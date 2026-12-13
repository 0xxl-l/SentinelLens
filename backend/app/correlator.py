from __future__ import annotations

import ipaddress
import re
from collections import defaultdict
from typing import Optional

from .db import IntelRepository
from .models import (
    BreachRecord,
    CorrelatedIP,
    CorrelationGraph,
    DetectedQueryType,
    DiscordUserProfile,
    ExposureSummary,
    GraphEdge,
    GraphNode,
    GraphNodeData,
    QueryType,
    SearchResponse,
)
from .snowflake import decode_snowflake, is_valid_discord_id


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MENTION_RE = re.compile(r"^<@!?(\d{17,20})>$")


def normalize_search_query(query: str) -> str:
    """Normalize whitespace, Discord <@id> mentions, and leading @ handles."""
    q = query.strip()
    mention = MENTION_RE.match(q)
    if mention:
        return mention.group(1)
    if q.startswith("@"):
        q = q.lstrip("@").strip()
    return q


def detect_query_type(query: str, requested_type: QueryType = "auto") -> DetectedQueryType:
    if requested_type != "auto":
        return requested_type

    q = normalize_search_query(query)
    if is_valid_discord_id(q):
        return "discord_id"
    if EMAIL_RE.match(q):
        return "email"
    try:
        ipaddress.ip_address(q)
        return "ip"
    except ValueError:
        pass
    return "username"


def _compute_exposure(
    breaches: list[BreachRecord],
    secondary_discord_ids: set[str],
) -> ExposureSummary:
    if not breaches:
        return ExposureSummary(
            score=0,
            level="clean",
            breach_count=0,
            unique_sources=0,
            exposed_emails=0,
            exposed_ips=0,
            has_password_hashes=False,
            secondary_accounts_linked=len(secondary_discord_ids),
        )

    sources = {b.source for b in breaches if b.source}
    emails = {b.email.lower() for b in breaches if b.email}
    ips = {b.ip_address for b in breaches if b.ip_address}
    has_hashes = any(bool(b.password_hash) for b in breaches)

    score = min(
        100,
        len(sources) * 18
        + len(emails) * 10
        + len(ips) * 8
        + (20 if has_hashes else 0)
        + len(secondary_discord_ids) * 10,
    )

    if score == 0:
        level = "clean"
    elif score < 25:
        level = "low"
    elif score < 55:
        level = "moderate"
    elif score < 80:
        level = "high"
    else:
        level = "critical"

    return ExposureSummary(
        score=score,
        level=level,
        breach_count=len(breaches),
        unique_sources=len(sources),
        exposed_emails=len(emails),
        exposed_ips=len(ips),
        has_password_hashes=has_hashes,
        secondary_accounts_linked=len(secondary_discord_ids),
    )


def _build_correlation_graph(
    *,
    root_type: DetectedQueryType,
    root_value: str,
    breaches: list[BreachRecord],
    profiles: list[DiscordUserProfile],
    username_history_usernames: list[tuple[str, str]],
) -> CorrelationGraph:
    nodes_map: dict[str, GraphNode] = {}
    edges_map: dict[str, GraphEdge] = {}

    def add_node(
        entity_type: str,
        value: str,
        label: Optional[str] = None,
        hop: int = 1,
        meta: Optional[str] = None,
    ) -> str:
        clean = value.strip()
        norm = clean.lower() if entity_type in ("email", "username", "source") else clean
        node_id = f"{entity_type}:{norm}"
        if node_id not in nodes_map:
            nodes_map[node_id] = GraphNode(
                id=node_id,
                type="intelNode",
                data=GraphNodeData(
                    label=label or clean,
                    entity_type=entity_type,  # type: ignore[arg-type]
                    value=clean,
                    hop=hop,
                    meta=meta,
                ),
            )
        else:
            if hop < nodes_map[node_id].data.hop:
                nodes_map[node_id].data.hop = hop
        return node_id

    def add_edge(source_id: str, target_id: str, label: str, hop: int = 1) -> None:
        if source_id == target_id:
            return
        edge_id = f"{source_id}->{target_id}:{label}"
        if edge_id not in edges_map:
            edges_map[edge_id] = GraphEdge(
                id=edge_id,
                source=source_id,
                target=target_id,
                label=label,
                hop=hop,
            )

    # Seed root node
    add_node(root_type, root_value, hop=0, meta="Search Root")

    # Add tracked Discord profiles & username history links
    for p in profiles:
        d_node = add_node(
            "discord_id",
            p.discord_id,
            label=p.discord_id,
            hop=0 if (root_type == "discord_id" and p.discord_id == root_value) else 1,
            meta=p.current_username or p.global_name,
        )
        if p.current_username:
            u_node = add_node("username", p.current_username, hop=1, meta="Current Handle")
            add_edge(d_node, u_node, "active_handle", hop=1)

    for did, uname in username_history_usernames:
        if did and uname:
            d_node = add_node("discord_id", did, hop=1)
            u_node = add_node("username", uname, hop=1, meta="Historical Handle")
            add_edge(d_node, u_node, "used_handle", hop=1)

    # Add breach correlation links: Discord ID -> Username -> Email -> IP -> Source
    for b in breaches:
        d_node = add_node("discord_id", b.discord_id, hop=b.hop) if b.discord_id else None
        u_node = add_node("username", b.username, hop=b.hop) if b.username else None
        e_node = add_node("email", b.email, hop=b.hop) if b.email else None
        i_node = add_node("ip", b.ip_address, hop=b.hop) if b.ip_address else None
        s_node = add_node("source", b.source, hop=b.hop, meta=b.leaked_at) if b.source else None

        if d_node and u_node:
            add_edge(d_node, u_node, "alias", hop=b.hop)
        if d_node and e_node:
            add_edge(d_node, e_node, "linked_email", hop=b.hop)
        elif u_node and e_node:
            add_edge(u_node, e_node, "linked_email", hop=b.hop)

        if e_node and i_node:
            add_edge(e_node, i_node, "observed_ip", hop=b.hop)
        elif d_node and i_node:
            add_edge(d_node, i_node, "observed_ip", hop=b.hop)
        elif u_node and i_node:
            add_edge(u_node, i_node, "observed_ip", hop=b.hop)

        # Link breach source to the primary anchor present on the row
        anchor = e_node or d_node or u_node or i_node
        if anchor and s_node:
            add_edge(anchor, s_node, "exposed_in", hop=b.hop)
        if i_node and s_node and anchor != i_node:
            add_edge(i_node, s_node, "logged_in", hop=b.hop)

    return CorrelationGraph(
        nodes=list(nodes_map.values()),
        edges=list(edges_map.values()),
    )


def run_correlated_search(
    repo: IntelRepository,
    query: str,
    requested_type: QueryType = "auto",
) -> SearchResponse:
    q = normalize_search_query(query)
    detected_type = detect_query_type(q, requested_type)

    snowflake = decode_snowflake(q) if detected_type == "discord_id" else None

    primary_discord_ids: set[str] = set()
    hop1_breaches: list[BreachRecord] = []

    if detected_type == "discord_id":
        primary_discord_ids.add(q)
        hop1_breaches = repo.query_breaches(discord_ids=[q])
    elif detected_type == "email":
        hop1_breaches = repo.query_breaches(emails=[q])
        for b in hop1_breaches:
            if b.discord_id:
                primary_discord_ids.add(b.discord_id)
    elif detected_type == "ip":
        hop1_breaches = repo.query_breaches(ips=[q])
        for b in hop1_breaches:
            if b.discord_id:
                primary_discord_ids.add(b.discord_id)
    else:  # username
        uname_variants = [q]
        if "#" in q:
            base = q.split("#", 1)[0].strip()
            if base and base.lower() != q.lower():
                uname_variants.append(base)
        matched_users = repo.find_users_by_username(q)
        for u in matched_users:
            primary_discord_ids.add(u.discord_id)
        hop1_breaches = repo.query_breaches(
            discord_ids=primary_discord_ids if primary_discord_ids else None,
            usernames=uname_variants,
        )
        for b in hop1_breaches:
            if b.discord_id:
                primary_discord_ids.add(b.discord_id)

    for b in hop1_breaches:
        b.hop = 1

    hop1_ids = {b.id for b in hop1_breaches}

    # Hop 2: Extract discovered emails, IPs, and Discord IDs from Hop 1 to uncover secondary hops
    seed_emails = {b.email.lower() for b in hop1_breaches if b.email}
    seed_ips = {b.ip_address for b in hop1_breaches if b.ip_address}
    seed_discord_ids = set(primary_discord_ids) | {b.discord_id for b in hop1_breaches if b.discord_id}

    if detected_type == "email":
        seed_emails.add(q.lower())
    elif detected_type == "ip":
        seed_ips.add(q)

    hop2_candidates = repo.query_breaches(
        discord_ids=seed_discord_ids if seed_discord_ids else None,
        emails=seed_emails if seed_emails else None,
        ips=seed_ips if seed_ips else None,
    )

    all_breaches: list[BreachRecord] = list(hop1_breaches)
    for b in hop2_candidates:
        if b.id not in hop1_ids:
            b.hop = 2
            all_breaches.append(b)

    # Collect all Discord IDs seen across Hop 1 & Hop 2
    all_discord_ids = set(seed_discord_ids)
    for b in all_breaches:
        if b.discord_id:
            all_discord_ids.add(b.discord_id)

    profiles = repo.get_users_by_ids(all_discord_ids)
    primary_profile: Optional[DiscordUserProfile] = None
    related_profiles: list[DiscordUserProfile] = []

    if detected_type == "discord_id":
        for p in profiles:
            if p.discord_id == q:
                primary_profile = p
            else:
                related_profiles.append(p)
        if primary_profile is None and snowflake is not None:
            # Synthesize minimal profile card if Snowflake is valid even before DB tracking
            primary_profile = DiscordUserProfile(
                discord_id=q,
                current_username=next((b.username for b in all_breaches if b.discord_id == q and b.username), None),
            )
    elif profiles:
        primary_profile = profiles[0]
        related_profiles = profiles[1:]
        if snowflake is None and is_valid_discord_id(primary_profile.discord_id):
            snowflake = decode_snowflake(primary_profile.discord_id)

    username_history = repo.get_username_history(all_discord_ids)
    indexed_messages = repo.get_messages(all_discord_ids, limit=100)

    # Aggregate Correlated IPs
    ip_buckets: dict[str, dict] = defaultdict(
        lambda: {
            "min_hop": 2,
            "occurrences": 0,
            "sources": set(),
            "emails": set(),
            "discord_ids": set(),
        }
    )
    for b in all_breaches:
        if not b.ip_address:
            continue
        bucket = ip_buckets[b.ip_address]
        bucket["min_hop"] = min(bucket["min_hop"], b.hop)
        bucket["occurrences"] += 1
        if b.source:
            bucket["sources"].add(b.source)
        if b.email:
            bucket["emails"].add(b.email)
        if b.discord_id:
            bucket["discord_ids"].add(b.discord_id)

    correlated_ips = [
        CorrelatedIP(
            ip_address=ip,
            hop=data["min_hop"],
            occurrences=data["occurrences"],
            sources=sorted(data["sources"]),
            linked_emails=sorted(data["emails"]),
            linked_discord_ids=sorted(data["discord_ids"]),
        )
        for ip, data in sorted(
            ip_buckets.items(),
            key=lambda item: (item[1]["min_hop"], -item[1]["occurrences"], item[0]),
        )
    ]

    secondary_ids = {
        did for did in all_discord_ids
        if not (detected_type == "discord_id" and did == q) and did not in primary_discord_ids
    }
    exposure = _compute_exposure(all_breaches, secondary_ids)

    history_pairs: list[tuple[str, str]] = []
    for h in username_history:
        if h.old_username:
            history_pairs.append((h.discord_id, h.old_username))
        history_pairs.append((h.discord_id, h.new_username))

    graph = _build_correlation_graph(
        root_type=detected_type,
        root_value=q,
        breaches=all_breaches,
        profiles=profiles,
        username_history_usernames=history_pairs,
    )

    return SearchResponse(
        query=q,
        detected_type=detected_type,
        snowflake=snowflake,
        profile=primary_profile,
        related_profiles=related_profiles,
        username_history=username_history,
        indexed_messages=indexed_messages,
        breaches=all_breaches,
        correlated_ips=correlated_ips,
        exposure=exposure,
        graph=graph,
    )
