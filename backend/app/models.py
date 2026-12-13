from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

from .snowflake import SnowflakeInfo
from backend.providers.base import ProviderResult


QueryType = Literal["auto", "discord_id", "email", "username", "ip"]
DetectedQueryType = Literal["discord_id", "email", "username", "ip"]


class StatsResponse(BaseModel):
    total_breaches: int
    tracked_users: int
    unique_ips: int
    unique_emails: int
    username_history_count: int
    indexed_messages_count: int
    breach_sources_count: int
    last_sync: Optional[str] = None
    sample_queries: list[dict[str, str]] = Field(default_factory=list)


class DiscordUserProfile(BaseModel):
    discord_id: str
    current_username: Optional[str] = None
    global_name: Optional[str] = None
    avatar_url: Optional[str] = None
    banner_url: Optional[str] = None
    banner_color: Optional[str] = None
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None


class UsernameHistoryEntry(BaseModel):
    id: int
    discord_id: str
    old_username: Optional[str] = None
    new_username: str
    changed_at: str


class IndexedMessageEntry(BaseModel):
    id: int
    message_id: str
    discord_id: str
    guild_id: Optional[str] = None
    channel_id: Optional[str] = None
    content: str
    created_at: str


class BreachRecord(BaseModel):
    id: int
    discord_id: Optional[str] = None
    email: Optional[str] = None
    username: Optional[str] = None
    ip_address: Optional[str] = None
    password_hash: Optional[str] = None
    source: str
    leaked_at: Optional[str] = None
    hop: int = 1


class GraphNodeData(BaseModel):
    label: str
    entity_type: Literal["discord_id", "username", "email", "ip", "source"]
    value: str
    hop: int = 1
    meta: Optional[str] = None


class GraphNode(BaseModel):
    id: str
    type: str = "intelNode"
    data: GraphNodeData


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str
    hop: int = 1


class CorrelationGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class CorrelatedIP(BaseModel):
    ip_address: str
    hop: int
    occurrences: int
    sources: list[str]
    linked_emails: list[str]
    linked_discord_ids: list[str]


class ExposureSummary(BaseModel):
    score: int
    level: Literal["clean", "low", "moderate", "high", "critical"]
    breach_count: int
    unique_sources: int
    exposed_emails: int
    exposed_ips: int
    has_password_hashes: bool
    secondary_accounts_linked: int


class ProviderCatalogItem(BaseModel):
    provider_id: str
    name: str
    tier: Literal[1, 2]
    supported_types: list[str]
    configured: bool
    status: str


class PivotSummary(BaseModel):
    stage1_discord_id: Optional[str] = None
    stage1_username: Optional[str] = None
    stage1_global_name: Optional[str] = None
    stage1_emails: list[str] = Field(default_factory=list)
    stage1_ips: list[str] = Field(default_factory=list)
    stage2_username_target: Optional[str] = None
    stage2_breach_targets: list[str] = Field(default_factory=list)
    stage2_ips_enriched: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    detected_type: DetectedQueryType
    snowflake: Optional[SnowflakeInfo] = None
    profile: Optional[DiscordUserProfile] = None
    related_profiles: list[DiscordUserProfile] = Field(default_factory=list)
    username_history: list[UsernameHistoryEntry] = Field(default_factory=list)
    indexed_messages: list[IndexedMessageEntry] = Field(default_factory=list)
    breaches: list[BreachRecord] = Field(default_factory=list)
    correlated_ips: list[CorrelatedIP] = Field(default_factory=list)
    ip_enrichment: dict[str, "IPIntelResponse"] = Field(default_factory=dict)
    exposure: ExposureSummary
    graph: CorrelationGraph
    provider_results: list[ProviderResult] = Field(default_factory=list)
    pivot_summary: Optional[PivotSummary] = None


class IngestResponse(BaseModel):
    filename: str
    source: str
    rows_processed: int
    rows_inserted: int
    rows_deduplicated: int
    duration_ms: float


class IPIntelResponse(BaseModel):
    ip_address: str
    status: str
    country: Optional[str] = None
    country_code: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None
    isp: Optional[str] = None
    org: Optional[str] = None
    asn: Optional[str] = None
    timezone: Optional[str] = None
    proxy: Optional[bool] = None
    hosting: Optional[bool] = None
    mobile: Optional[bool] = None
    ports: list[int] = Field(default_factory=list)
    hostnames: list[str] = Field(default_factory=list)
    vulns: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    is_private_or_reserved: bool = False
    cached: bool = False
    provider: str = "ip-api.com"


class CollectorStatusResponse(BaseModel):
    status: Literal["online", "idle", "offline", "unconfigured"]
    bot_tag: Optional[str] = None
    guilds_count: int = 0
    events_buffered: int = 0
    events_written: int = 0
    last_heartbeat: Optional[str] = None
    storage_engine: str = "SQLite (WAL Mode)"


SearchResponse.model_rebuild()
