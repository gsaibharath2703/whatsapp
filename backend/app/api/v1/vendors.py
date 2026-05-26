from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_super_admin
from app.core.security import create_access_token, create_refresh_token, hash_password
from app.core.uid import generate_uid
from app.db.models import (
    Campaign,
    Contact,
    User,
    UserRole,
    Vendor,
    VendorSetting,
    VendorUser,
    WhatsAppMessageLog,
    WhatsAppMessageQueue,
    WhatsAppTemplate,
)
from app.db.session import get_session
from app.schemas.vendor import VendorCreate, VendorOut, VendorUpdate

router = APIRouter(prefix="/vendors", tags=["vendors"])

_slug_re = re.compile(r"[^a-z0-9]+")


def _slugify(s: str) -> str:
    return _slug_re.sub("-", s.lower()).strip("-") or generate_uid(6)


class VendorPasswordChange(BaseModel):
    new_password: str


@router.get("", response_model=list[VendorOut])
async def list_vendors(
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    rows = (await db.execute(select(Vendor).order_by(Vendor.created_at.desc()))).scalars().all()
    return [VendorOut.model_validate(v) for v in rows]


@router.post("", response_model=VendorOut, status_code=status.HTTP_201_CREATED)
async def create_vendor(
    payload: VendorCreate,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    dup = await db.execute(
        select(User).where(or_(User.email == payload.admin_email, User.username == payload.admin_username))
    )
    if dup.scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "email_or_username_taken")
    vendor_admin_role = (
        await db.execute(select(UserRole).where(UserRole.slug == "vendor-admin"))
    ).scalar_one()
    vendor = Vendor(
        id=generate_uid(),
        name=payload.name,
        slug=payload.slug or f"{_slugify(payload.name)}-{generate_uid(4).lower()}",
        title=payload.name,
        status=payload.status,
    )
    db.add(vendor)
    await db.flush()
    admin = User(
        id=generate_uid(),
        first_name=payload.admin_first_name,
        last_name=payload.admin_last_name,
        username=payload.admin_username,
        email=payload.admin_email,
        mobile=payload.admin_mobile,
        password=hash_password(payload.admin_password),
        status=1,
        user_role_id=vendor_admin_role.id,
        vendor_id=vendor.id,
    )
    db.add(admin)
    await db.flush()
    db.add(VendorUser(id=generate_uid(), vendor_id=vendor.id, user_id=admin.id, data={"permissions": ["*"]}))
    await db.commit()
    await db.refresh(vendor)
    return VendorOut.model_validate(vendor)


@router.get("/{vendor_id}", response_model=VendorOut)
async def get_vendor(
    vendor_id: str,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    v = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not v:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    return VendorOut.model_validate(v)


@router.patch("/{vendor_id}", response_model=VendorOut)
async def update_vendor(
    vendor_id: str,
    payload: VendorUpdate,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    v = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not v:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    for k, val in payload.model_dump(exclude_unset=True).items():
        setattr(v, k, val)
    await db.commit()
    await db.refresh(v)
    return VendorOut.model_validate(v)


@router.delete("/{vendor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def soft_delete_vendor(
    vendor_id: str,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    v = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not v:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    v.status = 5
    await db.commit()
    return None


@router.delete("/{vendor_id}/permanent", status_code=status.HTTP_204_NO_CONTENT)
async def permanent_delete_vendor(
    vendor_id: str,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    v = (await db.execute(select(Vendor).where(Vendor.id == vendor_id))).scalar_one_or_none()
    if not v:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_not_found")
    # Cascade tear-down (most FKs already cascade; explicit for clarity).
    await db.execute(delete(WhatsAppMessageQueue).where(WhatsAppMessageQueue.vendor_id == vendor_id))
    await db.execute(delete(WhatsAppMessageLog).where(WhatsAppMessageLog.vendor_id == vendor_id))
    await db.execute(delete(WhatsAppTemplate).where(WhatsAppTemplate.vendor_id == vendor_id))
    await db.execute(delete(Campaign).where(Campaign.vendor_id == vendor_id))
    await db.execute(delete(Contact).where(Contact.vendor_id == vendor_id))
    await db.execute(delete(VendorSetting).where(VendorSetting.vendor_id == vendor_id))
    await db.execute(delete(VendorUser).where(VendorUser.vendor_id == vendor_id))
    users = (await db.execute(select(User).where(User.vendor_id == vendor_id))).scalars().all()
    for u in users:
        u.status = 5
    await db.delete(v)
    await db.commit()
    return None


@router.post("/{vendor_id}/password")
async def change_vendor_admin_password(
    vendor_id: str,
    payload: VendorPasswordChange,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    role = (await db.execute(select(UserRole).where(UserRole.slug == "vendor-admin"))).scalar_one()
    admin = (
        await db.execute(
            select(User).where(User.vendor_id == vendor_id).where(User.user_role_id == role.id)
        )
    ).scalar_one_or_none()
    if not admin:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_admin_not_found")
    admin.password = hash_password(payload.new_password)
    await db.commit()
    return {"success": True}


@router.post("/{vendor_id}/login-as")
async def login_as_vendor(
    vendor_id: str,
    ctx: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    role = (await db.execute(select(UserRole).where(UserRole.slug == "vendor-admin"))).scalar_one()
    admin = (
        await db.execute(
            select(User).where(User.vendor_id == vendor_id).where(User.user_role_id == role.id)
        )
    ).scalar_one_or_none()
    if not admin:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vendor_admin_not_found")
    access = create_access_token(admin.id, extra={"role_id": admin.user_role_id, "vendor_id": admin.vendor_id, "impersonator_id": ctx.user.id})
    refresh = create_refresh_token(admin.id)
    return {"access_token": access, "refresh_token": refresh, "impersonator_id": ctx.user.id}


@router.post("/logout-as")
async def logout_as(ctx: Annotated[AuthContext, Depends(require_super_admin)]):
    """Return signed access token for the original super-admin user. The caller is
    already authenticated as the super-admin, so this just produces fresh tokens."""
    access = create_access_token(ctx.user.id, extra={"role_id": ctx.user.user_role_id, "vendor_id": None})
    refresh = create_refresh_token(ctx.user.id)
    return {"access_token": access, "refresh_token": refresh}
