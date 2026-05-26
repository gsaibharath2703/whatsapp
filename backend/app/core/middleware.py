"""Production middleware: request-id propagation, security headers, simple
in-memory rate limit for auth-style endpoints, request access log.

Keep these middleware lightweight — they sit on every request.
"""
from __future__ import annotations

import time
import uuid
from collections import deque
from logging import getLogger
from typing import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

from app.core.logging_config import set_request_id

_logger = getLogger("app.access")


class RequestIDMiddleware(BaseHTTPMiddleware):
    HEADER = "x-request-id"

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get(self.HEADER) or uuid.uuid4().hex[:16]
        set_request_id(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            set_request_id(None)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers[self.HEADER] = rid
        _logger.info(
            "%s %s -> %d (%sms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply baseline security headers. API responses are JSON, so CSP can be strict;
    static-storage responses get a relaxed Cache-Control."""

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        response.headers.setdefault("x-content-type-options", "nosniff")
        response.headers.setdefault("x-frame-options", "DENY")
        response.headers.setdefault("referrer-policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("permissions-policy", "geolocation=(), microphone=(), camera=()")
        # HSTS is only meaningful behind TLS — emit it anyway; reverse-proxy will dedupe.
        response.headers.setdefault("strict-transport-security", "max-age=31536000; includeSubDomains")
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory rolling-window rate limiter for sensitive endpoints.

    Suitable for single-process production; in a multi-worker setup, swap for a
    Redis-backed counter (the protected-path list stays the same).
    """

    PROTECTED_PREFIXES = (
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/reset-password",
        "/api/v1/auth/2fa/challenge",
        "/api/v1/auth/2fa/recovery",
    )

    def __init__(self, app, *, max_requests: int = 30, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}

    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if not any(request.url.path.startswith(p) for p in self.PROTECTED_PREFIXES):
            return await call_next(request)
        ip = (request.client.host if request.client else "anonymous") or "anonymous"
        # Account for trusted proxy header.
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            ip = forwarded.split(",", 1)[0].strip() or ip
        key = f"{ip}:{request.url.path}"
        now = time.monotonic()
        window_start = now - self.window_seconds
        bucket = self._hits.setdefault(key, deque())
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            retry_after = int(self.window_seconds - (now - bucket[0])) + 1
            return JSONResponse(
                {"detail": "rate_limited"},
                status_code=429,
                headers={"retry-after": str(max(retry_after, 1))},
            )
        bucket.append(now)
        return await call_next(request)
