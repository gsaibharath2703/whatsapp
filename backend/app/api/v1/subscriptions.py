from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_vendor
from app.config import get_settings
from app.db.models import ManualSubscription, Subscription, SubscriptionPlan, Vendor
from app.db.session import get_session
from app.services.payments import (
    PaypalClient,
    PaystackClient,
    PhonePeClient,
    RazorpayClient,
    StripeClient,
    YoomoneyClient,
    load_paypal_config,
    load_paystack_config,
    load_phonepe_config,
    load_razorpay_config,
    load_stripe_config,
    load_yoomoney_config,
)

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


class CreateSubscriptionIn(BaseModel):
    plan_slug: str
    cycle: str = "monthly"  # "monthly" | "yearly"


class ChangePlanIn(BaseModel):
    plan_slug: str
    cycle: str = "monthly"


class ManualProceedIn(BaseModel):
    plan_slug: str
    payment_method: str  # "manual_bank" | "manual_upi"


class ManualDetailsIn(BaseModel):
    txn_reference: str
    note: str | None = None


def _plan_out(plan: SubscriptionPlan) -> dict[str, Any]:
    return {
        "id": plan.id,
        "slug": plan.slug,
        "name": plan.name,
        "description": plan.description,
        "is_active": plan.is_active,
        "is_free": plan.is_free,
        "is_popular": plan.is_popular,
        "trial_days": plan.trial_days,
        "monthly_price": plan.monthly_price,
        "yearly_price": plan.yearly_price,
        "currency": plan.currency,
        "features": plan.features or {},
        "sort_order": plan.sort_order,
    }


@router.get("/plans")
async def list_plans(db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.is_active.is_(True)).order_by(SubscriptionPlan.sort_order))
    ).scalars().all()
    return [_plan_out(row) for row in rows]


@router.get("")
async def my_subscription(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    sub = (
        await db.execute(
            select(Subscription)
            .where(Subscription.billable_id == ctx.vendor.id)
            .order_by(Subscription.created_at.desc())
        )
    ).scalars().first()
    manual = (
        await db.execute(
            select(ManualSubscription)
            .where(ManualSubscription.vendor_id == ctx.vendor.id)
            .order_by(ManualSubscription.created_at.desc())
        )
    ).scalars().first()
    return {
        "vendor_id": ctx.vendor.id,
        "stripe_subscription": {
            "id": sub.stripe_id,
            "status": sub.stripe_status,
            "price": sub.stripe_price,
            "ends_at": sub.ends_at,
        } if sub else None,
        "manual_subscription": {
            "id": manual.id,
            "plan_id": manual.plan_id,
            "status": manual.status,
            "amount": manual.amount,
            "currency": manual.currency,
            "txn_reference": manual.txn_reference,
        } if manual else None,
    }


# ---------- Stripe ----------
@router.post("/create")
async def create_stripe_subscription(
    payload: CreateSubscriptionIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == payload.plan_slug))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "plan_not_found")
    price_id = plan.stripe_yearly_price_id if payload.cycle == "yearly" else plan.stripe_monthly_price_id
    if not price_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "stripe_price_id_missing_for_plan")
    config = await load_stripe_config(db)
    frontend = get_settings().FRONTEND_URL
    return await StripeClient(config).create_checkout_session(
        price_id=price_id,
        success_url=f"{frontend}/console/subscription?status=success",
        cancel_url=f"{frontend}/console/subscription?status=cancel",
        customer_email=ctx.user.email,
        metadata={"vendor_id": ctx.vendor.id, "plan_slug": plan.slug, "cycle": payload.cycle},
    )


@router.post("/billing-portal")
async def billing_portal(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    if not ctx.vendor.stripe_id:
        return {"configured": False, "message": "vendor has no stripe customer id"}
    config = await load_stripe_config(db)
    return await StripeClient(config).create_billing_portal_session(
        customer_id=ctx.vendor.stripe_id, return_url=f"{get_settings().FRONTEND_URL}/console/subscription"
    )


@router.post("/cancel")
async def cancel_subscription(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)], at_period_end: bool = True):
    sub = (
        await db.execute(
            select(Subscription).where(Subscription.billable_id == ctx.vendor.id).order_by(Subscription.created_at.desc())
        )
    ).scalars().first()
    if not sub or not sub.stripe_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no_active_subscription")
    config = await load_stripe_config(db)
    return await StripeClient(config).cancel_subscription(sub.stripe_id, at_period_end=at_period_end)


@router.post("/resume")
async def resume_subscription(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    sub = (
        await db.execute(
            select(Subscription).where(Subscription.billable_id == ctx.vendor.id).order_by(Subscription.created_at.desc())
        )
    ).scalars().first()
    if not sub or not sub.stripe_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no_active_subscription")
    config = await load_stripe_config(db)
    return await StripeClient(config).resume_subscription(sub.stripe_id)


@router.get("/invoices")
async def list_invoices(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    if not ctx.vendor.stripe_id:
        return {"configured": False, "invoices": []}
    config = await load_stripe_config(db)
    return await StripeClient(config).list_invoices(customer_id=ctx.vendor.stripe_id)


@router.get("/invoice/{invoice_id}")
async def get_invoice(invoice_id: str, _: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    config = await load_stripe_config(db)
    return await StripeClient(config)._get(f"invoices/{invoice_id}")


# ---------- Manual subscriptions ----------
@router.post("/manual/proceed")
async def manual_proceed(payload: ManualProceedIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == payload.plan_slug))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "plan_not_found")
    sub = ManualSubscription(
        vendor_id=ctx.vendor.id,
        plan_id=plan.slug,
        status="pending",
        payment_method=payload.payment_method,
        amount=plan.monthly_price,
        currency=plan.currency,
    )
    db.add(sub)
    await db.commit()
    await db.refresh(sub)
    return {"id": sub.id, "status": sub.status, "plan_id": sub.plan_id}


@router.post("/manual/{sub_id}/details")
async def manual_details(sub_id: str, payload: ManualDetailsIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    sub = (await db.execute(select(ManualSubscription).where(ManualSubscription.vendor_id == ctx.vendor.id).where(ManualSubscription.id == sub_id))).scalar_one_or_none()
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "manual_subscription_not_found")
    sub.txn_reference = payload.txn_reference
    sub.payment_details = payload.note
    sub.status = "pending_review"
    await db.commit()
    return {"success": True, "status": sub.status}


@router.delete("/manual/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
async def manual_delete(sub_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    sub = (await db.execute(select(ManualSubscription).where(ManualSubscription.vendor_id == ctx.vendor.id).where(ManualSubscription.id == sub_id))).scalar_one_or_none()
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "manual_subscription_not_found")
    await db.delete(sub)
    await db.commit()
    return None


@router.get("/manual/upi-qr")
async def upi_qr(amount: str, upi_id: str, payee_name: str | None = "IonoraConnect"):
    upi_url = f"upi://pay?pa={quote(upi_id)}&pn={quote(payee_name or 'IonoraConnect')}&am={quote(amount)}&cu=INR"
    try:
        import qrcode  # type: ignore
        buf = io.BytesIO()
        qrcode.make(upi_url).save(buf, format="PNG")
        return Response(content=buf.getvalue(), media_type="image/png")
    except ImportError:
        return {"upi_url": upi_url, "note": "qrcode package missing"}


# ---------- Gateway-specific (PayPal, Razorpay, Paystack, YooMoney, PhonePe) ----------
@router.post("/paypal/order")
async def paypal_create_order(amount: str, currency: str = "USD", db: Annotated[AsyncSession, Depends(get_session)] = None):
    config = await load_paypal_config(db)
    return await PaypalClient(config).create_order(amount=amount, currency=currency)


@router.post("/paypal/capture")
async def paypal_capture(order_id: str, db: Annotated[AsyncSession, Depends(get_session)]):
    config = await load_paypal_config(db)
    return await PaypalClient(config).capture_order(order_id=order_id)


@router.post("/razorpay/order")
async def razorpay_order(amount_inr: float, currency: str = "INR", db: Annotated[AsyncSession, Depends(get_session)] = None):
    config = await load_razorpay_config(db)
    return await RazorpayClient(config).create_order(amount_paise=int(round(amount_inr * 100)), currency=currency)


class RazorpayVerifyIn(BaseModel):
    order_id: str
    payment_id: str
    signature: str


@router.post("/razorpay/verify")
async def razorpay_verify(payload: RazorpayVerifyIn, db: Annotated[AsyncSession, Depends(get_session)]):
    config = await load_razorpay_config(db)
    ok = RazorpayClient(config).verify_signature(order_id=payload.order_id, payment_id=payload.payment_id, signature=payload.signature)
    return {"verified": ok}


@router.post("/paystack/initialize")
async def paystack_initialize(email: str, amount_ngn: float, db: Annotated[AsyncSession, Depends(get_session)], currency: str = "NGN"):
    config = await load_paystack_config(db)
    return await PaystackClient(config).initialize_transaction(email=email, amount_kobo=int(round(amount_ngn * 100)), currency=currency)


@router.post("/paystack/verify")
async def paystack_verify(reference: str, db: Annotated[AsyncSession, Depends(get_session)]):
    config = await load_paystack_config(db)
    return await PaystackClient(config).verify_transaction(reference=reference)


@router.post("/yoomoney/checkout")
async def yoomoney_checkout(amount: str, currency: str = "RUB", db: Annotated[AsyncSession, Depends(get_session)] = None):
    config = await load_yoomoney_config(db)
    return await YoomoneyClient(config).create_payment(amount=amount, currency=currency, return_url=f"{get_settings().FRONTEND_URL}/payment-success")


@router.post("/yoomoney/capture")
async def yoomoney_capture(payment_id: str, db: Annotated[AsyncSession, Depends(get_session)]):
    config = await load_yoomoney_config(db)
    return await YoomoneyClient(config).get_payment(payment_id=payment_id)


@router.post("/phonepe/initiate")
async def phonepe_initiate(amount_inr: float, merchant_txn_id: str, mobile: str | None = None, db: Annotated[AsyncSession, Depends(get_session)] = None):
    config = await load_phonepe_config(db)
    return await PhonePeClient(config).initiate_payment(
        amount_paise=int(round(amount_inr * 100)),
        merchant_txn_id=merchant_txn_id,
        mobile=mobile,
        callback_url=f"{get_settings().FRONTEND_URL}/payment-success",
    )


@router.post("/phonepe/capture")
async def phonepe_capture(merchant_txn_id: str, db: Annotated[AsyncSession, Depends(get_session)]):
    config = await load_phonepe_config(db)
    return await PhonePeClient(config).check_status(merchant_txn_id=merchant_txn_id)


@router.get("/payment-success")
async def payment_success():
    return {"success": True, "message": "Thanks — your payment will be reconciled shortly."}
