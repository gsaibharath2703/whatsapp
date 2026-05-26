from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_vendor
from app.api.v1.realtime import broadcaster
from app.db.models import BotReply, Contact, ContactLabel, Label, WhatsAppMessageLog, WhatsAppTemplate
from app.db.session import get_session
from app.services.whatsapp import WhatsAppCloudClient, load_whatsapp_config

router = APIRouter(prefix="/chat", tags=["chat"])


class SendTextIn(BaseModel):
    body: str = Field(..., min_length=1, max_length=4096)
    preview_url: bool = False


class SendMediaIn(BaseModel):
    kind: str = Field(..., pattern=r"^(image|document|video|audio|sticker)$")
    link: str | None = None
    media_id: str | None = None
    caption: str | None = None
    filename: str | None = None


class SendTemplateIn(BaseModel):
    template_name: str
    language: str = "en_US"
    components: list[dict[str, Any]] | None = None


class SendInteractiveIn(BaseModel):
    message_data: dict[str, Any]


class NoteIn(BaseModel):
    notes: str | None = None


class AssignUserIn(BaseModel):
    assigned_user_id: str | None = None


class AssignLabelsIn(BaseModel):
    label_ids: list[str] = Field(default_factory=list)


def _contact_name(contact: Contact) -> str:
    return " ".join(filter(None, [contact.first_name, contact.last_name])).strip() or contact.phone or contact.wa_id or contact.id


def _message_out(row: WhatsAppMessageLog) -> dict[str, Any]:
    return {
        "id": row.id,
        "contact_id": row.contact_id,
        "campaign_id": row.campaign_id,
        "wab_message_id": row.wab_message_id,
        "is_incoming_message": bool(row.is_incoming_message),
        "status": row.status,
        "message_type": row.message_type,
        "message_body": row.message_body,
        "messaged_at": row.messaged_at,
        "data": row.data or {},
    }


async def _get_contact(db: AsyncSession, vendor_id: str, contact_id: str) -> Contact:
    contact = (
        await db.execute(select(Contact).where(Contact.vendor_id == vendor_id).where(Contact.id == contact_id))
    ).scalar_one_or_none()
    if not contact:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "contact_not_found")
    return contact


async def _log_outbound(
    db: AsyncSession,
    *,
    contact: Contact,
    vendor_id: str,
    message_type: str,
    body: str | None,
    result: dict[str, Any],
) -> WhatsAppMessageLog:
    now = datetime.now(timezone.utc)
    wab_message_id: str | None = None
    response = result.get("response")
    if isinstance(response, dict):
        msgs = response.get("messages")
        if isinstance(msgs, list) and msgs:
            wab_message_id = msgs[0].get("id")
    log = WhatsAppMessageLog(
        vendor_id=vendor_id,
        contact_id=contact.id,
        wab_message_id=wab_message_id,
        is_incoming_message=0,
        status="sent" if result.get("sent") else result.get("status", "failed"),
        message_type=message_type,
        message_body=body,
        messaged_at=now,
        timestamp=now,
        data={"send_result": result},
    )
    contact.messaged_at = now
    db.add(log)
    await db.commit()
    await db.refresh(log)
    await broadcaster.broadcast(vendor_id, {"type": "message.sent", "contact_id": contact.id, "message": _message_out(log)})
    return log


@router.get("/contacts")
async def chat_contacts(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    search: str | None = None,
    limit: int = Query(50, ge=1, le=200),
):
    query = select(Contact).where(Contact.vendor_id == ctx.vendor.id)
    if search:
        pattern = f"%{search}%"
        query = query.where(
            or_(
                Contact.first_name.ilike(pattern),
                Contact.last_name.ilike(pattern),
                Contact.phone.ilike(pattern),
                Contact.wa_id.ilike(pattern),
                Contact.email.ilike(pattern),
            )
        )
    rows = (
        await db.execute(query.order_by(Contact.messaged_at.desc().nullslast(), Contact.created_at.desc()).limit(limit))
    ).scalars().all()
    return [
        {
            "id": row.id,
            "name": _contact_name(row),
            "phone": row.phone,
            "wa_id": row.wa_id,
            "email": row.email,
            "unread_messages_count": row.unread_messages_count,
            "messaged_at": row.messaged_at,
            "assigned_user_id": row.assigned_user_id,
            "data": row.data or {},
        }
        for row in rows
    ]


@router.get("/{contact_id}/messages")
async def messages(
    contact_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    await _get_contact(db, ctx.vendor.id, contact_id)
    rows = (
        await db.execute(
            select(WhatsAppMessageLog)
            .where(WhatsAppMessageLog.vendor_id == ctx.vendor.id)
            .where(WhatsAppMessageLog.contact_id == contact_id)
            .order_by(WhatsAppMessageLog.messaged_at.desc().nullslast(), WhatsAppMessageLog.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
    ).scalars().all()
    return [_message_out(row) for row in reversed(rows)]


@router.post("/{contact_id}/send-text", status_code=status.HTTP_201_CREATED)
async def send_text(
    contact_id: str,
    payload: SendTextIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    to = contact.wa_id or contact.phone
    if not to:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "contact_missing_phone_or_wa_id")
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_text(
        to=to, body=payload.body, preview_url=payload.preview_url
    )
    log = await _log_outbound(db, contact=contact, vendor_id=ctx.vendor.id, message_type="text", body=payload.body, result=result)
    return {"message": _message_out(log), "send_result": result}


@router.post("/{contact_id}/send-media", status_code=status.HTTP_201_CREATED)
async def send_media(
    contact_id: str,
    payload: SendMediaIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    to = contact.wa_id or contact.phone
    if not to:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "contact_missing_phone_or_wa_id")
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_media(
        to,
        kind=payload.kind,
        link=payload.link,
        media_id=payload.media_id,
        caption=payload.caption,
        filename=payload.filename,
    )
    log = await _log_outbound(
        db,
        contact=contact,
        vendor_id=ctx.vendor.id,
        message_type=payload.kind,
        body=payload.caption or payload.link or payload.media_id,
        result=result,
    )
    return {"message": _message_out(log), "send_result": result}


@router.post("/{contact_id}/send-template", status_code=status.HTTP_201_CREATED)
async def send_template(
    contact_id: str,
    payload: SendTemplateIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    to = contact.wa_id or contact.phone
    if not to:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "contact_missing_phone_or_wa_id")
    template = (
        await db.execute(
            select(WhatsAppTemplate)
            .where(WhatsAppTemplate.vendor_id == ctx.vendor.id)
            .where(WhatsAppTemplate.template_name == payload.template_name)
        )
    ).scalar_one_or_none()
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_template(
        to,
        template_name=payload.template_name,
        language=payload.language or (template.language if template else "en_US"),
        components=payload.components,
    )
    log = await _log_outbound(
        db,
        contact=contact,
        vendor_id=ctx.vendor.id,
        message_type="template",
        body=f"[template:{payload.template_name}]",
        result=result,
    )
    return {"message": _message_out(log), "send_result": result}


@router.post("/{contact_id}/send-interactive", status_code=status.HTTP_201_CREATED)
async def send_interactive(
    contact_id: str,
    payload: SendInteractiveIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    to = contact.wa_id or contact.phone
    if not to:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "contact_missing_phone_or_wa_id")
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_interactive(
        to, message_data=payload.message_data
    )
    log = await _log_outbound(
        db,
        contact=contact,
        vendor_id=ctx.vendor.id,
        message_type="interactive",
        body="[interactive]",
        result=result,
    )
    return {"message": _message_out(log), "send_result": result}


@router.post("/{contact_id}/mark-read")
async def mark_read(contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    contact.unread_messages_count = 0
    await db.commit()
    await broadcaster.broadcast(ctx.vendor.id, {"type": "contact.read", "contact_id": contact.id})
    return {"success": True}


@router.put("/{contact_id}/notes")
async def update_notes(contact_id: str, payload: NoteIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    contact.data = {**(contact.data or {}), "notes": payload.notes}
    await db.commit()
    return {"success": True, "notes": payload.notes}


@router.put("/{contact_id}/assign-user")
async def assign_user(contact_id: str, payload: AssignUserIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    contact.assigned_user_id = payload.assigned_user_id
    await db.commit()
    await broadcaster.broadcast(ctx.vendor.id, {"type": "contact.assigned", "contact_id": contact.id, "assigned_user_id": payload.assigned_user_id})
    return {"success": True, "assigned_user_id": contact.assigned_user_id}


@router.delete("/{contact_id}/history", status_code=status.HTTP_204_NO_CONTENT)
async def clear_history(contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    await db.execute(
        delete(WhatsAppMessageLog)
        .where(WhatsAppMessageLog.vendor_id == ctx.vendor.id)
        .where(WhatsAppMessageLog.contact_id == contact_id)
    )
    await db.commit()
    return None


@router.get("/unread/count")
async def unread_count(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    count = (
        await db.execute(select(func.coalesce(func.sum(Contact.unread_messages_count), 0)).where(Contact.vendor_id == ctx.vendor.id))
    ).scalar_one()
    return {"unread_messages_count": int(count or 0)}


@router.get("/{contact_id}/active-bots")
async def active_bots(contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    rows = (
        await db.execute(
            select(BotReply).where(BotReply.vendor_id == ctx.vendor.id).where(BotReply.status == 1).order_by(BotReply.name)
        )
    ).scalars().all()
    return [{"id": row.id, "name": row.name, "trigger_keyword": row.trigger_keyword, "reply_type": row.reply_type, "data": row.data or {}} for row in rows]


@router.get("/{contact_id}/labels")
async def contact_labels(contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    rows = (
        await db.execute(
            select(Label, ContactLabel)
            .join(ContactLabel, Label.id == ContactLabel.label_id)
            .where(ContactLabel.contact_id == contact_id)
            .where(Label.vendor_id == ctx.vendor.id)
        )
    ).all()
    return [{"id": label.id, "name": label.name, "color": label.color} for label, _ in rows]


@router.post("/{contact_id}/labels")
async def assign_chat_labels(contact_id: str, payload: AssignLabelsIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    await db.execute(delete(ContactLabel).where(ContactLabel.contact_id == contact_id))
    for label_id in payload.label_ids:
        db.add(ContactLabel(contact_id=contact_id, label_id=label_id))
    await db.commit()
    return {"success": True, "label_ids": payload.label_ids}
