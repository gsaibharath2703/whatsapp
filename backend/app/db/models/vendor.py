from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._mixins import UidPKMixin, TimestampsMixin, vendor_fk, user_fk


class Vendor(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "vendors"

    name: Mapped[str] = mapped_column(String(190), nullable=False)
    slug: Mapped[str] = mapped_column(String(190), unique=True, index=True, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(190))
    status: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    logo_image: Mapped[Optional[str]] = mapped_column(String(255))
    type: Mapped[Optional[str]] = mapped_column(String(64))
    trial_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    stripe_id: Mapped[Optional[str]] = mapped_column(String(120), index=True)
    pm_type: Mapped[Optional[str]] = mapped_column(String(64))
    pm_last_four: Mapped[Optional[str]] = mapped_column(String(8))


class VendorUser(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "vendor_users"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    user_id: Mapped[str] = user_fk(nullable=False)
    data: Mapped[Optional[dict]] = mapped_column("__data", JSONB)


class VendorSetting(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "vendor_settings"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    setting_key: Mapped[str] = mapped_column(String(190), index=True, nullable=False)
    setting_value: Mapped[Optional[str]] = mapped_column(Text)
    data_type: Mapped[Optional[int]] = mapped_column(Integer, default=1)  # 1=str,2=bool,3=int,4=json
