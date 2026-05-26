"""Seed roles + Super Admin + Vendor Admin + plans + email templates + languages + pages.

Usage:
    python -m scripts.seed
"""
import asyncio
import sys
from pathlib import Path

# allow running as `python scripts/seed.py` from backend root
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.core.uid import generate_uid  # noqa: E402
from app.db.models import (  # noqa: E402
    EmailTemplate,
    Page,
    SubscriptionPlan,
    SystemLanguage,
    User,
    UserRole,
    Vendor,
    VendorSetting,
    VendorUser,
)
from app.db.session import AsyncSessionLocal  # noqa: E402


SEED_PASSWORD = "Password123!"


PLANS = [
    {
        "slug": "free",
        "name": "Free",
        "is_free": True,
        "trial_days": 0,
        "monthly_price": "0",
        "yearly_price": "0",
        "currency": "USD",
        "features": {
            "contacts": 2,
            "campaigns_monthly": 10,
            "bot_replies": 10,
            "bot_flows": 5,
            "contact_custom_fields": 2,
            "system_users": 0,
            "ai_chat_bot": 1,
            "api_access": 1,
        },
        "sort_order": 0,
    },
    {
        "slug": "plan_1",
        "name": "Standard",
        "is_popular": True,
        "trial_days": 7,
        "monthly_price": "10",
        "yearly_price": "100",
        "currency": "USD",
        "features": {
            "contacts": 5_000,
            "campaigns_monthly": 100,
            "bot_replies": 25,
            "bot_flows": 10,
            "contact_custom_fields": 5,
            "system_users": 5,
            "ai_chat_bot": 1,
            "api_access": 1,
        },
        "sort_order": 10,
    },
    {
        "slug": "plan_2",
        "name": "Premium",
        "trial_days": 7,
        "monthly_price": "20",
        "yearly_price": "199",
        "currency": "USD",
        "features": {
            "contacts": 25_000,
            "campaigns_monthly": 500,
            "bot_replies": 100,
            "bot_flows": 40,
            "contact_custom_fields": 20,
            "system_users": 25,
            "ai_chat_bot": 1,
            "api_access": 1,
        },
        "sort_order": 20,
    },
    {
        "slug": "plan_3",
        "name": "Ultimate",
        "trial_days": 14,
        "monthly_price": "30",
        "yearly_price": "299",
        "currency": "USD",
        "features": {
            "contacts": -1,
            "campaigns_monthly": -1,
            "bot_replies": -1,
            "bot_flows": -1,
            "contact_custom_fields": -1,
            "system_users": -1,
            "ai_chat_bot": 1,
            "api_access": 1,
        },
        "sort_order": 30,
    },
]


EMAIL_TEMPLATES = [
    {
        "slug": "welcome_user",
        "name": "Welcome — new user",
        "subject": "Welcome to {{vendor.name}}",
        "body_html": "<p>Hi {{user.first_name}},</p><p>Welcome to <b>{{vendor.name}}</b>. Your IonoraConnect workspace is ready.</p>",
        "body_text": "Hi {{user.first_name}},\n\nWelcome to {{vendor.name}}. Your IonoraConnect workspace is ready.",
    },
    {
        "slug": "activation",
        "name": "Account activation",
        "subject": "Confirm your IonoraConnect account",
        "body_html": "<p>Hi {{user.first_name}},</p><p>Click here to confirm your account: <a href=\"{{frontend_url}}/verify-email?token={{token}}\">Verify email</a></p>",
        "body_text": "Hi {{user.first_name}},\n\nVisit {{frontend_url}}/verify-email?token={{token}} to confirm your account.",
    },
    {
        "slug": "password_reset",
        "name": "Password reset",
        "subject": "Reset your IonoraConnect password",
        "body_html": "<p>Hi {{user.first_name}},</p><p>Use this link to reset your password: <a href=\"{{frontend_url}}/reset-password?token={{token}}&email={{user.email}}\">Reset password</a>. The link expires in 60 minutes.</p>",
        "body_text": "Hi {{user.first_name}},\n\nReset your password: {{frontend_url}}/reset-password?token={{token}}&email={{user.email}} (valid for 60 min).",
    },
    {
        "slug": "password_reset_mobile",
        "name": "Password reset — mobile app",
        "subject": "Your IonoraConnect password reset code",
        "body_html": "<p>Hi {{user.first_name}},</p><p>Your password reset code is <b>{{token}}</b></p>",
        "body_text": "Hi {{user.first_name}}, your password reset code is {{token}}.",
    },
    {
        "slug": "new_email_activation",
        "name": "Activate new email",
        "subject": "Confirm your new email address",
        "body_html": "<p>Confirm new email: <a href=\"{{frontend_url}}/confirm-email?token={{token}}\">Activate</a></p>",
        "body_text": "Confirm new email: {{frontend_url}}/confirm-email?token={{token}}",
    },
    {
        "slug": "manual_subscription_request",
        "name": "Manual subscription request",
        "subject": "New manual subscription request",
        "body_html": "<p>Vendor {{submission.vendor_id}} requested manual subscription for {{submission.plan_id}}.</p>",
        "body_text": "Vendor {{submission.vendor_id}} requested manual subscription for {{submission.plan_id}}.",
    },
    {
        "slug": "contact_form_submission",
        "name": "Contact form submission",
        "subject": "New contact form submission",
        "body_html": "<p>From {{submission.name}} <{{submission.email}}></p><p><b>{{submission.subject}}</b></p><p>{{submission.message}}</p>",
        "body_text": "From {{submission.name}} <{{submission.email}}>\n{{submission.subject}}\n\n{{submission.message}}",
    },
]


PAGES = [
    {"slug": "terms-and-conditions", "title": "Terms and Conditions", "content": "<p>Replace this content via Admin → Pages.</p>"},
    {"slug": "privacy-policy", "title": "Privacy Policy", "content": "<p>Replace this content via Admin → Pages.</p>"},
    {"slug": "refund-policy", "title": "Refund Policy", "content": "<p>Replace this content via Admin → Pages.</p>"},
]


async def main() -> None:
    async with AsyncSessionLocal() as db:
        for slug, name in [("super-admin", "Super Admin"), ("vendor-admin", "Vendor Admin"), ("vendor-user", "Vendor User")]:
            existing = (await db.execute(select(UserRole).where(UserRole.slug == slug))).scalar_one_or_none()
            if not existing:
                db.add(UserRole(id=generate_uid(), name=name, slug=slug))
        await db.commit()

        super_role = (await db.execute(select(UserRole).where(UserRole.slug == "super-admin"))).scalar_one()
        vendor_role = (await db.execute(select(UserRole).where(UserRole.slug == "vendor-admin"))).scalar_one()

        super_admin = (await db.execute(select(User).where(User.email == "admin@ionora.local"))).scalar_one_or_none()
        if not super_admin:
            db.add(
                User(
                    id=generate_uid(),
                    first_name="Super",
                    last_name="Admin",
                    username="superadmin",
                    email="admin@ionora.local",
                    password=hash_password(SEED_PASSWORD),
                    status=1,
                    user_role_id=super_role.id,
                )
            )

        vendor = (await db.execute(select(Vendor).where(Vendor.slug == "ionora-local"))).scalar_one_or_none()
        if not vendor:
            vendor = Vendor(
                id=generate_uid(),
                name="IONORA Local",
                slug="ionora-local",
                title="IONORA Local",
                status=1,
            )
            db.add(vendor)
            await db.flush()

        vendor_admin = (await db.execute(select(User).where(User.email == "vendor@ionora.local"))).scalar_one_or_none()
        if not vendor_admin:
            vendor_admin = User(
                id=generate_uid(),
                first_name="Vendor",
                last_name="Admin",
                username="vendoradmin",
                email="vendor@ionora.local",
                password=hash_password(SEED_PASSWORD),
                status=1,
                user_role_id=vendor_role.id,
                vendor_id=vendor.id,
            )
            db.add(vendor_admin)
            await db.flush()
            db.add(
                VendorUser(
                    id=generate_uid(),
                    vendor_id=vendor.id,
                    user_id=vendor_admin.id,
                    data={"permissions": ["*"]},
                )
            )

        api_token = (
            await db.execute(
                select(VendorSetting)
                .where(VendorSetting.vendor_id == vendor.id)
                .where(VendorSetting.setting_key == "api_access.token")
            )
        ).scalar_one_or_none()
        if not api_token:
            db.add(
                VendorSetting(
                    id=generate_uid(),
                    vendor_id=vendor.id,
                    setting_key="api_access.token",
                    setting_value="dev-vendor-api-token",
                    data_type=1,
                )
            )

        for plan in PLANS:
            existing = (await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.slug == plan["slug"]))).scalar_one_or_none()
            if not existing:
                db.add(SubscriptionPlan(**plan))

        for tpl in EMAIL_TEMPLATES:
            existing = (await db.execute(select(EmailTemplate).where(EmailTemplate.slug == tpl["slug"]))).scalar_one_or_none()
            if not existing:
                db.add(EmailTemplate(**tpl))

        for lang_code, lang_name, is_default in [("en", "English", True), ("es", "Spanish", False), ("hi", "Hindi", False)]:
            existing = (await db.execute(select(SystemLanguage).where(SystemLanguage.code == lang_code))).scalar_one_or_none()
            if not existing:
                db.add(SystemLanguage(code=lang_code, name=lang_name, is_default=is_default, is_active=True))

        for page in PAGES:
            existing = (await db.execute(select(Page).where(Page.page_slug == page["slug"]))).scalar_one_or_none()
            if not existing:
                db.add(Page(page_slug=page["slug"], page_title=page["title"], page_content=page["content"], status=1))

        await db.commit()
        print("Seed complete.")
        print(f"  Super Admin: admin@ionora.local / {SEED_PASSWORD} (or username 'superadmin')")
        print(f"  Vendor Admin: vendor@ionora.local / {SEED_PASSWORD} (or username 'vendoradmin')")
        print("  Vendor API token: dev-vendor-api-token")
        print(f"  Seeded {len(PLANS)} plans, {len(EMAIL_TEMPLATES)} email templates, {len(PAGES)} CMS pages.")


if __name__ == "__main__":
    asyncio.run(main())
