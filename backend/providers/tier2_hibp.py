from __future__ import annotations

import time
from urllib.parse import quote

import httpx

from backend.app.config import is_configured_secret, settings
from .base import BaseProvider, ProviderResult, TTLCache


class HIBPProvider(BaseProvider):
    """
    Have I Been Pwned API v3 adapter.
    Official spec: GET https://haveibeenpwned.com/api/v3/breachedaccount/{account}?truncateResponse=false
    Headers: hibp-api-key, User-Agent
    """

    provider_id = "hibp"
    name = "Have I Been Pwned (v3)"
    tier = 2
    supported_types = ("email",)

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    def is_configured(self) -> bool:
        return is_configured_secret(settings.hibp_api_key)

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if not self.is_configured():
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="not_configured",
                message="Set HIBP_API_KEY in .env to enable live HIBP v3 lookups.",
            )

        if query_type != "email":
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="HIBP breachedaccount API requires an email address.",
            )

        email = target.strip().lower()
        cache_key = f"hibp:{email}"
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

        url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{quote(email)}?truncateResponse=false"
        headers = {
            "hibp-api-key": settings.hibp_api_key.strip(),
            "User-Agent": "SentinelLens-OSINT/1.0",
        }

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(url, headers=headers)
            latency = round((time.perf_counter() - t0) * 1000, 2)

            if resp.status_code == 404:
                await self.cache.set(cache_key, [], ttl_override=1800)
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="active",
                    latency_ms=latency,
                    message="0 breaches found in HIBP",
                    records=[],
                )

            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After", "2")
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="rate_limited",
                    latency_ms=latency,
                    message=f"HIBP rate limit hit (Retry-After: {retry_after}s)",
                )

            if resp.status_code in (401, 403):
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="error",
                    latency_ms=latency,
                    message="HIBP API key rejected (HTTP 401/403).",
                )

            resp.raise_for_status()
            raw_list = resp.json()
            records = [
                {
                    "source": b.get("Name") or b.get("Title"),
                    "domain": b.get("Domain"),
                    "leaked_at": b.get("BreachDate"),
                    "pwn_count": b.get("PwnCount"),
                    "data_classes": b.get("DataClasses", []),
                    "is_verified": b.get("IsVerified", False),
                    "email": email,
                }
                for b in raw_list
                if isinstance(b, dict)
            ]
            await self.cache.set(cache_key, records, ttl_override=1800)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=f"{len(records)} breach(es) returned by HIBP",
                records=records,
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"HIBP request error: {type(exc).__name__}",
            )
