from __future__ import annotations

import time
from typing import Any
from urllib.parse import quote

import httpx

from backend.app.config import is_configured_secret, settings
from .base import BaseProvider, ProviderResult, TTLCache


class LeakCheckProvider(BaseProvider):
    """
    LeakCheck adapter:
    - When LEAKCHECK_API_KEY is set: tries Pro API v2 (GET https://leakcheck.io/api/v2/query/{query}),
      falling back to the free Public API if the key's plan lacks Pro API v2.
    - When LEAKCHECK_API_KEY is NOT set: automatically queries the free Public API
      (GET https://leakcheck.io/api/public?check={query}, 1 RPS) out-of-the-box.
    """

    provider_id = "leakcheck"
    name = "LeakCheck (Public / v2)"
    tier = 2
    supported_types = ("email", "username")

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    def has_api_key(self) -> bool:
        return is_configured_secret(settings.leakcheck_api_key)

    def is_configured(self) -> bool:
        # Works out of the box via LeakCheck's free Public API even without LEAKCHECK_API_KEY
        return True

    async def _query_public(
        self,
        client: httpx.AsyncClient,
        q: str,
        query_type: str,
        t0: float,
        cache_key: str,
        note: str = "Public API",
    ) -> ProviderResult:
        pub_resp = await client.get(
            f"https://leakcheck.io/api/public?check={quote(q, safe='')}",
            headers={"Accept": "application/json", "User-Agent": "SentinelLens-OSINT/2.0"},
        )
        latency = round((time.perf_counter() - t0) * 1000, 2)

        if pub_resp.status_code == 429:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="rate_limited",
                latency_ms=latency,
                message="LeakCheck Public API rate limit reached (1 RPS).",
                metadata={"mode": "free-public"},
            )

        pub_resp.raise_for_status()
        pub_data = pub_resp.json()

        if pub_data.get("success"):
            fields = pub_data.get("fields") or []
            sources = pub_data.get("sources") or []
            found_total = int(pub_data.get("found") or len(sources))
            records: list[dict[str, Any]] = []
            seen_src: set[tuple[str, str]] = set()
            for s in sources:
                if not isinstance(s, dict):
                    continue
                sname = str(s.get("name") or "LeakCheck Public").strip()
                sdate = str(s.get("date") or "").strip()
                key = (sname.lower(), sdate)
                if key in seen_src:
                    continue
                seen_src.add(key)
                records.append(
                    {
                        "source": sname,
                        "leaked_at": sdate or None,
                        "email": q if query_type == "email" else None,
                        "username": q if query_type == "username" else None,
                        "fields": fields,
                        "provider": "leakcheck-public",
                    }
                )
            await self.cache.set(cache_key, records, ttl_override=1800)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=f"{found_total} hit(s) across {len(records)} source(s) via {note}",
                records=records,
                metadata={"mode": "free-public", "found_total": found_total, "fields": fields},
            )

        if str(pub_data.get("error") or "").lower() == "not found":
            await self.cache.set(cache_key, [], ttl_override=1800)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=f"0 hits via {note}",
                records=[],
                metadata={"mode": "free-public", "found_total": 0},
            )

        return ProviderResult(
            provider_id=self.provider_id,
            name=self.name,
            tier=self.tier,
            status="error",
            latency_ms=latency,
            message=str(pub_data.get("error") or "LeakCheck Public API error"),
            metadata={"mode": "free-public"},
        )

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if query_type not in self.supported_types:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="LeakCheck supports email and username queries.",
            )

        q = target.strip().lstrip("@").split("#")[0].strip()
        has_key = self.has_api_key()
        mode_tag = "pro" if has_key else "pub"
        cache_key = f"leakcheck:{mode_tag}:{query_type}:{q.lower()}"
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

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                if not has_key:
                    return await self._query_public(client, q, query_type, t0, cache_key, note="Free Public API")

                url = f"https://leakcheck.io/api/v2/query/{quote(q, safe='')}"
                headers = {
                    "X-API-Key": settings.leakcheck_api_key.strip(),
                    "Accept": "application/json",
                    "User-Agent": "SentinelLens-OSINT/2.0",
                }
                resp = await client.get(url, headers=headers)

                if resp.status_code == 429:
                    return ProviderResult(
                        provider_id=self.provider_id,
                        name=self.name,
                        tier=self.tier,
                        status="rate_limited",
                        latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                        message="LeakCheck API rate limit reached (3 RPS).",
                    )

                if resp.status_code in (401, 403):
                    err_msg = ""
                    try:
                        err_msg = str(resp.json().get("error") or "")
                    except Exception:
                        err_msg = resp.text.strip()[:160]

                    if resp.status_code == 403 and "plan" in err_msg.lower():
                        return await self._query_public(
                            client, q, query_type, t0, cache_key, note="Public API (Pro v2 requires active plan)"
                        )

                    return ProviderResult(
                        provider_id=self.provider_id,
                        name=self.name,
                        tier=self.tier,
                        status="error",
                        latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                        message=err_msg or f"LeakCheck API key unauthorized (HTTP {resp.status_code}).",
                    )

                resp.raise_for_status()
                latency = round((time.perf_counter() - t0) * 1000, 2)
                payload = resp.json()
                if payload.get("success") is False:
                    return ProviderResult(
                        provider_id=self.provider_id,
                        name=self.name,
                        tier=self.tier,
                        status="error",
                        latency_ms=latency,
                        message=str(payload.get("error") or "LeakCheck returned failure"),
                    )

                raw_results = payload.get("result") or []
                records = []
                for row in raw_results:
                    if not isinstance(row, dict):
                        continue
                    src_info = row.get("source")
                    source_name = src_info.get("name") if isinstance(src_info, dict) else str(src_info or "LeakCheck")
                    breach_date = src_info.get("breach_date") if isinstance(src_info, dict) else None
                    records.append(
                        {
                            "source": source_name,
                            "leaked_at": breach_date,
                            "email": row.get("email"),
                            "username": row.get("username"),
                            "ip_address": row.get("ip") or row.get("ip_address"),
                            "fields": row.get("fields", []),
                            "provider": "leakcheck-v2",
                        }
                    )

                await self.cache.set(cache_key, records, ttl_override=1800)
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="active",
                    latency_ms=latency,
                    message=f"{len(records)} record(s) from LeakCheck v2",
                    records=records,
                    metadata={"mode": "pro-v2"},
                )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"LeakCheck request error: {type(exc).__name__}",
            )
