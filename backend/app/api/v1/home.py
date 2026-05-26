from __future__ import annotations

import io
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Configuration, Page, Translation, Vendor
from app.db.session import get_session
from app.services.mailer import send_template_email

router = APIRouter(prefix="/home", tags=["home"])


class ContactFormIn(BaseModel):
    name: str
    email: EmailStr
    subject: str | None = None
    message: str


@router.get("/landing")
async def landing(db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (
        await db.execute(select(Configuration).where(Configuration.config_key.like("general.%")))
    ).scalars().all()
    settings = {row.config_key.split(".", 1)[1]: (row.config_value or {}).get("value", row.config_value) for row in rows}
    return {"settings": settings}


@router.get("/page/{slug}")
async def public_page(slug: str, db: Annotated[AsyncSession, Depends(get_session)]):
    page = (await db.execute(select(Page).where(Page.page_slug == slug).where(Page.status == 1))).scalar_one_or_none()
    if not page:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "page_not_found")
    return {
        "id": page.id,
        "page_slug": page.page_slug,
        "page_title": page.page_title,
        "page_content": page.page_content,
    }


@router.get("/page-preview/{uid}/{slug}")
async def page_preview(uid: str, slug: str, db: Annotated[AsyncSession, Depends(get_session)]):
    page = (
        await db.execute(select(Page).where(Page.id == uid).where(Page.page_slug == slug))
    ).scalar_one_or_none()
    if not page:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "page_not_found")
    return {
        "id": page.id,
        "page_slug": page.page_slug,
        "page_title": page.page_title,
        "page_content": page.page_content,
        "status": page.status,
    }


@router.post("/contact")
async def contact_form(payload: ContactFormIn, db: Annotated[AsyncSession, Depends(get_session)]):
    """Send a contact-form email via the configured SMTP credentials, falling back
    to no-op + logging when SMTP is not configured."""
    rows = (
        await db.execute(select(Configuration).where(Configuration.config_key == "general.contact_email"))
    ).scalar_one_or_none()
    target = (rows.config_value or {}).get("value") if rows and isinstance(rows.config_value, dict) else "support@ionora.local"
    result = await send_template_email(
        db,
        slug="contact_form_submission",
        to=target or "support@ionora.local",
        context={"submission": payload.model_dump()},
    )
    return {"success": True, "delivery": result}


@router.get("/whatsapp-qr/{vendor_id}/{phone}")
async def whatsapp_qr(vendor_id: str, phone: str, db: Annotated[AsyncSession, Depends(get_session)]):
    vendor = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not vendor:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    wa_url = f"https://wa.me/{quote(phone)}?text={quote('Hello ' + (vendor.title or vendor.name))}"
    try:
        import qrcode  # type: ignore
        buf = io.BytesIO()
        qrcode.make(wa_url).save(buf, format="PNG")
        return Response(content=buf.getvalue(), media_type="image/png")
    except ImportError:
        return {"wa_url": wa_url, "note": "qrcode package not installed; URL returned instead"}


@router.get("/custom-styles.css", response_class=PlainTextResponse)
async def custom_styles_css(db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (
        await db.execute(
            select(Configuration).where(Configuration.config_key.like("application_styles_and_colors.%"))
        )
    ).scalars().all()
    parts: list[str] = [":root {"]
    for row in rows:
        key = row.config_key.split(".", 1)[1]
        val = row.config_value
        if isinstance(val, dict) and "value" in val:
            val = val["value"]
        if val:
            parts.append(f"  --{key.replace('_','-')}: {val};")
    parts.append("}")
    return PlainTextResponse("\n".join(parts), media_type="text/css")


@router.get("/server-compiled.js", response_class=PlainTextResponse)
async def server_compiled_js(db: Annotated[AsyncSession, Depends(get_session)], locale: str = Query("en")):
    rows = (
        await db.execute(select(Translation).where(Translation.locale == locale))
    ).scalars().all()
    body = "; ".join(
        f"window.__T_{r.translation_key.replace('.', '_').replace(' ', '_')}_={(r.translated_value or '')!r}"
        for r in rows
    )
    return PlainTextResponse(f"(function(){{ {body}; }})();", media_type="text/javascript")
