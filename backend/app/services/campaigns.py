from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Contact, WhatsAppMessageLog, WhatsAppMessageQueue
from app.services.whatsapp import WhatsAppCloudClient, load_whatsapp_config


async def queue_contacts_for_campaign(
    db: AsyncSession,
    *,
    vendor_id: str,
    campaign_id: str,
    contacts: list[Contact],
    message_body: str | None,
    scheduled_at: datetime | None,
    data: dict[str, Any] | None = None,
) -> int:
    count = 0
    for contact in contacts:
        db.add(
            WhatsAppMessageQueue(
                vendor_id=vendor_id,
                contact_id=contact.id,
                campaign_id=campaign_id,
                message_body=message_body,
                scheduled_at=scheduled_at,
                status=1,
                data=data or {},
            )
        )
        count += 1
    return count


async def process_queued_messages(
    db: AsyncSession,
    *,
    vendor_id: str | None = None,
    limit: int = 35,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    query = (
        select(WhatsAppMessageQueue)
        .where(WhatsAppMessageQueue.status == 1)
        .where((WhatsAppMessageQueue.scheduled_at.is_(None)) | (WhatsAppMessageQueue.scheduled_at <= now))
        .order_by(WhatsAppMessageQueue.created_at.asc())
        .limit(limit)
    )
    if vendor_id:
        query = query.where(WhatsAppMessageQueue.vendor_id == vendor_id)
    rows = (await db.execute(query)).scalars().all()
    processed = 0
    failed = 0
    not_configured = 0

    for item in rows:
        item.status = 3
        contact = None
        if item.contact_id:
            contact = (await db.execute(select(Contact).where(Contact.id == item.contact_id))).scalar_one_or_none()
        if not contact or not (contact.wa_id or contact.phone):
            item.status = 2
            item.retries += 1
            item.data = {**(item.data or {}), "error": "contact_missing_phone_or_wa_id"}
            failed += 1
            continue

        config = await load_whatsapp_config(db, item.vendor_id)
        data = item.data or {}
        client = WhatsAppCloudClient(config)
        to = contact.wa_id or contact.phone or ""
        if data.get("template_name"):
            result = await client.send_template(
                to,
                template_name=data["template_name"],
                language=data.get("template_language") or "en_US",
                components=data.get("template_components"),
            )
            message_type = "template"
            message_body = f"[template:{data['template_name']}]"
        else:
            message_body = item.message_body or ""
            result = await client.send_text(to, message_body)
            message_type = "text"

        status = "sent" if result.get("sent") else result.get("status", "failed")
        if status == "not_configured":
            not_configured += 1
            item.status = 2
            item.retries += 1
        elif status != "sent":
            failed += 1
            item.status = 2
            item.retries += 1
        else:
            item.status = 4
            processed += 1
        item.data = {**(item.data or {}), "send_result": result}
        wab_message_id = None
        response = result.get("response")
        if isinstance(response, dict):
            msgs = response.get("messages")
            if isinstance(msgs, list) and msgs:
                wab_message_id = msgs[0].get("id")
        db.add(
            WhatsAppMessageLog(
                vendor_id=item.vendor_id,
                contact_id=item.contact_id,
                campaign_id=item.campaign_id,
                wab_message_id=wab_message_id,
                is_incoming_message=0,
                status=status,
                message_type=message_type,
                message_body=message_body,
                messaged_at=now,
                timestamp=now,
                data={"queue_id": item.id, "send_result": result},
            )
        )
    await db.commit()
    return {"processed": processed, "failed": failed, "not_configured": not_configured}
