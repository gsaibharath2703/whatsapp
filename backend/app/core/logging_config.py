"""Structured logging setup — JSON output to stdout in production, key=value in dev.

Configures the root logger plus uvicorn / sqlalchemy / fastapi loggers so they
flow through a single formatter, and ensures `request_id` from the contextvar
is included automatically.
"""
from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone

from app.config import get_settings

_request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)


def set_request_id(value: str | None) -> None:
    _request_id_ctx.set(value)


def get_request_id() -> str | None:
    return _request_id_ctx.get()


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        rid = get_request_id()
        if rid:
            payload["request_id"] = rid
        for key in ("method", "path", "status_code", "duration_ms", "user_id", "vendor_id"):
            if key in record.__dict__:
                payload[key] = record.__dict__[key]
        return json.dumps(payload, default=str)


class _DevFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        rid = get_request_id()
        prefix = f"[{rid}] " if rid else ""
        base = f"{datetime.now(timezone.utc).strftime('%H:%M:%S')} {record.levelname:<7} {record.name}: {prefix}{record.getMessage()}"
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return base


def configure_logging() -> None:
    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    if settings.APP_ENV in {"production", "staging"}:
        handler.setFormatter(_JsonFormatter())
    else:
        handler.setFormatter(_DevFormatter())

    level = logging.DEBUG if settings.APP_DEBUG else logging.INFO

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)

    # Quiet noisy libraries unless DEBUG explicitly requested.
    for noisy in ("sqlalchemy.engine", "asyncpg", "httpcore", "httpx", "watchfiles"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    # Uvicorn's access logger writes its own format; align it with ours.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        log = logging.getLogger(name)
        log.handlers = [handler]
        log.propagate = False
        log.setLevel(level)
