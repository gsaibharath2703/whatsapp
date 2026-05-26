from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, String, DateTime, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._mixins import UidPKMixin, TimestampsMixin, vendor_fk


class Subscription(TimestampsMixin, Base):
    """Mirrors Laravel Cashier's subscriptions table (integer PK)."""
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    billable_type: Mapped[Optional[str]] = mapped_column(String(120))
    billable_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    type: Mapped[Optional[str]] = mapped_column(String(120))
    stripe_id: Mapped[Optional[str]] = mapped_column(String(120), unique=True)
    stripe_status: Mapped[Optional[str]] = mapped_column(String(60))
    stripe_price: Mapped[Optional[str]] = mapped_column(String(120))
    quantity: Mapped[Optional[int]] = mapped_column(Integer)
    currency: Mapped[Optional[str]] = mapped_column(String(8))
    trial_ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class ManualSubscription(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "manual_subscriptions"

    vendor_id: Mapped[str] = vendor_fk(nullable=False)
    plan_id: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    payment_method: Mapped[Optional[str]] = mapped_column(String(60))
    amount: Mapped[Optional[str]] = mapped_column(String(40))
    currency: Mapped[Optional[str]] = mapped_column(String(8))
    txn_reference: Mapped[Optional[str]] = mapped_column(String(190), index=True)
    starts_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    payment_details: Mapped[Optional[str]] = mapped_column(String(2000))


class SubscriptionPlan(UidPKMixin, TimestampsMixin, Base):
    """Subscription plan catalogue — mirrors `config/lw-plans.php`."""
    __tablename__ = "subscription_plans"

    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(190), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(2000))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_free: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_popular: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trial_days: Mapped[int] = mapped_column(Integer, default=0)
    monthly_price: Mapped[Optional[str]] = mapped_column(String(40))
    yearly_price: Mapped[Optional[str]] = mapped_column(String(40))
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    stripe_monthly_price_id: Mapped[Optional[str]] = mapped_column(String(120))
    stripe_yearly_price_id: Mapped[Optional[str]] = mapped_column(String(120))
    features: Mapped[Optional[dict]] = mapped_column(JSONB)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
