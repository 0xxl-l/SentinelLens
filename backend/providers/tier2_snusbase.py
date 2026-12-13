from __future__ import annotations

import time
from typing import Any

import httpx

from backend.app.config import is_configured_secret, settings
from .base import BaseProvider, ProviderResult, TTLCache


SNUSBASE_TYPE_MAP = {
    "email": "email",
    "username": "username",
    "ip": "lastip",
}


class SnusbaseProvider(BaseProvider):
    """
    Snusbase REST API adapter.
    Official spec: POST https://api.snusbase.com/data/search
    Headers: Auth: <SNUSBASE_API_KEY>, Content-Type: application/json
    Body: {"terms": [query], "types": [type]}
    """

    provider_id = "snusbase"
    name = "Snusbase"
    tier = 2
    supported_types = ("email", "username", "ip")

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    def is_configured(self) -> bool:
        return is_configured_secret(settings.snusbase_api_key)

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if not self.is_configured():
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="not_configured",
                message="Set SNUSBASE_API_KEY in .env to enable Snusbase lookups.",
            )

        sb_type = SNUSBASE_TYPE_MAP.get(query_type)
        if not sb_type:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="Snusbase supports email, username, and IP lookups.",
            )

        q = target.strip()
        cache_key = f"snusbase:{sb_type}:{q.lower()}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                cached=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"{len(cached)} record(s) found (cached)",
                records=cached,
            )

        headers = {
            "Auth": settings.snusbase_api_key.strip(),
            "Content-Type": "application/json",
            "User-Agent": "SentinelLens-OSINT/1.0",
        }
        body = {"terms": [q], "types": [sb_type], "wildcard": False}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post("https://api.snusbase.com/data/search", headers=headers, json=body)
            latency = round((time.perf_counter() - t0) * 1000, 2)

            if resp.status_code == 429:
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="rate_limited",
                    latency_ms=latency,
                    message="Snusbase API rate limit exceeded.",
                )

            if resp.status_code in (401, 403):
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="error",
                    latency_ms=latency,
                    message="Snusbase Auth key rejected.",
                )

            resp.raise_for_status()
            payload = resp.json()
            results_obj = payload.get("results") or {}
            records: list[dict[str, Any]] = []
            if isinstance(results_obj, dict):
                for db_name, rows in results_obj.items():
                    if not isinstance(rows, list):
                        continue
                    for r in rows:
                        if not isinstance(r, dict):
                            continue
                        records.append(
                            {
                                "source": db_name,
                                "email": r.get("email"),
                                "username": r.get("username"),
                                "ip_address": r.get("lastip") or r.get("ip"),
                                "password_hash": r.get("hash") or ("***" if r.get("password") else None),
                                "name": r.get("name"),
                            }
                        )

            await self.cache.set(cache_key, records, ttl_override=1800)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=f"{len(records)} record(s) from Snusbase",
                records=records,
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"Snusbase request error: {type(exc).__name__}",
            )
