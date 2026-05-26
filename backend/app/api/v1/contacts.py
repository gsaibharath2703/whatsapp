from __future__ import annotations

import csv
import io
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_vendor
from app.core.uid import generate_uid
from app.db.models import (
    Contact,
    ContactCustomField,
    ContactCustomFieldValue,
    ContactGroup,
    ContactLabel,
    GroupContact,
    Label,
    SavedContactFilter,
)
from app.db.session import get_session

router = APIRouter(prefix="/contacts", tags=["contacts"])


class ContactIn(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    wa_id: str | None = Field(default=None, max_length=60)
    language: str | None = "en"
    assigned_user_id: str | None = None
    data: dict[str, Any] | None = None


class GroupIn(BaseModel):
    name: str
    description: str | None = None
    status: int = 1


class LabelIn(BaseModel):
    name: str
    color: str | None = "#2563eb"


class CustomFieldIn(BaseModel):
    field_name: str
    field_key: str | None = None
    field_type: str = "text"


class BulkIdsIn(BaseModel):
    ids: list[str] = Field(default_factory=list)


class BulkAssignGroupsIn(BaseModel):
    contact_ids: list[str]
    group_ids: list[str]


class FilterIn(BaseModel):
    name: str
    filter_data: dict[str, Any] = Field(default_factory=dict)


def _contact_out(contact: Contact) -> dict[str, Any]:
    return {
        "id": contact.id,
        "first_name": contact.first_name,
        "last_name": contact.last_name,
        "name": " ".join(filter(None, [contact.first_name, contact.last_name])).strip() or contact.phone or contact.wa_id,
        "email": contact.email,
        "phone": contact.phone,
        "wa_id": contact.wa_id,
        "language": contact.language,
        "assigned_user_id": contact.assigned_user_id,
        "unread_messages_count": contact.unread_messages_count,
        "disable_ai_bot": contact.disable_ai_bot,
        "marketing_opt_out": contact.marketing_opt_out,
        "data": contact.data or {},
        "created_at": contact.created_at,
        "updated_at": contact.updated_at,
    }


async def _get_contact(db: AsyncSession, vendor_id: str, contact_id: str) -> Contact:
    contact = (
        await db.execute(select(Contact).where(Contact.vendor_id == vendor_id).where(Contact.id == contact_id))
    ).scalar_one_or_none()
    if not contact:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "contact_not_found")
    return contact


@router.get("")
async def list_contacts(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    search: str | None = None,
    group_id: str | None = None,
    label_id: str | None = None,
    blocked: bool | None = None,
    assigned_user_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
):
    query = select(Contact).where(Contact.vendor_id == ctx.vendor.id)
    count_query = select(func.count(Contact.id)).where(Contact.vendor_id == ctx.vendor.id)
    if search:
        pattern = f"%{search}%"
        condition = or_(
            Contact.first_name.ilike(pattern),
            Contact.last_name.ilike(pattern),
            Contact.email.ilike(pattern),
            Contact.phone.ilike(pattern),
            Contact.wa_id.ilike(pattern),
        )
        query = query.where(condition)
        count_query = count_query.where(condition)
    if group_id:
        sub = select(GroupContact.contact_id).where(GroupContact.contact_group_id == group_id)
        query = query.where(Contact.id.in_(sub))
        count_query = count_query.where(Contact.id.in_(sub))
    if label_id:
        sub = select(ContactLabel.contact_id).where(ContactLabel.label_id == label_id)
        query = query.where(Contact.id.in_(sub))
        count_query = count_query.where(Contact.id.in_(sub))
    if blocked is True:
        query = query.where(Contact.data["blocked"].astext == "true")
        count_query = count_query.where(Contact.data["blocked"].astext == "true")
    if assigned_user_id is not None:
        query = query.where(Contact.assigned_user_id == assigned_user_id)
        count_query = count_query.where(Contact.assigned_user_id == assigned_user_id)
    total = (await db.execute(count_query)).scalar_one()
    rows = (
        await db.execute(query.order_by(Contact.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    ).scalars().all()
    return {"items": [_contact_out(row) for row in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/filter-options")
async def filter_options(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    groups = (await db.execute(select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id))).scalars().all()
    labels = (await db.execute(select(Label).where(Label.vendor_id == ctx.vendor.id))).scalars().all()
    custom = (await db.execute(select(ContactCustomField).where(ContactCustomField.vendor_id == ctx.vendor.id))).scalars().all()
    saved = (await db.execute(select(SavedContactFilter).where(SavedContactFilter.vendor_id == ctx.vendor.id))).scalars().all()
    return {
        "groups": [{"id": g.id, "name": g.name} for g in groups],
        "labels": [{"id": l.id, "name": l.name, "color": l.color} for l in labels],
        "custom_fields": [{"id": c.id, "field_name": c.field_name, "field_key": c.field_key, "field_type": c.field_type} for c in custom],
        "saved_filters": [{"id": s.id, "name": s.name, "filter_data": s.filter_data or {}} for s in saved],
    }


@router.get("/filters")
async def list_filters(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(SavedContactFilter).where(SavedContactFilter.vendor_id == ctx.vendor.id))).scalars().all()
    return [{"id": r.id, "name": r.name, "filter_data": r.filter_data or {}} for r in rows]


@router.post("/filters", status_code=status.HTTP_201_CREATED)
async def create_filter(payload: FilterIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = SavedContactFilter(vendor_id=ctx.vendor.id, user_id=ctx.user.id, name=payload.name, filter_data=payload.filter_data)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "name": row.name, "filter_data": row.filter_data or {}}


@router.delete("/filters/{filter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_filter(filter_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(SavedContactFilter).where(SavedContactFilter.vendor_id == ctx.vendor.id).where(SavedContactFilter.id == filter_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "filter_not_found")
    await db.delete(row)
    await db.commit()
    return None


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_contact(
    payload: ContactIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    if not payload.phone and not payload.wa_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "phone_or_wa_id_required")
    existing = (
        await db.execute(
            select(Contact)
            .where(Contact.vendor_id == ctx.vendor.id)
            .where(or_(Contact.phone == payload.phone, Contact.wa_id == (payload.wa_id or payload.phone)))
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "contact_already_exists")
    contact = Contact(vendor_id=ctx.vendor.id, **payload.model_dump())
    if not contact.wa_id:
        contact.wa_id = contact.phone
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return _contact_out(contact)


@router.get("/{contact_id}")
async def get_contact(
    contact_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    return _contact_out(await _get_contact(db, ctx.vendor.id, contact_id))


@router.put("/{contact_id}")
async def update_contact(
    contact_id: str,
    payload: ContactIn,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(contact, key, value)
    await db.commit()
    await db.refresh(contact)
    return _contact_out(contact)


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    contact_id: str,
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    await db.delete(contact)
    await db.commit()
    return None


@router.post("/bulk-delete")
async def bulk_delete(payload: BulkIdsIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    if not payload.ids:
        return {"deleted": 0}
    result = await db.execute(
        delete(Contact).where(Contact.vendor_id == ctx.vendor.id).where(Contact.id.in_(payload.ids))
    )
    await db.commit()
    return {"deleted": result.rowcount or 0}


@router.post("/delete-all")
async def delete_all(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    result = await db.execute(delete(Contact).where(Contact.vendor_id == ctx.vendor.id))
    await db.commit()
    return {"deleted": result.rowcount or 0}


@router.post("/{contact_id}/block")
async def block_contact(contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    contact.data = {**(contact.data or {}), "blocked": True}
    await db.commit()
    return {"success": True}


@router.post("/{contact_id}/unblock")
async def unblock_contact(contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    contact.data = {**(contact.data or {}), "blocked": False}
    await db.commit()
    return {"success": True}


@router.post("/{contact_id}/toggle-ai-bot")
async def toggle_ai_bot(contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    contact.disable_ai_bot = 0 if contact.disable_ai_bot else 1
    await db.commit()
    return {"disable_ai_bot": contact.disable_ai_bot}


# ---------- Groups ----------
@router.get("/groups/list")
async def list_groups(
    ctx: Annotated[AuthContext, Depends(require_vendor)],
    db: Annotated[AsyncSession, Depends(get_session)],
    status_filter: int | None = None,
):
    query = select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id)
    if status_filter is not None:
        query = query.where(ContactGroup.status == status_filter)
    rows = (await db.execute(query.order_by(ContactGroup.name))).scalars().all()
    return [{"id": row.id, "name": row.name, "description": row.description, "status": row.status} for row in rows]


@router.post("/groups", status_code=status.HTTP_201_CREATED)
async def create_group(payload: GroupIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = ContactGroup(vendor_id=ctx.vendor.id, **payload.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "name": row.name, "description": row.description, "status": row.status}


@router.put("/groups/{group_id}")
async def update_group(group_id: str, payload: GroupIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id).where(ContactGroup.id == group_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "group_not_found")
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    await db.commit()
    return {"success": True}


@router.delete("/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_group(group_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id).where(ContactGroup.id == group_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "group_not_found")
    await db.delete(row)
    await db.commit()
    return None


@router.post("/groups/{group_id}/archive")
async def archive_group(group_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id).where(ContactGroup.id == group_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "group_not_found")
    row.status = 5
    await db.commit()
    return {"success": True}


@router.post("/groups/{group_id}/unarchive")
async def unarchive_group(group_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id).where(ContactGroup.id == group_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "group_not_found")
    row.status = 1
    await db.commit()
    return {"success": True}


@router.post("/groups/bulk-archive")
async def bulk_archive_groups(payload: BulkIdsIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id).where(ContactGroup.id.in_(payload.ids)))).scalars().all()
    for row in rows:
        row.status = 5
    await db.commit()
    return {"archived": len(rows)}


@router.post("/groups/bulk-delete")
async def bulk_delete_groups(payload: BulkIdsIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    result = await db.execute(delete(ContactGroup).where(ContactGroup.vendor_id == ctx.vendor.id).where(ContactGroup.id.in_(payload.ids)))
    await db.commit()
    return {"deleted": result.rowcount or 0}


@router.post("/bulk-assign-groups")
async def bulk_assign_groups(payload: BulkAssignGroupsIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    # Validate contacts belong to this vendor.
    existing_count = (
        await db.execute(select(func.count(Contact.id)).where(Contact.vendor_id == ctx.vendor.id).where(Contact.id.in_(payload.contact_ids)))
    ).scalar_one()
    if existing_count != len(payload.contact_ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "some_contacts_not_found_or_other_vendor")
    for contact_id in payload.contact_ids:
        for group_id in payload.group_ids:
            row = (
                await db.execute(
                    select(GroupContact)
                    .where(GroupContact.contact_id == contact_id)
                    .where(GroupContact.contact_group_id == group_id)
                )
            ).scalar_one_or_none()
            if not row:
                db.add(GroupContact(contact_id=contact_id, contact_group_id=group_id))
    await db.commit()
    return {"contacts": len(payload.contact_ids), "groups": len(payload.group_ids)}


@router.post("/{contact_id}/groups/{group_id}/remove")
async def remove_from_group(contact_id: str, group_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    await db.execute(
        delete(GroupContact)
        .where(GroupContact.contact_id == contact_id)
        .where(GroupContact.contact_group_id == group_id)
    )
    await db.commit()
    return {"success": True}


@router.post("/{contact_id}/groups")
async def assign_groups(contact_id: str, payload: dict[str, list[str]], ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    group_ids = payload.get("group_ids", [])
    await db.execute(delete(GroupContact).where(GroupContact.contact_id == contact_id))
    for group_id in group_ids:
        db.add(GroupContact(contact_id=contact_id, contact_group_id=group_id))
    await db.commit()
    return {"success": True, "group_ids": group_ids}


# ---------- Labels ----------
@router.get("/labels/list")
async def list_labels(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(Label).where(Label.vendor_id == ctx.vendor.id).order_by(Label.name))).scalars().all()
    return [{"id": row.id, "name": row.name, "color": row.color} for row in rows]


@router.post("/labels", status_code=status.HTTP_201_CREATED)
async def create_label(payload: LabelIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = Label(vendor_id=ctx.vendor.id, **payload.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "name": row.name, "color": row.color}


@router.put("/labels/{label_id}")
async def update_label(label_id: str, payload: LabelIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(Label).where(Label.vendor_id == ctx.vendor.id).where(Label.id == label_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "label_not_found")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    await db.commit()
    return {"id": row.id, "name": row.name, "color": row.color}


@router.delete("/labels/{label_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_label(label_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(Label).where(Label.vendor_id == ctx.vendor.id).where(Label.id == label_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "label_not_found")
    await db.delete(row)
    await db.commit()
    return None


@router.post("/{contact_id}/labels")
async def assign_labels(contact_id: str, payload: dict[str, list[str]], ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    label_ids = payload.get("label_ids", [])
    await db.execute(delete(ContactLabel).where(ContactLabel.contact_id == contact_id))
    for label_id in label_ids:
        db.add(ContactLabel(contact_id=contact_id, label_id=label_id))
    await db.commit()
    return {"success": True, "label_ids": label_ids}


# ---------- Custom fields ----------
@router.get("/custom-fields/list")
async def list_custom_fields(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(ContactCustomField).where(ContactCustomField.vendor_id == ctx.vendor.id).order_by(ContactCustomField.field_name))).scalars().all()
    return [{"id": row.id, "field_name": row.field_name, "field_key": row.field_key, "field_type": row.field_type} for row in rows]


@router.post("/custom-fields", status_code=status.HTTP_201_CREATED)
async def create_custom_field(payload: CustomFieldIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    field_key = payload.field_key or payload.field_name.lower().strip().replace(" ", "_")
    row = ContactCustomField(vendor_id=ctx.vendor.id, field_name=payload.field_name, field_key=field_key, field_type=payload.field_type)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "field_name": row.field_name, "field_key": row.field_key, "field_type": row.field_type}


@router.put("/custom-fields/{field_id}")
async def update_custom_field(field_id: str, payload: CustomFieldIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(ContactCustomField).where(ContactCustomField.vendor_id == ctx.vendor.id).where(ContactCustomField.id == field_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "custom_field_not_found")
    row.field_name = payload.field_name
    row.field_key = payload.field_key or row.field_key
    row.field_type = payload.field_type
    await db.commit()
    return {"id": row.id, "field_name": row.field_name, "field_key": row.field_key, "field_type": row.field_type}


@router.delete("/custom-fields/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_custom_field(field_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(ContactCustomField).where(ContactCustomField.vendor_id == ctx.vendor.id).where(ContactCustomField.id == field_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "custom_field_not_found")
    await db.delete(row)
    await db.commit()
    return None


@router.post("/{contact_id}/custom-field-values")
async def set_custom_field_values(contact_id: str, payload: dict[str, str | None], ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    await _get_contact(db, ctx.vendor.id, contact_id)
    for field_id, value in payload.items():
        row = (
            await db.execute(
                select(ContactCustomFieldValue)
                .where(ContactCustomFieldValue.contact_id == contact_id)
                .where(ContactCustomFieldValue.contact_custom_field_id == field_id)
            )
        ).scalar_one_or_none()
        if row:
            row.field_value = value
        else:
            db.add(ContactCustomFieldValue(contact_id=contact_id, contact_custom_field_id=field_id, field_value=value))
    await db.commit()
    return {"success": True}


@router.put("/{contact_id}/assign-user")
async def assign_team_member(contact_id: str, payload: dict[str, str | None], ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    contact = await _get_contact(db, ctx.vendor.id, contact_id)
    contact.assigned_user_id = payload.get("assigned_user_id")
    await db.commit()
    return {"success": True, "assigned_user_id": contact.assigned_user_id}


# ---------- Import / Export ----------
_IMPORT_TOKENS: set[str] = set()


@router.post("/import")
async def import_contacts(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)], file: UploadFile = File(...)):
    raw = await file.read()
    token = generate_uid(8)
    _IMPORT_TOKENS.add(token)
    created = 0
    skipped = 0
    filename = (file.filename or "").lower()
    if filename.endswith(".xlsx"):
        try:
            from openpyxl import load_workbook  # type: ignore
        except ImportError:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "openpyxl_not_installed")
        wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        header = [str(c).strip().lower() if c is not None else "" for c in next(rows_iter, [])]
        for row_tuple in rows_iter:
            if token not in _IMPORT_TOKENS:
                break
            row = dict(zip(header, [None if v is None else str(v) for v in row_tuple]))
            created_inc, skipped_inc = await _ingest_row(db, vendor_id=ctx.vendor.id, row=row, source=file.filename)
            created += created_inc
            skipped += skipped_inc
    else:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig", errors="ignore")))
        for row in reader:
            if token not in _IMPORT_TOKENS:
                break
            created_inc, skipped_inc = await _ingest_row(db, vendor_id=ctx.vendor.id, row=row, source=file.filename)
            created += created_inc
            skipped += skipped_inc
    _IMPORT_TOKENS.discard(token)
    await db.commit()
    return {"created": created, "skipped": skipped, "import_token": token}


@router.post("/abort-import")
async def abort_import(ctx: Annotated[AuthContext, Depends(require_vendor)], import_token: str | None = None):
    if import_token:
        _IMPORT_TOKENS.discard(import_token)
    else:
        _IMPORT_TOKENS.clear()
    return {"success": True}


async def _ingest_row(db: AsyncSession, *, vendor_id: str, row: dict[str, Any], source: str | None) -> tuple[int, int]:
    phone = (row.get("phone") or row.get("mobile") or "").strip() if isinstance(row.get("phone") or row.get("mobile"), str) else (row.get("phone") or row.get("mobile") or "")
    wa_id = (row.get("wa_id") or phone or "").strip() if isinstance(row.get("wa_id") or phone, str) else (row.get("wa_id") or phone)
    if not phone and not wa_id:
        return 0, 1
    existing = (
        await db.execute(
            select(Contact)
            .where(Contact.vendor_id == vendor_id)
            .where(or_(Contact.phone == phone, Contact.wa_id == wa_id))
        )
    ).scalar_one_or_none()
    if existing:
        return 0, 1
    db.add(
        Contact(
            id=generate_uid(),
            vendor_id=vendor_id,
            first_name=(row.get("first_name") or row.get("name")) or None,
            last_name=row.get("last_name") or None,
            email=row.get("email") or None,
            phone=phone or None,
            wa_id=wa_id or None,
            language=row.get("language") or "en",
            data={"import_filename": source},
        )
    )
    return 1, 0


@router.get("/export/csv")
async def export_contacts(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(Contact).where(Contact.vendor_id == ctx.vendor.id).order_by(Contact.created_at.desc()))).scalars().all()
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["first_name", "last_name", "email", "phone", "wa_id", "language"])
    for row in rows:
        writer.writerow([row.first_name, row.last_name, row.email, row.phone, row.wa_id, row.language])
    stream.seek(0)
    return StreamingResponse(iter([stream.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=contacts.csv"})


@router.get("/export/xlsx")
async def export_contacts_xlsx(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    try:
        from openpyxl import Workbook  # type: ignore
    except ImportError:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "openpyxl_not_installed")
    rows = (await db.execute(select(Contact).where(Contact.vendor_id == ctx.vendor.id).order_by(Contact.created_at.desc()))).scalars().all()
    wb = Workbook()
    ws = wb.active
    ws.append(["first_name", "last_name", "email", "phone", "wa_id", "language"])
    for row in rows:
        ws.append([row.first_name, row.last_name, row.email, row.phone, row.wa_id, row.language])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=contacts.xlsx"},
    )
