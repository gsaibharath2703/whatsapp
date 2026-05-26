from __future__ import annotations

import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_vendor
from app.db.models import WhatsAppTemplate
from app.db.session import get_session
from app.services.templates import (
    LANGUAGES,
    TemplateForm,
    build_components,
    validate_template_name,
)
from app.services.whatsapp import WhatsAppCloudClient, load_whatsapp_config

router = APIRouter(prefix="/templates", tags=["templates"])


# ----------------------------- schemas -----------------------------


class TemplateIn(BaseModel):
    template_name: str
    language: str | None = "en_US"
    category: str | None = "MARKETING"
    status: str | None = "LOCAL"
    data: dict[str, Any] | None = None


class MetaCreateIn(BaseModel):
    template_name: str
    language: str = "en_US"
    category: str = "MARKETING"
    components: list[dict[str, Any]]


class AnalyticsIn(BaseModel):
    start: int  # unix seconds
    end: int  # unix seconds
    granularity: str = "DAILY"
    product_type: str = "CLOUD_API"
    after: str | None = None


# ----------------------------- helpers -----------------------------


def _out(row: WhatsAppTemplate) -> dict[str, Any]:
    return {
        "id": row.id,
        "template_name": row.template_name,
        "language": row.language,
        "category": row.category,
        "status": row.status,
        "quality_score": row.quality_score,
        "rejected_reason": row.rejected_reason,
        "data": row.data or {},
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


async def _get_or_404(db: AsyncSession, vendor_id: str, template_id: str) -> WhatsAppTemplate:
    row = (
        await db.execute(
            select(WhatsAppTemplate)
            .where(WhatsAppTemplate.vendor_id == vendor_id)
            .where(WhatsAppTemplate.id == template_id)
        )
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "template_not_found")
    return row


# ----------------------------- routes -----------------------------


@router.get("/languages")
async def list_languages() -> list[dict[str, str]]:
    """Full WhatsApp template language list — used by the create/edit form picker."""
    return LANGUAGES


@router.get("")
async def list_templates(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    status_filter: str | None = None,
):
    """Plain array — used by chat page, send-template selector, campaign composer."""
    query = select(WhatsAppTemplate).where(WhatsAppTemplate.vendor_id == ctx.vendor.id)
    if status_filter:
        query = query.where(WhatsAppTemplate.status == status_filter)
    rows = (await db.execute(query.order_by(WhatsAppTemplate.template_name))).scalars().all()
    return [_out(row) for row in rows]


@router.get("/datatable")
async def list_templates_datatable(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    status_filter: str | None = None,
    q: str | None = Query(None, description="Search by template_name / category / language"),
    page: int = 1,
    per_page: int = 50,
):
    """Datatable-style list with pagination, search, and status filter."""
    query = select(WhatsAppTemplate).where(WhatsAppTemplate.vendor_id == ctx.vendor.id)
    count_query = (
        select(func.count())
        .select_from(WhatsAppTemplate)
        .where(WhatsAppTemplate.vendor_id == ctx.vendor.id)
    )
    if status_filter:
        query = query.where(WhatsAppTemplate.status == status_filter)
        count_query = count_query.where(WhatsAppTemplate.status == status_filter)
    if q:
        like = f"%{q.lower()}%"
        cond = or_(
            func.lower(WhatsAppTemplate.template_name).like(like),
            func.lower(WhatsAppTemplate.category).like(like),
            func.lower(WhatsAppTemplate.language).like(like),
        )
        query = query.where(cond)
        count_query = count_query.where(cond)
    total = (await db.execute(count_query)).scalar_one() or 0
    per_page = max(1, min(per_page, 200))
    page = max(1, page)
    rows = (
        await db.execute(
            query.order_by(WhatsAppTemplate.updated_at.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
        )
    ).scalars().all()
    return {
        "items": [_out(row) for row in rows],
        "total": int(total),
        "page": page,
        "per_page": per_page,
    }


@router.get("/{template_id}")
async def get_template(
    template_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    """Full template payload for the edit form."""
    return _out(await _get_or_404(db, ctx.vendor.id, template_id))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_template(
    payload: TemplateIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    row = WhatsAppTemplate(vendor_id=ctx.vendor.id, **payload.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _out(row)


@router.put("/{template_id}")
async def update_template(
    template_id: str,
    payload: TemplateIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    row = await _get_or_404(db, ctx.vendor.id, template_id)
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    await db.commit()
    await db.refresh(row)
    return _out(row)


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    delete_on_meta: bool = False,
):
    row = await _get_or_404(db, ctx.vendor.id, template_id)
    if delete_on_meta:
        await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).delete_template(name=row.template_name)
    await db.delete(row)
    await db.commit()
    return None


# ----------------------------- structured form create / update -----------------------------


@router.post("/from-form", status_code=status.HTTP_201_CREATED)
async def create_from_form(
    form: TemplateForm,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    """Accept the structured Alpine.js-equivalent form payload, build Meta components,
    save locally as a draft, and optionally submit to Meta in the same call (?submit=1).
    """
    cleaned_name = validate_template_name(form.template_name)
    try:
        components = build_components(form)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    row = WhatsAppTemplate(
        vendor_id=ctx.vendor.id,
        template_name=cleaned_name,
        language=form.language,
        category=form.category,
        status="LOCAL",
        data={"components": components, "form": form.model_dump()},
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _out(row)


@router.put("/from-form/{template_id}")
async def update_from_form(
    template_id: str,
    form: TemplateForm,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    row = await _get_or_404(db, ctx.vendor.id, template_id)
    cleaned_name = validate_template_name(form.template_name)
    try:
        components = build_components(form)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    row.template_name = cleaned_name
    row.language = form.language
    row.category = form.category
    row.data = {**(row.data or {}), "components": components, "form": form.model_dump()}
    if row.status not in {"PENDING", "APPROVED", "REJECTED"}:
        row.status = "LOCAL"
    await db.commit()
    await db.refresh(row)
    return _out(row)


# ----------------------------- meta operations -----------------------------


@router.post("/{template_id}/submit-to-meta")
async def submit_template_to_meta(
    template_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    row = await _get_or_404(db, ctx.vendor.id, template_id)
    components = (row.data or {}).get("components", [])
    if not components:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "components_required")
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).create_template(
        name=row.template_name,
        language=row.language or "en_US",
        category=row.category or "MARKETING",
        components=components,
    )
    if result.get("configured") is False:
        return result
    if result.get("success"):
        meta_response = result.get("response") or {}
        row.status = "PENDING"
        row.data = {**(row.data or {}), "meta_response": meta_response}
        if isinstance(meta_response, dict) and meta_response.get("id"):
            row.data = {**row.data, "template_id": meta_response.get("id")}
        await db.commit()
    else:
        # Surface Meta's rejection reason on the row so the UI can show it.
        meta_response = result.get("response") or {}
        if isinstance(meta_response, dict):
            err = meta_response.get("error") or {}
            row.rejected_reason = err.get("error_user_msg") or err.get("message") or row.rejected_reason
        row.data = {**(row.data or {}), "meta_response": meta_response}
        await db.commit()
    return result


@router.post("/meta/create")
async def create_template_on_meta(
    payload: MetaCreateIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    """Lower-level create — caller already built `components` themselves."""
    row = WhatsAppTemplate(
        vendor_id=ctx.vendor.id,
        template_name=payload.template_name,
        language=payload.language,
        category=payload.category,
        status="PENDING",
        data={"components": payload.components},
    )
    db.add(row)
    await db.flush()
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).create_template(
        name=payload.template_name,
        language=payload.language,
        category=payload.category,
        components=payload.components,
    )
    row.data = {**(row.data or {}), "meta_response": result.get("response")}
    if not result.get("success"):
        row.status = "LOCAL"
    await db.commit()
    await db.refresh(row)
    return {"template": _out(row), "result": result}


@router.post("/sync")
async def sync_templates(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    """Pull all templates from Meta and reconcile local rows.

    Old Laravel behaviour: also delete local rows whose template_id is not on Meta.
    We delete only rows that previously had a template_id (i.e. were known on Meta)
    and are now gone — never local-only drafts.
    """
    result = await WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id)).list_templates(limit=500)
    if not result.get("configured"):
        return result
    meta_items = result.get("templates") or []
    meta_ids = {str(i.get("id")) for i in meta_items if i.get("id")}
    synced = 0
    for item in meta_items:
        name = item.get("name")
        language = item.get("language")
        existing = (
            await db.execute(
                select(WhatsAppTemplate)
                .where(WhatsAppTemplate.vendor_id == ctx.vendor.id)
                .where(WhatsAppTemplate.template_name == name)
                .where(WhatsAppTemplate.language == language)
            )
        ).scalar_one_or_none()
        quality = item.get("quality_score")
        quality_value = quality.get("score") if isinstance(quality, dict) else quality
        if existing:
            existing.category = item.get("category")
            existing.status = item.get("status")
            existing.quality_score = quality_value
            existing.rejected_reason = item.get("rejected_reason")
            existing.data = {**(existing.data or {}), **item, "template_id": item.get("id")}
        else:
            db.add(
                WhatsAppTemplate(
                    vendor_id=ctx.vendor.id,
                    template_name=name,
                    language=language,
                    category=item.get("category"),
                    status=item.get("status"),
                    quality_score=quality_value,
                    rejected_reason=item.get("rejected_reason"),
                    data={**item, "template_id": item.get("id")},
                )
            )
        synced += 1
    # Prune rows whose template_id is no longer present on Meta.
    local_rows = (
        await db.execute(select(WhatsAppTemplate).where(WhatsAppTemplate.vendor_id == ctx.vendor.id))
    ).scalars().all()
    pruned = 0
    for row in local_rows:
        tpl_id = (row.data or {}).get("template_id") or (row.data or {}).get("id")
        if tpl_id and str(tpl_id) not in meta_ids:
            await db.delete(row)
            pruned += 1
    await db.commit()
    return {"configured": True, "synced": synced, "pruned": pruned, "response": result.get("response")}


# ----------------------------- header media upload -----------------------------


@router.post("/upload-header-media")
async def upload_header_media(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    file: UploadFile = File(...),
    media_type: str = Form(...),
):
    """Upload the file to Meta as a resumable upload session, return the `handle`
    that the caller must put into `example.header_handle` when creating the template.
    """
    if media_type not in {"image", "video", "document"}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_media_type")
    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "empty_file")
    mime = file.content_type or "application/octet-stream"
    client = WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id))
    result = await client.upload_resumable_media(file_bytes=data, mime_type=mime)
    if result.get("configured") is False:
        return result
    if not result.get("success"):
        return result
    return {
        "configured": True,
        "success": True,
        "handle": result.get("handle"),
        "filename": file.filename,
        "media_type": media_type,
        "mime_type": mime,
        "size": len(data),
    }


# ----------------------------- analytics -----------------------------


@router.get("/{template_id}/analytics")
async def template_analytics_get(
    template_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    """Convenience GET — returns analytics for the last 30 days for this template."""
    row = await _get_or_404(db, ctx.vendor.id, template_id)
    meta_id = (row.data or {}).get("template_id") or (row.data or {}).get("id")
    if not meta_id:
        return {
            "template": _out(row),
            "configured": True,
            "success": False,
            "message": "template_not_yet_on_meta",
        }
    end = int(time.time())
    start = end - 30 * 24 * 60 * 60
    client = WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id))
    result = await client.template_analytics(
        template_ids=[str(meta_id)], start=start, end=end, granularity="DAILY"
    )
    return {"template": _out(row), **result}


@router.post("/{template_id}/analytics")
async def template_analytics_post(
    template_id: str,
    payload: AnalyticsIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    """Analytics with a date range chosen by the user."""
    row = await _get_or_404(db, ctx.vendor.id, template_id)
    meta_id = (row.data or {}).get("template_id") or (row.data or {}).get("id")
    if not meta_id:
        return {
            "template": _out(row),
            "configured": True,
            "success": False,
            "message": "template_not_yet_on_meta",
        }
    client = WhatsAppCloudClient(await load_whatsapp_config(db, ctx.vendor.id))
    result = await client.template_analytics(
        template_ids=[str(meta_id)],
        start=payload.start,
        end=payload.end,
        granularity=payload.granularity,
        product_type=payload.product_type,
        after=payload.after,
    )
    return {"template": _out(row), **result}
