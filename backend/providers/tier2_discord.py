from __future__ import annotations

import time
from typing import Any, Optional

import httpx

from backend.app.config import is_configured_secret, settings
from .base import BaseProvider, ProviderResult, TTLCache


def _cdn_url(kind: str, user_id: str, hash_val: Optional[str], size: int = 256) -> Optional[str]:
    if not hash_val:
        return None
    ext = "gif" if hash_val.startswith("a_") else "png"
    return f"https://cdn.discordapp.com/{kind}/{user_id}/{hash_val}.{ext}?size={size}"


class DiscordBotLookupProvider(BaseProvider):
    """
    Discord REST API v10 User Lookup adapter.
    Endpoint: GET https://discord.com/api/v10/users/{user_id}
    Header: Authorization: Bot <DISCORD_BOT_TOKEN>
    """

    provider_id = "discord_bot_lookup"
    name = "Discord REST API v10 Lookup"
    tier = 2
    supported_types = ("discord_id",)

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    def is_configured(self) -> bool:
        return is_configured_secret(settings.discord_bot_token)

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if not self.is_configured():
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="not_configured",
                message="Set DISCORD_BOT_TOKEN in .env to fetch live avatars, global names, and banners.",
            )

        if query_type != "discord_id":
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="Discord REST lookup requires a numeric Discord ID.",
            )

        uid = target.strip()
        cache_key = f"discord_user:{uid}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                cached=True,
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"Live profile: @{cached.get('username')} (cached)",
                metadata=cached,
            )

        url = f"https://discord.com/api/v10/users/{uid}"
        headers = {
            "Authorization": f"Bot {settings.discord_bot_token.strip()}",
            "User-Agent": "SentinelLens-OSINT (https://localhost, 1.0)",
        }

        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(url, headers=headers)
            latency = round((time.perf_counter() - t0) * 1000, 2)

            if resp.status_code == 404:
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="error",
                    latency_ms=latency,
                    message="Discord user ID not found via REST API.",
                )

            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After", "1")
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="rate_limited",
                    latency_ms=latency,
                    message=f"Discord API rate limit hit (Retry-After: {retry_after}s)",
                )

            if resp.status_code in (401, 403):
                return ProviderResult(
                    provider_id=self.provider_id,
                    name=self.name,
                    tier=self.tier,
                    status="error",
                    latency_ms=latency,
                    message="DISCORD_BOT_TOKEN rejected (HTTP 401/403).",
                )

            resp.raise_for_status()
            u = resp.json()
            meta: dict[str, Any] = {
                "id": u.get("id"),
                "username": u.get("username"),
                "global_name": u.get("global_name"),
                "discriminator": u.get("discriminator"),
                "bot": bool(u.get("bot", False)),
                "avatar_hash": u.get("avatar"),
                "avatar_url": _cdn_url("avatars", uid, u.get("avatar"), size=256),
                "banner_hash": u.get("banner"),
                "banner_url": _cdn_url("banners", uid, u.get("banner"), size=512),
                "banner_color": u.get("banner_color"),
                "accent_color": u.get("accent_color"),
                "public_flags": u.get("public_flags"),
            }
            await self.cache.set(cache_key, meta, ttl_override=900)
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="active",
                latency_ms=latency,
                message=f"Live profile fetched: @{meta.get('username')}",
                metadata=meta,
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"Discord API error: {type(exc).__name__}",
            )
