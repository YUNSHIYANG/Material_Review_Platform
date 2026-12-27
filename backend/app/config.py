"""应用配置：全部可通过环境变量 / .env 覆盖。"""
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit
import secrets

from sqlalchemy.engine import make_url

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    app_name: str = "材料协同审核平台"
    # 安全
    app_env: Literal["development", "production"] = "development"
    secret_key: str = Field(default="", repr=False)
    token_expire_hours: int = Field(default=12, ge=1)
    cors_origins: str = ""
    # 数据库 / Redis
    database_url: str = Field(default="sqlite:///./dev.db", repr=False)
    postgres_password: str = Field(default="", repr=False)
    redis_url: str = "redis://localhost:6379/0"
    auto_create_tables: bool = True
    # 文件
    upload_dir: str = "uploads"
    max_file_size_mb: int = Field(default=50, ge=1, le=2048)
    first_review_count: int = Field(default=2, ge=1, le=20)
    # 业务阈值
    timeout_hours: int = 72
    cycle_threshold: int = 3          # 同人循环 ≥ 3 次挂起
    global_reassign_threshold: int = 5  # 全局重分配 ≥ 5 次挂起
    assignment_pending_multiplier: float = 2.0  # 分配算法：待办数 < 平均待办数*此倍数 才参与本轮分配
    cron_interval_minutes: int = 5
    # 登录安全
    login_fail_limit: int = 5
    login_lock_minutes: int = 30
    # 邮件
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = Field(default="", repr=False)
    smtp_use_ssl: bool = True
    mail_from: str = "review@example.com"
    site_base_url: str = "http://localhost:8000"
    # 锁
    lock_ttl: int = 30
    cron_lock_ttl: int = 600


    @property
    def is_production(self):
        return self.app_env == "production"

    @property
    def allowed_origins(self):
        return [s.strip() for s in self.cors_origins.split(",") if s.strip()]

    def model_post_init(self, context):
        self.site_base_url = self.site_base_url.rstrip("/")
        url = make_url(self.database_url)
        if self.postgres_password and url.get_backend_name() == "postgresql":
            url = url.set(password=self.postgres_password)
            self.database_url = url.render_as_string(hide_password=False)
        if not self.is_production:
            if not self.secret_key:
                self.secret_key = secrets.token_urlsafe(48)
            return
        if (len(self.secret_key.strip()) < 32 or self.secret_key.lower().startswith(
                ("replace_", "change_me", "please_change"))):
            raise ValueError("生产环境必须配置独立随机 SECRET_KEY，至少 32 字符")
        if url.get_backend_name() != "postgresql" or not url.password or len(url.password) < 16:
            raise ValueError("生产环境要求 PostgreSQL 和独立的数据库密码，至少 16 字符")
        if url.password == self.secret_key or url.password.lower().startswith("replace_"):
            raise ValueError("请单独设置数据库密码")
        for origin in [self.site_base_url, *self.allowed_origins]:
            parts = urlsplit(origin)
            if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                    or "*" in origin or parts.path or parts.query or parts.fragment):
                raise ValueError("正式站点与允许来源必须为明确的 HTTPS 地址，不能含路径或通配符")


@lru_cache
def get_settings() -> Settings:
    return Settings()
