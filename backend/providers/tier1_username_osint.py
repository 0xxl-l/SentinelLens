from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import quote

import httpx

from .base import BaseProvider, ProviderResult, TTLCache


@dataclass(frozen=True)
class PlatformProbe:
    name: str
    category: str
    probe_url: str
    profile_url: str
    method: str = "GET"
    mode: str = "status"  # "json_key" | "json_list" | "json_gt0" | "roblox_post" | "html_absent" | "status"
    json_key: Optional[str] = None
    absent_marker: Optional[str] = None


PROBES: tuple[PlatformProbe, ...] = (
    PlatformProbe(
        name="GitHub",
        category="Dev",
        probe_url="https://api.github.com/users/{u_enc}",
        profile_url="https://github.com/{u_enc}",
        mode="json_key",
        json_key="login",
    ),
    PlatformProbe(
        name="GitLab",
        category="Dev",
        probe_url="https://gitlab.com/api/v4/users?username={u_enc}",
        profile_url="https://gitlab.com/{u_enc}",
        mode="json_list",
    ),
    PlatformProbe(
        name="HackerNews",
        category="Tech",
        probe_url="https://hacker-news.firebaseio.com/v0/user/{u_enc}.json",
        profile_url="https://news.ycombinator.com/user?id={u_enc}",
        mode="json_key",
        json_key="id",
    ),
    PlatformProbe(
        name="Chess.com",
        category="Gaming",
        probe_url="https://api.chess.com/pub/player/{u_lower_enc}",
        profile_url="https://www.chess.com/member/{u_lower_enc}",
        mode="json_key",
        json_key="username",
    ),
    PlatformProbe(
        name="Lichess",
        category="Gaming",
        probe_url="https://lichess.org/api/user/{u_enc}",
        profile_url="https://lichess.org/@/{u_enc}",
        mode="json_key",
        json_key="id",
    ),
    PlatformProbe(
        name="Keybase",
        category="Identity",
        probe_url="https://keybase.io/_/api/1.0/user/lookup.json?username={u_enc}",
        profile_url="https://keybase.io/{u_enc}",
        mode="json_key",
        json_key="them",
    ),
    PlatformProbe(
        name="Dev.to",
        category="Dev",
        probe_url="https://dev.to/api/users/by_username?url={u_enc}",
        profile_url="https://dev.to/{u_enc}",
        mode="json_key",
        json_key="username",
    ),
    PlatformProbe(
        name="Codewars",
        category="Dev",
        probe_url="https://www.codewars.com/api/v1/users/{u_enc}",
        profile_url="https://www.codewars.com/users/{u_enc}",
        mode="json_key",
        json_key="username",
    ),
    PlatformProbe(
        name="Scratch",
        category="Dev",
        probe_url="https://api.scratch.mit.edu/users/{u_enc}",
        profile_url="https://scratch.mit.edu/users/{u_enc}",
        mode="json_key",
        json_key="username",
    ),
    PlatformProbe(
        name="DockerHub",
        category="Dev",
        probe_url="https://hub.docker.com/v2/users/{u_enc}/",
        profile_url="https://hub.docker.com/u/{u_enc}",
        mode="json_key",
        json_key="username",
    ),
    PlatformProbe(
        name="RubyGems",
        category="Dev",
        probe_url="https://rubygems.org/api/v1/profiles/{u_enc}.json",
        profile_url="https://rubygems.org/profiles/{u_enc}",
        mode="json_key",
        json_key="handle",
    ),
    PlatformProbe(
        name="npm",
        category="Dev",
        probe_url="https://api.npms.io/v2/search?q=maintainer:{u_enc}&size=1",
        profile_url="https://www.npmjs.com/~{u_enc}",
        mode="json_gt0",
        json_key="total",
    ),
    PlatformProbe(
        name="Roblox",
        category="Gaming",
        probe_url="https://users.roblox.com/v1/usernames/users",
        profile_url="https://www.roblox.com/search/users?keyword={u_enc}",
        method="POST",
        mode="roblox_post",
    ),
    PlatformProbe(
        name="Mastodon",
        category="Social",
        probe_url="https://mastodon.social/api/v1/accounts/lookup?acct={u_enc}",
        profile_url="https://mastodon.social/@{u_enc}",
        mode="json_key",
        json_key="username",
    ),
    PlatformProbe(
        name="Steam",
        category="Gaming",
        probe_url="https://steamcommunity.com/id/{u_enc}",
        profile_url="https://steamcommunity.com/id/{u_enc}",
        mode="html_absent",
        absent_marker="The specified profile could not be found",
    ),
    PlatformProbe(
        name="Linktree",
        category="Social",
        probe_url="https://linktr.ee/{u_enc}",
        profile_url="https://linktr.ee/{u_enc}",
        mode="status",
    ),
    PlatformProbe(
        name="Replit",
        category="Dev",
        probe_url="https://replit.com/@{u_enc}",
        profile_url="https://replit.com/@{u_enc}",
        mode="status",
    ),
    PlatformProbe(
        name="Twitch",
        category="Streaming",
        probe_url="https://www.twitch.tv/{u_lower_enc}",
        profile_url="https://www.twitch.tv/{u_lower_enc}",
        mode="html_absent",
        absent_marker="<title>Twitch</title>",
    ),
)

USERNAME_SANITIZE_RE = re.compile(r"^[a-zA-Z0-9._-]{2,39}$")


class UsernameOSINTProvider(BaseProvider):
    """
    Live async username availability / profile discovery across 18 public platforms.
    Uses official JSON APIs where available and content-verified HTTP probes elsewhere.
    """

    provider_id = "username_osint"
    name = "Live Username OSINT Scanner"
    tier = 1
    supported_types = ("username",)

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    async def _probe_one(
        self,
        client: httpx.AsyncClient,
        sem: asyncio.Semaphore,
        probe: PlatformProbe,
        username: str,
    ) -> dict[str, Any]:
        u_clean = username.strip()
        u_enc = quote(u_clean, safe="")
        u_lower_enc = quote(u_clean.lower(), safe="")
        url = probe.probe_url.format(u_enc=u_enc, u_lower_enc=u_lower_enc)
        profile_url = probe.profile_url.format(u_enc=u_enc, u_lower_enc=u_lower_enc)

        t0 = time.perf_counter()
        async with sem:
            try:
                if probe.method == "POST":
                    resp = await client.post(url, json={"usernames": [u_clean]}, follow_redirects=True)
                else:
                    resp = await client.get(url, follow_redirects=True)
                latency = round((time.perf_counter() - t0) * 1000, 1)

                if resp.status_code == 404:
                    return {
                        "platform": probe.name,
                        "category": probe.category,
                        "status": "not_found",
                        "http_status": resp.status_code,
                        "url": profile_url,
                        "latency_ms": latency,
                    }

                if resp.status_code in (429, 403):
                    return {
                        "platform": probe.name,
                        "category": probe.category,
                        "status": "rate_limited",
                        "http_status": resp.status_code,
                        "url": profile_url,
                        "latency_ms": latency,
                    }

                if resp.status_code != 200:
                    return {
                        "platform": probe.name,
                        "category": probe.category,
                        "status": "unknown",
                        "http_status": resp.status_code,
                        "url": profile_url,
                        "latency_ms": latency,
                    }

                found = False
                if probe.mode == "status":
                    found = True
                elif probe.mode == "html_absent":
                    marker = probe.absent_marker or ""
                    found = marker not in resp.text
                elif probe.mode == "json_list":
                    data = resp.json()
                    found = isinstance(data, list) and len(data) > 0
                elif probe.mode == "json_gt0":
                    data = resp.json()
                    found = isinstance(data, dict) and int(data.get(probe.json_key or "") or 0) > 0
                elif probe.mode == "roblox_post":
                    data = resp.json()
                    rows = data.get("data") if isinstance(data, dict) else None
                    if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                        found = True
                        if rows[0].get("id"):
                            profile_url = f"https://www.roblox.com/users/{rows[0]['id']}/profile"
                elif probe.mode == "json_key":
                    data = resp.json()
                    found = isinstance(data, dict) and bool(data.get(probe.json_key or ""))

                return {
                    "platform": probe.name,
                    "category": probe.category,
                    "status": "found" if found else "not_found",
                    "http_status": resp.status_code,
                    "url": profile_url,
                    "latency_ms": latency,
                }
            except Exception as exc:
                latency = round((time.perf_counter() - t0) * 1000, 1)
                return {
                    "platform": probe.name,
                    "category": probe.category,
                    "status": "error",
                    "http_status": None,
                    "url": profile_url,
                    "latency_ms": latency,
                    "detail": type(exc).__name__,
                }

    async def scan_username(self, username: str) -> dict[str, Any]:
        clean = username.strip().lstrip("@").split("#")[0].strip()
        if not USERNAME_SANITIZE_RE.match(clean):
            return {
                "username": clean,
                "valid_handle": False,
                "found_count": 0,
                "checked_count": 0,
                "results": [],
                "cached": False,
            }

        cache_key = f"osint_user_v2:{clean.lower()}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            copy = dict(cached)
            copy["cached"] = True
            return copy

        sem = asyncio.Semaphore(10)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) SentinelLens-OSINT/2.0",
            "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
        }
        async with httpx.AsyncClient(timeout=4.5, headers=headers) as client:
            tasks = [self._probe_one(client, sem, p, clean) for p in PROBES]
            results = await asyncio.gather(*tasks)

        order = {"found": 0, "not_found": 1, "rate_limited": 2, "unknown": 3, "error": 4}
        results.sort(key=lambda r: (order.get(r["status"], 5), r["platform"]))

        found_count = sum(1 for r in results if r["status"] == "found")
        payload = {
            "username": clean,
            "valid_handle": True,
            "found_count": found_count,
            "checked_count": len(results),
            "results": results,
            "cached": False,
        }
        await self.cache.set(cache_key, payload, ttl_override=900)
        return payload

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if query_type != "username":
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="Applies to usernames/handles.",
            )

        scan = await self.scan_username(target)
        latency = round((time.perf_counter() - t0) * 1000, 2)
        return ProviderResult(
            provider_id=self.provider_id,
            name=self.name,
            tier=self.tier,
            status="active",
            cached=bool(scan.get("cached", False)),
            latency_ms=latency,
            message=f"{scan['found_count']}/{scan['checked_count']} public profiles matched",
            records=[r for r in scan["results"] if r["status"] == "found"],
            metadata=scan,
        )
