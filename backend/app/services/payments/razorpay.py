from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.payments._common import get_config_group, not_configured


@dataclass
class RazorpayConfig:
    key_id: str | None
    key_secret: str | None
    webhook_secret: str | None
    mode: str

    @property
    def configured(self) -> bool:
        return bool(self.key_id and self.key_secret)


async def load_razorpay_config(db: AsyncSession) -> RazorpayConfig:
    payload = await get_config_group(db, "razorpay_payment")
    mode = (payload.get("razorpay_mode") or "test").lower()
    if mode == "live":
        key_id = payload.get("razorpay_live_publishable_key") or payload.get("razorpay_publishable_key")
        secret = payload.get("razorpay_live_secret_key")
        webhook = payload.get("razorpay_live_webhook_secret")
    else:
        key_id = payload.get("razorpay_testing_publishable_key")
        secret = payload.get("razorpay_testing_secret_key")
        webhook = payload.get("razorpay_testing_webhook_secret")
    return RazorpayConfig(key_id=key_id, key_secret=secret, webhook_secret=webhook, mode=mode)


class RazorpayClient:
    BASE = "https://api.razorpay.com/v1"

    def __init__(self, config: RazorpayConfig):
        self.config = config

    async def create_order(self, *, amount_paise: int, currency: str = "INR", receipt: str | None = None) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("razorpay", ["key_id", "key_secret"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self.BASE}/orders",
                auth=(self.config.key_id or "", self.config.key_secret or ""),
                json={"amount": amount_paise, "currency": currency, "receipt": receipt or "ionora"},
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}

    def verify_signature(self, *, order_id: str, payment_id: str, signature: str) -> bool:
        if not self.config.key_secret:
            return False
        msg = f"{order_id}|{payment_id}".encode("utf-8")
        digest = hmac.new(self.config.key_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(digest, signature)
