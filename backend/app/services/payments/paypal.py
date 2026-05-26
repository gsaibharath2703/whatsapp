from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.payments._common import get_config_group, not_configured


@dataclass
class PaypalConfig:
    client_id: str | None
    client_secret: str | None
    mode: str  # "sandbox" | "live"

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @property
    def base(self) -> str:
        return "https://api-m.paypal.com" if self.mode == "live" else "https://api-m.sandbox.paypal.com"


async def load_paypal_config(db: AsyncSession) -> PaypalConfig:
    payload = await get_config_group(db, "paypal_payment", "payment")
    mode = (payload.get("paypal_mode") or "sandbox").lower()
    return PaypalConfig(
        client_id=payload.get("paypal_client_id") or payload.get("paypal_testing_client_id") or payload.get("paypal_live_client_id"),
        client_secret=payload.get("paypal_client_secret") or payload.get("paypal_testing_client_secret") or payload.get("paypal_live_client_secret"),
        mode=mode,
    )


class PaypalClient:
    def __init__(self, config: PaypalConfig):
        self.config = config

    async def _token(self) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("paypal", ["client_id", "client_secret"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self.config.base}/v1/oauth2/token",
                auth=(self.config.client_id or "", self.config.client_secret or ""),
                data={"grant_type": "client_credentials"},
                headers={"Accept": "application/json"},
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "token": body.get("access_token"), "response": body}

    async def create_order(self, *, amount: str, currency: str = "USD", reference: str | None = None) -> dict[str, Any]:
        token = await self._token()
        if not token.get("configured"):
            return token
        if not token.get("success"):
            return token
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self.config.base}/v2/checkout/orders",
                headers={"Authorization": f"Bearer {token['token']}", "Content-Type": "application/json"},
                json={
                    "intent": "CAPTURE",
                    "purchase_units": [
                        {
                            "reference_id": reference or "ionora",
                            "amount": {"currency_code": currency, "value": amount},
                        }
                    ],
                },
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}

    async def capture_order(self, *, order_id: str) -> dict[str, Any]:
        token = await self._token()
        if not token.get("configured") or not token.get("success"):
            return token
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self.config.base}/v2/checkout/orders/{order_id}/capture",
                headers={"Authorization": f"Bearer {token['token']}", "Content-Type": "application/json"},
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}
