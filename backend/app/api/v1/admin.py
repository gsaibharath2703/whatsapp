from __future__ import annotations

import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_super_admin
from app.db.models import (
    Configuration,
    ManualSubscription,
    Subscription,
    SubscriptionPlan,
    SystemLanguage,
    Translation,
    Vendor,
)
from app.db.session import get_session

router = APIRouter(prefix="/admin", tags=["admin"])


# ---------- Plans CRUD ----------
class PlanIn(BaseModel):
    slug: str
    name: str
    description: str | None = None
    is_active: bool = True
    is_free: bool = False
    is_popular: bool = False
    trial_days: int = 0
    monthly_price: str | None = None
    yearly_price: str | None = None
    currency: str = "USD"
    stripe_monthly_price_id: str | None = None
    stripe_yearly_price_id: str | None = None
    features: dict[str, Any] | None = None
    sort_order: int = 0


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
        "stripe_monthly_price_id": plan.stripe_monthly_price_id,
        "stripe_yearly_price_id": plan.stripe_yearly_price_id,
        "features": plan.features or {},
        "sort_order": plan.sort_order,
    }


@router.get("/plans")
async def list_plans(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(SubscriptionPlan).order_by(SubscriptionPlan.sort_order))).scalars().all()
    return [_plan_out(r) for r in rows]


@router.post("/plans", status_code=status.HTTP_201_CREATED)
async def create_plan(payload: PlanIn, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    if (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == payload.slug))).scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "plan_slug_taken")
    plan = SubscriptionPlan(**payload.model_dump())
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    return _plan_out(plan)


@router.put("/plans/{plan_id}")
async def update_plan(plan_id: str, payload: PlanIn, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == plan_id))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "plan_not_found")
    for k, v in payload.model_dump().items():
        setattr(plan, k, v)
    await db.commit()
    return _plan_out(plan)


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(plan_id: str, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    plan = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == plan_id))).scalar_one_or_none()
    if not plan:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "plan_not_found")
    await db.delete(plan)
    await db.commit()
    return None


# ---------- Stripe webhook setup helper ----------
@router.post("/stripe-webhook-setup")
async def stripe_webhook_setup(payload: dict[str, str], _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    """Persist webhook secret to `configurations` once the user has created it in
    the Stripe dashboard; we cannot create webhook endpoints unsigned."""
    secret = payload.get("secret") or payload.get("webhook_secret")
    if not secret:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "secret_required")
    key = "payment.stripe_testing_webhook_secret"
    row = (await db.execute(select(Configuration).where(Configuration.config_key == key))).scalar_one_or_none()
    if row:
        row.config_value = {"value": secret}
    else:
        db.add(Configuration(config_key=key, config_value={"value": secret}))
    await db.commit()
    return {"success": True}


# ---------- Subscriptions (Stripe + Manual) ----------
@router.get("/subscriptions")
async def list_admin_subscriptions(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(Subscription).order_by(Subscription.created_at.desc()))).scalars().all()
    return [
        {
            "id": r.id,
            "stripe_id": r.stripe_id,
            "stripe_status": r.stripe_status,
            "stripe_price": r.stripe_price,
            "billable_id": r.billable_id,
            "ends_at": r.ends_at,
            "trial_ends_at": r.trial_ends_at,
            "currency": r.currency,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.delete("/subscriptions")
async def delete_subscription_entries(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    result = await db.execute(delete(Subscription))
    await db.commit()
    return {"deleted": result.rowcount or 0}


@router.get("/manual-subscriptions")
async def list_admin_manual_subscriptions(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(ManualSubscription).order_by(ManualSubscription.created_at.desc()))).scalars().all()
    return [
        {
            "id": r.id,
            "vendor_id": r.vendor_id,
            "plan_id": r.plan_id,
            "status": r.status,
            "amount": r.amount,
            "currency": r.currency,
            "txn_reference": r.txn_reference,
            "payment_method": r.payment_method,
            "starts_at": r.starts_at,
            "ends_at": r.ends_at,
            "created_at": r.created_at,
        }
        for r in rows
    ]


class ManualApprovalIn(BaseModel):
    status: str


@router.put("/manual-subscriptions/{sub_id}/status")
async def update_manual_subscription(sub_id: str, payload: ManualApprovalIn, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    sub = (await db.execute(select(ManualSubscription).where(ManualSubscription.id == sub_id))).scalar_one_or_none()
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "manual_subscription_not_found")
    sub.status = payload.status
    await db.commit()
    return {"id": sub.id, "status": sub.status}


# ---------- Translations ----------
class LanguageIn(BaseModel):
    code: str
    name: str
    is_default: bool = False
    is_active: bool = True


class TranslationIn(BaseModel):
    locale: str
    translation_key: str
    translated_value: str | None = None
    context: str | None = None


@router.get("/translations/languages")
async def list_languages(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(SystemLanguage).order_by(SystemLanguage.code))).scalars().all()
    return [{"id": l.id, "code": l.code, "name": l.name, "is_default": l.is_default, "is_active": l.is_active} for l in rows]


@router.post("/translations/languages", status_code=status.HTTP_201_CREATED)
async def add_language(payload: LanguageIn, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    if (await db.execute(select(SystemLanguage).where(SystemLanguage.code == payload.code))).scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "language_exists")
    row = SystemLanguage(**payload.model_dump())
    db.add(row)
    await db.commit()
    return {"id": row.id, "code": row.code, "name": row.name}


@router.delete("/translations/languages/{lang_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_language(lang_id: str, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(SystemLanguage).where(SystemLanguage.id == lang_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "language_not_found")
    await db.delete(row)
    await db.commit()
    return None


@router.get("/translations")
async def list_translations(locale: str, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (
        await db.execute(select(Translation).where(Translation.locale == locale).order_by(Translation.translation_key))
    ).scalars().all()
    return [{"id": r.id, "key": r.translation_key, "value": r.translated_value, "context": r.context} for r in rows]


@router.put("/translations")
async def upsert_translation(payload: TranslationIn, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (
        await db.execute(
            select(Translation)
            .where(Translation.locale == payload.locale)
            .where(Translation.translation_key == payload.translation_key)
        )
    ).scalar_one_or_none()
    if row:
        row.translated_value = payload.translated_value
        row.context = payload.context
    else:
        db.add(Translation(**payload.model_dump()))
    await db.commit()
    return {"success": True}


@router.post("/translations/auto-translate")
async def auto_translate(payload: dict[str, str], _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    """Use Microsoft Translator if `integrations.microsoft_translator_api_key` is set,
    otherwise return a `not_configured` advisory."""
    rows = (
        await db.execute(
            select(Configuration).where(
                Configuration.config_key.in_([
                    "integrations.microsoft_translator_api_key",
                    "integrations.microsoft_translator_region",
                ])
            )
        )
    ).scalars().all()
    cfg = {r.config_key.split(".", 1)[1]: (r.config_value or {}).get("value", r.config_value) for r in rows}
    key = cfg.get("microsoft_translator_api_key")
    if not key:
        return {"configured": False, "message": "Microsoft Translator key not configured"}
    text = payload.get("text", "")
    to = payload.get("to", "en")
    import httpx
    async with httpx.AsyncClient(timeout=30) as client:
        res = await client.post(
            "https://api.cognitive.microsofttranslator.com/translate",
            params={"api-version": "3.0", "to": to},
            headers={
                "Ocp-Apim-Subscription-Key": key,
                "Ocp-Apim-Subscription-Region": cfg.get("microsoft_translator_region") or "global",
                "Content-Type": "application/json",
            },
            json=[{"Text": text}],
        )
    return {"configured": True, "status_code": res.status_code, "response": res.json() if res.content else {}}


# ---------- Operations ----------
@router.post("/operations/optimize")
async def operations_optimize(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    await db.execute(__import__("sqlalchemy", fromlist=["text"]).text("VACUUM ANALYZE;"))
    return {"success": True, "action": "vacuum_analyze"}


@router.post("/operations/clear-cache")
async def operations_clear_cache(_: Annotated[AuthContext, Depends(require_super_admin)]):
    return {"success": True, "action": "no_cache_to_clear", "note": "FastAPI server is stateless."}


# ---------- License ----------
@router.get("/license")
async def get_license(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(Configuration).where(Configuration.config_key == "internals.license_info"))).scalar_one_or_none()
    return row.config_value if row else {"licensed": False}


@router.delete("/license", status_code=status.HTTP_204_NO_CONTENT)
async def remove_license(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    await db.execute(delete(Configuration).where(Configuration.config_key == "internals.license_info"))
    await db.commit()
    return None


# ---------- Addons (advisory) ----------
@router.get("/addons")
async def list_addons():
    return {
        "installed": [],
        "available": [],
        "message": "Addon plugin system is intentionally out of scope for the Python port. Use the new admin features instead.",
    }


# ---------- Mobile app config ----------
@router.get("/mobile-app-config")
async def mobile_app_config(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(Configuration).where(Configuration.config_key.like("mobile_app.%")))).scalars().all()
    return {r.config_key.split(".", 1)[1]: r.config_value for r in rows}


@router.put("/mobile-app-config")
async def update_mobile_app_config(payload: dict[str, Any], _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    for key, value in payload.items():
        full_key = f"mobile_app.{key}"
        row = (await db.execute(select(Configuration).where(Configuration.config_key == full_key))).scalar_one_or_none()
        normalized = value if isinstance(value, (dict, list)) else {"value": value}
        if row:
            row.config_value = normalized
        else:
            db.add(Configuration(config_key=full_key, config_value=normalized))
    await db.commit()
    return {"success": True}
