from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, require_super_admin
from app.db.models import Page
from app.db.session import get_session

router = APIRouter(prefix="/pages", tags=["pages"])


class PageIn(BaseModel):
    page_slug: str
    page_title: str
    page_content: str | None = None
    status: int = 1


def _out(row: Page) -> dict:
    return {
        "id": row.id,
        "page_slug": row.page_slug,
        "page_title": row.page_title,
        "page_content": row.page_content,
        "status": row.status,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


@router.get("")
async def list_pages(_: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    rows = (await db.execute(select(Page).order_by(Page.created_at.desc()))).scalars().all()
    return [_out(row) for row in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_page(payload: PageIn, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = Page(**payload.model_dump())
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _out(row)


@router.put("/{page_id}")
async def update_page(page_id: str, payload: PageIn, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(Page).where(Page.id == page_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "page_not_found")
    for key, value in payload.model_dump().items():
        setattr(row, key, value)
    await db.commit()
    await db.refresh(row)
    return _out(row)


@router.delete("/{page_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_page(page_id: str, _: Annotated[AuthContext, Depends(require_super_admin)], db: Annotated[AsyncSession, Depends(get_session)]):
    row = (await db.execute(select(Page).where(Page.id == page_id))).scalar_one_or_none()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "page_not_found")
    await db.delete(row)
    await db.commit()
    return None

