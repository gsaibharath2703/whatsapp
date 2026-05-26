from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Campaign,
    Contact,
    ContactGroup,
    ContactLabel,
    GroupContact,
    Label,
    Vendor,
    VendorSetting,
    WhatsAppMessageLog,
    WhatsAppTemplate,
)
from app.db.session import get_session
from app.services.campaigns import queue_contacts_for_campaign
from app.services.whatsapp import WhatsAppCloudClient, load_whatsapp_config

router = APIRouter(prefix="/api/{vendor_id}", tags=["external-vendor-api"])


class ExternalContext:
    def __init__(self, vendor: Vendor):
        self.vendor = vendor


class SendMessageIn(BaseModel):
    phone: str
    message: str


class SendMediaIn(BaseModel):
    phone: str
    kind: str
    link: str | None = None
    media_id: str | None = None
    caption: str | None = None
    filename: str | None = None


class SendTemplateIn(BaseModel):
    phone: str
    template_name: str
    language: str = "en_US"
    components: list[dict[str, Any]] | None = None


class SendInteractiveIn(BaseModel):
    phone: str
    message_data: dict[str, Any]


class SendCarouselIn(BaseModel):
    phone: str
    template_name: str
    language: str = "en_US"
    cards: list[dict[str, Any]]


class ContactIn(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str
    wa_id: str | None = None
    data: dict[str, Any] | None = None


class AssignTeamIn(BaseModel):
    phone: str
    user_id: str | None = None


class GroupAssignIn(BaseModel):
    phone: str
    group_ids: list[str]


class LabelAssignIn(BaseModel):
    phone: str
    label_ids: list[str]


class CampaignIn(BaseModel):
    name: str
    message_body: str | None = None
    template_name: str | None = None
    template_language: str | None = None
    template_components: list[dict[str, Any]] | None = None
    all_contacts: bool = True
    contact_ids: list[str] | None = None


async def external_auth(
    vendor_id: str,
    db: Annotated[AsyncSession, Depends(get_session)],
    authorization: Annotated[str | None, Header()] = None,
    token: str | None = Query(default=None),
) -> ExternalContext:
    vendor = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not vendor:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    supplied = token
    if authorization and authorization.lower().startswith("bearer "):
        supplied = authorization.split(" ", 1)[1].strip()
    rows = (
        await db.execute(
            select(VendorSetting)
            .where(VendorSetting.vendor_id == vendor.id)
            .where(VendorSetting.setting_key.in_([
                "api_access.token",
                "api_access_token",
                "api.access_token",
                "internals.vendor_api_access_token",
            ]))
        )
    ).scalars().all()
    valid = {row.setting_value for row in rows if row.setting_value}
    if supplied not in valid:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_vendor_api_token")
    return ExternalContext(vendor)


async def _get_or_create_contact(db: AsyncSession, vendor_id: str, phone: str) -> Contact:
    contact = (
        await db.execute(
            select(Contact)
            .where(Contact.vendor_id == vendor_id)
            .where(or_(Contact.phone == phone, Contact.wa_id == phone))
        )
    ).scalar_one_or_none()
    if contact:
        return contact
    contact = Contact(vendor_id=vendor_id, phone=phone, wa_id=phone, data={"source": "external_api"})
    db.add(contact)
    await db.flush()
    return contact


# ---------- Send ----------
@router.post("/contact/send-message")
async def api_send_message(payload: SendMessageIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_text(payload.phone, payload.message)
    log = WhatsAppMessageLog(
        vendor_id=ctx.vendor.id,
        contact_id=contact.id,
        is_incoming_message=0,
        status="sent" if result.get("sent") else result.get("status", "failed"),
        message_type="text",
        message_body=payload.message,
        data={"source": "external_api", "send_result": result},
    )
    db.add(log)
    await db.commit()
    return {"success": result.get("sent", False), "message_id": log.id, "send_result": result}


@router.post("/contact/send-media-message")
async def api_send_media(payload: SendMediaIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_media(
        payload.phone,
        kind=payload.kind,
        link=payload.link,
        media_id=payload.media_id,
        caption=payload.caption,
        filename=payload.filename,
    )
    log = WhatsAppMessageLog(
        vendor_id=ctx.vendor.id,
        contact_id=contact.id,
        is_incoming_message=0,
        status="sent" if result.get("sent") else result.get("status", "failed"),
        message_type=payload.kind,
        message_body=payload.caption or payload.link or payload.media_id,
        data={"source": "external_api", "send_result": result},
    )
    db.add(log)
    await db.commit()
    return {"success": result.get("sent", False), "message_id": log.id, "send_result": result}


@router.post("/contact/send-template-message")
async def api_send_template(payload: SendTemplateIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_template(
        payload.phone,
        template_name=payload.template_name,
        language=payload.language,
        components=payload.components,
    )
    log = WhatsAppMessageLog(
        vendor_id=ctx.vendor.id,
        contact_id=contact.id,
        is_incoming_message=0,
        status="sent" if result.get("sent") else result.get("status", "failed"),
        message_type="template",
        message_body=f"[template:{payload.template_name}]",
        data={"source": "external_api", "send_result": result, "template": payload.model_dump()},
    )
    db.add(log)
    await db.commit()
    return {"success": result.get("sent", False), "message_id": log.id, "send_result": result}


@router.post("/contact/send-interactive-message")
async def api_send_interactive(payload: SendInteractiveIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).send_interactive(
        payload.phone, message_data=payload.message_data
    )
    log = WhatsAppMessageLog(
        vendor_id=ctx.vendor.id,
        contact_id=contact.id,
        is_incoming_message=0,
        status="sent" if result.get("sent") else result.get("status", "failed"),
        message_type="interactive",
        message_body="[interactive]",
        data={"source": "external_api", "send_result": result, "interactive": payload.message_data},
    )
    db.add(log)
    await db.commit()
    return {"success": result.get("sent", False), "message_id": log.id, "send_result": result}


@router.post("/contact/send-carousel-template-message")
async def api_send_carousel(payload: SendCarouselIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    components = [{"type": "carousel", "cards": payload.cards}]
    return await api_send_template(
        SendTemplateIn(phone=payload.phone, template_name=payload.template_name, language=payload.language, components=components),
        ctx,
        db,
    )


@router.get("/contact/message-status")
async def api_message_status(message_id: str, _: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(WhatsAppMessageLog).where(WhatsAppMessageLog.id == message_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "message_not_found")
    return {"message_id": row.id, "status": row.status, "wab_message_id": row.wab_message_id}


@router.get("/contact/template-list")
async def api_template_list(ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    local = (await db.execute(select(WhatsAppTemplate).where(WhatsAppTemplate.vendor_id == ctx.vendor.id))).scalars().all()
    return [
        {"id": t.id, "template_name": t.template_name, "language": t.language, "category": t.category, "status": t.status}
        for t in local
    ]


# ---------- Contact CRUD ----------
@router.post("/contact/create")
async def api_contact_create(payload: ContactIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    existing = (
        await db.execute(
            select(Contact)
            .where(Contact.vendor_id == ctx.vendor.id)
            .where(or_(Contact.phone == payload.phone, Contact.wa_id == (payload.wa_id or payload.phone)))
        )
    ).scalar_one_or_none()
    if existing:
        return {"success": True, "contact_id": existing.id, "created": False}
    contact_data = payload.model_dump()
    contact_data["wa_id"] = payload.wa_id or payload.phone
    row = Contact(vendor_id=ctx.vendor.id, **contact_data)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"success": True, "contact_id": row.id, "created": True}


@router.post("/contact/update/{phone}")
async def api_contact_update(phone: str, payload: ContactIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = (
        await db.execute(
            select(Contact)
            .where(Contact.vendor_id == ctx.vendor.id)
            .where(or_(Contact.phone == phone, Contact.wa_id == phone))
        )
    ).scalar_one_or_none()
    if not contact:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "contact_not_found")
    data = payload.model_dump(exclude_unset=True, exclude={"phone"})
    for k, v in data.items():
        setattr(contact, k, v)
    await db.commit()
    return {"success": True, "contact_id": contact.id}


@router.post("/contact/assign-team-member")
async def api_assign_team(payload: AssignTeamIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    contact.assigned_user_id = payload.user_id
    await db.commit()
    return {"success": True, "contact_id": contact.id, "assigned_user_id": payload.user_id}


@router.get("/contacts")
async def api_contacts(ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)], limit: int = 250):
    rows = (await db.execute(select(Contact).where(Contact.vendor_id == ctx.vendor.id).order_by(Contact.created_at.desc()).limit(limit))).scalars().all()
    return [{"id": row.id, "first_name": row.first_name, "last_name": row.last_name, "phone": row.phone, "wa_id": row.wa_id, "email": row.email} for row in rows]


@router.get("/contact")
async def api_contact_single(phone: str, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = (
        await db.execute(
            select(Contact)
            .where(Contact.vendor_id == ctx.vendor.id)
            .where(or_(Contact.phone == phone, Contact.wa_id == phone))
        )
    ).scalar_one_or_none()
    if not contact:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "contact_not_found")
    return {"id": contact.id, "first_name": contact.first_name, "last_name": contact.last_name, "phone": contact.phone, "wa_id": contact.wa_id, "email": contact.email}


@router.get("/contact/groups")
async def api_groups(ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id))).scalars().all()
    return [{"id": g.id, "name": g.name} for g in rows]


@router.get("/contact/labels-tags")
async def api_labels(ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(Label).where(Label.vendor_id == ctx.vendor.id))).scalars().all()
    return [{"id": l.id, "name": l.name, "color": l.color} for l in rows]


@router.post("/contact/assign-groups")
async def api_assign_groups(payload: GroupAssignIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    for gid in payload.group_ids:
        existing = (
            await db.execute(
                select(GroupContact).where(GroupContact.contact_id == contact.id).where(GroupContact.contact_group_id == gid)
            )
        ).scalar_one_or_none()
        if not existing:
            db.add(GroupContact(contact_id=contact.id, contact_group_id=gid))
    await db.commit()
    return {"success": True}


@router.post("/contact/unassign-groups")
async def api_unassign_groups(payload: GroupAssignIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    await db.execute(
        delete(GroupContact)
        .where(GroupContact.contact_id == contact.id)
        .where(GroupContact.contact_group_id.in_(payload.group_ids))
    )
    await db.commit()
    return {"success": True}


@router.post("/contact/assign-labels")
async def api_assign_labels(payload: LabelAssignIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    for lid in payload.label_ids:
        existing = (
            await db.execute(
                select(ContactLabel).where(ContactLabel.contact_id == contact.id).where(ContactLabel.label_id == lid)
            )
        ).scalar_one_or_none()
        if not existing:
            db.add(ContactLabel(contact_id=contact.id, label_id=lid))
    await db.commit()
    return {"success": True}


@router.post("/contact/unassign-labels")
async def api_unassign_labels(payload: LabelAssignIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_or_create_contact(db, ctx.vendor.id, payload.phone)
    await db.execute(
        delete(ContactLabel)
        .where(ContactLabel.contact_id == contact.id)
        .where(ContactLabel.label_id.in_(payload.label_ids))
    )
    await db.commit()
    return {"success": True}


# ---------- Campaigns ----------
@router.post("/campaign/schedule")
async def api_campaign_schedule(payload: CampaignIn, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    query = select(Contact).where(Contact.vendor_id == ctx.vendor.id)
    if not payload.all_contacts and payload.contact_ids:
        query = query.where(Contact.id.in_(payload.contact_ids))
    contacts = (await db.execute(query)).scalars().all()
    campaign = Campaign(
        vendor_id=ctx.vendor.id,
        name=payload.name,
        data={
            "message_body": payload.message_body,
            "template_name": payload.template_name,
            "template_language": payload.template_language,
            "template_components": payload.template_components,
            "total_contacts": len(contacts),
            "source": "external_api",
        },
    )
    db.add(campaign)
    await db.flush()
    queued = await queue_contacts_for_campaign(
        db,
        vendor_id=ctx.vendor.id,
        campaign_id=campaign.id,
        contacts=contacts,
        message_body=payload.message_body,
        scheduled_at=None,
        data={"source": "external_api", "template_name": payload.template_name, "template_language": payload.template_language, "template_components": payload.template_components},
    )
    await db.commit()
    return {"success": True, "campaign_id": campaign.id, "queued": queued}


@router.get("/campaign")
async def api_campaigns(ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(Campaign).where(Campaign.vendor_id == ctx.vendor.id).order_by(Campaign.created_at.desc()).limit(100))).scalars().all()
    return [{"id": row.id, "name": row.name, "status": row.status, "data": row.data or {}} for row in rows]


@router.get("/campaign-status/{campaign_id}")
async def api_campaign_status(campaign_id: str, ctx: Annotated[ExternalContext, Depends(external_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(Campaign).where(Campaign.vendor_id == ctx.vendor.id).where(Campaign.id == campaign_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "campaign_not_found")
    return {"id": row.id, "name": row.name, "status": row.status, "data": row.data or {}}
