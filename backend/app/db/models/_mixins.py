"""Shared column mixins for the WhatsJet port.

The old Laravel project uses `_id` (string UID) as primary key on most tables
and the `vendors__id` / `users__id` naming convention for foreign keys. We
preserve those database-side names while exposing pythonic attributes
(`id`, `vendor_id`, `user_id`).
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import String, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.uid import generate_uid


class UidPKMixin:
    """Primary key column `_id` (string UID)."""
    id: Mapped[str] = mapped_column(
        "_id", String(36), primary_key=True, default=generate_uid
    )


class TimestampsMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=True,
    )


def vendor_fk(nullable: bool = False) -> Mapped[Optional[str]]:
    """FK to vendors._id, named vendors__id per legacy convention."""
    return mapped_column(
        "vendors__id",
        String(36),
        ForeignKey("vendors._id", ondelete="CASCADE"),
        nullable=nullable,
        index=True,
    )  # type: ignore[return-value]


def user_fk(nullable: bool = True) -> Mapped[Optional[str]]:
    return mapped_column(
        "users__id",
        String(36),
        ForeignKey("users._id", ondelete="SET NULL"),
        nullable=nullable,
        index=True,
    )  # type: ignore[return-value]


def contact_fk(nullable: bool = False) -> Mapped[Optional[str]]:
    return mapped_column(
        "contacts__id",
        String(36),
        ForeignKey("contacts._id", ondelete="CASCADE"),
        nullable=nullable,
        index=True,
    )  # type: ignore[return-value]


def campaign_fk(nullable: bool = True) -> Mapped[Optional[str]]:
    return mapped_column(
        "campaigns__id",
        String(36),
        ForeignKey("campaigns._id", ondelete="CASCADE"),
        nullable=nullable,
        index=True,
    )  # type: ignore[return-value]
