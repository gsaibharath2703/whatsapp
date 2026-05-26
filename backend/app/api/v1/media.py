from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_super_admin, require_vendor
from app.config import get_settings
from app.core.uid import generate_uid
from app.db.models import Configuration
from app.db.session import get_session

router = APIRouter(prefix="/media", tags=["media"])

_ALLOWED_ADMIN_KINDS = {"logo", "logo_dark", "logo_small", "favicon", "favicon_dark", "addon_zip"}


def _vendor_dir(vendor_id: str, media_type: str = "general") -> Path:
    root = Path(get_settings().STORAGE_ROOT).resolve()
    target = (root / "vendors" / vendor_id / media_type).resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def _admin_dir(kind: str) -> Path:
    root = Path(get_settings().STORAGE_ROOT).resolve()
    target = (root / "admin" / kind).resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_media(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    file: UploadFile = File(...),
    media_type: str = "general",
):
    suffix = Path(file.filename or "upload.bin").suffix
    safe_name = f"{generate_uid()}{suffix}"
    target = _vendor_dir(ctx.vendor.id, media_type) / safe_name
    content = await file.read()
    target.write_bytes(content)
    rel = target.relative_to(Path(get_settings().STORAGE_ROOT).resolve()).as_posix()
    return {
        "filename": file.filename,
        "stored_name": safe_name,
        "media_type": media_type,
        "size": len(content),
        "path": rel,
        "url": f"{get_settings().PUBLIC_STORAGE_URL}/{rel}",
    }


@router.get("")
async def list_media(ctx: Annotated[AuthContext, Depends(require_vendor)], media_type: str = "general"):
    base = _vendor_dir(ctx.vendor.id, media_type)
    rows = []
    for item in sorted(base.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True):
        if item.is_file():
            rel = item.relative_to(Path(get_settings().STORAGE_ROOT).resolve()).as_posix()
            rows.append({"name": item.name, "path": rel, "url": f"{get_settings().PUBLIC_STORAGE_URL}/{rel}", "size": item.stat().st_size})
    return rows


@router.delete("/{media_type}/{filename}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(media_type: str, filename: str, ctx: Annotated[AuthContext, Depends(require_vendor)]):
    base = _vendor_dir(ctx.vendor.id, media_type)
    target = (base / filename).resolve()
    if base not in target.parents or not target.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "media_not_found")
    target.unlink()
    return None


# ---------- Admin uploads ----------
@router.post("/admin/{kind}", status_code=status.HTTP_201_CREATED)
async def admin_upload(
    kind: str,
    _: Annotated[AuthContext, Depends(require_super_admin)],
    db: Annotated[AsyncSession, Depends(get_session)],
    file: UploadFile = File(...),
):
    if kind not in _ALLOWED_ADMIN_KINDS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_kind")
    suffix = Path(file.filename or "upload.bin").suffix
    safe_name = f"{generate_uid()}{suffix}"
    target = _admin_dir(kind) / safe_name
    content = await file.read()
    target.write_bytes(content)
    rel = target.relative_to(Path(get_settings().STORAGE_ROOT).resolve()).as_posix()
    url = f"{get_settings().PUBLIC_STORAGE_URL}/{rel}"
    if kind != "addon_zip":
        config_key = f"general.{kind}"
        row = (await db.execute(select(Configuration).where(Configuration.config_key == config_key))).scalar_one_or_none()
        if row:
            row.config_value = {"value": url}
        else:
            db.add(Configuration(config_key=config_key, config_value={"value": url}))
        await db.commit()
    return {"url": url, "path": rel, "kind": kind}


@router.get("/admin")
async def admin_list(_: Annotated[AuthContext, Depends(require_super_admin)]):
    root = Path(get_settings().STORAGE_ROOT).resolve() / "admin"
    if not root.exists():
        return []
    out = []
    for kind_dir in root.iterdir():
        if not kind_dir.is_dir():
            continue
        for item in sorted(kind_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True):
            if item.is_file():
                rel = item.relative_to(Path(get_settings().STORAGE_ROOT).resolve()).as_posix()
                out.append({"name": item.name, "kind": kind_dir.name, "url": f"{get_settings().PUBLIC_STORAGE_URL}/{rel}", "size": item.stat().st_size})
    return out


@router.delete("/admin/{kind}/{filename}", status_code=status.HTTP_204_NO_CONTENT)
async def admin_delete(kind: str, filename: str, _: Annotated[AuthContext, Depends(require_super_admin)]):
    base = _admin_dir(kind)
    target = (base / filename).resolve()
    if base not in target.parents or not target.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "media_not_found")
    target.unlink()
    return None
