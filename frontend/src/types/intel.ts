export type QueryType = "auto" | "discord_id" | "email" | "username" | "ip";
export type DetectedQueryType = "discord_id" | "email" | "username" | "ip";
export type ProviderStatus = "active" | "not_configured" | "rate_limited" | "error" | "unsupported";

export interface SampleQuery {
  label: string;
  query: string;
  type: DetectedQueryType;
}

export interface StatsResponse {
  total_breaches: number;
  tracked_users: number;
  unique_ips: number;
  unique_emails: number;
  username_history_count: number;
  indexed_messages_count: number;
  breach_sources_count: number;
  last_sync: string | null;
  sample_queries: SampleQuery[];
}

export interface SnowflakeInfo {
  id: string;
  valid: boolean;
  timestamp_ms: number;
  created_at_utc: string;
  relative_age: string;
  worker_id: number;
  process_id: number;
  increment: number;
}

export interface DiscordUserProfile {
  discord_id: string;
  current_username: string | null;
  global_name: string | null;
  avatar_url: string | null;
  banner_url?: string | null;
  banner_color?: string | null;
  first_seen: string | null;
  last_seen: string | null;
}

export interface UsernameHistoryEntry {
  id: number;
  discord_id: string;
  old_username: string | null;
  new_username: string;
  changed_at: string;
}

export interface IndexedMessageEntry {
  id: number;
  message_id: string;
  discord_id: string;
  guild_id: string | null;
  channel_id: string | null;
  content: string;
  created_at: string;
}

export interface BreachRecord {
  id: number;
  discord_id: string | null;
  email: string | null;
  username: string | null;
  ip_address: string | null;
  password_hash: string | null;
  source: string;
  leaked_at: string | null;
  hop: number;
}

export interface CorrelatedIP {
  ip_address: string;
  hop: number;
  occurrences: number;
  sources: string[];
  linked_emails: string[];
  linked_discord_ids: string[];
}

export interface ExposureSummary {
  score: number;
  level: "clean" | "low" | "moderate" | "high" | "critical";
  breach_count: number;
  unique_sources: number;
  exposed_emails: number;
  exposed_ips: number;
  has_password_hashes: boolean;
  secondary_accounts_linked: number;
}

export interface GraphNodeData extends Record<string, unknown> {
  label: string;
  entity_type: "discord_id" | "username" | "email" | "ip" | "source";
  value: string;
  hop: number;
  meta: string | null;
}

export interface GraphNode {
  id: string;
  type: string;
  data: GraphNodeData;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  hop: number;
}

export interface CorrelationGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface ProviderResult {
  provider_id: string;
  name: string;
  tier: 1 | 2;
  status: ProviderStatus;
  cached: boolean;
  latency_ms: number;
  message: string | null;
  records: Record<string, unknown>[];
  metadata: Record<string, unknown>;
}

export interface ProviderCatalogItem {
  provider_id: string;
  name: string;
  tier: 1 | 2;
  supported_types: string[];
  configured: boolean;
  status: string;
}

export interface UsernameOsintProbe {
  platform: string;
  category: string;
  status: "found" | "not_found" | "rate_limited" | "unknown" | "error";
  http_status: number | null;
  url: string;
  latency_ms: number;
}

export interface PivotSummary {
  stage1_discord_id: string | null;
  stage1_username: string | null;
  stage1_global_name: string | null;
  stage1_emails: string[];
  stage1_ips: string[];
  stage2_username_target: string | null;
  stage2_breach_targets: string[];
  stage2_ips_enriched: string[];
}

export interface SearchResponse {
  query: string;
  detected_type: DetectedQueryType;
  snowflake: SnowflakeInfo | null;
  profile: DiscordUserProfile | null;
  related_profiles: DiscordUserProfile[];
  username_history: UsernameHistoryEntry[];
  indexed_messages: IndexedMessageEntry[];
  breaches: BreachRecord[];
  correlated_ips: CorrelatedIP[];
  ip_enrichment?: Record<string, IPIntelResponse>;
  exposure: ExposureSummary;
  graph: CorrelationGraph;
  provider_results: ProviderResult[];
  pivot_summary?: PivotSummary | null;
}

export interface IngestResponse {
  filename: string;
  source: string;
  rows_processed: number;
  rows_inserted: number;
  rows_deduplicated: number;
  duration_ms: number;
}

export interface IPIntelResponse {
  ip_address: string;
  status: string;
  country: string | null;
  country_code: string | null;
  region: string | null;
  city: string | null;
  isp: string | null;
  org: string | null;
  asn: string | null;
  timezone: string | null;
  proxy?: boolean | null;
  hosting?: boolean | null;
  mobile?: boolean | null;
  ports?: number[];
  hostnames?: string[];
  vulns?: string[];
  tags?: string[];
  is_private_or_reserved: boolean;
  cached: boolean;
  provider: string;
}

export interface CollectorStatusResponse {
  status: "online" | "idle" | "offline" | "unconfigured";
  bot_tag: string | null;
  guilds_count: number;
  events_buffered: number;
  events_written: number;
  last_heartbeat: string | null;
  storage_engine: string;
}
