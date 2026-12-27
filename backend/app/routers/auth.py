"""认证路由：登录、登出、修改密码、当前用户。"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..audit import write_audit
from ..config import get_settings
from ..deps import get_current_user, TOKEN_COOKIE
from ..models import LoginSession, User
from ..schemas import ChangePasswordIn, LoginIn, LoginOut
from ..security import (
    check_login_lock,
    create_access_token,
    record_login_failure,
    revoke_sessions,
    set_user_password,
    unlock_user,
    verify_password,
)
from ..utils import utcnow

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginOut, response_model_exclude_none=True)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == data.username).with_for_update().first()
    if user is None or user.is_deleted:
        # 统一错误信息，避免枚举用户名
        raise HTTPException(status_code=400, detail="用户名或密码错误")
    check_login_lock(user)
    if not verify_password(data.password, user.password_hash):
        record_login_failure(user)
        write_audit(db, user.id, "LOGIN_FAILED", outcome="denied",
                    remark="登录失败，账号已锁定" if user.locked_until else "登录失败")
        db.commit()
        if user.locked_until and user.locked_until > utcnow():
            raise HTTPException(status_code=423, detail="连续登录失败次数过多，账户已锁定30分钟")
        raise HTTPException(status_code=400, detail="用户名或密码错误")

    unlock_user(user)
    token = create_access_token(db, user)
    write_audit(db, user.id, "LOGIN", remark="登录成功")
    db.commit()
    browser = request.headers.get("X-Requested-With") == "ReviewPlatform"
    if browser:
        settings = get_settings()
        response.set_cookie(TOKEN_COOKIE, token, httponly=True, secure=settings.is_production,
                            samesite="strict", path="/api", max_age=settings.token_expire_hours * 3600)
    return LoginOut(
        access_token=None if browser else token,
        role=user.role,
        username=user.username,
        real_name=user.real_name or user.username,
        need_password_change=user.password_changed_at is None,
    )


@router.post("/change-password")
def change_password(data: ChangePasswordIn, response: Response, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.refresh(user, with_for_update=True)
    if user.is_deleted or not verify_password(data.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="原密码错误")
    if data.old_password == data.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与原密码相同")
    set_user_password(user, data.new_password)
    revoke_sessions(db, user.id)
    write_audit(db, user.id, "CHANGE_PASSWORD", target_user_id=user.id, remark="自主改密，已结束全部会话")
    db.commit()
    _clear_cookie(response)
    return {"message": "密码修改成功，请重新登录"}


def _clear_cookie(response: Response):
    response.delete_cookie(TOKEN_COOKIE, path="/api", httponly=True,
                           secure=get_settings().is_production, samesite="strict")


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    db.query(LoginSession).filter_by(id=request.state.session_id, user_id=user.id).delete()
    write_audit(db, user.id, "LOGOUT", remark="退出当前会话")
    db.commit()
    _clear_cookie(response)
    return {"message": "已退出登录"}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "real_name": user.real_name or user.username,
        "email": user.email,
        "need_password_change": user.password_changed_at is None,
        "current_pending_count": user.current_pending_count,
        "total_completed_count": user.total_completed_count,
    }
