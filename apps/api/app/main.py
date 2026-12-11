# apps/api/app/main.py

import os
import uuid
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
if ENV_FILE.is_file():
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

from apps.api.app.api.router import api_router
from apps.api.app.deps import get_s3_client
from core.infrastructure.s3.client import allowed_bases
from core.infrastructure.auth.tokens import assert_jwt_configured
from core.infrastructure.sql.base import init_db


logger = logging.getLogger(__name__)


_PROD = os.getenv("HUB_ENV", "dev").strip().lower() in {"prod", "production"}


def _allowed_hosts() -> list[str]:
    hosts = [item.strip().lower() for item in os.getenv("ALLOWED_HOSTS", "").split(",") if item.strip()]
    if any(item == "*" for item in hosts):
        raise RuntimeError("ALLOWED_HOSTS не может быть *")
    if _PROD and not hosts:
        raise RuntimeError("В проде задайте ALLOWED_HOSTS=ваш.домен")
    return hosts or ["localhost", "127.0.0.1", "testserver"]


def _assert_prod_exposure() -> None:
    if not _PROD:
        return
    public = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if not public.startswith("https://") or "*" in public:
        raise RuntimeError("В проде задайте PUBLIC_BASE_URL=https://...")
    bad = [
        origin for origin in allowed_bases()
        if origin == "*" or "*" in origin or origin.startswith("http://")
    ]
    if bad:
        raise RuntimeError("В проде CORS не может содержать '*' или http://")
    _allowed_hosts()


_assert_prod_exposure()

app = FastAPI(
    title="HUB Dataset Annotation Platform (MVP)",
    version="1.0.0",
    docs_url=None if _PROD else "/docs",
    redoc_url=None if _PROD else "/redoc",
    openapi_url=None if _PROD else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(allowed_bases()),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    expose_headers=["X-Total-Count"],
    max_age=600,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=_allowed_hosts())


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/") and request.url.path != "/api/media":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = [
        {"loc": err.get("loc"), "msg": err.get("msg"), "type": err.get("type")}
        for err in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    request_id = uuid.uuid4().hex
    logger.exception("unhandled error request_id=%s path=%s", request_id, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "request_id": request_id},
    )


app.include_router(api_router)


@app.on_event("startup")
def startup_event():
    """Инициализирует БД и проверяет доступность S3 при старте приложения."""
    try:
        assert_jwt_configured()
        print("[OK] JWT_SECRET задан.")
    except Exception as exc:
        print(f"[ERROR] {exc}")
        raise

    try:
        init_db()
        print("[OK] Инициализация БД выполнена.")
    except Exception:
        logger.exception("DB init failed")
        print("[ERROR] Ошибка инициализации БД при старте")
        raise

    try:
        s3 = get_s3_client()
        s3.ensure_bucket()
        print(f"[OK] Storage ({'S3' if s3.is_remote else 'local'}) готов.")
    except Exception:
        logger.exception("Storage check failed")
        print("[ERROR] Не удалось проверить storage при старте")
        if get_s3_client().is_remote:
            raise


@app.get("/health", tags=["system"])
def health_check():
    """Эндпоинт проверки работоспособности сервиса."""
    return {"status": "ok", "service": "hub-backend-mvp"}