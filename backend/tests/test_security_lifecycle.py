"""账号生命周期、凭据发放、部署设置及审计回归。"""
import io

import openpyxl
import pytest
from sqlalchemy import create_engine

from app.config import Settings, get_settings
from app.database import Base, prepare_schema
from app.models import AdminAuditLog, EmailLog, LoginSession, User
from app.utils import utcnow
from conftest import make_user

INITIAL = "Passw0rd!x"
WEB = {"X-Requested-With": "ReviewPlatform"}


def sign_in(client, name, password=INITIAL):
    response = client.post("/api/auth/login", json={"username": name, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_logout_and_browser_session(client, db):
    user = make_user(db, "team", username="demo")
    db.commit()
    other_device = sign_in(client, user.username)
    result = client.post("/api/auth/login", headers=WEB, json={"username": user.username, "password": INITIAL})
    assert "access_token" not in result.json()
    assert "httponly" in result.headers["set-cookie"].lower()
    assert "samesite=strict" in result.headers["set-cookie"].lower()
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 403
    assert client.post("/api/auth/logout", headers=WEB).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=other_device).status_code == 200
    assert db.query(LoginSession).count() == 1
    assert client.post("/api/auth/logout", headers=other_device).status_code == 200
    assert db.query(LoginSession).count() == 0


def test_migration_preserves_unclaimed_credentials_and_audits(tmp_path):
    engine = create_engine("sqlite:///" + (tmp_path / "migration.db").as_posix())
    # 使用旧版非空 operator_id 的审计表，模拟存量 SQLite 升级。
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE admin_audit_logs (id INTEGER PRIMARY KEY, "
                             "operator_id INTEGER NOT NULL, operation_type VARCHAR(30) NOT NULL, created_at DATETIME NOT NULL)")
        conn.exec_driver_sql("INSERT INTO admin_audit_logs VALUES (17, 0, 'TIMEOUT_CYCLE_ALERT', '2026-08-01 12:10:50')")
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for name, changed, deleted in [("pending", None, False), ("used", utcnow(), False), ("gone", None, True)]:
            conn.execute(User.__table__.insert().values(
                username=name, password_hash="unchanged", plain_password="old", role="team",
                password_changed_at=changed, is_deleted=deleted))
    prepare_schema(engine)
    prepare_schema(engine)
    with engine.connect() as conn:
        assert conn.exec_driver_sql("select id, operator_id, operation_type, created_at from admin_audit_logs").one() == (
            17, None, "TIMEOUT_CYCLE_ALERT", "2026-08-01 12:10:50")
        assert dict(conn.exec_driver_sql("select username, plain_password from users").all()) == {
            "pending": "old", "used": None, "gone": None}
    engine.dispose()


def test_reset_change_and_credential_export(client, db):
    make_user(db, "super_admin", username="owner")
    team = make_user(db, "team", username="preview")
    db.commit()
    owner = sign_in(client, "owner")
    original = sign_in(client, "preview")
    url = "/api/super/users/export"

    def exported():
        r = client.post(url, headers=owner, json={"password": INITIAL})
        assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
        ws = openpyxl.load_workbook(io.BytesIO(r.content)).active
        return next(row[5] for row in ws.values if row[0] == "preview")

    for path in [url, "/api/super/submissions/download"]:
        assert client.get(path, headers=owner).status_code in (404, 405, 422)
        assert client.post(path, headers=owner).status_code == 422
        assert client.post(path, headers=owner, json={"password": "invalid"}).status_code == 403
    result = client.post(f"/api/super/users/{team.id}/reset-password", headers=owner, json={"password": INITIAL})
    temporary = result.json()["temp_password"]
    assert client.get("/api/auth/me", headers=original).status_code == 401
    assert exported() == temporary
    first = sign_in(client, "preview", temporary)
    second = sign_in(client, "preview", temporary)
    assert client.post("/api/auth/change-password", headers=first,
                       json={"old_password": temporary, "new_password": "UpdatedPass!234"}).status_code == 200
    assert db.query(LoginSession).filter_by(user_id=team.id).count() == 0
    assert client.get("/api/auth/me", headers=second).status_code == 401
    db.refresh(team)
    assert team.plain_password is None and exported() == "已修改（不显示）"
    rows = client.get("/api/super/audit-logs", headers=owner).json()
    assert not any(secret in str(rows) for secret in [INITIAL, temporary, "UpdatedPass!234", "invalid"])
    denied = [r for r in rows if r["operation_type"] == "VERIFY_FAILED"]
    assert len(denied) == 2 and all(r["outcome"] == "denied" and r["operator_name"] == "owner" for r in denied)


def test_role_and_account_changes(client, db):
    owner = make_user(db, "super_admin", username="boss")
    db.commit()
    h = sign_in(client, "boss")
    data = dict(username="reviewer", role="staff", real_name="审核员", student_id="T234",
                email="reviewer@example.com", password=INITIAL)
    key = client.post("/api/super/users", headers=h, json=data).json()["id"]
    url = f"/api/super/users/{key}"
    first = sign_in(client, "reviewer")
    assert client.put(url, headers=h, json={**data, "role": "admin"}).status_code == 200
    assert client.get("/api/auth/me", headers=first).status_code == 401
    assert client.put(url, headers=h, json={**data, "role": "staff"}).status_code == 200
    assert client.get("/api/auth/me", headers=first).status_code == 401
    second = sign_in(client, "reviewer")
    assert client.delete(url, headers=h).status_code == 200
    assert client.get("/api/auth/me", headers=second).status_code == 401
    assert db.get(User, key).plain_password is None
    rows = client.get("/api/super/audit-logs", headers=h,
                      params={"operation": "UPDATE_USER", "operator_id": owner.id}).json()
    assert len(rows) == 2 and all(r["ip_address"] for r in rows)
    assert rows[0]["snapshot_before"]["role"] == "admin"
    assert rows[0]["snapshot_after"]["role"] == "staff"
    older = client.get("/api/super/audit-logs", headers=h, params={"before_id": rows[0]["id"]}).json()
    assert older[0]["id"] == rows[1]["id"]
    assert INITIAL not in str(rows)


def test_mail_actions(client, db, monkeypatch):
    make_user(db, "super_admin", username="boss")
    log = EmailLog(recipient="demo@example.com", content="private body", status="failed")
    db.add(log)
    db.commit()
    h = sign_in(client, "boss")
    monkeypatch.setattr("app.routers.super_admin._attempt", lambda _: False)
    client.post(f"/api/super/emails/{log.id}/resend", headers=h)
    client.post("/api/super/emails/banner/dismiss", headers=h)
    assert db.query(AdminAuditLog).filter_by(operation_type="RESEND_EMAIL").one().outcome == "failed"
    assert db.query(AdminAuditLog).filter_by(operation_type="DISMISS_MAIL_ALERT").count() == 1
    assert "private body" not in client.get("/api/super/audit-logs", headers=h).text


def test_production_settings():
    config = dict(app_env="production", secret_key="test-secret-" + "A" * 40,
                  database_url="postgresql+psycopg://review@db:5432/review",
                  postgres_password="test-only-secret@:db", site_base_url="https://review.example.org")
    assert Settings(**config).is_production
    for key, bad in [("site_base_url", "http://localhost"), ("cors_origins", "*"), ("secret_key", ""),
                     ("postgres_password", "review"), ("database_url", "sqlite://")]:
        with pytest.raises(ValueError):
            Settings(**{**config, key: bad})


def test_production_https_cookie(client, db, monkeypatch):
    make_user(db, "team", username="team")
    db.commit()
    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "site_base_url", "https://review.example.org")
    assert client.get("/health").status_code == 400
    r = client.post(settings.site_base_url + "/api/auth/login", headers={**WEB, "Origin": settings.site_base_url},
                    json={"username": "team", "password": INITIAL})
    assert r.status_code == 200 and "secure" in r.headers["set-cookie"].lower()
    assert "strict-transport-security" in r.headers
