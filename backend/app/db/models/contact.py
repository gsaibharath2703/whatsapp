from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._mixins import UidPKMixin, TimestampsMixin, vendor_fk, contact_fk, user_fk


class Contact(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "contacts"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    first_name: Mapped[Optional[str]] = mapped_column(String(120))
    last_name: Mapped[Optional[str]] = mapped_column(String(120))
    email: Mapped[Optional[str]] = mapped_column(String(190), index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), index=True)
    wa_id: Mapped[Optional[str]] = mapped_column(String(60), index=True)
    country_id: Mapped[Optional[str]] = mapped_column(
        "countries__id", String(36), ForeignKey("countries._id"), nullable=True, index=True
    )
    assigned_user_id: Mapped[Optional[str]] = mapped_column(
        "assigned_users__id", String(36), ForeignKey("users._id", ondelete="SET NULL"), nullable=True, index=True
    )
    language: Mapped[Optional[str]] = mapped_column(String(10))
    messaged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    unread_messages_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    disable_ai_bot: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    marketing_opt_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)


class ContactGroup(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "contact_groups"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    name: Mapped[str] = mapped_column(String(190), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class GroupContact(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "group_contacts"

    contact_group_id: Mapped[str] = mapped_column(
        "contact_groups__id", String(36), ForeignKey("contact_groups._id", ondelete="CASCADE"), nullable=False, index=True
    )
    contact_id: Mapped[str] = contact_fk(nullable=False)


class Label(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "labels"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    color: Mapped[Optional[str]] = mapped_column(String(16))


class ContactLabel(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "contact_labels"

    contact_id: Mapped[str] = contact_fk(nullable=False)
    label_id: Mapped[str] = mapped_column(
        "labels__id", String(36), ForeignKey("labels._id", ondelete="CASCADE"), nullable=False, index=True
    )


class ContactCustomField(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "contact_custom_fields"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    field_name: Mapped[str] = mapped_column(String(190), nullable=False)
    field_key: Mapped[Optional[str]] = mapped_column(String(190), index=True)
    field_type: Mapped[str] = mapped_column(String(40), default="text", nullable=False)


class ContactCustomFieldValue(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "contact_custom_field_values"

    contact_id: Mapped[str] = contact_fk(nullable=False)
    contact_custom_field_id: Mapped[str] = mapped_column(
        "contact_custom_fields__id",
        String(36),
        ForeignKey("contact_custom_fields._id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_value: Mapped[Optional[str]] = mapped_column(Text)


class SavedContactFilter(UidPKMixin, TimestampsMixin, Base):
    """Persisted advanced contact filter — replaces the JSON blob stored on the
    legacy vendor_settings 'contact_filter' key."""
    __tablename__ = "saved_contact_filters"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    user_id: Mapped[Optional[str]] = mapped_column(
        "users__id",
        String(36),
        ForeignKey("users._id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(190), nullable=False)
    filter_data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)
