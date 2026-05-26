from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, get_current_auth, require_vendor
from app.config import get_settings
from app.core.security import create_access_token, create_refresh_token, hash_password, verify_password
from app.core.uid import generate_uid
from app.db.models import TokenRegistry, User, UserDevice, UserRole, VendorSetting, VendorUser
from app.db.session import get_session
from app.schemas.user import PasswordChangeIn, UserOut, UserProfileUpdate
from app.services.twofactor import (
    generate_recovery_codes,
    generate_secret,
    provisioning_uri,
    qr_png_data_url,
    verify_code,
)

router = APIRouter(prefix="/users", tags=["users"])


class TeamMemberCreate(BaseModel):
    first_name: str
    last_name: str | None = None
    email: EmailStr
    username: str | None = None
    mobile: str | None = None
    password: str
    permissions: list[str] | None = None


class TeamMemberUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    username: str | None = None
    mobile: str | None = None
    permissions: list[str] | None = None
    status: int | None = None
    password: str | None = None


class DeviceTokenIn(BaseModel):
    device_identifier: str
    device_name: str | None = None
    push_token: str | None = None


class TwoFAConfirmIn(BaseModel):
    code: str
    secret: str


@router.get("/me", response_model=UserOut)
async def get_me(ctx: Annotated[AuthContext, Depends(get_current_auth)]):
    return UserOut.model_validate(ctx.user)


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: UserProfileUpdate,
    ctx: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(ctx.user, k, v)
    await db.commit()
    await db.refresh(ctx.user)
    return UserOut.model_validate(ctx.user)


@router.post("/me/password")
async def change_password(
    payload: PasswordChangeIn,
    ctx: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    if not ctx.user.password or not verify_password(payload.current_password, ctx.user.password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "current_password_incorrect")
    ctx.user.password = hash_password(payload.new_password)
    await db.commit()
    return {"success": True}


@router.post("/me/locale")
async def set_locale(payload: dict[str, str], ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    ctx.user.locale = payload.get("locale", "en")
    await db.commit()
    return {"success": True, "locale": ctx.user.locale}


@router.post("/me/theme")
async def set_theme(payload: dict[str, str], ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    ctx.user.app_theme = payload.get("theme", "light")
    await db.commit()
    return {"success": True, "theme": ctx.user.app_theme}


@router.post("/me/disable-sound-notifications")
async def disable_sound_notifications(payload: dict[str, bool], ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    if not ctx.vendor:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "vendor_required")
    key = "internals.disable_sound_notifications"
    row = (
        await db.execute(
            select(VendorSetting).where(VendorSetting.vendor_id == ctx.vendor.id).where(VendorSetting.setting_key == key)
        )
    ).scalar_one_or_none()
    value = "1" if payload.get("disabled") else "0"
    if row:
        row.setting_value = value
    else:
        db.add(VendorSetting(id=generate_uid(), vendor_id=ctx.vendor.id, setting_key=key, setting_value=value))
    await db.commit()
    return {"success": True}


@router.post("/me/profile-pic")
async def upload_profile_pic(
    ctx: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_session)],
    file: UploadFile = File(...),
):
    settings = get_settings()
    suffix = Path(file.filename or "upload.bin").suffix
    safe_name = f"{generate_uid()}{suffix}"
    folder = Path(settings.STORAGE_ROOT).resolve() / "users" / ctx.user.id
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / safe_name
    target.write_bytes(await file.read())
    rel = target.relative_to(Path(settings.STORAGE_ROOT).resolve()).as_posix()
    ctx.user.profile_image = f"{settings.PUBLIC_STORAGE_URL}/{rel}"
    await db.commit()
    return {"profile_image": ctx.user.profile_image}


# ----- 2FA setup -----
@router.get("/me/2fa/qr")
async def get_2fa_qr(ctx: Annotated[AuthContext, Depends(get_current_auth)]):
    secret = generate_secret()
    uri = provisioning_uri(secret, account=ctx.user.email)
    return {"secret": secret, "otpauth_uri": uri, "qr_png_data_url": qr_png_data_url(uri)}


@router.post("/me/2fa/confirm")
async def confirm_2fa(payload: TwoFAConfirmIn, ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    if not verify_code(payload.secret, payload.code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_code")
    codes = generate_recovery_codes()
    ctx.user.two_factor_secret = payload.secret
    ctx.user.two_factor_recovery_codes = {"codes": codes}
    await db.commit()
    return {"success": True, "recovery_codes": codes}


@router.post("/me/2fa/disable")
async def disable_2fa(ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    ctx.user.two_factor_secret = None
    ctx.user.two_factor_recovery_codes = None
    await db.commit()
    return {"success": True}


@router.get("/me/2fa/recovery-codes")
async def get_2fa_recovery_codes(ctx: Annotated[AuthContext, Depends(get_current_auth)]):
    return {"codes": (ctx.user.two_factor_recovery_codes or {}).get("codes", [])}


# ----- Device tokens (mobile app) -----
@router.post("/me/devices", status_code=status.HTTP_201_CREATED)
async def register_device(payload: DeviceTokenIn, ctx: Annotated[AuthContext, Depends(get_current_auth)], db: Annotated[AsyncSession, Depends(get_session)]):
    existing = (
        await db.execute(
            select(UserDevice)
            .where(UserDevice.user_id == ctx.user.id)
            .where(UserDevice.device_identifier == payload.device_identifier)
        )
    ).scalar_one_or_none()
    if existing:
        existing.device_name = payload.device_name
    else:
        db.add(UserDevice(user_id=ctx.user.id, device_identifier=payload.device_identifier, device_name=payload.device_name))
    if payload.push_token:
        db.add(
            TokenRegistry(
                user_id=ctx.user.id,
                token_key=f"push:{payload.device_identifier}",
                token_value=payload.push_token,
            )
        )
    await db.commit()
    return {"success": True}


# ----- Team members (vendor scope) -----
@router.get("", response_model=list[UserOut])
async def list_team_members(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    rows = (
        await db.execute(select(User).where(User.vendor_id == ctx.vendor.id).order_by(User.created_at.desc()))
    ).scalars().all()
    return [UserOut.model_validate(u) for u in rows]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_team_member(
    payload: TeamMemberCreate,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    dup = (
        await db.execute(
            select(User).where(or_(User.email == payload.email, User.username == (payload.username or payload.email)))
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(status.HTTP_409_CONFLICT, "email_or_username_taken")
    role = (await db.execute(select(UserRole).where(UserRole.slug == "vendor-user"))).scalar_one()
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
        vendor_id=ctx.vendor.id,
    )
    db.add(user)
    await db.flush()
    db.add(VendorUser(id=generate_uid(), vendor_id=ctx.vendor.id, user_id=user.id, data={"permissions": payload.permissions or ["chat", "contacts"]}))
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)


@router.put("/{user_id}", response_model=UserOut)
async def update_team_member(
    user_id: str,
    payload: TeamMemberUpdate,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    user = (
        await db.execute(select(User).where(User.vendor_id == ctx.vendor.id).where(User.id == user_id))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "team_member_not_found")
    data = payload.model_dump(exclude_unset=True)
    if "password" in data and data["password"]:
        user.password = hash_password(data.pop("password"))
    permissions = data.pop("permissions", None)
    for k, v in data.items():
        setattr(user, k, v)
    if permissions is not None:
        vu = (
            await db.execute(select(VendorUser).where(VendorUser.user_id == user.id).where(VendorUser.vendor_id == ctx.vendor.id))
        ).scalar_one_or_none()
        if vu:
            vu.data = {**(vu.data or {}), "permissions": permissions}
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_team_member(
    user_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    user = (await db.execute(select(User).where(User.vendor_id == ctx.vendor.id).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "team_member_not_found")
    if user.id == ctx.user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "cannot_delete_self")
    user.status = 5
    await db.commit()
    return None


@router.post("/{user_id}/login-as")
async def login_as_user(
    user_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    user = (
        await db.execute(select(User).where(User.vendor_id == ctx.vendor.id).where(User.id == user_id))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "team_member_not_found")
    access = create_access_token(user.id, extra={"role_id": user.user_role_id, "vendor_id": user.vendor_id, "impersonator_id": ctx.user.id})
    refresh = create_refresh_token(user.id)
    return {"access_token": access, "refresh_token": refresh, "impersonator_id": ctx.user.id}
