"""Smoke tests — run with `pytest -q`.

These hit the in-process FastAPI app via httpx.ASGITransport; they don't talk to
PostgreSQL. The goal is to validate router wiring + import graph stays healthy.
"""
import asyncio
import os
import sys
from pathlib import Path

import pytest

# Make sure the backend root is on sys.path when running `pytest tests/`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Ensure required env vars are present for app import.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@127.0.0.1:65535/test")
os.environ.setdefault("DATABASE_URL_SYNC", "postgresql+psycopg2://test:test@127.0.0.1:65535/test")
os.environ.setdefault("JWT_SECRET", "test-secret-32-bytes-minimum-okay-1234567890")
os.environ.setdefault("ENABLE_WEBHOOK_WORKER", "false")
os.environ.setdefault("ENABLE_CAMPAIGN_WORKER", "false")


def _client():
    """Return an httpx.AsyncClient mounted on the FastAPI app, lifespan disabled.

    We intentionally avoid `lifespan="on"` so the APScheduler doesn't try to
    connect to PostgreSQL during tests.
    """
    import httpx
    from app.main import app
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def test_app_imports():
    """Confirm the FastAPI module imports cleanly with the configured env."""
    from app.main import app
    assert app.title.startswith("IonoraConnect")
    paths = {getattr(r, "path", "") for r in app.routes}
    # Sanity check: a handful of key routes are present.
    for required in [
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/contacts",
        "/api/v1/chat/contacts",
        "/api/v1/campaigns",
        "/api/v1/templates",
        "/api/v1/bots/replies",
        "/api/v1/whatsapp/status",
        "/api/v1/dashboard/vendor",
        "/api/v1/subscriptions",
        "/api/v1/admin/plans",
        "/api/v1/webhooks/stripe",
        "/api/v1/home/contact",
        "/whatsapp-webhook/{vendor_id}",
        "/ws/vendor/{vendor_id}",
        "/health",
    ]:
        assert required in paths, f"missing route: {required}"


@pytest.mark.asyncio
async def test_health_endpoint():
    async with _client() as client:
        res = await client.get("/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"


@pytest.mark.asyncio
async def test_openapi_lists_payment_webhooks():
    async with _client() as client:
        res = await client.get("/openapi.json")
        assert res.status_code == 200
        spec = res.json()
        for path in [
            "/api/v1/webhooks/stripe",
            "/api/v1/webhooks/razorpay",
            "/api/v1/webhooks/paypal",
            "/api/v1/webhooks/paystack",
            "/api/v1/webhooks/yoomoney",
            "/api/v1/webhooks/phonepe",
        ]:
            assert path in spec["paths"], f"missing webhook path: {path}"


@pytest.mark.asyncio
async def test_unauthenticated_endpoints_return_401():
    async with _client() as client:
        for path in ["/api/v1/auth/me", "/api/v1/contacts", "/api/v1/dashboard/vendor"]:
            res = await client.get(path)
            assert res.status_code == 401, f"{path} should be 401 without auth, got {res.status_code}"


@pytest.mark.asyncio
async def test_security_headers_and_request_id():
    """Every response must carry the production security headers + request-id."""
    async with _client() as client:
        res = await client.get("/health")
        assert res.status_code == 200
        assert res.headers.get("x-content-type-options") == "nosniff"
        assert res.headers.get("x-frame-options") == "DENY"
        assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
        assert "strict-transport-security" in res.headers
        assert res.headers.get("x-request-id"), "x-request-id header should be present"


@pytest.mark.asyncio
async def test_healthz_and_root():
    async with _client() as client:
        for path in ["/health", "/healthz"]:
            res = await client.get(path)
            assert res.status_code == 200, path
        root = await client.get("/")
        assert root.status_code == 200
        body = root.json()
        assert "docs_url" in body
        assert body.get("readiness") == "/readyz"
