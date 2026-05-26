from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_super_admin, require_vendor
from app.db.models import (
    Campaign,
    Contact,
    Vendor,
    WhatsAppMessageLog,
    WhatsAppMessageQueue,
    WhatsAppTemplate,
)
from app.db.session import get_session

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/central")
async def central_stats(
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
    since_days: int = Query(365, ge=1, le=3650),
):
    total_vendors = (await db.execute(select(func.count(Vendor.id)))).scalar_one()
    active_vendors = (await db.execute(select(func.count(Vendor.id)).where(Vendor.status == 1))).scalar_one()
    since = datetime.now(timezone.utc) - timedelta(days=since_days)
    recent_vendors = (
        await db.execute(
            select(Vendor).where(Vendor.created_at >= since).order_by(Vendor.created_at.desc()).limit(10)
        )
    ).scalars().all()

    # Per-month registration counts for the last 12 months
    monthly_rows = (
        await db.execute(
            select(
                func.date_trunc("month", Vendor.created_at).label("month"),
                func.count(Vendor.id).label("count"),
            )
            .where(Vendor.created_at >= datetime.now(timezone.utc) - timedelta(days=365))
            .group_by("month")
            .order_by("month")
        )
    ).all()
    return {
        "total_vendors": total_vendors,
        "active_vendors": active_vendors,
        "recent_vendors": [
            {"id": v.id, "name": v.name, "status": v.status, "created_at": v.created_at.isoformat()}
            for v in recent_vendors
        ],
        "monthly_registrations": [
            {"month": row.month.isoformat() if row.month else None, "count": row.count}
            for row in monthly_rows
        ],
    }


@router.get("/vendor")
async def vendor_stats(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    since_days: int = Query(30, ge=1, le=365),
):
    vendor_id = ctx.vendor.id
    contacts_count = (
        await db.execute(select(func.count(Contact.id)).where(Contact.vendor_id == vendor_id))
    ).scalar_one()
    campaigns_count = (
        await db.execute(select(func.count(Campaign.id)).where(Campaign.vendor_id == vendor_id))
    ).scalar_one()
    templates_count = (
        await db.execute(
            select(func.count(WhatsAppTemplate.id)).where(WhatsAppTemplate.vendor_id == vendor_id)
        )
    ).scalar_one()
    unread_count = (
        await db.execute(
            select(func.coalesce(func.sum(Contact.unread_messages_count), 0)).where(Contact.vendor_id == vendor_id)
        )
    ).scalar_one()
    since = datetime.now(timezone.utc) - timedelta(days=since_days)
    sent_in_window = (
        await db.execute(
            select(func.count(WhatsAppMessageLog.id))
            .where(WhatsAppMessageLog.vendor_id == vendor_id)
            .where(WhatsAppMessageLog.is_incoming_message == 0)
            .where(WhatsAppMessageLog.messaged_at >= since)
        )
    ).scalar_one()
    received_in_window = (
        await db.execute(
            select(func.count(WhatsAppMessageLog.id))
            .where(WhatsAppMessageLog.vendor_id == vendor_id)
            .where(WhatsAppMessageLog.is_incoming_message == 1)
            .where(WhatsAppMessageLog.messaged_at >= since)
        )
    ).scalar_one()
    queue_pending = (
        await db.execute(
            select(func.count(WhatsAppMessageQueue.id))
            .where(WhatsAppMessageQueue.vendor_id == vendor_id)
            .where(WhatsAppMessageQueue.status == 1)
        )
    ).scalar_one()
    daily_rows = (
        await db.execute(
            select(
                func.date_trunc("day", WhatsAppMessageLog.messaged_at).label("day"),
                func.count(WhatsAppMessageLog.id).label("count"),
                WhatsAppMessageLog.is_incoming_message,
            )
            .where(WhatsAppMessageLog.vendor_id == vendor_id)
            .where(WhatsAppMessageLog.messaged_at >= since)
            .group_by("day", WhatsAppMessageLog.is_incoming_message)
            .order_by("day")
        )
    ).all()
    return {
        "contacts_count": contacts_count,
        "campaigns_count": campaigns_count,
        "templates_count": templates_count,
        "unread_messages_count": int(unread_count or 0),
        "sent_in_window": sent_in_window,
        "received_in_window": received_in_window,
        "queue_pending": queue_pending,
        "daily_volume": [
            {
                "day": row.day.isoformat() if row.day else None,
                "count": row.count,
                "direction": "incoming" if row.is_incoming_message else "outgoing",
            }
            for row in daily_rows
        ],
    }


@router.get("/ping-pong")
async def ping_pong(_: Annotated[AuthContext, Depends(require_vendor)]):
    return {"ping": "pong", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.post("/register-demo-numbers")
async def register_demo_numbers(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    demo_phones = [
        ("Demo Customer", "+15555550100"),
        ("Demo Lead", "+15555550101"),
        ("Demo VIP", "+15555550102"),
    ]
    created = 0
    for name, phone in demo_phones:
        existing = (
            await db.execute(
                select(Contact).where(Contact.vendor_id == ctx.vendor.id).where(Contact.phone == phone)
            )
        ).scalar_one_or_none()
        if existing:
            continue
        first, *rest = name.split(" ", 1)
        db.add(
            Contact(
                vendor_id=ctx.vendor.id,
                first_name=first,
                last_name=rest[0] if rest else None,
                phone=phone,
                wa_id=phone,
                data={"source": "demo"},
            )
        )
        created += 1
    await db.commit()
    return {"created": created}
