from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Configuration


async def get_config_group(db: AsyncSession, *prefixes: str) -> dict[str, Any]:
    """Return a flat key/value dict of all config rows matching the given prefixes."""
    out: dict[str, Any] = {}
    for prefix in prefixes:
        rows = (
            await db.execute(
                select(Configuration).where(Configuration.config_key.like(f"{prefix}.%"))
            )
        ).scalars().all()
        for row in rows:
            key = row.config_key.split(".", 1)[1]
            v = row.config_value
            if isinstance(v, dict) and "value" in v:
                out[key] = v["value"]
            else:
                out[key] = v
    return out


def not_configured(provider: str, missing: list[str]) -> dict[str, Any]:
    return {
        "configured": False,
        "success": False,
        "provider": provider,
        "missing": missing,
        "status": "not_configured",
    }
