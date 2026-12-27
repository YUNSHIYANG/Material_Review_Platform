"""数据库引擎与会话管理。"""
import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import get_settings

logger = logging.getLogger("app")

settings = get_settings()

_engine_kwargs = {"pool_pre_ping": True}
if settings.database_url.startswith("sqlite"):
    _engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(settings.database_url, future=True, **_engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)

Base = declarative_base()


def sync_missing_columns(db_bind, base) -> None:
    """幂等补齐：为已存在的表添加模型中新增的列。

    Base.metadata.create_all 只会创建缺失的“表”，不会给已有表加“列”；
    Docker 持久卷（pgdata）升级旧库时若缺列，SQLAlchemy 查询将直接报错。
    此处用最简 ALTER TABLE ADD COLUMN 补齐（不补外键/索引），SQLite 与 PostgreSQL 均适用。
    """
    from sqlalchemy import inspect, text

    inspector = inspect(db_bind)
    existing_tables = set(inspector.get_table_names())
    with db_bind.begin() as conn:
        for table in base.metadata.sorted_tables:
            if table.name not in existing_tables:
                continue
            existing_cols = {c["name"] for c in inspector.get_columns(table.name)}
            for col in table.columns:
                if col.name in existing_cols:
                    continue
                col_type = col.type.compile(dialect=db_bind.dialect)
                ddl = f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col_type}'
                conn.execute(text(ddl))
                logger.info("补齐缺失列：%s.%s", table.name, col.name)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def supports_row_lock(db) -> bool:
    """SQLite 不支持 FOR UPDATE / SKIP LOCKED，仅 PG/MySQL 使用行锁。"""
    return db.bind.dialect.name in ("postgresql", "mysql", "mariadb")


def prepare_schema(bind):
    """初始化或升级，兼容已有数据卷。清理已改密及已删除账号原先留存的明文。"""
    from sqlalchemy import inspect, text, update
    from .models import AdminAuditLog, User

    sync_missing_columns(bind, Base)
    Base.metadata.create_all(bind=bind)
    cols = inspect(bind).get_columns("admin_audit_logs")
    legacy = any(c["name"] == "operator_id" and not c["nullable"] for c in cols)
    with bind.begin() as conn:
        if legacy and bind.dialect.name == "postgresql":
            conn.execute(text("ALTER TABLE admin_audit_logs ALTER COLUMN operator_id DROP NOT NULL"))
        elif legacy and bind.dialect.name == "sqlite":
            # 旧版 SQLite 用 0 代表系统，保留全部原始记录和主键，迁移为可空外键。
            table = AdminAuditLog.__table__
            if {c["name"] for c in cols} != set(table.columns.keys()):
                raise RuntimeError("检测到自定义审计表，请先人工迁移 operator_id 为可空字段")
            if not conn.connection.driver_connection.in_transaction:
                conn.exec_driver_sql("BEGIN IMMEDIATE")
            conn.exec_driver_sql("ALTER TABLE admin_audit_logs RENAME TO admin_audit_logs_legacy")
            table.create(conn)
            columns = ", ".join(table.columns.keys())
            select_cols = ", ".join("NULLIF(operator_id, 0)" if n == "operator_id" else n
                                    for n in table.columns.keys())
            conn.exec_driver_sql(f"INSERT INTO admin_audit_logs ({columns}) SELECT {select_cols} "
                                 "FROM admin_audit_logs_legacy")
            conn.exec_driver_sql("DROP TABLE admin_audit_logs_legacy")
        result = conn.execute(
            update(User.__table__).where(
                User.plain_password.is_not(None),
                User.password_changed_at.is_not(None) | User.is_deleted.is_(True),
            ).values(plain_password=None, updated_at=User.updated_at)
        )
        if result.rowcount:
            logger.info("已清理 %s 条已改密或已停用账号的历史明文", result.rowcount)
