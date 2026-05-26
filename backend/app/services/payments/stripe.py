from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.payments._common import get_config_group, not_configured


@dataclass
class StripeConfig:
    secret_key: str | None
    publishable_key: str | None
    webhook_secret: str | None
    mode: str  # "test" | "live"

    @property
    def configured(self) -> bool:
        return bool(self.secret_key)


async def load_stripe_config(db: AsyncSession) -> StripeConfig:
    payload = await get_config_group(db, "payment")
    mode = (payload.get("stripe_mode") or "test").lower()
    if mode == "live":
        secret = payload.get("stripe_live_secret_key")
        pub = payload.get("stripe_live_publishable_key")
    else:
        secret = payload.get("stripe_testing_secret_key")
        pub = payload.get("stripe_testing_publishable_key")
    webhook = payload.get(f"stripe_{mode}_webhook_secret") or payload.get("stripe_testing_webhook_secret")
    return StripeConfig(secret_key=secret, publishable_key=pub, webhook_secret=webhook, mode=mode)


class StripeClient:
    """Thin httpx wrapper around the Stripe REST API."""

    BASE = "https://api.stripe.com/v1"

    def __init__(self, config: StripeConfig):
        self.config = config

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.config.secret_key}",
            "Content-Type": "application/x-www-form-urlencoded",
        }

    async def _post(self, path: str, data: dict[str, Any]) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("stripe", ["secret_key"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(f"{self.BASE}/{path}", headers=self._headers(), data=data)
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}

    async def _get(self, path: str) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("stripe", ["secret_key"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.get(f"{self.BASE}/{path}", headers={"Authorization": f"Bearer {self.config.secret_key}"})
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}

    async def create_checkout_session(
        self,
        *,
        price_id: str,
        success_url: str,
        cancel_url: str,
        customer_email: str | None = None,
        mode: str = "subscription",
        metadata: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        data: dict[str, Any] = {
            "mode": mode,
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": "1",
            "success_url": success_url,
            "cancel_url": cancel_url,
        }
        if customer_email:
            data["customer_email"] = customer_email
        if metadata:
            for key, value in metadata.items():
                data[f"metadata[{key}]"] = value
        return await self._post("checkout/sessions", data)

    async def create_billing_portal_session(self, *, customer_id: str, return_url: str) -> dict[str, Any]:
        return await self._post(
            "billing_portal/sessions", {"customer": customer_id, "return_url": return_url}
        )

    async def retrieve_subscription(self, subscription_id: str) -> dict[str, Any]:
        return await self._get(f"subscriptions/{subscription_id}")

    async def cancel_subscription(self, subscription_id: str, *, at_period_end: bool = True) -> dict[str, Any]:
        if at_period_end:
            return await self._post(f"subscriptions/{subscription_id}", {"cancel_at_period_end": "true"})
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.delete(f"{self.BASE}/subscriptions/{subscription_id}", headers={"Authorization": f"Bearer {self.config.secret_key}"})
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}

    async def resume_subscription(self, subscription_id: str) -> dict[str, Any]:
        return await self._post(f"subscriptions/{subscription_id}", {"cancel_at_period_end": "false"})

    async def update_subscription_price(self, subscription_id: str, *, new_price_id: str, item_id: str) -> dict[str, Any]:
        data = {
            f"items[0][id]": item_id,
            f"items[0][price]": new_price_id,
            "proration_behavior": "create_prorations",
        }
        return await self._post(f"subscriptions/{subscription_id}", data)

    async def list_invoices(self, *, customer_id: str, limit: int = 10) -> dict[str, Any]:
        return await self._get(f"invoices?customer={customer_id}&limit={limit}")
