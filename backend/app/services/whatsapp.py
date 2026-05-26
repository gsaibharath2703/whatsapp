from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import VendorSetting


@dataclass
class WhatsAppConfig:
    access_token: str | None
    phone_number_id: str | None
    business_account_id: str | None
    verify_token: str | None
    graph_api_version: str
    graph_api_base: str
    app_id: str | None = None
    app_secret: str | None = None

    @property
    def can_send_messages(self) -> bool:
        return bool(self.access_token and self.phone_number_id)

    @property
    def can_manage_templates(self) -> bool:
        return bool(self.access_token and self.business_account_id)


_SETTING_ALIASES = {
    "access_token": [
        "whatsapp_cloud_api_setup.whatsapp_access_token",
        "whatsapp_cloud_api_setup.access_token",
        "whatsapp_cloud_api_setup.permanent_access_token",
        "whatsapp.access_token",
        "whatsapp_access_token",
    ],
    "phone_number_id": [
        "whatsapp_cloud_api_setup.current_phone_number_id",
        "whatsapp_cloud_api_setup.phone_number_id",
        "whatsapp.phone_number_id",
        "whatsapp_phone_number_id",
    ],
    "business_account_id": [
        "whatsapp_cloud_api_setup.whatsapp_business_account_id",
        "whatsapp_cloud_api_setup.business_account_id",
        "whatsapp.waba_id",
        "whatsapp_business_account_id",
    ],
    "verify_token": [
        "whatsapp_cloud_api_setup.webhook_verify_token",
        "whatsapp.verify_token",
        "whatsapp_webhook_verify_token",
    ],
    "graph_api_version": [
        "whatsapp_cloud_api_setup.graph_api_version",
        "whatsapp.graph_api_version",
    ],
    "app_id": [
        "whatsapp_cloud_api_setup.facebook_app_id",
        "social-login.facebook_client_id",
    ],
    "app_secret": [
        "whatsapp_cloud_api_setup.facebook_app_secret",
        "social-login.facebook_client_secret",
    ],
}


async def load_whatsapp_config(db: AsyncSession, vendor_id: str) -> WhatsAppConfig:
    settings = get_settings()
    rows = (
        await db.execute(select(VendorSetting).where(VendorSetting.vendor_id == vendor_id))
    ).scalars().all()
    values = {row.setting_key: row.setting_value for row in rows}

    def find(name: str) -> str | None:
        for key in _SETTING_ALIASES.get(name, []):
            value = values.get(key)
            if value and value != "***":
                return value
        env_name = f"WHATSAPP_{name.upper()}"
        return getattr(settings, env_name, None)

    return WhatsAppConfig(
        access_token=find("access_token"),
        phone_number_id=find("phone_number_id"),
        business_account_id=find("business_account_id"),
        verify_token=find("verify_token") or "ionora-local-webhook-token",
        graph_api_version=find("graph_api_version") or settings.WHATSAPP_GRAPH_API_VERSION,
        graph_api_base=settings.WHATSAPP_GRAPH_API_BASE.rstrip("/"),
        app_id=find("app_id"),
        app_secret=find("app_secret"),
    )


_NOT_CONFIGURED_SEND = {
    "configured": False,
    "sent": False,
    "status": "not_configured",
    "message": "WhatsApp access token or phone number ID is missing.",
}
_NOT_CONFIGURED_WABA = {
    "configured": False,
    "status": "not_configured",
    "message": "WhatsApp business account ID or access token is missing.",
}


class WhatsAppCloudClient:
    def __init__(self, config: WhatsAppConfig):
        self.config = config

    def _url(self, path: str) -> str:
        return f"{self.config.graph_api_base}/{self.config.graph_api_version}/{path.lstrip('/')}"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.config.access_token}", "Content-Type": "application/json"}

    async def _send(self, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self._url(f"{self.config.phone_number_id}/messages"),
                headers=self._headers(),
                json=payload,
            )
        try:
            data = response.json()
        except ValueError:
            data = {"raw": response.text}
        return {
            "configured": True,
            "sent": response.is_success,
            "status_code": response.status_code,
            "payload": payload,
            "response": data,
        }

    # ----- send text / media / template / interactive -----
    async def send_text(self, to: str, body: str, preview_url: bool = False) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        return await self._send({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": preview_url, "body": body},
        })

    async def send_media(self, to: str, *, kind: str, link: str | None = None, media_id: str | None = None, caption: str | None = None, filename: str | None = None) -> dict[str, Any]:
        """`kind` ∈ {image, document, video, audio, sticker}."""
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        if not link and not media_id:
            return {"configured": True, "sent": False, "status": "missing_media", "message": "Provide link or media_id"}
        media: dict[str, Any] = {}
        if media_id:
            media["id"] = media_id
        else:
            media["link"] = link
        if caption and kind in {"image", "document", "video"}:
            media["caption"] = caption
        if filename and kind == "document":
            media["filename"] = filename
        return await self._send({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": kind,
            kind: media,
        })

    async def send_template(self, to: str, *, template_name: str, language: str = "en_US", components: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        return await self._send({
            "messaging_product": "whatsapp",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language},
                "components": components or [],
            },
        })

    async def send_interactive(self, to: str, *, message_data: dict[str, Any]) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        return await self._send({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": message_data,
        })

    async def mark_as_read(self, message_id: str) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        return await self._send({
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": message_id,
        })

    # ----- templates -----
    async def list_templates(self, limit: int = 100) -> dict[str, Any]:
        if not self.config.can_manage_templates:
            return {**_NOT_CONFIGURED_WABA, "templates": []}
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                self._url(f"{self.config.business_account_id}/message_templates"),
                headers=self._headers(),
                params={"limit": limit},
            )
        data = response.json() if response.content else {}
        return {
            "configured": True,
            "status_code": response.status_code,
            "templates": data.get("data", []),
            "response": data,
        }

    async def create_template(self, *, name: str, language: str, category: str, components: list[dict[str, Any]]) -> dict[str, Any]:
        if not self.config.can_manage_templates:
            return _NOT_CONFIGURED_WABA
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self._url(f"{self.config.business_account_id}/message_templates"),
                headers=self._headers(),
                json={"name": name, "language": language, "category": category, "components": components},
            )
        data = response.json() if response.content else {}
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": data}

    async def delete_template(self, *, name: str, hsm_id: str | None = None) -> dict[str, Any]:
        if not self.config.can_manage_templates:
            return _NOT_CONFIGURED_WABA
        params: dict[str, Any] = {"name": name}
        if hsm_id:
            params["hsm_id"] = hsm_id
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.delete(
                self._url(f"{self.config.business_account_id}/message_templates"),
                headers=self._headers(),
                params=params,
            )
        data = response.json() if response.content else {}
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": data}

    # ----- media uploads / downloads -----
    async def upload_media(self, *, file_bytes: bytes, filename: str, mime_type: str) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=60) as client:
            files = {"file": (filename, file_bytes, mime_type)}
            data = {"messaging_product": "whatsapp", "type": mime_type}
            response = await client.post(
                self._url(f"{self.config.phone_number_id}/media"),
                headers={"Authorization": f"Bearer {self.config.access_token}"},
                files=files,
                data=data,
            )
        body = response.json() if response.content else {}
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": body}

    async def download_media(self, *, media_id: str) -> dict[str, Any]:
        if not self.config.access_token:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=60) as client:
            meta = await client.get(self._url(media_id), headers=self._headers())
            if not meta.is_success:
                return {"configured": True, "success": False, "status_code": meta.status_code, "response": meta.text}
            url = meta.json().get("url")
            if not url:
                return {"configured": True, "success": False, "status": "missing_url"}
            response = await client.get(url, headers=self._headers())
        return {
            "configured": True,
            "success": response.is_success,
            "status_code": response.status_code,
            "content_type": response.headers.get("content-type"),
            "bytes": response.content,
        }

    # ----- business profile / display name / register phone -----
    async def health_status(self) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(self._url(self.config.phone_number_id or ""), headers=self._headers())
        return {"configured": True, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def sync_phone_numbers(self) -> dict[str, Any]:
        if not self.config.can_manage_templates:
            return _NOT_CONFIGURED_WABA
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(self._url(f"{self.config.business_account_id}/phone_numbers"), headers=self._headers())
        return {"configured": True, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def business_profile(self) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                self._url(f"{self.config.phone_number_id}/whatsapp_business_profile"),
                headers=self._headers(),
                params={"fields": "about,address,description,email,profile_picture_url,websites,vertical"},
            )
        return {"configured": True, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def update_business_profile(self, data: dict[str, Any]) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self._url(f"{self.config.phone_number_id}/whatsapp_business_profile"),
                headers=self._headers(),
                json={**data, "messaging_product": "whatsapp"},
            )
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def display_name(self) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                self._url(self.config.phone_number_id or ""),
                headers=self._headers(),
                params={"fields": "verified_name,display_phone_number,quality_rating,code_verification_status,name_status"},
            )
        return {"configured": True, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def update_display_name(self, *, new_name: str) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self._url(f"{self.config.phone_number_id}/request_change_verified_name"),
                headers=self._headers(),
                json={"new_verified_name": new_name},
            )
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def register_phone_number(self, *, pin: str) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self._url(f"{self.config.phone_number_id}/register"),
                headers=self._headers(),
                json={"messaging_product": "whatsapp", "pin": pin},
            )
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def set_two_step_verification(self, *, pin: str) -> dict[str, Any]:
        if not self.config.can_send_messages:
            return _NOT_CONFIGURED_SEND
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self._url(f"{self.config.phone_number_id}"),
                headers=self._headers(),
                json={"pin": pin},
            )
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def enable_template_analytics(self) -> dict[str, Any]:
        if not self.config.can_manage_templates:
            return _NOT_CONFIGURED_WABA
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self._url(f"{self.config.business_account_id}"),
                headers=self._headers(),
                json={"is_enabled_for_insights": True},
            )
        return {"configured": True, "success": response.is_success, "status_code": response.status_code, "response": response.json() if response.content else {}}

    async def upload_resumable_media(self, *, file_bytes: bytes, mime_type: str) -> dict[str, Any]:
        """Two-step resumable upload used for template HEADER media handles.

        Step 1: POST /{app_id}/uploads?file_length=N&file_type=MIME -> { id }
        Step 2: POST /{upload_id} with binary body + Authorization OAuth + file_offset:0 -> { h }
        Returns { configured, success, handle } where handle is the value to put into
        `example.header_handle` when creating a template.
        """
        if not self.config.app_id or not self.config.access_token:
            return {
                "configured": False,
                "status": "not_configured",
                "message": "Facebook app_id or access_token is missing — set it in Settings → WhatsApp Cloud API.",
            }
        async with httpx.AsyncClient(timeout=120) as client:
            session = await client.post(
                self._url(f"{self.config.app_id}/uploads"),
                headers={"Authorization": f"Bearer {self.config.access_token}"},
                params={"file_length": len(file_bytes), "file_type": mime_type},
            )
            if not session.is_success:
                return {
                    "configured": True,
                    "success": False,
                    "status_code": session.status_code,
                    "response": session.json() if session.content else {"raw": session.text},
                }
            upload_id = (session.json() or {}).get("id")
            if not upload_id:
                return {"configured": True, "success": False, "status": "no_upload_id", "response": session.json()}
            upload = await client.post(
                f"{self.config.graph_api_base}/{self.config.graph_api_version}/{upload_id}",
                headers={
                    "Authorization": f"OAuth {self.config.access_token}",
                    "file_offset": "0",
                    "Content-Type": mime_type,
                },
                content=file_bytes,
            )
        body = upload.json() if upload.content else {}
        return {
            "configured": True,
            "success": upload.is_success,
            "status_code": upload.status_code,
            "handle": body.get("h"),
            "response": body,
        }

    async def template_analytics(
        self,
        *,
        template_ids: list[str],
        start: int,
        end: int,
        granularity: str = "DAILY",
        product_type: str = "CLOUD_API",
        after: str | None = None,
    ) -> dict[str, Any]:
        """GET /{waba_id}/template_analytics — start/end are unix timestamps (seconds)."""
        if not self.config.can_manage_templates:
            return _NOT_CONFIGURED_WABA
        params: dict[str, Any] = {
            "start": start,
            "end": end,
            "granularity": granularity,
            "metric_types": "['SENT','DELIVERED','READ','CLICKED']",
            "template_ids": "[" + ",".join(str(t) for t in template_ids) + "]",
            "product_type": product_type,
        }
        if after:
            params["after"] = after
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                self._url(f"{self.config.business_account_id}/template_analytics"),
                headers=self._headers(),
                params=params,
            )
        return {
            "configured": True,
            "success": response.is_success,
            "status_code": response.status_code,
            "response": response.json() if response.content else {},
        }

    async def get_template(self, *, template_id: str) -> dict[str, Any]:
        """GET /{template_id} — fetch a single template definition from Meta."""
        if not self.config.access_token:
            return _NOT_CONFIGURED_WABA
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(self._url(template_id), headers=self._headers())
        return {
            "configured": True,
            "success": response.is_success,
            "status_code": response.status_code,
            "response": response.json() if response.content else {},
        }
