from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_current_auth
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.uid import generate_uid
from app.db.models import PasswordReset, User, UserRole, Vendor, VendorUser
from app.db.session import get_session
from app.schemas.auth import LoginIn, MeOut, RegisterVendorIn, TokenOut
from app.services.mailer import send_template_email
from app.services.twofactor import (
    consume_recovery_code,
    code_in,
    generate_recovery_codes,
    verify_code,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_slug_re = re.compile(r"[^a-z0-9]+")


def _slugify(s: str) -> str:
    return _slug_re.sub("-", s.lower()).strip("-") or generate_uid(6)


# ----- LoginIn / Register -----
@router.post("/login")
async def login(payload: LoginIn, db: Annotated[AsyncSession, Depends(get_session)]):
    ident = payload.email.strip()
    user = (
        await db.execute(
            select(User).where(or_(User.email == ident, User.username == ident, User.mobile == ident))
        )
    ).scalar_one_or_none()
    if not user or not user.password or not verify_password(payload.password, user.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_credentials")
    if user.status != 1:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "account_inactive")
    if user.two_factor_secret:
        # Short-lived ticket signalling 2FA needed.
        ticket = create_access_token(user.id, extra={"type": "2fa_pending", "purpose": "2fa"})
        return {"requires_2fa": True, "ticket": ticket}
    access = create_access_token(user.id, extra={"role_id": user.user_role_id, "vendor_id": user.vendor_id})
    refresh = create_refresh_token(user.id)
    return TokenOut(access_token=access, refresh_token=refresh).model_dump()


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
async def register_vendor(
    payload: RegisterVendorIn,
    db: Annotated[AsyncSession, Depends(get_session)],
):
    if not payload.accept_terms:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "must_accept_terms")
    dup = await db.execute(
        select(User).where(or_(User.email == payload.email, User.username == payload.username))
    )
    if dup.scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "email_or_username_taken")
    role = (await db.execute(select(UserRole).where(UserRole.slug == "vendor-admin"))).scalar_one()
    vendor = Vendor(
        id=generate_uid(),
        name=payload.vendor_name,
        slug=f"{_slugify(payload.vendor_name)}-{generate_uid(4).lower()}",
        title=payload.vendor_name,
        status=1,
    )
    db.add(vendor)
    await db.flush()
    user = User(
        id=generate_uid(),
        first_name=payload.first_name,
        last_name=payload.last_name,
        username=payload.username,
        email=payload.email,
        mobile=payload.mobile,
        password=hash_password(payload.password),
        status=1,
        user_role_id=role.id,
        vendor_id=vendor.id,
    )
    db.add(user)
    await db.flush()
    db.add(VendorUser(id=generate_uid(), vendor_id=vendor.id, user_id=user.id, data={"permissions": ["*"]}))
    await db.commit()

    try:
        await send_template_email(
            db,
            slug="welcome_user",
            to=user.email,
            context={"user": user, "vendor": vendor},
        )
    except Exception:  # pragma: no cover — best-effort
        pass

    access = create_access_token(user.id, extra={"role_id": role.id, "vendor_id": vendor.id})
    refresh = create_refresh_token(user.id)
    return TokenOut(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenOut)
async def refresh(payload: dict[str, str], db: Annotated[AsyncSession, Depends(get_session)]):
    refresh_token = payload.get("refresh_token") or ""
    try:
        token_payload = decode_token(refresh_token)
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_token")
    if token_payload.get("type") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "wrong_token_type")
    user_id = token_payload["sub"]
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user or user.status != 1:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user_inactive")
    access = create_access_token(user.id, extra={"role_id": user.user_role_id, "vendor_id": user.vendor_id})
    new_refresh = create_refresh_token(user.id)
    return TokenOut(access_token=access, refresh_token=new_refresh)


@router.post("/logout")
async def logout(_: Annotated[AuthContext, Depends(get_current_auth)]):
    return {"success": True}


@router.get("/me", response_model=MeOut)
async def me(ctx: Annotated[AuthContext, Depends(get_current_auth)]):
    return MeOut(
        id=ctx.user.id,
        email=ctx.user.email,
        username=ctx.user.username,
        first_name=ctx.user.first_name,
        last_name=ctx.user.last_name,
        role_slug=ctx.role.slug,
        vendor_id=ctx.vendor.id if ctx.vendor else None,
        vendor_slug=ctx.vendor.slug if ctx.vendor else None,
        vendor_name=ctx.vendor.name if ctx.vendor else None,
    )


# ----- Forgot password / reset -----
class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    email: EmailStr
    token: str
    password: str = Field(..., min_length=8)


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordIn, db: Annotated[AsyncSession, Depends(get_session)]):
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if not user:
        # Don't reveal existence.
        return {"success": True}
    token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    existing = (await db.execute(select(PasswordReset).where(PasswordReset.email == user.email))).scalar_one_or_none()
    if existing:
        existing.token = token_hash
        existing.created_at = datetime.now(timezone.utc)
    else:
        db.add(PasswordReset(email=user.email, token=token_hash))
    await db.commit()
    await send_template_email(
        db,
        slug="password_reset",
        to=user.email,
        context={"user": user, "token": token, "frontend_url": __import__("app.config", fromlist=["get_settings"]).get_settings().FRONTEND_URL},
    )
    return {"success": True}


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordIn, db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(PasswordReset).where(PasswordReset.email == payload.email))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_or_expired_token")
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    if row.token != token_hash:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_or_expired_token")
    if (datetime.now(timezone.utc) - (row.created_at or datetime.now(timezone.utc))).total_seconds() > 60 * 60:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_or_expired_token")
    user = (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_or_expired_token")
    user.password = hash_password(payload.password)
    await db.delete(row)
    await db.commit()
    return {"success": True}


# ----- Confirm password -----
class ConfirmPasswordIn(BaseModel):
    password: str


@router.post("/confirm-password")
async def confirm_password(payload: ConfirmPasswordIn, ctx: Annotated[AuthContext, Depends(get_current_auth)]):
    if not ctx.user.password or not verify_password(payload.password, ctx.user.password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "password_incorrect")
    return {"success": True}


# ----- Email verification -----
class VerifyEmailIn(BaseModel):
    token: str


@router.post("/verify-email/send")
async def send_verify_email(ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    if ctx.user.email_verified_at:
        return {"already_verified": True}
    token = secrets.token_urlsafe(48)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    ctx.user.remember_token = token_hash
    await db.commit()
    await send_template_email(
        db,
        slug="activation",
        to=ctx.user.email,
        context={"user": ctx.user, "token": token, "frontend_url": __import__("app.config", fromlist=["get_settings"]).get_settings().FRONTEND_URL},
    )
    return {"success": True}


@router.post("/verify-email")
async def verify_email(payload: VerifyEmailIn, ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    if not ctx.user.remember_token or ctx.user.remember_token != token_hash:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_token")
    ctx.user.email_verified_at = datetime.now(timezone.utc)
    ctx.user.remember_token = None
    await db.commit()
    return {"success": True}


# ----- Account activation (via email-verification token only) -----
class ActivateAccountIn(BaseModel):
    user_id: str
    token: str


@router.post("/activate/{user_id}")
async def activate_account(user_id: str, payload: ActivateAccountIn, db: Annotated[AsyncSession, Depends(get_session)]):
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user_not_found")
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    if user.remember_token != token_hash:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_token")
    user.status = 1
    user.email_verified_at = datetime.now(timezone.utc)
    user.remember_token = None
    await db.commit()
    return {"success": True}


# ----- 2FA challenge / recovery -----
class TwoFAIn(BaseModel):
    ticket: str
    code: str


@router.post("/2fa/challenge", response_model=TokenOut)
async def two_factor_challenge(payload: TwoFAIn, db: Annotated[AsyncSession, Depends(get_session)]):
    try:
        token_payload = decode_token(payload.ticket)
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_ticket")
    if token_payload.get("purpose") != "2fa":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_ticket")
    user_id = token_payload["sub"]
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user or not user.two_factor_secret:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "two_factor_not_setup")
    if not verify_code(user.two_factor_secret, payload.code):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_code")
    access = create_access_token(user.id, extra={"role_id": user.user_role_id, "vendor_id": user.vendor_id})
    refresh = create_refresh_token(user.id)
    return TokenOut(access_token=access, refresh_token=refresh)


@router.post("/2fa/recovery", response_model=TokenOut)
async def two_factor_recovery(payload: TwoFAIn, db: Annotated[AsyncSession, Depends(get_session)]):
    try:
        token_payload = decode_token(payload.ticket)
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_ticket")
    user_id = token_payload["sub"]
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user or not user.two_factor_recovery_codes:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "no_recovery_codes")
    codes = (user.two_factor_recovery_codes or {}).get("codes", [])
    if not code_in(codes, payload.code):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_code")
    remaining = consume_recovery_code(codes, payload.code)
    user.two_factor_recovery_codes = {"codes": remaining}
    await db.commit()
    access = create_access_token(user.id, extra={"role_id": user.user_role_id, "vendor_id": user.vendor_id})
    refresh = create_refresh_token(user.id)
    return TokenOut(access_token=access, refresh_token=refresh)


# ----- Social login (Google / Facebook) -----
class SocialCallbackIn(BaseModel):
    code: str
    redirect_uri: str


async def _get_global_config(db: AsyncSession, prefix: str) -> dict[str, Any]:
    from app.db.models import Configuration
    rows = (
        await db.execute(
            select(Configuration).where(Configuration.config_key.like(f"{prefix}.%"))
        )
    ).scalars().all()
    out: dict[str, Any] = {}
    for row in rows:
        key = row.config_key.split(".", 1)[1]
        v = row.config_value
        out[key] = v["value"] if isinstance(v, dict) and "value" in v else v
    return out


@router.get("/social/{provider}/url")
async def social_url(provider: str, redirect_uri: str, db: Annotated[AsyncSession, Depends(get_session)]):
    cfg = await _get_global_config(db, "social-login")
    if provider == "google":
        if not cfg.get("google_client_id"):
            return {"configured": False, "missing": "google_client_id"}
        return {
            "configured": True,
            "url": (
                "https://accounts.google.com/o/oauth2/v2/auth?"
                f"client_id={cfg['google_client_id']}&redirect_uri={redirect_uri}"
                "&response_type=code&scope=openid%20email%20profile"
            ),
        }
    if provider == "facebook":
        if not cfg.get("facebook_client_id"):
            return {"configured": False, "missing": "facebook_client_id"}
        return {
            "configured": True,
            "url": (
                "https://www.facebook.com/v18.0/dialog/oauth?"
                f"client_id={cfg['facebook_client_id']}&redirect_uri={redirect_uri}"
                "&scope=email,public_profile"
            ),
        }
    raise HTTPException(status.HTTP_400_BAD_REQUEST, "unknown_provider")


@router.post("/social/{provider}/callback", response_model=TokenOut)
async def social_callback(provider: str, payload: SocialCallbackIn, db: Annotated[AsyncSession, Depends(get_session)]):
    cfg = await _get_global_config(db, "social-login")
    import httpx

    if provider == "google":
        if not cfg.get("google_client_id") or not cfg.get("google_client_secret"):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "google_oauth_not_configured")
        async with httpx.AsyncClient(timeout=30) as client:
            token_res = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": cfg["google_client_id"],
                    "client_secret": cfg["google_client_secret"],
                    "code": payload.code,
                    "redirect_uri": payload.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_body = token_res.json()
            access_token = token_body.get("access_token")
            if not access_token:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "google_token_exchange_failed")
            user_res = await client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            profile = user_res.json()
        email = profile.get("email")
        first_name = profile.get("given_name")
        last_name = profile.get("family_name")
    elif provider == "facebook":
        if not cfg.get("facebook_client_id") or not cfg.get("facebook_client_secret"):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "facebook_oauth_not_configured")
        async with httpx.AsyncClient(timeout=30) as client:
            token_res = await client.get(
                "https://graph.facebook.com/v18.0/oauth/access_token",
                params={
                    "client_id": cfg["facebook_client_id"],
                    "client_secret": cfg["facebook_client_secret"],
                    "code": payload.code,
                    "redirect_uri": payload.redirect_uri,
                },
            )
            token_body = token_res.json()
            access_token = token_body.get("access_token")
            if not access_token:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "facebook_token_exchange_failed")
            user_res = await client.get(
                "https://graph.facebook.com/me",
                params={"fields": "email,first_name,last_name", "access_token": access_token},
            )
            profile = user_res.json()
        email = profile.get("email")
        first_name = profile.get("first_name")
        last_name = profile.get("last_name")
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "unknown_provider")

    if not email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "no_email_from_provider")
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user:
        role = (await db.execute(select(UserRole).where(UserRole.slug == "vendor-admin"))).scalar_one()
        vendor = Vendor(
            id=generate_uid(),
            name=(first_name or email.split("@")[0]),
            slug=f"{_slugify((first_name or 'user'))}-{generate_uid(4).lower()}",
            title=first_name or email.split("@")[0],
            status=1,
        )
        db.add(vendor)
        await db.flush()
        user = User(
            id=generate_uid(),
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=None,
            email_verified_at=datetime.now(timezone.utc),
            status=1,
            user_role_id=role.id,
            vendor_id=vendor.id,
        )
        db.add(user)
        await db.flush()
        db.add(VendorUser(id=generate_uid(), vendor_id=vendor.id, user_id=user.id, data={"permissions": ["*"]}))
        await db.commit()
    access = create_access_token(user.id, extra={"role_id": user.user_role_id, "vendor_id": user.vendor_id})
    refresh = create_refresh_token(user.id)
    return TokenOut(access_token=access, refresh_token=refresh)
