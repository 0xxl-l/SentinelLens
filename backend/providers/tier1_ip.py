from __future__ import annotations

import asyncio
import ipaddress
import time
from typing import Any

import httpx

from backend.app.config import settings
from .base import BaseProvider, ProviderResult, TTLCache


_TEST_NET_METADATA: dict[str, dict[str, Any]] = {
    "192.0.2.": {
        "country": "United States",
        "country_code": "US",
        "region": "Virginia",
        "city": "Ashburn",
        "isp": "TEST-NET-1 Fiber Backbone (RFC 5737)",
        "org": "RFC 5737 Demo ASN",
        "asn": "AS64512 TEST-NET-1",
        "timezone": "America/New_York",
        "proxy": False,
        "hosting": True,
        "mobile": False,
    },
    "198.51.100.": {
        "country": "Germany",
        "country_code": "DE",
        "region": "Hesse",
        "city": "Frankfurt am Main",
        "isp": "TEST-NET-2 Cloud Transit (RFC 5737)",
        "org": "RFC 5737 Demo ASN",
        "asn": "AS64513 TEST-NET-2",
        "timezone": "Europe/Berlin",
        "proxy": True,
        "hosting": True,
        "mobile": False,
    },
    "203.0.113.": {
        "country": "Netherlands",
        "country_code": "NL",
        "region": "North Holland",
        "city": "Amsterdam",
        "isp": "TEST-NET-3 Egress Node (RFC 5737)",
        "org": "RFC 5737 Demo ASN",
        "asn": "AS64514 TEST-NET-3",
        "timezone": "Europe/Amsterdam",
        "proxy": True,
        "hosting": False,
        "mobile": False,
    },
}


class LiveIPProvider(BaseProvider):
    """
    Live IP Intelligence via ip-api.com (with ipwho.is fallback) + Shodan InternetDB
    (`https://internetdb.shodan.io/{ip}` for open ports, hostnames, tags, and CVEs)
    with in-memory TTL caching.
    """

    provider_id = "live_ip_intel"
    name = "Live IP + Shodan InternetDB"
    tier = 1
    supported_types = ("ip",)

    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache

    async def _fetch_shodan_internetdb(self, ip_str: str) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                r = await client.get(
                    f"https://internetdb.shodan.io/{ip_str}",
                    headers={"Accept": "application/json", "User-Agent": "SentinelLens-OSINT/2.0"},
                )
            if r.status_code == 200:
                data = r.json()
                return {
                    "ports": [int(p) for p in (data.get("ports") or []) if isinstance(p, int)],
                    "hostnames": [str(h) for h in (data.get("hostnames") or []) if h],
                    "vulns": [str(v) for v in (data.get("vulns") or []) if v],
                    "tags": [str(t) for t in (data.get("tags") or []) if t],
                }
        except Exception:
            pass
        return {"ports": [], "hostnames": [], "vulns": [], "tags": []}

    async def _fetch_geoip(self, ip_str: str) -> dict[str, Any]:
        ip_api_url = (
            f"http://ip-api.com/json/{ip_str}"
            "?fields=status,message,country,countryCode,regionName,city,isp,org,as,timezone,proxy,hosting,mobile"
        )
        try:
            async with httpx.AsyncClient(timeout=4.5) as client:
                r = await client.get(ip_api_url, headers={"User-Agent": "SentinelLens-OSINT/2.0"})
                if r.status_code == 200:
                    data = r.json()
                    if data.get("status") == "success":
                        return {
                            "ip_address": ip_str,
                            "status": "success",
                            "country": data.get("country"),
                            "country_code": data.get("countryCode"),
                            "region": data.get("regionName"),
                            "city": data.get("city"),
                            "isp": data.get("isp"),
                            "org": data.get("org"),
                            "asn": data.get("as"),
                            "timezone": data.get("timezone"),
                            "proxy": bool(data.get("proxy", False)),
                            "hosting": bool(data.get("hosting", False)),
                            "mobile": bool(data.get("mobile", False)),
                            "is_private_or_reserved": False,
                            "cached": False,
                            "provider": "ip-api.com + Shodan InternetDB",
                        }
        except Exception:
            pass

        try:
            async with httpx.AsyncClient(timeout=4.5) as client:
                r = await client.get(f"https://ipwho.is/{ip_str}", headers={"User-Agent": "SentinelLens-OSINT/2.0"})
                if r.status_code == 200:
                    data = r.json()
                    if data.get("success") is True:
                        conn = data.get("connection") or {}
                        tz = data.get("timezone") or {}
                        asn_num = conn.get("asn")
                        asn_str = f"AS{asn_num} {conn.get('org') or ''}".strip() if asn_num else None
                        return {
                            "ip_address": ip_str,
                            "status": "success",
                            "country": data.get("country"),
                            "country_code": data.get("country_code"),
                            "region": data.get("region"),
                            "city": data.get("city"),
                            "isp": conn.get("isp"),
                            "org": conn.get("org"),
                            "asn": asn_str,
                            "timezone": tz.get("id") if isinstance(tz, dict) else None,
                            "proxy": None,
                            "hosting": None,
                            "mobile": None,
                            "is_private_or_reserved": False,
                            "cached": False,
                            "provider": "ipwho.is + Shodan InternetDB",
                        }
        except Exception:
            pass

        return {
            "ip_address": ip_str,
            "status": "lookup_unavailable",
            "provider": "ip-api.com",
            "cached": False,
        }

    async def lookup(self, ip_address: str) -> dict[str, Any]:
        ip_str = ip_address.strip()
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError:
            return {
                "ip_address": ip_str,
                "status": "invalid",
                "provider": "validator",
                "ports": [],
                "hostnames": [],
                "vulns": [],
                "tags": [],
            }

        cache_key = f"ip_v2:{ip_str}"
        cached = await self.cache.get(cache_key)
        if cached is not None:
            copy = dict(cached)
            copy["cached"] = True
            return copy

        for prefix, meta in _TEST_NET_METADATA.items():
            if ip_str.startswith(prefix):
                payload = {
                    "ip_address": ip_str,
                    "status": "success",
                    "is_private_or_reserved": True,
                    "cached": False,
                    "provider": "synthetic-rfc5737",
                    "ports": [],
                    "hostnames": [],
                    "vulns": [],
                    "tags": [],
                    **meta,
                }
                await self.cache.set(cache_key, payload)
                return payload

        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved or ip_obj.is_link_local:
            payload = {
                "ip_address": ip_str,
                "status": "reserved",
                "country": "Private / Reserved Network",
                "isp": "RFC 1918 / Local Subnet",
                "asn": "N/A",
                "proxy": False,
                "hosting": False,
                "mobile": False,
                "ports": [],
                "hostnames": [],
                "vulns": [],
                "tags": [],
                "is_private_or_reserved": True,
                "cached": False,
                "provider": "local-cidr",
            }
            await self.cache.set(cache_key, payload)
            return payload

        if not settings.enable_external_geoip:
            return {
                "ip_address": ip_str,
                "status": "offline",
                "provider": "disabled",
                "cached": False,
                "ports": [],
                "hostnames": [],
                "vulns": [],
                "tags": [],
            }

        geo_data, shodan_data = await asyncio.gather(
            self._fetch_geoip(ip_str),
            self._fetch_shodan_internetdb(ip_str),
        )
        payload = {**geo_data, **shodan_data}
        if payload.get("status") == "success" or shodan_data["ports"] or shodan_data["hostnames"]:
            if payload.get("status") != "success" and (shodan_data["ports"] or shodan_data["hostnames"]):
                payload["status"] = "success"
            await self.cache.set(cache_key, payload)
        return payload

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if query_type != "ip":
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="Applies to IPv4/IPv6 addresses.",
            )

        data = await self.lookup(target)
        latency = round((time.perf_counter() - t0) * 1000, 2)
        ok = data.get("status") in ("success", "reserved")
        ports = data.get("ports") or []
        port_note = f" · {len(ports)} open port(s)" if ports else ""
        return ProviderResult(
            provider_id=self.provider_id,
            name=self.name,
            tier=self.tier,
            status="active" if ok else "error",
            cached=bool(data.get("cached", False)),
            latency_ms=latency,
            message=f"{data.get('country') or data.get('status')} · {data.get('asn') or 'N/A'}{port_note}",
            metadata=data,
        )
