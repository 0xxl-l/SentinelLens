from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote

import httpx

from backend.app.config import is_configured_secret, settings
from .base import BaseProvider, ProviderResult, TTLCache


class HudsonRockProvider(BaseProvider):
    """
    Hudson Rock Cavalier Infostealer API adapter.
    - Free public OSINT endpoints (no key needed for email/username):
      GET https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-email?email=...
      GET https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-username?username=...
    - Commercial v3 endpoints (when HUDSONROCK_API_KEY is set, also supports IP):
      POST https://api.hudsonrock.com/json/v3/search-by-{email|username|ip}
      Header: api-key: <HUDSONROCK_API_KEY>
    """

    provider_id = "hudsonrock"
    name = "Hudson Rock Cavalier"
    tier = 2
    supported_types = ("email", "username", "ip")

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    def has_api_key(self) -> bool:
        return is_configured_secret(settings.hudsonrock_api_key)

    def is_configured(self) -> bool:
        return self.has_api_key() or settings.enable_hudsonrock_free_osint

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        has_key = self.has_api_key()

        if query_type not in self.supported_types:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="Cavalier supports email, username, and IP (commercial key) lookups.",
            )

        if query_type == "ip" and not has_key:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="not_configured",
                message="IP search requires HUDSONROCK_API_KEY (free OSINT tier supports email & username).",
            )

        if not self.is_configured():
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="not_configured",
                message="Set HUDSONROCK_API_KEY in .env or enable free Cavalier OSINT.",
            )

        q = target.strip()
        mode = "commercial-v3" if has_key else "free-osint-v2"
        cache_key = f"hudsonrock:{mode}:{query_type}:{q.lower()}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                cached=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"{len(cached)} stealer record(s) ({mode}, cached)",
                records=cached,
                metadata={"mode": mode},
            )

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                if has_key:
                    ep = {
                        "email": ("https://api.hudsonrock.com/json/v3/search-by-email", {"email": q}),
                        "username": ("https://api.hudsonrock.com/json/v3/search-by-username", {"username": q}),
                        "ip": ("https://api.hudsonrock.com/json/v3/search-by-ip", {"ip": q}),
                    }[query_type]
                    resp = await client.post(
                        ep[0],
                        headers={
                            "api-key": settings.hudsonrock_api_key.strip(),
                            "Content-Type": "application/json",
                            "Accept": "application/json",
                        },
                        json=ep[1],
                    )
                else:
                    if query_type == "email":
                        url = f"https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-email?email={quote(q)}"
                    else:
                        url = f"https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-username?username={quote(q)}"
                    resp = await client.get(url, headers={"Accept": "application/json", "User-Agent": "SentinelLens-OSINT/1.0"})

            latency = round((time.perf_counter() - t0) * 1000, 2)
            if resp.status_code == 429:
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="rate_limited",
                    latency_ms=latency,
                    message="Hudson Rock Cavalier rate limit exceeded.",
                    metadata={"mode": mode},
                )

            if resp.status_code in (401, 403):
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="error",
                    latency_ms=latency,
                    message="Hudson Rock API key rejected.",
                    metadata={"mode": mode},
                )

            if resp.status_code == 400:
                detail = resp.text.strip()[:160]
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="active",
                    latency_ms=latency,
                    message=f"0 stealer hits ({detail or 'query skipped by provider'})",
                    records=[],
                    metadata={"mode": mode},
                )

            resp.raise_for_status()
            data = resp.json()
            stealers = data.get("stealers") or data.get("data") or []
            records: list[dict[str, Any]] = []
            if isinstance(stealers, list):
                for s in stealers:
                    if not isinstance(s, dict):
                        continue
                    records.append(
                        {
                            "source": f"HudsonRock:{s.get('malware_family') or 'Infostealer'}",
                            "date_compromised": s.get("date_compromised") or s.get("date_uploaded"),
                            "computer_name": s.get("computer_name"),
                            "operating_system": s.get("operating_system"),
                            "ip_address": s.get("ip"),
                            "top_passwords": s.get("top_passwords", []),
                            "top_logins": s.get("top_logins", []),
                        }
                    )

            await self.cache.set(cache_key, records, ttl_override=1800)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=f"{len(records)} stealer hit(s) via {mode}",
                records=records,
                metadata={"mode": mode, "total_corporate_services": data.get("total_corporate_services")},
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"Hudson Rock request error: {type(exc).__name__}",
                metadata={"mode": mode},
            )
