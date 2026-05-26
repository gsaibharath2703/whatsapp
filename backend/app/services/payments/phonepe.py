from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.payments._common import get_config_group, not_configured


@dataclass
class PhonePeConfig:
    merchant_id: str | None
    salt_key: str | None
    salt_index: str | None
    mode: str  # "uat" | "production"

    @property
    def configured(self) -> bool:
        return bool(self.merchant_id and self.salt_key)

    @property
    def base(self) -> str:
        if self.mode == "production":
            return "https://api.phonepe.com/apis/hermes"
        return "https://api-preprod.phonepe.com/apis/pg-sandbox"


async def load_phonepe_config(db: AsyncSession) -> PhonePeConfig:
    payload = await get_config_group(db, "phonepe_payment")
    return PhonePeConfig(
        merchant_id=payload.get("phonepe_merchant_id"),
        salt_key=payload.get("phonepe_salt_key"),
        salt_index=payload.get("phonepe_salt_index") or "1",
        mode=(payload.get("phonepe_mode") or "uat").lower(),
    )


class PhonePeClient:
    def __init__(self, config: PhonePeConfig):
        self.config = config

    def _checksum(self, payload_b64: str, endpoint: str) -> str:
        digest = hashlib.sha256((payload_b64 + endpoint + (self.config.salt_key or "")).encode("utf-8")).hexdigest()
        return f"{digest}###{self.config.salt_index}"

    async def initiate_payment(self, *, amount_paise: int, merchant_txn_id: str, mobile: str | None, callback_url: str) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("phonepe", ["merchant_id", "salt_key"])
        body = {
            "merchantId": self.config.merchant_id,
            "merchantTransactionId": merchant_txn_id,
            "merchantUserId": "ionora",
            "amount": amount_paise,
            "redirectUrl": callback_url,
            "redirectMode": "POST",
            "callbackUrl": callback_url,
            "mobileNumber": mobile or "",
            "paymentInstrument": {"type": "PAY_PAGE"},
        }
        encoded = base64.b64encode(json.dumps(body).encode("utf-8")).decode("ascii")
        checksum = self._checksum(encoded, "/pg/v1/pay")
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"{self.config.base}/pg/v1/pay",
                headers={"Content-Type": "application/json", "X-VERIFY": checksum},
                json={"request": encoded},
            )
        data = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": data}

    async def check_status(self, *, merchant_txn_id: str) -> dict[str, Any]:
        if not self.config.configured:
            return not_configured("phonepe", ["merchant_id", "salt_key"])
        endpoint = f"/pg/v1/status/{self.config.merchant_id}/{merchant_txn_id}"
        checksum = self._checksum("", endpoint)
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.get(
                f"{self.config.base}{endpoint}",
                headers={"X-VERIFY": checksum, "X-MERCHANT-ID": self.config.merchant_id or ""},
            )
        body = res.json() if res.content else {}
        return {"configured": True, "success": res.is_success, "status_code": res.status_code, "response": body}
