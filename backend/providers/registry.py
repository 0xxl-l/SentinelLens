from __future__ import annotations

import asyncio
import time
from typing import Any

from backend.app.config import settings
from backend.app.correlator import detect_query_type, normalize_search_query, run_correlated_search
from backend.app.db import IntelRepository
from backend.app.models import (
    CorrelatedIP,
    CorrelationGraph,
    DiscordUserProfile,
    GraphEdge,
    GraphNode,
    GraphNodeData,
    IPIntelResponse,
    PivotSummary,
    QueryType,
    SearchResponse,
)
from backend.app.snowflake import SnowflakeInfo
from .base import BaseProvider, ProviderResult, TTLCache
from .tier1_gravatar import GravatarProvider
from .tier1_ip import LiveIPProvider
from .tier1_local_db import LocalIndexedDBProvider
from .tier1_proxynova_comb import ProxyNovaCOMBProvider
from .tier1_snowflake import SnowflakeProvider
from .tier1_username_osint import UsernameOSINTProvider
from .tier1_xposedornot import XposedOrNotProvider
from .tier2_discord import DiscordBotLookupProvider
from .tier2_hibp import HIBPProvider
from .tier2_hudsonrock import HudsonRockProvider
from .tier2_leakcheck import LeakCheckProvider
from .tier2_snusbase import SnusbaseProvider


class ProviderRegistry:
    """
    Central registry orchestrating Tier 1 (zero-key) and Tier 2 (.env-driven) providers
    with Automatic Two-Stage Pivot Chaining.
    """

    def __init__(self, repo: IntelRepository) -> None:
        self.repo = repo
        self.cache = TTLCache(ttl_seconds=settings.geoip_cache_ttl_seconds, max_items=4096)
        self.local_db = LocalIndexedDBProvider(repo)
        self.snowflake = SnowflakeProvider()
        self.live_ip = LiveIPProvider(self.cache)
        self.username_osint = UsernameOSINTProvider(self.cache)
        self.xposedornot = XposedOrNotProvider(self.cache)
        self.proxynova_comb = ProxyNovaCOMBProvider(self.cache)
        self.gravatar = GravatarProvider(self.cache)
        self.hibp = HIBPProvider(self.cache)
        self.leakcheck = LeakCheckProvider(self.cache)
        self.snusbase = SnusbaseProvider(self.cache)
        self.hudsonrock = HudsonRockProvider(self.cache)
        self.discord_bot = DiscordBotLookupProvider(self.cache)

        self.all_providers: list[BaseProvider] = [
            self.snowflake,
            self.live_ip,
            self.username_osint,
            self.xposedornot,
            self.proxynova_comb,
            self.gravatar,
            self.local_db,
            self.discord_bot,
            self.hudsonrock,
            self.hibp,
            self.leakcheck,
            self.snusbase,
        ]

    async def _safe_call(
        self,
        provider: BaseProvider,
        coro: Any,
        timeout_sec: float = 10.0,
    ) -> ProviderResult:
        """Execute a provider coroutine with strict timeout and exception isolation."""
        t0 = time.perf_counter()
        try:
            return await asyncio.wait_for(coro, timeout=timeout_sec)
        except asyncio.TimeoutError:
            return ProviderResult(
                provider_id=provider.provider_id,
                name=provider.name,
                tier=provider.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"Timed out after {timeout_sec:.0f}s",
            )
        except Exception as exc:
            return ProviderResult(
                provider_id=provider.provider_id,
                name=provider.name,
                tier=provider.tier,
                status="error",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                message=f"Provider exception: {type(exc).__name__}",
            )

    def get_provider_catalog(self) -> list[dict[str, Any]]:
        catalog: list[dict[str, Any]] = []
        for p in self.all_providers:
            configured = p.is_configured()
            catalog.append(
                {
                    "provider_id": p.provider_id,
                    "name": p.name,
                    "tier": p.tier,
                    "supported_types": list(p.supported_types),
                    "configured": configured,
                    "status": "active" if configured else "not_configured",
                }
            )
        return catalog

    async def _query_pivoted_breach_provider(
        self,
        provider: BaseProvider,
        candidate_targets: list[tuple[str, str]],
    ) -> ProviderResult:
        """
        Query a Tier 2 breach provider against the highest-signal Stage 1 targets.
        Returns `not_configured` immediately if the provider has no API key,
        or merges hits across supported resolved targets (email, username, ip).
        """
        if not provider.is_configured():
            return await provider.query("", "email")

        supported_pairs: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for val, qtype in candidate_targets:
            clean = (val or "").strip()
            if not clean or not provider.supports(qtype):
                continue
            key = (clean.lower(), qtype)
            if key not in seen:
                seen.add(key)
                supported_pairs.append((clean, qtype))

        if not supported_pairs:
            return ProviderResult(
                provider_id=provider.provider_id,
                name=provider.name,
                tier=provider.tier,
                status="unsupported",
                message="No Stage 1 email, username, or IP resolved to pivot on.",
            )

        # Query up to 2 highest-priority targets (e.g. primary email + username)
        selected = supported_pairs[:2]
        sub_results = await asyncio.gather(
            *(provider.query(val, qtype) for val, qtype in selected)
        )

        # Merge results cleanly
        merged_records: list[dict[str, Any]] = []
        total_latency = 0.0
        any_active = False
        any_rate_limited = False
        any_cached = False
        messages: list[str] = []

        for (val, qtype), res in zip(selected, sub_results):
            total_latency = max(total_latency, res.latency_ms)
            if res.cached:
                any_cached = True
            if res.status == "active":
                any_active = True
                merged_records.extend(res.records)
                messages.append(f"[{qtype}:{val}] {res.message}")
            elif res.status == "rate_limited":
                any_rate_limited = True
                messages.append(f"[{qtype}:{val}] {res.message}")
            else:
                messages.append(f"[{qtype}:{val}] {res.message}")

        merged_meta: dict[str, Any] = {"pivoted_targets": [f"{qt}:{v}" for v, qt in selected]}
        for res in sub_results:
            if res.status == "active" and res.metadata:
                for k, v in res.metadata.items():
                    if k not in merged_meta and v is not None:
                        merged_meta[k] = v

        final_status = (
            "active"
            if any_active
            else ("rate_limited" if any_rate_limited else sub_results[0].status)
        )
        return ProviderResult(
            provider_id=provider.provider_id,
            name=provider.name,
            tier=provider.tier,
            status=final_status,
            cached=any_cached,
            latency_ms=round(total_latency, 2),
            message=" | ".join(messages),
            records=merged_records,
            metadata=merged_meta,
        )

    async def execute_pipelined_search(
        self,
        raw_query: str,
        requested_type: QueryType = "auto",
    ) -> SearchResponse:
        """
        Automatic Multi-Stage Pivot Chaining:
        - Stage 1 (Identity Resolution): Local 2-hop SQLite DB + Snowflake Decoder + Discord REST Lookup.
        - Stage 2 (Automatic Pivot): Extract resolved username/global_name, emails, and IPs from Stage 1,
          then concurrently run Username OSINT Scanner, Tier 2 Breach/Stealer APIs, and Live IP Intelligence.
        """
        cleaned = normalize_search_query(raw_query)
        detected = detect_query_type(cleaned, requested_type)

        # =====================================================================
        # STAGE 1: Identity Resolution (Local DB + Snowflake + Discord Bot API)
        # =====================================================================
        t_local0 = time.perf_counter()
        local_res = run_correlated_search(self.repo, cleaned, requested_type)
        local_latency = round((time.perf_counter() - t_local0) * 1000, 2)

        local_provider_res = ProviderResult(
            provider_id=self.local_db.provider_id,
            name=self.local_db.name,
            tier=self.local_db.tier,
            status="active",
            latency_ms=local_latency,
            message=f"{len(local_res.breaches)} breach rows · {len(local_res.username_history)} handle events",
            records=[b.model_dump() for b in local_res.breaches],
        )

        # Run Snowflake + Discord Bot Lookup concurrently in Stage 1
        stage1_discord_target = (
            cleaned
            if detected == "discord_id"
            else (local_res.profile.discord_id if local_res.profile else None)
        )

        snowflake_task = (
            self.snowflake.query(cleaned, "discord_id")
            if detected == "discord_id"
            else (
                self.snowflake.query(stage1_discord_target, "discord_id")
                if stage1_discord_target
                else asyncio.sleep(0, result=ProviderResult(
                    provider_id=self.snowflake.provider_id,
                    name=self.snowflake.name,
                    tier=1,
                    status="unsupported",
                    message="Applies to 17–20 digit Discord IDs.",
                ))
            )
        )

        discord_task = (
            self.discord_bot.query(stage1_discord_target, "discord_id")
            if stage1_discord_target
            else self.discord_bot.query("", "username")
        )

        snowflake_res, discord_res = await asyncio.gather(
            self._safe_call(self.snowflake, snowflake_task, timeout_sec=5.0),
            self._safe_call(self.discord_bot, discord_task, timeout_sec=8.0),
        )

        # Populate Snowflake metadata when reverse-resolved from username/email/IP
        if local_res.snowflake is None and snowflake_res.status == "active" and snowflake_res.metadata:
            try:
                local_res.snowflake = SnowflakeInfo(**snowflake_res.metadata)
            except Exception:
                pass

        # Enrich profile header with live Discord REST API v10 metadata if available
        live_discord_username: str | None = None
        live_discord_global: str | None = None
        if discord_res.status == "active" and discord_res.metadata:
            meta = discord_res.metadata
            live_discord_username = meta.get("username")
            live_discord_global = meta.get("global_name")
            if local_res.profile is None:
                local_res.profile = DiscordUserProfile(
                    discord_id=str(meta.get("id") or stage1_discord_target or cleaned)
                )
            local_res.profile.current_username = live_discord_username or local_res.profile.current_username
            local_res.profile.global_name = live_discord_global or local_res.profile.global_name
            local_res.profile.avatar_url = meta.get("avatar_url") or local_res.profile.avatar_url
            local_res.profile.banner_url = meta.get("banner_url")
            local_res.profile.banner_color = meta.get("banner_color")

        # Extract Stage 1 resolved identity attributes for Stage 2 pivoting
        local_username = (
            local_res.profile.current_username
            if local_res.profile and local_res.profile.current_username
            else None
        ) or (local_res.breaches[0].username if local_res.breaches else None)

        local_global = (
            local_res.profile.global_name
            if local_res.profile and local_res.profile.global_name
            else None
        )

        resolved_username = (
            cleaned if detected == "username" else (live_discord_username or local_username)
        )
        resolved_global_name = live_discord_global or local_global
        pivot_username_target = resolved_username or resolved_global_name

        stage1_emails = sorted(
            {
                *(b.email for b in local_res.breaches if b.email),
                *([cleaned] if detected == "email" else []),
            }
        )
        stage1_ips = sorted(
            {
                *(ip.ip_address for ip in local_res.correlated_ips if ip.ip_address),
                *([cleaned] if detected == "ip" else []),
            }
        )

        # =====================================================================
        # STAGE 2: Automatic Concurrent Pivot (OSINT + Breach APIs + IP Intel)
        # =====================================================================
        breach_candidate_targets: list[tuple[str, str]] = []
        for em in stage1_emails:
            breach_candidate_targets.append((em, "email"))
        if pivot_username_target:
            breach_candidate_targets.append((pivot_username_target, "username"))
        for ip_val in stage1_ips:
            breach_candidate_targets.append((ip_val, "ip"))

        # Launch Username OSINT + all live breach/stealer providers concurrently with per-provider timeouts
        if pivot_username_target:
            osint_coro = self._safe_call(self.username_osint, self.username_osint.query(pivot_username_target, "username"), timeout_sec=10.0)
        else:
            osint_coro = self._safe_call(self.username_osint, self.username_osint.query("", "discord_id"), timeout_sec=5.0)

        xon_coro = self._safe_call(self.xposedornot, self._query_pivoted_breach_provider(self.xposedornot, breach_candidate_targets), timeout_sec=10.0)
        comb_coro = self._safe_call(self.proxynova_comb, self._query_pivoted_breach_provider(self.proxynova_comb, breach_candidate_targets), timeout_sec=12.0)
        grav_coro = self._safe_call(self.gravatar, self._query_pivoted_breach_provider(self.gravatar, breach_candidate_targets), timeout_sec=8.0)
        hr_coro = self._safe_call(self.hudsonrock, self._query_pivoted_breach_provider(self.hudsonrock, breach_candidate_targets), timeout_sec=10.0)
        hibp_coro = self._safe_call(self.hibp, self._query_pivoted_breach_provider(self.hibp, breach_candidate_targets), timeout_sec=10.0)
        lc_coro = self._safe_call(self.leakcheck, self._query_pivoted_breach_provider(self.leakcheck, breach_candidate_targets), timeout_sec=10.0)
        sb_coro = self._safe_call(self.snusbase, self._query_pivoted_breach_provider(self.snusbase, breach_candidate_targets), timeout_sec=10.0)

        osint_res, xon_res, comb_res, grav_res, hr_res, hibp_res, lc_res, sb_res = await asyncio.gather(
            osint_coro, xon_coro, comb_coro, grav_coro, hr_coro, hibp_coro, lc_coro, sb_coro
        )

        # Feed emails discovered by ProxyNova COMB into XposedOrNot & Gravatar if Stage 1 had no email
        comb_emails = [
            rec["email"]
            for rec in comb_res.records
            if isinstance(rec.get("email"), str) and rec.get("email")
        ]
        unique_comb_emails: list[str] = []
        seen_ce: set[str] = set()
        for em in comb_emails:
            if em.lower() not in seen_ce:
                seen_ce.add(em.lower())
                unique_comb_emails.append(em)

        if not stage1_emails and unique_comb_emails:
            xon_res, grav_res = await asyncio.gather(
                self._safe_call(self.xposedornot, self.xposedornot.query(unique_comb_emails[0], "email"), timeout_sec=10.0),
                self._safe_call(self.gravatar, self.gravatar.query(unique_comb_emails[0], "email"), timeout_sec=8.0),
            )
            if xon_res.status == "active":
                xon_res.message = f"[comb-email:{unique_comb_emails[0]}] {xon_res.message}"

        # Enrich avatar with Gravatar if no Discord avatar was resolved
        if grav_res.status == "active" and grav_res.metadata:
            grav_avatar = grav_res.metadata.get("avatar_url")
            if not grav_avatar and isinstance(grav_res.metadata, dict):
                # Also check single-target metadata when wrapped by _query_pivoted_breach_provider
                pass
            if grav_avatar:
                if local_res.profile is None:
                    local_res.profile = DiscordUserProfile(
                        discord_id=stage1_discord_target or "",
                        current_username=pivot_username_target or (stage1_emails[0] if stage1_emails else cleaned),
                        global_name=grav_res.metadata.get("display_name"),
                        avatar_url=grav_avatar,
                    )
                elif not local_res.profile.avatar_url:
                    local_res.profile.avatar_url = grav_avatar
                    if not local_res.profile.global_name and grav_res.metadata.get("display_name"):
                        local_res.profile.global_name = grav_res.metadata.get("display_name")

        if pivot_username_target and detected != "username" and osint_res.status == "active":
            osint_res.message = f"Pivoted @{pivot_username_target} · {osint_res.message}"
            osint_res.metadata["pivoted_from"] = cleaned

        # Collect any additional IPs discovered in Stage 2 external breach results
        external_ips: dict[str, set[str]] = {}
        for ext_res in (hr_res, lc_res, sb_res):
            for rec in ext_res.records:
                ext_ip = (rec.get("ip_address") or "").strip() if isinstance(rec.get("ip_address"), str) else ""
                if ext_ip:
                    external_ips.setdefault(ext_ip, set()).add(str(rec.get("source") or ext_res.name))

        existing_ip_set = {c.ip_address for c in local_res.correlated_ips}
        if detected == "ip" and cleaned not in existing_ip_set:
            local_res.correlated_ips.insert(
                0,
                CorrelatedIP(
                    ip_address=cleaned,
                    hop=1,
                    occurrences=1,
                    sources=["Live IP + Shodan InternetDB"],
                    linked_emails=stage1_emails[:3],
                    linked_discord_ids=[stage1_discord_target] if stage1_discord_target else [],
                ),
            )
            existing_ip_set.add(cleaned)

        for ext_ip, ext_sources in external_ips.items():
            if ext_ip not in existing_ip_set:
                local_res.correlated_ips.append(
                    CorrelatedIP(
                        ip_address=ext_ip,
                        hop=2,
                        occurrences=1,
                        sources=sorted(ext_sources),
                        linked_emails=(stage1_emails or unique_comb_emails)[:3],
                        linked_discord_ids=[stage1_discord_target] if stage1_discord_target else [],
                    )
                )

        all_ips_to_enrich = sorted(
            {
                *stage1_ips,
                *external_ips.keys(),
            }
        )[:12]

        # Enrich all discovered IPs concurrently via LiveIPProvider with per-IP timeouts
        t_ip0 = time.perf_counter()
        if all_ips_to_enrich:
            async def _safe_ip_lookup(ip_val: str) -> dict[str, Any]:
                try:
                    return await asyncio.wait_for(self.live_ip.lookup(ip_val), timeout=8.0)
                except Exception:
                    return {"ip_address": ip_val, "status": "lookup_unavailable", "provider": "ip-api.com"}

            enriched_list = list(await asyncio.gather(*(_safe_ip_lookup(ip) for ip in all_ips_to_enrich)))
            ip_latency = round((time.perf_counter() - t_ip0) * 1000, 2)
            ip_enrichment_map: dict[str, IPIntelResponse] = {}
            for ip_str, data in zip(all_ips_to_enrich, enriched_list):
                ip_enrichment_map[ip_str] = IPIntelResponse(**data)

            local_res.ip_enrichment = ip_enrichment_map
            ip_provider_res = ProviderResult(
                provider_id=self.live_ip.provider_id,
                name=self.live_ip.name,
                tier=self.live_ip.tier,
                status="active",
                cached=all(d.get("cached", False) for d in enriched_list),
                latency_ms=ip_latency,
                message=f"Enriched {len(all_ips_to_enrich)} correlated IP(s) from Stage 1/2",
                records=enriched_list,
                metadata={"enriched_ips": all_ips_to_enrich},
            )
        else:
            ip_provider_res = ProviderResult(
                provider_id=self.live_ip.provider_id,
                name=self.live_ip.name,
                tier=self.live_ip.tier,
                status="unsupported",
                message="No IP addresses discovered in Stage 1 or Stage 2 to enrich.",
            )

        # Feed live external breach hits and COMB-discovered emails into Correlation Graph
        _augment_graph_with_live_hits(
            graph=local_res.graph,
            root_type=detected,
            root_value=cleaned,
            resolved_username=pivot_username_target,
            live_providers=[comb_res, xon_res, lc_res, hr_res],
        )

        local_res.provider_results = [
            local_provider_res,
            snowflake_res,
            discord_res,
            osint_res,
            ip_provider_res,
            comb_res,
            xon_res,
            lc_res,
            grav_res,
            hr_res,
            hibp_res,
            sb_res,
        ]

        all_discovered_emails = sorted({*stage1_emails, *unique_comb_emails[:15]})
        local_res.pivot_summary = PivotSummary(
            stage1_discord_id=stage1_discord_target,
            stage1_username=resolved_username,
            stage1_global_name=resolved_global_name,
            stage1_emails=all_discovered_emails,
            stage1_ips=stage1_ips,
            stage2_username_target=pivot_username_target,
            stage2_breach_targets=[f"{qt}:{v}" for v, qt in breach_candidate_targets[:4]],
            stage2_ips_enriched=all_ips_to_enrich,
        )

        return local_res


def _augment_graph_with_live_hits(
    *,
    graph: CorrelationGraph,
    root_type: str,
    root_value: str,
    resolved_username: str | None,
    live_providers: list[ProviderResult],
) -> None:
    """Merge live external breach sources & COMB-discovered emails into CorrelationGraph."""
    existing_nodes = {n.id: n for n in graph.nodes}
    existing_edges = {e.id: e for e in graph.edges}

    def ensure_node(entity_type: str, value: str, hop: int = 2, meta: str | None = None) -> str:
        clean = value.strip()
        norm = clean.lower() if entity_type in ("email", "username", "source") else clean
        nid = f"{entity_type}:{norm}"
        if nid not in existing_nodes:
            node = GraphNode(
                id=nid,
                type="intelNode",
                data=GraphNodeData(
                    label=clean,
                    entity_type=entity_type,  # type: ignore[arg-type]
                    value=clean,
                    hop=hop,
                    meta=meta,
                ),
            )
            existing_nodes[nid] = node
            graph.nodes.append(node)
        return nid

    def ensure_edge(src: str, dst: str, label: str, hop: int = 2) -> None:
        if src == dst:
            return
        eid = f"{src}->{dst}:{label}"
        if eid not in existing_edges:
            edge = GraphEdge(id=eid, source=src, target=dst, label=label, hop=hop)
            existing_edges[eid] = edge
            graph.edges.append(edge)

    root_norm = root_value.strip().lower() if root_type in ("email", "username", "source") else root_value.strip()
    root_id = f"{root_type}:{root_norm}"
    anchor_id = root_id if root_id in existing_nodes else ensure_node(root_type, root_value, hop=0, meta="Search Root")

    if resolved_username and root_type != "username":
        u_id = ensure_node("username", resolved_username, hop=1, meta="Resolved Handle")
        ensure_edge(anchor_id, u_id, "active_handle", hop=1)
        anchor_id = u_id

    added_emails = 0
    added_sources = 0

    for prov in live_providers:
        if not prov.records:
            continue
        for rec in prov.records:
            rec_email = (rec.get("email") or "").strip() if isinstance(rec.get("email"), str) else ""
            rec_user = (rec.get("username") or "").strip() if isinstance(rec.get("username"), str) else ""
            rec_src = (rec.get("source") or prov.name).strip()

            email_node = None
            if rec_email and (f"email:{rec_email.lower()}" in existing_nodes or added_emails < 15):
                if f"email:{rec_email.lower()}" not in existing_nodes:
                    added_emails += 1
                email_node = ensure_node("email", rec_email, hop=2, meta=f"Via {prov.name}")
                ensure_edge(anchor_id, email_node, "comb_email" if prov.provider_id == "proxynova_comb" else "linked_email", hop=2)

            src_target = email_node or (ensure_node("username", rec_user, hop=2) if rec_user else anchor_id)
            if rec_src and (f"source:{rec_src.lower()}" in existing_nodes or added_sources < 15):
                if f"source:{rec_src.lower()}" not in existing_nodes:
                    added_sources += 1
                src_node = ensure_node(
                    "source",
                    rec_src,
                    hop=2,
                    meta=str(rec.get("leaked_at") or prov.name),
                )
                ensure_edge(src_target, src_node, "exposed_in", hop=2)
