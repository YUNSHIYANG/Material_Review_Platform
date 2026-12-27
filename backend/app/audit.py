"""超管操作审计：统一快照结构与写审计。"""
from contextvars import ContextVar

from sqlalchemy.orm import Session

from .models import AdminAuditLog, AdminReview, Submission, User


# 请求内记录连接来源。后台任务没有 HTTP 请求。
client_meta = ContextVar("client_meta", default=(None, None))


def build_snapshot(db: Session, submission: Submission, admin: User | None = None, staff: User | None = None) -> dict:
    admin_review = db.query(AdminReview).filter(AdminReview.submission_id == submission.id).first()
    return {
        "submission": {
            "status": submission.status,
            "first_review_required_count": submission.required_reviewers,
            "assigned_admin_id": submission.assigned_admin_id,
            "is_admin_pending_deducted": submission.is_admin_pending_deducted,
            "cycle_count": submission.cycle_count,
            "total_reassign_count": submission.total_reassign_count,
            "reassign_history": list(submission.reassign_history or []),
            "intervention_reset_count": submission.intervention_reset_count,
            "version": submission.version,
        },
        "admin": (
            {
                "current_pending_count": admin.current_pending_count,
                "total_completed_count": admin.total_completed_count,
                "system_forced_penalty": admin.system_forced_penalty,
            }
            if admin
            else None
        ),
        "admin_review": (
            {
                "id": admin_review.id,
                "admin_id": admin_review.admin_id,
                "final_result": admin_review.final_result,
                "admin_comment": admin_review.admin_comment,
                "reviewed_at": admin_review.reviewed_at.isoformat() if admin_review.reviewed_at else None,
                "is_system_forced": admin_review.is_system_forced,
            }
            if admin_review
            else None
        ),
        "staff": (
            {
                "current_pending_count": staff.current_pending_count,
                "total_completed_count": staff.total_completed_count,
            }
            if staff
            else None
        ),
    }


def write_audit(
    db: Session,
    operator_id: int,
    operation_type: str,
    target_user_id: int | None = None,
    target_submission_id: int | None = None,
    snapshot_before: dict | None = None,
    snapshot_after: dict | None = None,
    remark: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    outcome: str = "success",
) -> None:
    ip, ua = client_meta.get() if operator_id else (None, None)
    actor = db.get(User, operator_id) if operator_id else None
    db.add(
        AdminAuditLog(
            operator_id=operator_id or None,
            operator_name=actor.username if actor else "系统任务",
            operator_role=actor.role if actor else "system",
            outcome=outcome,
            operation_type=operation_type,
            target_user_id=target_user_id,
            target_submission_id=target_submission_id,
            snapshot_before=snapshot_before,
            snapshot_after=snapshot_after,
            remark=remark,
            ip_address=(ip_address or ip or "")[:45] or None,
            user_agent=(user_agent or ua or "")[:255] or None,
        )
    )
    db.flush()
