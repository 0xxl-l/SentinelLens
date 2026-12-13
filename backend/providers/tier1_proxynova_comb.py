from __future__ import annotations

import asyncio
import re
import time
from typing import Any
from urllib.parse import quote

import httpx

from .base import BaseProvider, ProviderResult, TTLCache


EMAIL_LINE_RE = re.compile(r"^([^@\s:]+@[^@\s:]+\.[^@\s:]+)")


def _mask_password_indicator(raw_pw: str) -> str:
    pw = raw_pw.strip()
    if not pw:
        return "None"
    return f"Password exposed ({len(pw)} chars · redacted)"


class ProxyNovaCOMBProvider(BaseProvider):
    """
    ProxyNova COMB (Compilation of Many Breaches) Free Public API adapter.
    Official spec: GET https://api.proxynova.com/comb?query={query}&start=0&limit=50
    Rate limit: ~100 req/min (no API key required).
    """

    provider_id = "proxynova_comb"
    name = "ProxyNova COMB (3.2B+)"
    tier = 1
    supported_types = ("email", "username")

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if query_type not in self.supported_types:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="ProxyNova COMB searches emails and usernames.",
            )

        q = target.strip().lstrip("@").split("#")[0].strip()
        if len(q) < 3:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="Query too short for COMB lookup (min 3 characters).",
            )

        cache_key = f"comb:{query_type}:{q.lower()}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                cached=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=cached["message"] + " (cached)",
                records=cached["records"],
                metadata=cached["metadata"],
            )

        url = f"https://api.proxynova.com/comb?query={quote(q, safe='')}&start=0&limit=50"
        headers = {
            "Accept": "application/json",
            "User-Agent": "SentinelLens-OSINT/2.0",
        }

        try:
            resp: httpx.Response | None = None
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                for attempt in range(2):
                    try:
                        resp = await client.get(url, headers=headers)
                        break
                    except httpx.TransportError:
                        if attempt == 0:
                            await asyncio.sleep(0.35)
                            continue
                        raise
            assert resp is not None
            latency = round((time.perf_counter() - t0) * 1000, 2)

            if resp.status_code == 429:
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="rate_limited",
                    latency_ms=latency,
                    message="ProxyNova COMB rate limit reached (~100 req/min).",
                )

            if resp.status_code == 400:
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="active",
                    latency_ms=latency,
                    message="0 COMB records matched",
                    records=[],
                    metadata={"total_count": 0, "discovered_emails": []},
                )

            resp.raise_for_status()
            payload = resp.json()
            total_count = int(payload.get("count") or 0)
            lines = payload.get("lines") or []

            records: list[dict[str, Any]] = []
            discovered_emails: list[str] = []
            seen_emails: set[str] = set()
            seen_rows: set[tuple[str, str]] = set()

            for line in lines:
                if not isinstance(line, str) or not line.strip():
                    continue
                parts = re.split(r"[:;]", line.strip(), maxsplit=1)
                identifier = parts[0].strip()
                pw_part = parts[1] if len(parts) > 1 else ""

                email_match = EMAIL_LINE_RE.match(identifier)
                email_val = email_match.group(1) if email_match else (identifier if "@" in identifier else None)
                username_val = None if email_val else identifier

                if email_val and email_val.lower() not in seen_emails:
                    seen_emails.add(email_val.lower())
                    discovered_emails.append(email_val)

                pw_indicator = _mask_password_indicator(pw_part)
                dedup_key = ((email_val or username_val or "").lower(), pw_indicator)
                if dedup_key in seen_rows:
                    continue
                seen_rows.add(dedup_key)

                records.append(
                    {
                        "source": "COMB",
                        "email": email_val,
                        "username": username_val,
                        "password_indicator": pw_indicator,
                        "has_password": bool(pw_part.strip()),
                        "leaked_at": "2021-02 (COMB)",
                        "provider": "proxynova-comb",
                    }
                )

            msg = f"{total_count:,} COMB match(es) ({len(discovered_emails)} unique email(s))"
            meta = {
                "total_count": total_count,
                "returned_lines": len(lines),
                "discovered_emails": discovered_emails,
            }
            await self.cache.set(
                cache_key,
                {"message": msg, "records": records, "metadata": meta},
                ttl_override=1800,
            )
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=msg,
                records=records,
                metadata=meta,
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"ProxyNova COMB request error: {type(exc).__name__}",
            )
