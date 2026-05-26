"""Configuration and vendor-settings endpoints.

The old WhatsJet keeps central config in the `configurations` table and per-vendor
config in `vendor_settings`. Both are key-value JSON stores grouped by pageType.
"""
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_super_admin, require_vendor
from app.core.uid import generate_uid
from app.db.models import Configuration, VendorSetting
from app.db.session import get_session

router = APIRouter(tags=["settings"])

_HIDDEN_PREFIXES = ("password", "secret", "key", "token", "access_token")


def _redact(key: str, value: Any) -> Any:
    k = key.lower()
    if any(p in k for p in _HIDDEN_PREFIXES) and isinstance(value, str) and value:
        return "***"
    return value


@router.get("/configurations/{page_type}")
async def get_configurations(
    page_type: str,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    rows = (
        await db.execute(
            select(Configuration).where(Configuration.config_key.like(f"{page_type}.%"))
        )
    ).scalars().all()
    return {row.config_key.split(".", 1)[1]: row.config_value for row in rows}


@router.put("/configurations/{page_type}")
async def update_configurations(
    page_type: str,
    payload: dict[str, Any],
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    for key, value in payload.items():
        full_key = f"{page_type}.{key}"
        existing = (
            await db.execute(select(Configuration).where(Configuration.config_key == full_key))
        ).scalar_one_or_none()
        if existing:
            existing.config_value = value if isinstance(value, (dict, list)) else {"value": value}
        else:
            db.add(Configuration(config_key=full_key, config_value=value if isinstance(value, (dict, list)) else {"value": value}))
    await db.commit()
    return {"success": True}


@router.get("/vendor-settings/{page_type}")
async def get_vendor_settings(
    page_type: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    rows = (
        await db.execute(
            select(VendorSetting)
            .where(VendorSetting.vendor_id == ctx.vendor.id)
            .where(VendorSetting.setting_key.like(f"{page_type}.%"))
        )
    ).scalars().all()
    return {row.setting_key.split(".", 1)[1]: _redact(row.setting_key, row.setting_value) for row in rows}


@router.put("/vendor-settings/{page_type}")
async def update_vendor_settings(
    page_type: str,
    payload: dict[str, Any],
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    for key, value in payload.items():
        full_key = f"{page_type}.{key}"
        existing = (
            await db.execute(
                select(VendorSetting)
                .where(VendorSetting.vendor_id == ctx.vendor.id)
                .where(VendorSetting.setting_key == full_key)
            )
        ).scalar_one_or_none()
        value_str = value if isinstance(value, str) else (None if value is None else str(value))
        if existing:
            existing.setting_value = value_str
        else:
            db.add(
                VendorSetting(
                    id=generate_uid(),
                    vendor_id=ctx.vendor.id,
                    setting_key=full_key,
                    setting_value=value_str,
                )
            )
    await db.commit()
    return {"success": True}
