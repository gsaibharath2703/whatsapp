from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.payments._common import get_config_group, not_configured


@dataclass
class YoomoneyConfig:
    shop_id: str | None
    secret_key: str | None

    @property
    def configured(self) -> bool:
        return bool(self.shop_id and self.secret_key)


async def load_yoomoney_config(db: AsyncSession) -> YoomoneyConfig:
    payload = await get_config_group(db, "yoomoney_payment")
    return YoomoneyConfig(
        shop_id=payload.get("yoomoney_shop_id"),
        secret_key=payload.get("yoomoney_secret_key"),
    )


class YoomoneyClient:
    BASE = "https://api.yookassa.ru/v3"

    def __init__(self, config: YoomoneyConfig):
        self.config = config

    async def create_payment(self, *, amount: str, currency: str = "RUB", return_url: str, description: str | None = None) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("yoomoney", ["shop_id", "secret_key"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self.BASE}/payments",
                auth=(self.config.shop_id or "", self.config.secret_key or ""),
                headers={"Idempotence-Key": amount + return_url, "Content-Type": "application/json"},
                json={
                    "amount": {"value": amount, "currency": currency},
                    "confirmation": {"type": "redirect", "return_url": return_url},
                    "description": description or "IonoraConnect Subscription",
                    "capture": True,
                },
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}

    async def get_payment(self, *, payment_id: str) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("yoomoney", ["shop_id", "secret_key"])
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.get(
                f"{self.BASE}/payments/{payment_id}",
                auth=(self.config.shop_id or "", self.config.secret_key or ""),
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}
