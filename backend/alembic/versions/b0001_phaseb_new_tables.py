"""phase B new tables: subscription_plans, saved_contact_filters, email_templates, translations, system_languages

Revision ID: b0001_phaseb
Revises: a6490c5e4253
Create Date: 2026-05-12 10:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b0001_phaseb"
down_revision: Union[str, None] = "a6490c5e4253"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "subscription_plans",
        sa.Column("_id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=190), nullable=False),
        sa.Column("description", sa.String(length=2000), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_free", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_popular", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("trial_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("monthly_price", sa.String(length=40), nullable=True),
        sa.Column("yearly_price", sa.String(length=40), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="USD"),
        sa.Column("stripe_monthly_price_id", sa.String(length=120), nullable=True),
        sa.Column("stripe_yearly_price_id", sa.String(length=120), nullable=True),
        sa.Column("features", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("_id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_subscription_plans_slug"), "subscription_plans", ["slug"], unique=True)

    op.create_table(
        "saved_contact_filters",
        sa.Column("_id", sa.String(length=36), nullable=False),
        sa.Column("vendors__id", sa.String(length=36), nullable=False),
        sa.Column("users__id", sa.String(length=36), nullable=True),
        sa.Column("name", sa.String(length=190), nullable=False),
        sa.Column("__data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["vendors__id"], ["vendors._id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["users__id"], ["users._id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("_id"),
    )
    op.create_index(op.f("ix_saved_contact_filters_vendors__id"), "saved_contact_filters", ["vendors__id"])
    op.create_index(op.f("ix_saved_contact_filters_users__id"), "saved_contact_filters", ["users__id"])

    op.create_table(
        "email_templates",
        sa.Column("_id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=190), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("body_html", sa.Text(), nullable=True),
        sa.Column("body_text", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("_id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_email_templates_slug"), "email_templates", ["slug"], unique=True)

    op.create_table(
        "translations",
        sa.Column("_id", sa.String(length=36), nullable=False),
        sa.Column("locale", sa.String(length=10), nullable=False),
        sa.Column("translation_key", sa.String(length=500), nullable=False),
        sa.Column("translated_value", sa.Text(), nullable=True),
        sa.Column("context", sa.String(length=190), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("_id"),
    )
    op.create_index(op.f("ix_translations_locale"), "translations", ["locale"])
    op.create_index(op.f("ix_translations_translation_key"), "translations", ["translation_key"])
    op.create_unique_constraint(
        "uq_translations_locale_key", "translations", ["locale", "translation_key"]
    )

    op.create_table(
        "system_languages",
        sa.Column("_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("_id"),
        sa.UniqueConstraint("code"),
    )


def downgrade() -> None:
    op.drop_table("system_languages")
    op.drop_constraint("uq_translations_locale_key", "translations", type_="unique")
    op.drop_index(op.f("ix_translations_translation_key"), table_name="translations")
    op.drop_index(op.f("ix_translations_locale"), table_name="translations")
    op.drop_table("translations")
    op.drop_index(op.f("ix_email_templates_slug"), table_name="email_templates")
    op.drop_table("email_templates")
    op.drop_index(op.f("ix_saved_contact_filters_users__id"), table_name="saved_contact_filters")
    op.drop_index(op.f("ix_saved_contact_filters_vendors__id"), table_name="saved_contact_filters")
    op.drop_table("saved_contact_filters")
    op.drop_index(op.f("ix_subscription_plans_slug"), table_name="subscription_plans")
    op.drop_table("subscription_plans")
