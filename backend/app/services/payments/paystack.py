from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.payments._common import get_config_group, not_configured


@dataclass
class PaystackConfig:
    secret_key: str | None
    public_key: str | None
    mode: str

    @property
    def configured(self) -> bool:
        return bool(self.secret_key)


async def load_paystack_config(db: AsyncSession) -> PaystackConfig:
    payload = await get_config_group(db, "paystack_payment")
    mode = (payload.get("paystack_mode") or "test").lower()
    if mode == "live":
        secret = payload.get("paystack_checkout_live_secret_key")
        public = payload.get("paystack_checkout_live_publishable_key")
    else:
        secret = payload.get("paystack_checkout_testing_secret_key")
        public = payload.get("paystack_checkout_testing_publishable_key")
    return PaystackConfig(secret_key=secret, public_key=public, mode=mode)


class PaystackClient:
    BASE = "https://api.paystack.co"

    def __init__(self, config: PaystackConfig):
        self.config = config

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.config.secret_key}", "Content-Type": "application/json"}

    async def initialize_transaction(self, *, email: str, amount_kobo: int, currency: str = "NGN", reference: str | None = None, callback_url: str | None = None) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("paystack", ["secret_key"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self.BASE}/transaction/initialize",
                headers=self._headers(),
                json={
                    "email": email,
                    "amount": amount_kobo,
                    "currency": currency,
                    "reference": reference,
                    "callback_url": callback_url,
                },
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}

    async def verify_transaction(self, *, reference: str) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("paystack", ["secret_key"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.get(
                f"{self.BASE}/transaction/verify/{reference}",
                headers=self._headers(),
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}
