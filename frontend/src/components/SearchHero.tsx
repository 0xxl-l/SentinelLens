import React from "react";
import {
  ArrowRight,
  Database,
  Globe,
  Hash,
  History,
  Loader2,
  Mail,
  Search,
  Sparkles,
  User,
} from "lucide-react";
import type { QueryType, StatsResponse } from "../types/intel";
import { clientDetectQueryType, formatUtcTimestamp, QUERY_TYPE_LABELS } from "../lib/format";

interface SearchHeroProps {
  query: string;
  onQueryChange: (val: string) => void;
  queryType: QueryType;
  onQueryTypeChange: (type: QueryType) => void;
  onSubmit: (overrideQuery?: string, overrideType?: QueryType) => void;
  loading: boolean;
  stats: StatsResponse | null;
  compact?: boolean;
}

const FILTER_PILLS: { value: QueryType; label: string }[] = [
  { value: "auto", label: "Auto-Detect" },
  { value: "discord_id", label: "Discord ID" },
  { value: "username", label: "Username" },
  { value: "email", label: "Email" },
  { value: "ip", label: "IP Address" },
];

function TypeIcon({ type }: { type: string }) {
  switch (type) {
    case "discord_id":
      return <Hash className="h-3.5 w-3.5 text-emerald-400" />;
    case "email":
      return <Mail className="h-3.5 w-3.5 text-amber-400" />;
    case "ip":
      return <Globe className="h-3.5 w-3.5 text-rose-400" />;
    default:
      return <User className="h-3.5 w-3.5 text-zinc-300" />;
  }
}

export const SearchHero: React.FC<SearchHeroProps> = ({
  query,
  onQueryChange,
  queryType,
  onQueryTypeChange,
  onSubmit,
  loading,
  stats,
  compact = false,
}) => {
  const detected = clientDetectQueryType(query, queryType);
  const showDetectedBadge = query.trim().length > 0;

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) {
      onSubmit();
    }
  };

  return (
    <section className={compact ? "w-full" : "mx-auto w-full max-w-3xl pt-12 pb-8"}>
      {!compact && (
        <div className="mb-8 text-center">
          <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-[#27272A] bg-[#111114] px-3 py-1 text-xs font-medium text-[#A1A1AA]">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
            Local OSINT &amp; Multi-Hop Breach Correlation Engine
          </div>
          <h1 className="text-3xl font-semibold tracking-tight text-[#FAFAFA] sm:text-4xl">
            Investigate Discord Entities &amp; Breach Trails
          </h1>
          <p className="mt-2.5 text-sm text-[#A1A1AA] sm:text-base">
            Decode Snowflakes, audit username history, and correlate linked emails and IP addresses across indexed datasets.
          </p>
        </div>
      )}

      <form onSubmit={handleFormSubmit} className="relative">
        <div className="flex items-center rounded-xl border border-[#27272A] bg-[#111114] p-1.5 shadow-2xl transition-colors focus-within:border-zinc-500">
          <div className="flex items-center pl-3 pr-2 text-[#71717A]">
            {loading ? <Loader2 className="h-4 w-4 animate-spin text-emerald-500" /> : <Search className="h-4 w-4" />}
          </div>
          <input
            type="text"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Enter Discord ID, username, email, or IP address..."
            className="w-full bg-transparent py-2.5 pr-3 font-mono text-sm text-[#FAFAFA] placeholder-[#71717A] focus:outline-none"
            spellCheck={false}
            autoComplete="off"
          />

          {showDetectedBadge && (
            <div className="mr-2 hidden items-center gap-1.5 rounded-md border border-[#27272A] bg-[#09090B] px-2.5 py-1 text-xs font-medium text-[#A1A1AA] sm:flex whitespace-nowrap">
              <TypeIcon type={detected} />
              <span>{QUERY_TYPE_LABELS[detected]}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={loading || !query.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#FAFAFA] px-4 py-2 text-xs font-semibold text-[#09090B] transition hover:bg-zinc-200 disabled:cursor-not-allowed disabled:opacity-40 whitespace-nowrap"
          >
            <span>Investigate</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </form>

      {/* Quick-filter pills */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {FILTER_PILLS.map((pill) => {
            const active = queryType === pill.value;
            return (
              <button
                key={pill.value}
                type="button"
                onClick={() => onQueryTypeChange(pill.value)}
                className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                  active
                    ? "border-zinc-500 bg-zinc-800 text-[#FAFAFA]"
                    : "border-[#27272A] bg-[#111114] text-[#A1A1AA] hover:border-zinc-700 hover:text-[#FAFAFA]"
                }`}
              >
                {pill.label}
              </button>
            );
          })}
        </div>

        {!compact && stats?.sample_queries && stats.sample_queries.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs text-[#71717A]">
            <Sparkles className="h-3 w-3 text-zinc-500" />
            <span>Try:</span>
            {stats.sample_queries.slice(0, 3).map((sample) => (
              <button
                key={`${sample.type}-${sample.query}`}
                type="button"
                onClick={() => {
                  onQueryChange(sample.query);
                  onQueryTypeChange("auto");
                  onSubmit(sample.query, "auto");
                }}
                className="rounded border border-[#27272A] bg-[#09090B] px-2 py-0.5 font-mono text-[11px] text-[#A1A1AA] transition hover:border-zinc-600 hover:text-[#FAFAFA]"
              >
                {sample.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Live DB stats bar on landing hero */}
      {!compact && stats && (
        <div className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-[#27272A] bg-[#111114] p-3.5">
            <div className="flex items-center justify-between text-xs text-[#A1A1AA]">
              <span>Indexed Breaches</span>
              <Database className="h-3.5 w-3.5 text-zinc-500" />
            </div>
            <div className="mt-1.5 font-mono text-xl font-semibold text-[#FAFAFA]">
              {stats.total_breaches.toLocaleString()}
            </div>
            <div className="mt-0.5 text-[11px] text-[#71717A]">
              {stats.breach_sources_count} unique sources
            </div>
          </div>

          <div className="rounded-xl border border-[#27272A] bg-[#111114] p-3.5">
            <div className="flex items-center justify-between text-xs text-[#A1A1AA]">
              <span>Tracked Users</span>
              <User className="h-3.5 w-3.5 text-zinc-500" />
            </div>
            <div className="mt-1.5 font-mono text-xl font-semibold text-[#FAFAFA]">
              {stats.tracked_users.toLocaleString()}
            </div>
            <div className="mt-0.5 text-[11px] text-[#71717A]">
              {stats.username_history_count} handle changes
            </div>
          </div>

          <div className="rounded-xl border border-[#27272A] bg-[#111114] p-3.5">
            <div className="flex items-center justify-between text-xs text-[#A1A1AA]">
              <span>Unique IPs</span>
              <Globe className="h-3.5 w-3.5 text-zinc-500" />
            </div>
            <div className="mt-1.5 font-mono text-xl font-semibold text-[#FAFAFA]">
              {stats.unique_ips.toLocaleString()}
            </div>
            <div className="mt-0.5 text-[11px] text-[#71717A]">
              {stats.unique_emails.toLocaleString()} unique emails
            </div>
          </div>

          <div className="rounded-xl border border-[#27272A] bg-[#111114] p-3.5">
            <div className="flex items-center justify-between text-xs text-[#A1A1AA]">
              <span>Last Sync</span>
              <History className="h-3.5 w-3.5 text-zinc-500" />
            </div>
            <div className="mt-1.5 font-mono text-xs font-medium text-[#FAFAFA] leading-snug">
              {stats.last_sync ? formatUtcTimestamp(stats.last_sync) : "Awaiting sync"}
            </div>
            <div className="mt-1 text-[11px] text-[#71717A]">
              {stats.indexed_messages_count} messages indexed
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
