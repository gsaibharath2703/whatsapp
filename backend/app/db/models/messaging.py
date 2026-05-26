from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._mixins import UidPKMixin, TimestampsMixin, vendor_fk, contact_fk, campaign_fk


class WhatsAppTemplate(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "whatsapp_templates"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    template_name: Mapped[str] = mapped_column(String(190), index=True, nullable=False)
    language: Mapped[Optional[str]] = mapped_column(String(20))
    category: Mapped[Optional[str]] = mapped_column(String(60))
    status: Mapped[Optional[str]] = mapped_column(String(40))  # APPROVED|REJECTED|PENDING
    quality_score: Mapped[Optional[str]] = mapped_column(String(40))
    rejected_reason: Mapped[Optional[str]] = mapped_column(Text)
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)  # full Meta template object


class WhatsAppMessageLog(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "whatsapp_message_logs"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    contact_id: Mapped[Optional[str]] = contact_fk(nullable=True)
    campaign_id: Mapped[Optional[str]] = campaign_fk(nullable=True)
    wab_phone_number_id: Mapped[Optional[str]] = mapped_column(String(60), index=True)
    wab_message_id: Mapped[Optional[str]] = mapped_column(String(190), index=True)
    is_incoming_message: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[Optional[str]] = mapped_column(String(40), index=True)
    message_type: Mapped[Optional[str]] = mapped_column(String(40))
    message_body: Mapped[Optional[str]] = mapped_column(Text)
    timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    messaged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)


class WhatsAppMessageQueue(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "whatsapp_message_queue"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    contact_id: Mapped[Optional[str]] = contact_fk(nullable=True)
    campaign_id: Mapped[Optional[str]] = campaign_fk(nullable=True)
    message_body: Mapped[Optional[str]] = mapped_column(Text)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[int] = mapped_column(Integer, default=1, nullable=False, index=True)  # 1=queued,2=failed,3=processing
    retries: Mapped[int] = mapped_column(Integer, default=0)
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)


class WhatsAppWebhookQueue(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "whatsapp_webhook_queue"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    webhook_payload: Mapped[Optional[dict]] = mapped_column(JSONB)
    processed: Mapped[bool] = mapped_column(default=False, nullable=False, index=True)
    error: Mapped[Optional[str]] = mapped_column(Text)


class Campaign(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "campaigns"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    name: Mapped[str] = mapped_column(String(190), nullable=False)
    status: Mapped[int] = mapped_column(Integer, default=1, index=True)  # 1=active, 5=archived
    template_id: Mapped[Optional[str]] = mapped_column(
        "whatsapp_templates__id",
        String(36),
        ForeignKey("whatsapp_templates._id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)


class CampaignGroup(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "campaign_groups"

    campaign_id: Mapped[str] = campaign_fk(nullable=False)
    contact_group_id: Mapped[str] = mapped_column(
        "contact_groups__id",
        String(36),
        ForeignKey("contact_groups._id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
