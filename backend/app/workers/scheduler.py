from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select, update

from app.config import get_settings
from app.db.models import Configuration, WhatsAppMessageLog, WhatsAppWebhookQueue
from app.db.session import AsyncSessionLocal
from app.services.campaigns import process_queued_messages

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


async def drain_campaign_queue() -> None:
    settings = get_settings()
    async with AsyncSessionLocal() as db:
        await process_queued_messages(db, limit=settings.CAMPAIGN_MESSAGES_PER_LOT)


async def drain_webhook_queue() -> None:
    """Mark any stale unprocessed webhook rows older than 25 min as processed=true with an error.
    The webhook endpoint processes payloads inline; this is a safety net for ones that crashed mid-process."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=25)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            update(WhatsAppWebhookQueue)
            .where(WhatsAppWebhookQueue.processed.is_(False))
            .where(WhatsAppWebhookQueue.created_at < cutoff)
            .values(processed=True, error="abandoned_after_25min")
        )
        await db.commit()
        if (result.rowcount or 0) > 0:
            logger.info("Marked %d stale webhook rows as abandoned", result.rowcount or 0)


async def cleanup_vendor_temp_media() -> None:
    """Remove `vendors/{vendor_id}/temp_*` files older than 24 hours."""
    settings = get_settings()
    root = Path(settings.STORAGE_ROOT).resolve() / "vendors"
    if not root.exists():
        return
    cutoff = time.time() - 24 * 3600
    removed = 0
    for vendor_dir in root.iterdir():
        if not vendor_dir.is_dir():
            continue
        temp_root = vendor_dir / "temp"
        if not temp_root.exists():
            continue
        for f in temp_root.rglob("*"):
            try:
                if f.is_file() and f.stat().st_mtime < cutoff:
                    f.unlink()
                    removed += 1
            except OSError:
                pass
    if removed:
        logger.info("Removed %d expired temp media files", removed)


async def cleanup_old_messages() -> None:
    """Honor `misc_settings.enable_automatic_message_deletion` and `delete_whatsapp_message_days`.
    Nullifies the `data` JSON column on logs older than N days (kept lightweight summary intact)."""
    async with AsyncSessionLocal() as db:
        enabled_row = (
            await db.execute(select(Configuration).where(Configuration.config_key == "misc_settings.enable_automatic_message_deletion"))
        ).scalar_one_or_none()
        if not enabled_row:
            return
        value = enabled_row.config_value
        flag = False
        if isinstance(value, dict):
            v = value.get("value")
            flag = bool(v) and str(v) not in {"0", "false", ""}
        else:
            flag = bool(value)
        if not flag:
            return
        days_row = (
            await db.execute(select(Configuration).where(Configuration.config_key == "misc_settings.delete_whatsapp_message_days"))
        ).scalar_one_or_none()
        days = 90
        if days_row and isinstance(days_row.config_value, dict):
            try:
                days = int(days_row.config_value.get("value", days))
            except (ValueError, TypeError):
                pass
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = await db.execute(
            update(WhatsAppMessageLog)
            .where(WhatsAppMessageLog.messaged_at < cutoff)
            .where(WhatsAppMessageLog.data.isnot(None))
            .values(data=None)
        )
        await db.commit()
        if (result.rowcount or 0) > 0:
            logger.info("Nullified data on %d old message logs", result.rowcount or 0)


def start_scheduler() -> None:
    settings = get_settings()
    if scheduler.running:
        return
    if settings.ENABLE_CAMPAIGN_WORKER:
        scheduler.add_job(
            drain_campaign_queue,
            "interval",
            seconds=settings.CAMPAIGN_DRAIN_INTERVAL_SEC,
            id="campaign_queue_drain",
            replace_existing=True,
            max_instances=1,
        )
    if settings.ENABLE_WEBHOOK_WORKER:
        scheduler.add_job(
            drain_webhook_queue,
            "interval",
            seconds=max(settings.WEBHOOK_DRAIN_INTERVAL_SEC, 60),
            id="webhook_queue_drain",
            replace_existing=True,
            max_instances=1,
        )
    scheduler.add_job(
        cleanup_vendor_temp_media,
        CronTrigger(hour=3, minute=0),
        id="cleanup_vendor_temp_media",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.add_job(
        cleanup_old_messages,
        CronTrigger(hour=3, minute=30),
        id="cleanup_old_messages",
        replace_existing=True,
        max_instances=1,
    )
    scheduler.start()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
