"""FastAPI 依赖：鉴权与角色校验。"""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .database import get_db
from .models import LoginSession, User
from .utils import utcnow
from .security import decode_access_token

TOKEN_COOKIE = "access_token"


def _token_from_request(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return request.cookies.get(TOKEN_COOKIE, "")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _token_from_request(request)
    if not token:
        raise HTTPException(status_code=401, detail="未登录或登录已失效")
    payload = decode_access_token(token)
    session = db.query(LoginSession).filter_by(id=payload["jti"]).first()
    if not session or session.expires_at <= utcnow() or str(session.user_id) != payload["sub"]:
        raise HTTPException(status_code=401, detail="登录已失效，请重新登录")
    user = db.get(User, session.user_id)
    if not user or user.is_deleted or user.role != payload["role"]:
        raise HTTPException(status_code=401, detail="账号不存在或登录已失效")
    request.state.session_id = session.id
    if user.password_changed_at is None and request.url.path not in {
        "/api/auth/me", "/api/auth/change-password", "/api/auth/logout",
    }:
        raise HTTPException(status_code=403, detail="NEED_PASSWORD_CHANGE")
    return user


def require_role(*roles: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="没有操作权限")
        return user

    return checker
