from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_vendor
from app.db.models import Campaign, CampaignGroup, Contact, GroupContact, WhatsAppMessageLog, WhatsAppMessageQueue
from app.db.session import get_session
from app.services.campaigns import process_queued_messages, queue_contacts_for_campaign

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


class CampaignIn(BaseModel):
    name: str
    message_body: str | None = None
    template_id: str | None = None
    template_name: str | None = None
    template_language: str | None = None
    template_components: list[dict[str, Any]] | None = None
    scheduled_at: datetime | None = None
    contact_ids: list[str] | None = None
    group_ids: list[str] | None = None
    all_contacts: bool = False
    data: dict[str, Any] | None = None


class TargetCountIn(BaseModel):
    contact_ids: list[str] | None = None
    group_ids: list[str] | None = None
    all_contacts: bool = False


def _out(row: Campaign, queued: int | None = None, sent: int | None = None, failed: int | None = None) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "status": row.status,
        "template_id": row.template_id,
        "scheduled_at": row.scheduled_at,
        "data": row.data or {},
        "queued": queued,
        "sent": sent,
        "failed": failed,
        "created_at": row.created_at,
    }


async def _campaign(db: AsyncSession, vendor_id: str, campaign_id: str) -> Campaign:
    row = (
        await db.execute(select(Campaign).where(Campaign.vendor_id == vendor_id).where(Campaign.id == campaign_id))
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "campaign_not_found")
    return row


async def _resolve_target_contacts(
    db: AsyncSession,
    *,
    vendor_id: str,
    contact_ids: list[str] | None,
    group_ids: list[str] | None,
    all_contacts: bool,
) -> list[Contact]:
    query = select(Contact).where(Contact.vendor_id == vendor_id)
    if all_contacts:
        pass
    elif contact_ids:
        query = query.where(Contact.id.in_(contact_ids))
    elif group_ids:
        group_contact_rows = (
            await db.execute(select(GroupContact.contact_id).where(GroupContact.contact_group_id.in_(group_ids)))
        ).scalars().all()
        query = query.where(Contact.id.in_(group_contact_rows or ["__none__"]))
    else:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "select_contacts_or_groups_or_all_contacts")
    return (await db.execute(query)).scalars().all()


@router.get("")
async def list_campaigns(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)], status_filter: int | None = None):
    query = select(Campaign).where(Campaign.vendor_id == ctx.vendor.id)
    if status_filter is not None:
        query = query.where(Campaign.status == status_filter)
    rows = (await db.execute(query.order_by(Campaign.created_at.desc()))).scalars().all()
    return [_out(row) for row in rows]


@router.post("/target-count")
async def target_count(payload: TargetCountIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contacts = await _resolve_target_contacts(
        db,
        vendor_id=ctx.vendor.id,
        contact_ids=payload.contact_ids,
        group_ids=payload.group_ids,
        all_contacts=payload.all_contacts,
    )
    return {"count": len(contacts)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_campaign(payload: CampaignIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contacts = await _resolve_target_contacts(
        db,
        vendor_id=ctx.vendor.id,
        contact_ids=payload.contact_ids,
        group_ids=payload.group_ids,
        all_contacts=payload.all_contacts,
    )
    campaign = Campaign(
        vendor_id=ctx.vendor.id,
        name=payload.name,
        template_id=payload.template_id,
        scheduled_at=payload.scheduled_at,
        status=1,
        data={
            **(payload.data or {}),
            "message_body": payload.message_body,
            "all_contacts": payload.all_contacts,
            "selected_contact_ids": payload.contact_ids or [],
            "selected_group_ids": payload.group_ids or [],
            "total_contacts": len(contacts),
            "template_name": payload.template_name,
            "template_language": payload.template_language,
            "template_components": payload.template_components,
        },
    )
    db.add(campaign)
    await db.flush()
    for group_id in payload.group_ids or []:
        db.add(CampaignGroup(campaign_id=campaign.id, contact_group_id=group_id))
    queued = await queue_contacts_for_campaign(
        db,
        vendor_id=ctx.vendor.id,
        campaign_id=campaign.id,
        contacts=contacts,
        message_body=payload.message_body,
        scheduled_at=payload.scheduled_at,
        data={
            "template_id": payload.template_id,
            "template_name": payload.template_name,
            "template_language": payload.template_language,
            "template_components": payload.template_components,
            "campaign_name": payload.name,
        },
    )
    await db.commit()
    await db.refresh(campaign)
    return _out(campaign, queued=queued)


@router.get("/{campaign_id}/status")
async def campaign_status(campaign_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = await _campaign(db, ctx.vendor.id, campaign_id)
    queued = (
        await db.execute(select(func.count(WhatsAppMessageQueue.id)).where(WhatsAppMessageQueue.campaign_id == campaign_id).where(WhatsAppMessageQueue.status == 1))
    ).scalar_one()
    sent = (
        await db.execute(select(func.count(WhatsAppMessageLog.id)).where(WhatsAppMessageLog.campaign_id == campaign_id).where(WhatsAppMessageLog.status == "sent"))
    ).scalar_one()
    failed = (
        await db.execute(select(func.count(WhatsAppMessageQueue.id)).where(WhatsAppMessageQueue.campaign_id == campaign_id).where(WhatsAppMessageQueue.status == 2))
    ).scalar_one()
    expired = (
        await db.execute(select(func.count(WhatsAppMessageQueue.id)).where(WhatsAppMessageQueue.campaign_id == campaign_id).where(WhatsAppMessageQueue.status == 9))
    ).scalar_one()
    return {**_out(row, queued=queued, sent=sent, failed=failed), "expired": expired}


@router.post("/{campaign_id}/archive")
async def archive_campaign(campaign_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = await _campaign(db, ctx.vendor.id, campaign_id)
    row.status = 5
    await db.commit()
    return {"success": True}


@router.post("/{campaign_id}/unarchive")
async def unarchive_campaign(campaign_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = await _campaign(db, ctx.vendor.id, campaign_id)
    row.status = 1
    await db.commit()
    return {"success": True}


@router.post("/{campaign_id}/abort")
async def abort_campaign(campaign_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = await _campaign(db, ctx.vendor.id, campaign_id)
    row.status = 9
    queue_rows = (
        await db.execute(select(WhatsAppMessageQueue).where(WhatsAppMessageQueue.campaign_id == campaign_id).where(WhatsAppMessageQueue.status == 1))
    ).scalars().all()
    for queue in queue_rows:
        queue.status = 9
    await db.commit()
    return {"success": True, "aborted_queue_items": len(queue_rows)}


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_campaign(campaign_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = await _campaign(db, ctx.vendor.id, campaign_id)
    await db.delete(row)
    await db.commit()
    return None


@router.get("/{campaign_id}/logs")
async def campaign_logs(
    campaign_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    type: str = Query("queue", pattern=r"^(queue|executed|expired)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    await _campaign(db, ctx.vendor.id, campaign_id)
    if type == "queue":
        base = select(WhatsAppMessageQueue).where(WhatsAppMessageQueue.campaign_id == campaign_id).where(WhatsAppMessageQueue.status.in_([1, 3]))
    elif type == "expired":
        base = select(WhatsAppMessageQueue).where(WhatsAppMessageQueue.campaign_id == campaign_id).where(WhatsAppMessageQueue.status == 9)
    else:
        base = select(WhatsAppMessageLog).where(WhatsAppMessageLog.campaign_id == campaign_id)
    rows = (await base.offset((page - 1) * page_size).limit(page_size)).all() if False else (
        await db.execute(base.offset((page - 1) * page_size).limit(page_size))
    ).scalars().all()
    if type == "executed":
        return [
            {"id": r.id, "contact_id": r.contact_id, "status": r.status, "messaged_at": r.messaged_at, "message_type": r.message_type}
            for r in rows
        ]
    return [
        {"id": r.id, "contact_id": r.contact_id, "status": r.status, "scheduled_at": r.scheduled_at, "retries": r.retries}
        for r in rows
    ]


@router.get("/{campaign_id}/report")
async def campaign_report(
    campaign_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    type: str = Query("executed", pattern=r"^(queue|executed|expired)$"),
):
    await _campaign(db, ctx.vendor.id, campaign_id)
    if type == "executed":
        rows = (
            await db.execute(select(WhatsAppMessageLog).where(WhatsAppMessageLog.campaign_id == campaign_id))
        ).scalars().all()
        header = ["id", "contact_id", "status", "messaged_at", "message_type", "message_body"]
        data = [[r.id, r.contact_id, r.status, r.messaged_at.isoformat() if r.messaged_at else "", r.message_type, r.message_body or ""] for r in rows]
    else:
        status_filter = 9 if type == "expired" else 1
        rows = (
            await db.execute(
                select(WhatsAppMessageQueue)
                .where(WhatsAppMessageQueue.campaign_id == campaign_id)
                .where(WhatsAppMessageQueue.status == status_filter)
            )
        ).scalars().all()
        header = ["id", "contact_id", "status", "scheduled_at", "retries", "message_body"]
        data = [[r.id, r.contact_id, r.status, r.scheduled_at.isoformat() if r.scheduled_at else "", r.retries, r.message_body or ""] for r in rows]
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(header)
    for row in data:
        writer.writerow(row)
    stream.seek(0)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=campaign-{campaign_id}-{type}.csv"},
    )


@router.post("/{campaign_id}/requeue-failed")
async def requeue_failed(campaign_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (
        await db.execute(select(WhatsAppMessageQueue).where(WhatsAppMessageQueue.campaign_id == campaign_id).where(WhatsAppMessageQueue.status == 2))
    ).scalars().all()
    for row in rows:
        row.status = 1
        row.retries = 0
    await db.commit()
    return {"requeued": len(rows)}


@router.post("/process-queue")
async def process_queue(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)], limit: int = Query(35, ge=1, le=250)):
    return await process_queued_messages(db, vendor_id=ctx.vendor.id, limit=limit)


@router.get("/presets")
async def list_presets(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    """Non-template "preset" messages — stored as vendor settings under `campaign_presets.*`."""
    from app.db.models import VendorSetting
    rows = (
        await db.execute(
            select(VendorSetting)
            .where(VendorSetting.vendor_id == ctx.vendor.id)
            .where(VendorSetting.setting_key.like("campaign_presets.%"))
        )
    ).scalars().all()
    return [
        {"key": r.setting_key.split(".", 1)[1], "value": r.setting_value}
        for r in rows
    ]
