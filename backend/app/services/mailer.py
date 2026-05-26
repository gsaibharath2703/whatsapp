from __future__ import annotations

import logging
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Configuration, EmailTemplate

logger = logging.getLogger(__name__)

_TEMPLATE_RE = re.compile(r"\{\{\s*([\w\.]+)\s*\}\}")


def render_template(body: str | None, context: dict[str, Any]) -> str:
    if not body:
        return ""

    def _resolve(key: str) -> str:
        value: Any = context
        for part in key.split("."):
            if isinstance(value, dict):
                value = value.get(part)
            else:
                value = getattr(value, part, "")
            if value is None:
                return ""
        return str(value)

    return _TEMPLATE_RE.sub(lambda m: _resolve(m.group(1)), body)


async def get_email_settings(db: AsyncSession) -> dict[str, Any]:
    rows = (
        await db.execute(
            select(Configuration).where(Configuration.config_key.like("email.%"))
        )
    ).scalars().all()
    out: dict[str, Any] = {}
    for row in rows:
        key = row.config_key.split(".", 1)[1]
        v = row.config_value
        if isinstance(v, dict) and "value" in v:
            out[key] = v["value"]
        else:
            out[key] = v
    return out


async def send_template_email(
    db: AsyncSession,
    *,
    slug: str,
    to: str,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render `email_templates` row with simple `{{ var }}` interpolation.

    Sends via aiosmtplib if SMTP credentials present in `configurations`.
    Otherwise logs and returns a `not_configured` status — never silently fails.
    """
    template = (
        await db.execute(select(EmailTemplate).where(EmailTemplate.slug == slug).where(EmailTemplate.is_active.is_(True)))
    ).scalar_one_or_none()
    if not template:
        return {"sent": False, "status": "template_not_found", "slug": slug}

    ctx = context or {}
    subject = render_template(template.subject, ctx)
    body_html = render_template(template.body_html, ctx)
    body_text = render_template(template.body_text or template.body_html, ctx)

    settings = await get_email_settings(db)
    host = settings.get("smtp_mail_host")
    port = settings.get("smtp_mail_port")
    username = settings.get("smtp_mail_username")
    password = settings.get("smtp_mail_password_or_apikey")
    from_address = settings.get("mail_from_address") or "no-reply@ionora.local"
    from_name = settings.get("mail_from_name") or "IonoraConnect"

    if not host or not port:
        logger.info(
            "[mailer:no_smtp] to=%s subject=%r body=%r",
            to,
            subject,
            (body_text or body_html)[:500],
        )
        return {"sent": False, "status": "smtp_not_configured", "subject": subject, "preview": (body_text or body_html)[:500]}

    try:
        import aiosmtplib  # type: ignore
        from email.message import EmailMessage

        message = EmailMessage()
        message["From"] = f"{from_name} <{from_address}>"
        message["To"] = to
        message["Subject"] = subject
        if body_text:
            message.set_content(body_text)
        if body_html:
            message.add_alternative(body_html, subtype="html")

        await aiosmtplib.send(
            message,
            hostname=host,
            port=int(port),
            username=username or None,
            password=password or None,
            start_tls=True,
        )
        return {"sent": True, "status": "sent"}
    except Exception as exc:  # pragma: no cover — network-dependent
        logger.exception("Failed to send email")
        return {"sent": False, "status": "smtp_error", "error": str(exc)}
