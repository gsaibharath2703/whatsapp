from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ManualSubscription, Subscription, Vendor
from app.db.session import get_session
from app.services.payments import load_razorpay_config, load_stripe_config

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _verify_stripe(signature: str, payload: bytes, secret: str) -> bool:
    try:
        timestamp_part, sig_part = (None, None)
        for kv in signature.split(","):
            k, _, v = kv.partition("=")
            if k == "t":
                timestamp_part = v
            elif k == "v1":
                sig_part = v
        if not timestamp_part or not sig_part:
            return False
        signed_payload = f"{timestamp_part}.{payload.decode('utf-8')}"
        digest = hmac.new(secret.encode("utf-8"), signed_payload.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(digest, sig_part)
    except Exception:
        return False


@router.post("/stripe")
async def stripe_webhook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
    stripe_signature: Annotated[str | None, Header(alias="stripe-signature")] = None,
):
    config = await load_stripe_config(db)
    body = await request.body()
    if config.webhook_secret and stripe_signature and not _verify_stripe(stripe_signature, body, config.webhook_secret):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_signature")
    event = await request.json()
    event_type = event.get("type")
    data = (event.get("data") or {}).get("object") or {}

    if event_type in {"customer.subscription.created", "customer.subscription.updated", "customer.subscription.deleted"}:
        sub_id = data.get("id")
        existing = (await db.execute(select(Subscription).where(Subscription.stripe_id == sub_id))).scalar_one_or_none()
        customer_id = data.get("customer")
        vendor = (await db.execute(select(Vendor).where(Vendor.stripe_id == customer_id))).scalar_one_or_none()
        ends_at = None
        if data.get("current_period_end"):
            ends_at = datetime.fromtimestamp(int(data["current_period_end"]), tz=timezone.utc)
        record = existing or Subscription(stripe_id=sub_id)
        record.stripe_status = data.get("status")
        record.stripe_price = (data.get("items", {}).get("data", [{}])[0].get("price") or {}).get("id") if data.get("items") else None
        record.quantity = (data.get("items", {}).get("data", [{}])[0].get("quantity")) if data.get("items") else None
        record.currency = data.get("currency")
        record.ends_at = ends_at
        record.billable_type = "vendor"
        if vendor:
            record.billable_id = vendor.id
        if not existing:
            db.add(record)
        await db.commit()
    return {"received": True, "type": event_type}


@router.post("/razorpay")
async def razorpay_webhook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
    x_razorpay_signature: Annotated[str | None, Header(alias="x-razorpay-signature")] = None,
):
    config = await load_razorpay_config(db)
    body = await request.body()
    if config.webhook_secret and x_razorpay_signature:
        digest = hmac.new(config.webhook_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(digest, x_razorpay_signature):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_signature")
    event = await request.json()
    return {"received": True, "event": event.get("event")}


@router.post("/paystack")
async def paystack_webhook(request: Request, db: Annotated[AsyncSession, Depends(get_session)]):
    event = await request.json()
    return {"received": True, "event": event.get("event")}


@router.post("/yoomoney")
async def yoomoney_webhook(request: Request, db: Annotated[AsyncSession, Depends(get_session)]):
    event = await request.json()
    return {"received": True, "event": event.get("event")}


@router.post("/paypal")
async def paypal_webhook(request: Request, db: Annotated[AsyncSession, Depends(get_session)]):
    event = await request.json()
    return {"received": True, "event_type": event.get("event_type")}


@router.post("/phonepe")
async def phonepe_webhook(request: Request, db: Annotated[AsyncSession, Depends(get_session)]):
    event = await request.json()
    return {"received": True, "code": event.get("code")}
