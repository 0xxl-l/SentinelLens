from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote

import httpx

from .base import BaseProvider, ProviderResult, TTLCache


class XposedOrNotProvider(BaseProvider):
    """
    XposedOrNot Free Public API v1 adapter (no API key required).
    Official spec: GET https://api.xposedornot.com/v1/check-email/{email}
    Rate limits: 2 req/s, 25 req/hr, 100 req/day per IP.
    """

    provider_id = "xposedornot"
    name = "XposedOrNot (Free Public)"
    tier = 1
    supported_types = ("email",)

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if query_type != "email":
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="XposedOrNot checks email addresses.",
            )

        email = target.strip().lower()
        cache_key = f"xposedornot:{email}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                cached=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"{len(cached)} breach(es) found (cached)",
                records=cached,
            )

        url = f"https://api.xposedornot.com/v1/check-email/{quote(email)}"
        headers = {
            "Accept": "application/json",
            "User-Agent": "SentinelLens-OSINT/2.0",
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, headers=headers)
            latency = round((time.perf_counter() - t0) * 1000, 2)

            if resp.status_code == 404:
                await self.cache.set(cache_key, [], ttl_override=3600)
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="active",
                    latency_ms=latency,
                    message="0 breaches found in XposedOrNot",
                    records=[],
                )

            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After", "60")
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="rate_limited",
                    latency_ms=latency,
                    message=f"XposedOrNot rate limit hit (Retry-After: {retry_after}s)",
                )

            resp.raise_for_status()
            payload = resp.json()

            if payload.get("Error") or payload.get("status") != "success":
                # {"Error": "Not found", "email": null} means clean
                if str(payload.get("Error") or "").lower() == "not found":
                    await self.cache.set(cache_key, [], ttl_override=3600)
                    return ProviderResult(
                        provider_id=self.provider_id,
                        name=self.name,
                        tier=self.tier,
                        status="active",
                        latency_ms=latency,
                        message="0 breaches found in XposedOrNot",
                        records=[],
                    )
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="error",
                    latency_ms=latency,
                    message=str(payload.get("Error") or "Unexpected XposedOrNot response"),
                )

            # `breaches` is typically [["Canva", "Tumblr", ...]]
            raw_breaches = payload.get("breaches") or []
            flat_names: list[str] = []
            for item in raw_breaches:
                if isinstance(item, list):
                    flat_names.extend(str(x).strip() for x in item if x)
                elif isinstance(item, str) and item.strip():
                    flat_names.append(item.strip())

            records: list[dict[str, Any]] = [
                {
                    "source": name,
                    "email": email,
                    "leaked_at": None,
                    "provider": "xposedornot",
                }
                for name in flat_names
            ]

            await self.cache.set(cache_key, records, ttl_override=3600)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=f"{len(records)} breach(es) returned by XposedOrNot",
                records=records,
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"XposedOrNot request error: {type(exc).__name__}",
            )
