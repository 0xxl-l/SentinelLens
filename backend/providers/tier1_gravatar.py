from __future__ import annotations

import hashlib
import time
from typing import Any

import httpx

from .base import BaseProvider, ProviderResult, TTLCache


class GravatarProvider(BaseProvider):
    """
    Gravatar Free Public Profile & Avatar Provider (MD5(email)).
    - Checks https://www.gravatar.com/avatar/{hash}?d=404
    - Queries https://en.gravatar.com/{hash}.json for public display name & linked accounts.
    """

    provider_id = "gravatar"
    name = "Gravatar Public Profile"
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
                message="Gravatar lookups require an email address.",
            )

        email = target.strip().lower()
        md5_hash = hashlib.md5(email.encode("utf-8")).hexdigest()
        cache_key = f"gravatar:{md5_hash}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                cached=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=cached["message"],
                records=cached["records"],
                metadata=cached["metadata"],
            )

        avatar_url = f"https://www.gravatar.com/avatar/{md5_hash}?d=404&s=256"
        profile_json_url = f"https://en.gravatar.com/{md5_hash}.json"
        headers = {"User-Agent": "SentinelLens-OSINT/2.0", "Accept": "application/json"}

        try:
            async with httpx.AsyncClient(timeout=4.5, headers=headers) as client:
                av_resp = await client.head(avatar_url)
                has_avatar = av_resp.status_code == 200
                prof_resp = await client.get(profile_json_url)

            latency = round((time.perf_counter() - t0) * 1000, 2)
            display_name = None
            preferred_username = None
            profile_url = None
            accounts: list[dict[str, Any]] = []

            if prof_resp.status_code == 200:
                data = prof_resp.json()
                entries = data.get("entry") or []
                if isinstance(entries, list) and entries:
                    entry = entries[0]
                    display_name = entry.get("displayName")
                    preferred_username = entry.get("preferredUsername")
                    profile_url = entry.get("profileUrl")
                    for acc in entry.get("accounts") or []:
                        if isinstance(acc, dict):
                            accounts.append(
                                {
                                    "platform": acc.get("shortname") or acc.get("domain"),
                                    "url": acc.get("url"),
                                    "username": acc.get("username") or acc.get("display"),
                                }
                            )

            found = has_avatar or bool(profile_url)
            meta = {
                "email": email,
                "md5": md5_hash,
                "found": found,
                "avatar_url": avatar_url if has_avatar else None,
                "profile_url": profile_url,
                "display_name": display_name,
                "preferred_username": preferred_username,
                "accounts": accounts,
            }
            msg = (
                f"Gravatar profile found ({len(accounts)} linked account(s))"
                if found
                else "No public Gravatar profile for this email"
            )
            await self.cache.set(cache_key, {"message": msg, "records": accounts, "metadata": meta}, ttl_override=3600)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=msg,
                records=accounts,
                metadata=meta,
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"Gravatar error: {type(exc).__name__}",
            )
