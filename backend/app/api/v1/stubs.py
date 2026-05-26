"""Stub routers for features that arrive in Phase B+. Each returns a structured
'feature_pending' response so the frontend can render a clean placeholder.
"""
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, require_vendor


def _make_stub(prefix: str, tag: str, name: str) -> APIRouter:
    r = APIRouter(prefix=prefix, tags=[tag])

    @r.get("")
    async def _index(_: Annotated[AuthContext, Depends(require_vendor)]):  # noqa: ANN202
        return {
            "feature": name,
            "status": "pending",
            "message": (
                f"The {name} module is planned for Phase B. "
                "Inventory complete; implementation pending."
            ),
        }

    return r


contacts = _make_stub("/contacts", "contacts", "Contacts")
campaigns = _make_stub("/campaigns", "campaigns", "Campaigns")
templates = _make_stub("/templates", "templates", "Templates")
chat = _make_stub("/chat", "chat", "Chat")
bots = _make_stub("/bots", "bots", "Bot Replies / Flows")
whatsapp = _make_stub("/whatsapp", "whatsapp", "WhatsApp Cloud API")
subscriptions = _make_stub("/subscriptions", "subscriptions", "Subscriptions")
media = _make_stub("/media", "media", "Media Library")
translations = _make_stub("/translations", "translations", "Translations")
pages = _make_stub("/pages", "pages", "CMS Pages")
