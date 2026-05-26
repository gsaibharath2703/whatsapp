from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.db.models import Subscription, User, UserRole, Vendor
from app.db.session import get_session

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


class AuthContext:
    def __init__(self, user: User, role: UserRole, vendor: Optional[Vendor]):
        self.user = user
        self.role = role
        self.vendor = vendor

    @property
    def is_super_admin(self) -> bool:
        return self.role.slug == "super-admin"

    @property
    def is_vendor_admin(self) -> bool:
        return self.role.slug == "vendor-admin"


async def get_current_auth(
    token: Annotated[Optional[str], Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> AuthContext:
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not_authenticated")
    try:
        payload = decode_token(token)
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_token")
    if payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong_token_type")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing_subject")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.status != 1:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user_inactive")
    role = (await db.execute(select(UserRole).where(UserRole.id == user.user_role_id))).scalar_one()
    vendor: Optional[Vendor] = None
    if user.vendor_id:
        vendor = (await db.execute(select(Vendor).where(Vendor.id == user.vendor_id))).scalar_one_or_none()
    return AuthContext(user=user, role=role, vendor=vendor)


def require_super_admin(ctx: Annotated[AuthContext, Depends(get_current_auth)]) -> AuthContext:
    if not ctx.is_super_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "super_admin_required")
    return ctx


def require_vendor(ctx: Annotated[AuthContext, Depends(get_current_auth)]) -> AuthContext:
    if not ctx.vendor:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "vendor_required")
    return ctx


async def require_active_plan(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> AuthContext:
    if ctx.vendor and ctx.vendor.ends_at and ctx.vendor.ends_at < datetime.now(timezone.utc):
        sub = (
            await db.execute(
                select(Subscription)
                .where(Subscription.billable_id == ctx.vendor.id)
                .where(Subscription.stripe_status.in_(["active", "trialing"]))
            )
        ).scalars().first()
        if not sub:
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "no_active_plan")
    return ctx
