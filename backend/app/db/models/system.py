from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, String, Text, DateTime, ForeignKey, Boolean, BigInteger, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models._mixins import UidPKMixin, TimestampsMixin, vendor_fk, user_fk


class UserRole(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "user_roles"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)


class User(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "users"

    first_name: Mapped[Optional[str]] = mapped_column(String(120))
    last_name: Mapped[Optional[str]] = mapped_column(String(120))
    username: Mapped[Optional[str]] = mapped_column(String(120), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(190), unique=True, index=True, nullable=False)
    mobile: Mapped[Optional[str]] = mapped_column(String(40))
    password: Mapped[Optional[str]] = mapped_column(String(255))
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    remember_token: Mapped[Optional[str]] = mapped_column(String(120))
    two_factor_secret: Mapped[Optional[str]] = mapped_column(Text)
    two_factor_recovery_codes: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    profile_image: Mapped[Optional[str]] = mapped_column(String(255))
    locale: Mapped[Optional[str]] = mapped_column(String(10))
    timezone: Mapped[Optional[str]] = mapped_column(String(80))
    app_theme: Mapped[Optional[str]] = mapped_column(String(20))
    vendor_id: Mapped[Optional[str]] = vendor_fk(nullable=True)
    user_role_id: Mapped[str] = mapped_column(
        "user_roles__id", String(36), ForeignKey("user_roles._id"), nullable=False, index=True
    )


class LoginLog(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "login_logs"

    user_id: Mapped[Optional[str]] = user_fk(nullable=True)
    vendor_id: Mapped[Optional[str]] = vendor_fk(nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64))
    user_agent: Mapped[Optional[str]] = mapped_column(Text)
    login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PasswordReset(Base):
    __tablename__ = "password_resets"

    email: Mapped[str] = mapped_column(String(190), primary_key=True)
    token: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TokenRegistry(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "token_registry"

    user_id: Mapped[Optional[str]] = user_fk(nullable=True)
    token_key: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    token_value: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class UserDevice(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "user_devices"

    user_id: Mapped[Optional[str]] = user_fk(nullable=True)
    device_identifier: Mapped[str] = mapped_column(String(255), nullable=False)
    device_name: Mapped[Optional[str]] = mapped_column(String(255))


class Configuration(TimestampsMixin, Base):
    """Global admin key/value store. Uses integer PK per legacy schema."""
    __tablename__ = "configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_key: Mapped[str] = mapped_column(String(190), unique=True, index=True, nullable=False)
    config_value: Mapped[Optional[dict]] = mapped_column(JSONB)


class Page(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "pages"

    vendor_id: Mapped[Optional[str]] = vendor_fk(nullable=True)
    page_slug: Mapped[str] = mapped_column(String(190), index=True, nullable=False)
    page_title: Mapped[str] = mapped_column(String(255), nullable=False)
    page_content: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[int] = mapped_column(Integer, default=1)


class Country(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "countries"

    country_name: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[Optional[str]] = mapped_column(String(8), index=True)
    phone_code: Mapped[Optional[int]] = mapped_column(Integer)
    currency_code: Mapped[Optional[str]] = mapped_column(String(8))


class ActivityLog(UidPKMixin, TimestampsMixin, Base):
    __tablename__ = "activity_logs"

    vendor_id: Mapped[Optional[str]] = vendor_fk(nullable=True)
    user_id: Mapped[Optional[str]] = user_fk(nullable=True)
    action: Mapped[Optional[str]] = mapped_column(String(120))
    entity_type: Mapped[Optional[str]] = mapped_column(String(120))
    entity_id: Mapped[Optional[str]] = mapped_column(String(36))
    description: Mapped[Optional[str]] = mapped_column(Text)
    activity: Mapped[Optional[dict]] = mapped_column(JSONB)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64))


class EmailTemplate(UidPKMixin, TimestampsMixin, Base):
    """Ported from `resources/views/emails/*.blade.php`. Renderable via simple
    `{{ var }}` interpolation in `services/mailer.py`."""
    __tablename__ = "email_templates"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(190), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body_html: Mapped[Optional[str]] = mapped_column(Text)
    body_text: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Translation(UidPKMixin, TimestampsMixin, Base):
    """Ported from `locale/*.po` files — key/value translations per locale."""
    __tablename__ = "translations"

    locale: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    translation_key: Mapped[str] = mapped_column(String(500), index=True, nullable=False)
    translated_value: Mapped[Optional[str]] = mapped_column(Text)
    context: Mapped[Optional[str]] = mapped_column(String(190))


class SystemLanguage(UidPKMixin, TimestampsMixin, Base):
    """Supported UI language registry."""
    __tablename__ = "system_languages"

    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
