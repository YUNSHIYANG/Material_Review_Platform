"""初始化数据表。首次创建超管时从环境变量读取初始凭据。"""
import argparse
import os

from .config import get_settings
from .database import SessionLocal, engine, prepare_schema
from .models import User
from .security import set_user_password

settings = get_settings()


def init_db():
    prepare_schema(engine)
    print("数据表创建完成")


def create_super_admin(username: str, password: str, email: str):
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            if existing.is_deleted or existing.role != "super_admin":
                raise SystemExit("指定的初始化账号已停用或角色不符，请核对 SUPER_ADMIN_USERNAME")
            print(f"超级管理员 {username} 已存在，跳过")
            return
        if not password or password.startswith("REPLACE_") or password == "Admin@1234":
            raise SystemExit("请设置独立的 SUPER_ADMIN_PASSWORD 后初始化")
        if settings.is_production and (len(password) < 12 or password in {settings.secret_key, settings.postgres_password}):
            raise SystemExit("生产环境超管初始密码至少 12 位，且不可与服务凭据相同")
        user = User(
            username=username,
            role="super_admin",
            real_name="超级管理员",
            email=email or "",
            password_changed_at=None,  # 首次登录强制改密
        )
        set_user_password(user, password, temporary=True)
        db.add(user)
        db.commit()
        print(f"超级管理员 {username} 创建成功（首次登录需修改密码）")
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="初始化数据库与超级管理员")
    parser.add_argument("-u", "--username", default=os.getenv("SUPER_ADMIN_USERNAME", "superadmin"))
    parser.add_argument("-p", "--password", default=os.getenv("SUPER_ADMIN_PASSWORD", ""))
    parser.add_argument("--email", default=os.getenv("SUPER_ADMIN_EMAIL", ""))
    args = parser.parse_args()

    init_db()
    create_super_admin(args.username, args.password, args.email)


if __name__ == "__main__":
    main()
