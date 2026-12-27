"""超管设置、附件边界、工单初审人数及补审回归测试。"""
from datetime import timedelta

import pytest
from fastapi import HTTPException

from app.assignment import assign_first_review
from app.config import get_settings
from app.config_store import set_config
from app.flows import submit_admin_review, submit_staff_review, supplement_first_review, withdraw_staff_review
from app.models import AdminAuditLog, Submission, User
from app.routers.admin_router import detail
from app.routers.super_admin import recommend_staff
from app.routers.team import _build_anonymous_chain
from app.security import create_access_token
from app.utils import utcnow
from conftest import make_submission, make_user


def headers(db, user):
    return {"Authorization": f"Bearer {create_access_token(db, user)}"}


def test_config_permissions_validation_and_audit(client, db):
    boss = headers(db, make_user(db, "super_admin", real_name="超管"))
    team = headers(db, make_user(db, "team", real_name="团队"))
    url = "/api/super/config"
    before = client.get(url, headers=boss).json()
    assert before["max_file_size_mb"] == 50
    assert before["first_review_count"] == 2
    changes = dict(max_file_size_mb=80, first_review_count=3, password="Passw0rd!x")
    assert client.put(url, headers=team, json=changes).status_code == 403
    assert client.put(url, headers=boss, json={**changes, "password": "wrong"}).status_code == 403
    for key, value in [
        ("first_review_count", 0), ("first_review_count", 21), ("first_review_count", 2.5),
        ("max_file_size_mb", -1), ("max_file_size_mb", 2049), ("max_file_size_mb", True),
    ]:
        assert client.put(url, headers=boss, json={**changes, key: value}).status_code == 422
    assert client.get(url, headers=boss).json() == before
    assert client.put(url, headers=boss, json=changes).status_code == 200
    after = client.get(url, headers=boss).json()
    assert after == {**before, "max_file_size_mb": 80, "first_review_count": 3}
    audit = db.query(AdminAuditLog).filter_by(operation_type="CONFIG_UPDATE").one()
    assert audit.snapshot_before == {"config": before}
    assert audit.snapshot_after == {"config": after}
    assert client.get("/api/team/upload-config", headers=team).json() == {"max_file_size_mb": 80}


def test_upload_limit_and_single_reviewer(client, db, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path))
    team = headers(db, make_user(db, "team", real_name="团队"))
    reviewer = make_user(db, "staff", real_name="甲")
    for name in ("A", "B"):
        make_user(db, "admin", real_name=name)
    set_config(db, "first_review_count", 1)
    set_config(db, "max_file_size_mb", 1)
    db.commit()

    def upload(size):
        return client.post("/api/team/submissions", headers=team, files={"file": ("材料.zip", b"x" * size)})

    assert upload(1024 * 1024 + 1).status_code == 413
    assert db.query(Submission).count() == 0
    assert not list(tmp_path.iterdir())
    response = upload(1024 * 1024)
    assert response.status_code == 200, response.text
    sub = db.get(Submission, response.json()["submission_id"])
    assert sub.required_reviewers == len(sub.staff_reviews) == 1
    submit_staff_review(db, sub, reviewer, True, "同意")
    assert sub.status == "admin_reviewing"


def test_three_reviews_use_snapshot_and_respect_exclusions(db):
    team = make_user(db, "team", real_name="团队", member_student_ids=["0"])
    staff = [make_user(db, "staff", real_name=f"审核员{i}", student_id=str(i)) for i in range(4)]
    staff[3].current_pending_count = 10
    for name in ("A", "B"):
        make_user(db, "admin", real_name=name)
    set_config(db, "first_review_count", 3)
    sub = make_submission(db, team)
    assign_first_review(db, sub, team)
    db.commit()
    set_config(db, "first_review_count", 1)
    db.expire_all()
    assert sub.required_reviewers == 3
    assert {r.reviewer_id for r in sub.staff_reviews} == {u.id for u in staff[1:]}
    for user in staff[1:3]:
        submit_staff_review(db, sub, user, True, "通过")
    assert sub.status == "first_reviewing"
    row = next(r for r in sub.staff_reviews if r.reviewer_id == staff[1].id)
    row.personal_deadline = utcnow() + timedelta(hours=1)
    withdraw_staff_review(db, sub, staff[1])
    assert row.delay_used
    submit_staff_review(db, sub, staff[1], True, "通过")
    submit_staff_review(db, sub, staff[3], True, "通过")
    assert sub.status == "admin_reviewing"
    admin = db.get(User, sub.assigned_admin_id)
    assert detail(sub.id, db, admin)["completion"] == "3/3"
    submit_admin_review(db, sub, admin, True, "同意", sub.version)
    labels = [r["reviewer_label"] for r in _build_anonymous_chain(db, sub)]
    assert len(set(labels)) == 4
    assert make_submission(db, team, submit_round=2).required_reviewers == 2  # 旧工单无快照


def test_shortage_and_supplement_use_original_required_count(db):
    team = make_user(db, "team", real_name="团队", member_student_ids=["0"])
    boss = make_user(db, "super_admin", real_name="超管")
    staff = [make_user(db, "staff", real_name=f"审核员{i}", student_id=str(i)) for i in range(3)]
    set_config(db, "first_review_count", 3)
    sub = make_submission(db, team)
    tasks = assign_first_review(db, sub, team)
    db.commit()
    assert "不足3人" in tasks[0]["content"]
    assert sub.can_supplement
    set_config(db, "first_review_count", 1)
    staff.append(make_user(db, "staff", real_name="审核员3", student_id="3"))
    ids = recommend_staff(sub.id, db, boss)["recommended_ids"]
    assert set(ids) == {u.id for u in staff[1:]}
    for invalid in [ids[:2], ids[:2] + [ids[0]], ids[:2] + [staff[0].id]]:
        with pytest.raises(HTTPException):
            supplement_first_review(db, sub, boss, invalid, sub.version, None, None)
    supplement_first_review(db, sub, boss, ids, sub.version, None, None)
    db.commit()
    db.expire_all()
    assert not sub.can_supplement
    assert len(sub.staff_reviews) == 3
    for user in staff[1:]:
        submit_staff_review(db, sub, user, True, "同意")
    assert sub.first_review_skip_reason is None
