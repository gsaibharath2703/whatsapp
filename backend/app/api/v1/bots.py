from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_vendor
from app.db.models import BotFlow, BotReply, Contact
from app.db.session import get_session

router = APIRouter(prefix="/bots", tags=["bots"])


class BotReplyIn(BaseModel):
    name: str | None = None
    trigger_keyword: str | None = None
    reply_type: str | None = "text"
    status: int = 1
    bot_flow_id: str | None = None
    data: dict[str, Any] | None = None


class BotFlowIn(BaseModel):
    name: str
    status: int = 1
    start_trigger_subject: str | None = None
    data: dict[str, Any] | None = None


class BuilderDataIn(BaseModel):
    flow_builder_data: dict[str, Any]


def _reply(row: BotReply) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "trigger_keyword": row.trigger_keyword,
        "reply_type": row.reply_type,
        "status": row.status,
        "bot_flow_id": row.bot_flow_id,
        "data": row.data or {},
    }


def _flow(row: BotFlow) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "status": row.status,
        "start_trigger_subject": row.start_trigger_subject,
        "data": row.data or {},
    }


@router.get("/replies")
async def list_replies(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(BotReply).where(BotReply.vendor_id == ctx.vendor.id).order_by(BotReply.created_at.desc()))).scalars().all()
    return [_reply(row) for row in rows]


@router.post("/replies", status_code=status.HTTP_201_CREATED)
async def create_reply(payload: BotReplyIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = BotReply(vendor_id=ctx.vendor.id, **payload.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _reply(row)


@router.put("/replies/{reply_id}")
async def update_reply(reply_id: str, payload: BotReplyIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotReply).where(BotReply.vendor_id == ctx.vendor.id).where(BotReply.id == reply_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_reply_not_found")
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    await db.commit()
    return _reply(row)


@router.post("/replies/{reply_id}/duplicate", status_code=status.HTTP_201_CREATED)
async def duplicate_reply(reply_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotReply).where(BotReply.vendor_id == ctx.vendor.id).where(BotReply.id == reply_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_reply_not_found")
    copy = BotReply(
        vendor_id=ctx.vendor.id,
        bot_flow_id=row.bot_flow_id,
        name=f"{row.name or 'Bot'} Copy",
        trigger_keyword=row.trigger_keyword,
        reply_type=row.reply_type,
        status=row.status,
        data=row.data or {},
    )
    db.add(copy)
    await db.commit()
    await db.refresh(copy)
    return _reply(copy)


@router.delete("/replies/{reply_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reply(reply_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotReply).where(BotReply.vendor_id == ctx.vendor.id).where(BotReply.id == reply_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_reply_not_found")
    await db.delete(row)
    await db.commit()
    return None


@router.get("/replies/{reply_id}/preview/{contact_id}")
async def preview_reply(reply_id: str, contact_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotReply).where(BotReply.vendor_id == ctx.vendor.id).where(BotReply.id == reply_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_reply_not_found")
    contact = (
        await db.execute(select(Contact).where(Contact.vendor_id == ctx.vendor.id).where(Contact.id == contact_id))
    ).scalar_one_or_none()
    body = (row.data or {}).get("body") or ""
    if contact:
        body = body.replace("{{first_name}}", contact.first_name or "")
        body = body.replace("{{last_name}}", contact.last_name or "")
    return {"reply": _reply(row), "rendered_body": body, "contact_id": contact_id}


@router.get("/quick-replies")
async def quick_replies(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (
        await db.execute(
            select(BotReply)
            .where(BotReply.vendor_id == ctx.vendor.id)
            .where(BotReply.status == 1)
            .where(BotReply.reply_type == "text")
            .order_by(BotReply.name)
        )
    ).scalars().all()
    return [{"id": row.id, "name": row.name, "trigger_keyword": row.trigger_keyword, "body": (row.data or {}).get("body") or ""} for row in rows]


@router.get("/flows")
async def list_flows(ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(BotFlow).where(BotFlow.vendor_id == ctx.vendor.id).order_by(BotFlow.created_at.desc()))).scalars().all()
    return [_flow(row) for row in rows]


@router.post("/flows", status_code=status.HTTP_201_CREATED)
async def create_flow(payload: BotFlowIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = BotFlow(vendor_id=ctx.vendor.id, **payload.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _flow(row)


@router.get("/flows/{flow_id}")
async def get_flow(flow_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotFlow).where(BotFlow.vendor_id == ctx.vendor.id).where(BotFlow.id == flow_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_flow_not_found")
    return _flow(row)


@router.put("/flows/{flow_id}")
async def update_flow(flow_id: str, payload: BotFlowIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotFlow).where(BotFlow.vendor_id == ctx.vendor.id).where(BotFlow.id == flow_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_flow_not_found")
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    await db.commit()
    return _flow(row)


@router.put("/flows/{flow_id}/builder-data")
async def update_flow_builder_data(flow_id: str, payload: BuilderDataIn, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotFlow).where(BotFlow.vendor_id == ctx.vendor.id).where(BotFlow.id == flow_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_flow_not_found")
    row.data = {**(row.data or {}), "flow_builder_data": payload.flow_builder_data}
    await db.commit()
    return _flow(row)


@router.delete("/flows/{flow_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_flow(flow_id: str, ctx: Annotated[AuthContext, Depends(require_vendor)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(BotFlow).where(BotFlow.vendor_id == ctx.vendor.id).where(BotFlow.id == flow_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "bot_flow_not_found")
    await db.delete(row)
    await db.commit()
    return None
