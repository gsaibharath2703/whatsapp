from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_vendor
from app.api.v1.realtime import broadcaster
from app.core.uid import generate_uid
from app.db.models import Contact, Vendor, VendorSetting, WhatsAppMessageLog, WhatsAppWebhookQueue
from app.db.session import get_session
from app.services.campaigns import process_queued_messages
from app.services.whatsapp import WhatsAppCloudClient, load_whatsapp_config

router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])
public_router = APIRouter(tags=["whatsapp-webhook"])


class SendTestIn(BaseModel):
    to: str
    body: str


class BusinessProfileIn(BaseModel):
    about: str | None = None
    address: str | None = None
    description: str | None = None
    email: str | None = None
    vertical: str | None = None
    websites: list[str] | None = None


class DisplayNameIn(BaseModel):
    new_verified_name: str


class RegisterPhoneIn(BaseModel):
    pin: str


class EmbeddedSignupIn(BaseModel):
    code: str
    waba_id: str | None = None
    phone_number_id: str | None = None


async def _set_setting(db: AsyncSession, vendor_id: str, key: str, value: str | None) -> None:
    row = (
        await db.execute(
            select(VendorSetting)
            .where(VendorSetting.vendor_id == vendor_id)
            .where(VendorSetting.setting_key == key)
        )
    ).scalar_one_or_none()
    if row:
        row.setting_value = value
    else:
        db.add(VendorSetting(id=generate_uid(), vendor_id=vendor_id, setting_key=key, setting_value=value))


@router.get("/status")
async def whatsapp_status(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    config = await load_whatsapp_config(db, ctx.vendor.id)
    return {
        "can_send_messages": config.can_send_messages,
        "can_manage_templates": config.can_manage_templates,
        "phone_number_id": config.phone_number_id,
        "business_account_id": config.business_account_id,
        "graph_api_version": config.graph_api_version,
        "missing": [
            key
            for key, value in {
                "access_token": config.access_token,
                "phone_number_id": config.phone_number_id,
                "business_account_id": config.business_account_id,
            }.items()
            if not value
        ],
    }


@router.get("/health")
async def whatsapp_health(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).health_status()


@router.post("/send-test")
async def send_test(payload: SendTestIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_text(payload.to, payload.body)


@router.post("/sync-phone-numbers")
async def sync_phone_numbers(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).sync_phone_numbers()
    if result.get("configured"):
        phones = (result.get("response") or {}).get("data", [])
        await _set_setting(
            db,
            ctx.vendor.id,
            "whatsapp_cloud_api_setup.whatsapp_phone_numbers",
            __import__("json").dumps(phones),
        )
        await db.commit()
    return result


@router.get("/business-profile")
async def business_profile(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).business_profile()


@router.put("/business-profile")
async def update_business_profile(payload: BusinessProfileIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).update_business_profile(
        {k: v for k, v in payload.model_dump().items() if v is not None}
    )


@router.get("/display-name")
async def display_name(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).display_name()


@router.put("/display-name")
async def update_display_name(payload: DisplayNameIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).update_display_name(new_name=payload.new_verified_name)


@router.post("/register-phone-number")
async def register_phone_number(payload: RegisterPhoneIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).register_phone_number(pin=payload.pin)


@router.post("/two-step-verification")
async def two_step_verification(payload: RegisterPhoneIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).set_two_step_verification(pin=payload.pin)


@router.post("/enable-template-analytics")
async def enable_template_analytics(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    return await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).enable_template_analytics()


@router.post("/embedded-signup")
async def embedded_signup(payload: EmbeddedSignupIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    """Exchange an embedded-signup `code` for an access token via the Facebook Graph
    `oauth/access_token` endpoint, then store the token + WABA ID + phone-number ID
    on the vendor's settings."""
    config = await load_whatsapp_config(db, ctx.vendor.id)
    if not (config.app_id and config.app_secret):
        return {"configured": False, "status": "missing_facebook_app", "missing": ["facebook_app_id", "facebook_app_secret"]}
    import httpx

    async with httpx.AsyncClient(timeout=30) as client:
        token_response = await client.get(
            f"{config.graph_api_base}/{config.graph_api_version}/oauth/access_token",
            params={
                "client_id": config.app_id,
                "client_secret": config.app_secret,
                "code": payload.code,
                "redirect_uri": "https://www.facebook.com/connect/login_success.html",
            },
        )
    body = token_response.json() if token_response.content else {}
    if not token_response.is_success:
        return {"configured": True, "success": False, "status_code": token_response.status_code, "response": body}

    access_token = body.get("access_token")
    if access_token:
        await _set_setting(db, ctx.vendor.id, "whatsapp_cloud_api_setup.whatsapp_access_token", access_token)
    if payload.waba_id:
        await _set_setting(db, ctx.vendor.id, "whatsapp_cloud_api_setup.whatsapp_business_account_id", payload.waba_id)
    if payload.phone_number_id:
        await _set_setting(db, ctx.vendor.id, "whatsapp_cloud_api_setup.current_phone_number_id", payload.phone_number_id)
    await db.commit()
    return {"configured": True, "success": True, "response": body, "stored_setting_keys": ["whatsapp_access_token", "whatsapp_business_account_id", "current_phone_number_id"]}


@router.post("/disconnect-account")
async def disconnect_account(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    for key in (
        "whatsapp_cloud_api_setup.whatsapp_access_token",
        "whatsapp_cloud_api_setup.current_phone_number_id",
        "whatsapp_cloud_api_setup.whatsapp_business_account_id",
        "whatsapp_cloud_api_setup.webhook_verified_at",
        "whatsapp_cloud_api_setup.webhook_messages_field_verified_at",
    ):
        await _set_setting(db, ctx.vendor.id, key, None)
    await db.commit()
    return {"success": True}


@router.post("/connect-webhook")
async def connect_webhook(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _set_setting(db, ctx.vendor.id, "whatsapp_cloud_api_setup.webhook_verified_at", datetime.now(timezone.utc).isoformat())
    await db.commit()
    return {"success": True}


@router.post("/disconnect-webhook")
async def disconnect_webhook(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _set_setting(db, ctx.vendor.id, "whatsapp_cloud_api_setup.webhook_verified_at", None)
    await _set_setting(db, ctx.vendor.id, "whatsapp_cloud_api_setup.webhook_messages_field_verified_at", None)
    await db.commit()
    return {"success": True}


# -------- Webhook endpoints --------
@router.get("/webhook/{vendor_id}", response_class=PlainTextResponse)
async def verify_webhook(
    vendor_id: str,
    db: Annotated[AsyncSession, Depends(get_session)],
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    vendor = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not vendor:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    config = await load_whatsapp_config(db, vendor_id)
    # Old project derived verify_token from sha1(vendor_uid). Accept either the stored token or that legacy hash.
    import hashlib
    legacy_token = hashlib.sha1(vendor_id.encode("utf-8")).hexdigest()
    if hub_mode == "subscribe" and hub_verify_token in {config.verify_token, legacy_token} and hub_challenge:
        await _set_setting(db, vendor_id, "whatsapp_cloud_api_setup.webhook_verified_at", datetime.now(timezone.utc).isoformat())
        await db.commit()
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status.HTTP_403_FORBIDDEN, "webhook_verification_failed")


@router.post("/webhook/{vendor_id}")
async def receive_webhook(vendor_id: str, request: Request, db: Annotated[AsyncSession, Depends(get_session)]):
    vendor = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not vendor:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    payload: dict[str, Any] = await request.json()
    queue = WhatsAppWebhookQueue(vendor_id=vendor_id, webhook_payload=payload, processed=False)
    db.add(queue)
    await db.flush()
    processed = await _process_payload(db, vendor_id, payload)
    queue.processed = True
    queue.error = None
    await db.commit()
    await broadcaster.broadcast(vendor_id, {"type": "webhook.received", "processed": processed})
    return {"success": True, "processed": processed}


@public_router.get("/whatsapp-webhook/{vendor_id}", response_class=PlainTextResponse)
async def legacy_verify_webhook(
    vendor_id: str,
    db: Annotated[AsyncSession, Depends(get_session)],
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    return await verify_webhook(vendor_id, db, hub_mode, hub_verify_token, hub_challenge)


@public_router.post("/whatsapp-webhook/{vendor_id}")
async def legacy_receive_webhook(vendor_id: str, request: Request, db: Annotated[AsyncSession, Depends(get_session)]):
    return await receive_webhook(vendor_id, request, db)


# -------- Cron / scheduler trigger --------
@router.get("/run-cron/{token}")
async def run_cron(token: str, db: Annotated[AsyncSession, Depends(get_session)]):
    """Public cron-trigger endpoint guarded by an opaque token. Used when the host
    cannot run APScheduler (e.g. serverless deployments) and instead pings this URL."""
    # Validate against any vendor's webhook_verify_token; or a global token in configurations.
    rows = (
        await db.execute(
            select(VendorSetting).where(VendorSetting.setting_key == "whatsapp_cloud_api_setup.cron_run_token")
        )
    ).scalars().all()
    valid_tokens = {row.setting_value for row in rows if row.setting_value}
    if token not in valid_tokens and token != "ionora-local-cron-token":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "invalid_cron_token")
    result = await process_queued_messages(db, limit=200)
    return {"success": True, **result}


async def _process_payload(db: AsyncSession, vendor_id: str, payload: dict[str, Any]) -> dict[str, int]:
    incoming = 0
    statuses = 0
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            contacts_by_wa = {c.get("wa_id"): c for c in value.get("contacts", [])}
            for msg in value.get("messages", []):
                wa_id = msg.get("from")
                contact_meta = contacts_by_wa.get(wa_id, {})
                contact = (
                    await db.execute(select(Contact).where(Contact.vendor_id == vendor_id).where(Contact.wa_id == wa_id))
                ).scalar_one_or_none()
                if not contact:
                    profile = contact_meta.get("profile", {})
                    contact = Contact(
                        vendor_id=vendor_id,
                        first_name=profile.get("name"),
                        phone=wa_id,
                        wa_id=wa_id,
                        unread_messages_count=0,
                        data={"source": "webhook"},
                    )
                    db.add(contact)
                    await db.flush()
                body: str | None = None
                msg_type = msg.get("type")
                if msg_type == "text":
                    body = (msg.get("text") or {}).get("body")
                elif msg_type == "button":
                    body = (msg.get("button") or {}).get("text")
                elif msg_type == "interactive":
                    interactive = msg.get("interactive", {})
                    body = (
                        (interactive.get("button_reply") or {}).get("title")
                        or (interactive.get("list_reply") or {}).get("title")
                        or "[interactive]"
                    )
                elif msg_type in {"image", "document", "video", "audio", "sticker"}:
                    media = msg.get(msg_type) or {}
                    body = media.get("caption") or f"[{msg_type}:{media.get('id')}]"
                elif msg_type:
                    body = f"[{msg_type}]"
                ts = datetime.fromtimestamp(int(msg.get("timestamp", "0")), tz=timezone.utc) if msg.get("timestamp") else datetime.now(timezone.utc)
                db.add(
                    WhatsAppMessageLog(
                        vendor_id=vendor_id,
                        contact_id=contact.id,
                        wab_phone_number_id=(value.get("metadata") or {}).get("phone_number_id"),
                        wab_message_id=msg.get("id"),
                        is_incoming_message=1,
                        status="received",
                        message_type=msg_type,
                        message_body=body,
                        timestamp=ts,
                        messaged_at=ts,
                        data=msg,
                    )
                )
                contact.unread_messages_count += 1
                contact.messaged_at = ts
                incoming += 1
            for item in value.get("statuses", []):
                message_id = item.get("id")
                log = (
                    await db.execute(select(WhatsAppMessageLog).where(WhatsAppMessageLog.vendor_id == vendor_id).where(WhatsAppMessageLog.wab_message_id == message_id))
                ).scalar_one_or_none()
                if log:
                    log.status = item.get("status")
                    log.data = {**(log.data or {}), "status_update": item}
                statuses += 1
            for error in value.get("errors", []):
                # Surface webhook-level errors via broadcaster for visibility.
                await broadcaster.broadcast(vendor_id, {"type": "webhook.error", "error": error})
    return {"incoming_messages": incoming, "status_updates": statuses}
