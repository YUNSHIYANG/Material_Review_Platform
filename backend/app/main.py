"""FastAPI 应用入口。"""
import logging
import os
import time
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .audit import client_meta
from .database import engine, prepare_schema
from .deps import TOKEN_COOKIE
from .routers import admin_router, auth, files, staff, super_admin, team
from .timeout_scanner import start_scheduler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")


def _setup_file_logging() -> None:
    """把应用与 uvicorn 的日志同时写入 LOG_DIR/app.log（配合持久卷挂载，容器重建不丢日志）。

    日志按 10MB 轮转、保留 5 份；stdout 输出保持原样（docker compose logs 仍可用）。
    """
    log_dir = os.environ.get("LOG_DIR", "/app/logs")
    try:
        os.makedirs(log_dir, exist_ok=True)
        handler = RotatingFileHandler(
            os.path.join(log_dir, "app.log"), maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        formatter = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        formatter.converter = lambda ts: time.gmtime(ts + 8 * 3600)  # 文件日志统一使用东八区时间
        handler.setFormatter(formatter)
        for name in ("", "uvicorn", "uvicorn.access", "uvicorn.error", "app"):
            logging.getLogger(name).addHandler(handler)
        logger.info("文件日志已启用：%s/app.log", log_dir)
    except Exception as e:  # noqa: BLE001 日志目录不可写时不影响服务启动
        logger.warning("文件日志初始化失败（忽略）：%s", e)


_setup_file_logging()

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        prepare_schema(engine)
    if not settings.smtp_host:
        logger.warning(
            "SMTP_HOST 未配置：系统邮件将全部发送失败（记录为 failed 并进入重试队列）。"
            "请在环境变量中配置 SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASSWORD/MAIL_FROM 后重启。"
        )
    scheduler = start_scheduler()
    yield
    if scheduler:
        scheduler.shutdown()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.allowed_origins, allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"],
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # 不向客户端回显请求体中的密码、令牌或其他字段原值。
    return JSONResponse(status_code=422, content={"detail": "请求参数不完整或格式有误"})


@app.middleware("http")
async def request_boundary(request: Request, call_next):
    if settings.is_production:
        if request.url.scheme != "https":
            return JSONResponse(status_code=400, content={"detail": "请使用 HTTPS 访问正式平台"})
    if request.url.path.startswith("/api/") and request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        browser = request.headers.get("X-Requested-With") == "ReviewPlatform"
        bearer = request.headers.get("Authorization", "").startswith("Bearer ")
        if TOKEN_COOKIE in request.cookies and not browser and not bearer:
            return JSONResponse(status_code=403, content={"detail": "请从平台页面提交"})
        if browser and origin and settings.is_production and origin != settings.site_base_url:
            return JSONResponse(status_code=403, content={"detail": "请求来源与平台不一致"})
    context = client_meta.set((request.client.host if request.client else None, request.headers.get("user-agent")))
    try:
        return await call_next(request)
    finally:
        client_meta.reset(context)


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(team.router)
app.include_router(staff.router)
app.include_router(admin_router.router)
app.include_router(super_admin.router)
app.include_router(files.router)

# ---- 前端静态资源（Docker 构建时拷贝到 static/，实现前后端同源） ----
STATIC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "static"))
_ASSETS_DIR = os.path.join(STATIC_DIR, "assets")


@app.middleware("http")
async def cache_control_middleware(request: Request, call_next):
    """SPA 缓存策略：index.html 必须每次重新校验（no-cache），避免重建后浏览器沿用旧壳；
    带内容哈希的资源文件可长期缓存（immutable），哈希变化即视为新 URL。"""
    response = await call_next(request)
    path = request.url.path
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if settings.is_production and request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path == "/" or path.endswith("index.html"):
        response.headers["Cache-Control"] = "no-cache"
    return response


def _serve_static(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not Found")
    file_path = os.path.join(STATIC_DIR, full_path)
    if full_path and os.path.isfile(file_path):
        return FileResponse(file_path)
    index = os.path.join(STATIC_DIR, "index.html")
    if os.path.isfile(index):
        return FileResponse(index)
    raise HTTPException(status_code=404, detail="Not Found")


if os.path.isdir(_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=_ASSETS_DIR), name="assets")

if os.path.isdir(STATIC_DIR):
    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        return _serve_static(full_path)
