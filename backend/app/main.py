from contextlib import asynccontextmanager
from logging import getLogger
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.external import router as external_api_router
from app.api.v1.realtime import router as ws_router
from app.api.v1.router import api_v1
from app.api.v1.whatsapp import public_router as whatsapp_public_router
from app.config import get_settings
from app.core.logging_config import configure_logging
from app.core.middleware import RateLimitMiddleware, RequestIDMiddleware, SecurityHeadersMiddleware
from app.db.session import AsyncSessionLocal, engine
from app.workers.scheduler import start_scheduler, stop_scheduler

_settings = get_settings()
configure_logging()
_logger = getLogger("app.startup")


@asynccontextmanager
async def lifespan(_: FastAPI):
    _logger.info("Starting %s (env=%s, debug=%s)", _settings.APP_NAME, _settings.APP_ENV, _settings.APP_DEBUG)
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()
        await engine.dispose()
        _logger.info("Shutdown complete")


app = FastAPI(
    title=_settings.APP_NAME,
    version="1.0.0",
    debug=_settings.APP_DEBUG,
    lifespan=lifespan,
)

# Middleware stack (outermost first). CORS is added last so it runs first.
app.add_middleware(RequestIDMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests=30, window_seconds=60)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["x-request-id"],
)

app.include_router(api_v1)
app.include_router(external_api_router)
app.include_router(ws_router)
app.include_router(whatsapp_public_router)
Path(_settings.STORAGE_ROOT).mkdir(parents=True, exist_ok=True)
app.mount(_settings.PUBLIC_STORAGE_URL, StaticFiles(directory=_settings.STORAGE_ROOT), name="storage")


@app.get("/health")
async def health():
    """Liveness probe — process is up. Returns 200 even if DB is down."""
    return {"status": "ok", "app": _settings.APP_NAME, "env": _settings.APP_ENV, "version": app.version}


@app.get("/healthz")
async def healthz():
    """Kubernetes-style liveness probe (alias)."""
    return {"status": "ok"}


@app.get("/readyz")
async def readyz():
    """Readiness probe — checks DB connectivity. Returns 503 if DB is unreachable."""
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {"status": "ready", "checks": {"database": "ok"}}
    except Exception as exc:  # pragma: no cover — network-dependent
        return JSONResponse({"status": "not_ready", "checks": {"database": str(exc)}}, status_code=503)


@app.get("/")
async def root():
    return {
        "name": _settings.APP_NAME,
        "version": app.version,
        "docs_url": "/docs",
        "openapi_url": "/openapi.json",
        "health": "/health",
        "readiness": "/readyz",
    }
