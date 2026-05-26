from typing import Optional

from sqlalchemy import Integer, String, Text, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._mixins import UidPKMixin, TimestampsMixin, vendor_fk


class BotFlow(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "bot_flows"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    name: Mapped[str] = mapped_column(String(190), nullable=False)
    status: Mapped[int] = mapped_column(Integer, default=1, index=True)
    start_trigger_subject: Mapped[Optional[str]] = mapped_column(String(190))
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)  # flow_builder_data


class BotReply(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "bot_replies"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    bot_flow_id: Mapped[Optional[str]] = mapped_column(
        "bot_flows__id",
        String(36),
        ForeignKey("bot_flows._id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[Optional[str]] = mapped_column(String(190))
    trigger_keyword: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    reply_type: Mapped[Optional[str]] = mapped_column(String(40))  # text|media|template|interactive
    status: Mapped[int] = mapped_column(Integer, default=1, index=True)
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)
