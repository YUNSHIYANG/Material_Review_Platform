"""密码哈希、Token、密码复杂度与登录锁定逻辑。"""
import re
import secrets
import string
from datetime import timedelta

import bcrypt
import jwt
from fastapi import HTTPException

from .config import get_settings
from .models import LoginSession
from .utils import utcnow

settings = get_settings()

COMPLEXITY_RE = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9]).{8,}$")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def set_user_password(user, plaintext: str, *, temporary: bool = False) -> None:
    """只有开户和重置操作能显式保留待发放密码。"""
    validate_password_complexity(plaintext)
    user.password_hash = hash_password(plaintext)
    user.password_changed_at = None if temporary else utcnow()
    user.plain_password = plaintext if temporary else None


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def validate_password_complexity(password: str):
    if len((password or "").encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="密码最多 72 个 UTF-8 字节")
    if not COMPLEXITY_RE.match(password or ""):
        raise HTTPException(
            status_code=400,
            detail="密码长度不少于8位，且须同时包含大写字母、小写字母、数字和特殊字符",
        )


def generate_temp_password(length: int = 8) -> str:
    """生成含大小写字母+数字+特殊字符的 8 位临时密码。"""
    random = secrets.SystemRandom()

    lower = random.choice(string.ascii_lowercase)
    upper = random.choice(string.ascii_uppercase)
    digit = random.choice(string.digits)
    special = random.choice("!@#$%^&*")
    rest = "".join(
        random.choices(string.ascii_letters + string.digits + "!@#$%^&*", k=length - 4)
    )
    chars = list(lower + upper + digit + special + rest)
    random.shuffle(chars)
    return "".join(chars)


def create_access_token(db, user) -> str:
    now = utcnow()
    expires = now + timedelta(hours=settings.token_expire_hours)
    sid = secrets.token_urlsafe(32)
    db.query(LoginSession).filter(LoginSession.expires_at <= now).delete(synchronize_session=False)
    db.add(LoginSession(id=sid, user_id=user.id, expires_at=expires))
    db.flush()
    return jwt.encode(
        {"sub": str(user.id), "role": user.role, "jti": sid, "exp": expires, "iat": now},
        settings.secret_key, algorithm="HS256",
    )


def revoke_sessions(db, user_id: int) -> None:
    db.query(LoginSession).filter_by(user_id=user_id).delete(synchronize_session="fetch")


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"],
                          options={"require": ["sub", "role", "jti", "exp", "iat"]})
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="登录已失效，请重新登录")


def check_login_lock(user) -> None:
    """锁定期间的所有登录尝试：返回锁定错误，且不更新任何计数字段。"""
    if user.locked_until and user.locked_until > utcnow():
        raise HTTPException(status_code=423, detail="账户已锁定，请30分钟后再试")


def record_login_failure(user) -> None:
    user.login_fail_count += 1
    if user.login_fail_count >= settings.login_fail_limit:
        user.locked_until = utcnow() + timedelta(minutes=settings.login_lock_minutes)


def unlock_user(user) -> None:
    user.login_fail_count = 0
    user.locked_until = None
