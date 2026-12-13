import React from "react";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Download,
  Info,
  Printer,
  ShieldAlert,
  User,
} from "lucide-react";
import type { SearchResponse } from "../types/intel";
import { QUERY_TYPE_LABELS } from "../lib/format";

interface ProfileHeaderProps {
  data: SearchResponse;
}

const EXPOSURE_STYLES: Record<
  SearchResponse["exposure"]["level"],
  { badge: string; dot: string; label: string }
> = {
  clean: {
    badge: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
    dot: "bg-emerald-500",
    label: "Clean",
  },
  low: {
    badge: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
    dot: "bg-emerald-500",
    label: "Low Exposure",
  },
  moderate: {
    badge: "border-amber-500/30 bg-amber-500/10 text-amber-400",
    dot: "bg-amber-500",
    label: "Moderate Exposure",
  },
  high: {
    badge: "border-rose-500/30 bg-rose-500/10 text-rose-400",
    dot: "bg-rose-500",
    label: "High Exposure",
  },
  critical: {
    badge: "border-rose-500/40 bg-rose-500/15 text-rose-400",
    dot: "bg-rose-500",
    label: "Critical Exposure",
  },
};

export const ProfileHeader: React.FC<ProfileHeaderProps> = ({ data }) => {
  const { profile, snowflake, exposure, detected_type, query, provider_results } = data;
  const displayName =
    profile?.current_username ||
    profile?.global_name ||
    (detected_type === "username" ? query : undefined) ||
    data.breaches[0]?.username ||
    query;

  const primaryDiscordId =
    (profile?.discord_id && profile.discord_id.trim()) || snowflake?.id || null;

  const liveBreachHits = provider_results
    .filter((p) =>
      ["proxynova_comb", "xposedornot", "leakcheck", "hudsonrock", "hibp", "snusbase"].includes(
        p.provider_id
      )
    )
    .reduce((acc, p) => acc + p.records.length, 0);

  const osintFoundCount = Number(
    provider_results.find((p) => p.provider_id === "username_osint")?.metadata?.found_count ?? 0
  );

  const effectiveLevel: SearchResponse["exposure"]["level"] =
    exposure.breach_count === 0 && liveBreachHits > 0
      ? liveBreachHits >= 20
        ? "high"
        : "moderate"
      : exposure.level;

  const style = EXPOSURE_STYLES[effectiveLevel];
  const isUnresolvedUsernameSearch = detected_type === "username" && !primaryDiscordId;

  const handleExportJson = () => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `sentinellens-${query.replace(/[^a-zA-Z0-9._-]/g, "_")}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="overflow-hidden rounded-xl border border-[#27272A] bg-[#111114]">
      {profile?.banner_url && (
        <div className="h-24 w-full border-b border-[#27272A] bg-[#09090B]">
          <img src={profile.banner_url} alt="Discord banner" className="h-full w-full object-cover opacity-85" />
        </div>
      )}
      <div className="p-5">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          {/* Left: Avatar + Identity */}
          <div className="flex items-start gap-4">
            <div className="flex h-14 w-14 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-[#27272A] bg-[#09090B]">
              {profile?.avatar_url ? (
                <img src={profile.avatar_url} alt={displayName} className="h-full w-full object-cover" />
              ) : (
                <User className="h-6 w-6 text-[#A1A1AA]" />
              )}
            </div>

            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="truncate text-lg font-semibold text-[#FAFAFA]">
                  {isUnresolvedUsernameSearch ? `@${displayName}` : displayName}
                </h2>
                {profile?.global_name && profile.global_name !== displayName && (
                  <span className="text-xs text-[#A1A1AA]">({profile.global_name})</span>
                )}
                <span className="rounded border border-[#27272A] bg-[#09090B] px-2 py-0.5 text-[11px] font-medium text-[#A1A1AA]">
                  {isUnresolvedUsernameSearch ? "Username Intelligence" : QUERY_TYPE_LABELS[detected_type]}
                </span>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.badge}`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
                  {exposure.breach_count > 0
                    ? `${style.label} · ${exposure.score}/100`
                    : liveBreachHits > 0
                    ? `${liveBreachHits} Live Exposure(s)`
                    : style.label}
                </span>
              </div>

              <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#A1A1AA]">
                {primaryDiscordId && (
                  <span className="font-mono text-[#FAFAFA]">
                    ID: <span className="text-zinc-300">{primaryDiscordId}</span>
                  </span>
                )}
                {snowflake && (
                  <span className="inline-flex items-center gap-1.5">
                    <Calendar className="h-3.5 w-3.5 text-[#71717A]" />
                    <span>Created:</span>
                    <span className="font-mono text-zinc-200">{snowflake.created_at_utc}</span>
                    <span className="text-[#71717A]">({snowflake.relative_age})</span>
                  </span>
                )}
                {isUnresolvedUsernameSearch && (
                  <span className="font-mono text-xs text-emerald-400">
                    {osintFoundCount} OSINT profile(s) · {liveBreachHits} live breach hit(s)
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Right: Quick Exposure Metrics + Export */}
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-4 rounded-lg border border-[#27272A] bg-[#09090B] px-3.5 py-2 text-xs">
              <div>
                <div className="text-[#71717A]">Live Hits</div>
                <div className="font-mono font-semibold text-[#FAFAFA]">{liveBreachHits}</div>
              </div>
              <div className="h-6 w-px bg-[#27272A]" />
              <div>
                <div className="text-[#71717A]">Local Rows</div>
                <div className="font-mono font-semibold text-[#FAFAFA]">{exposure.breach_count}</div>
              </div>
              <div className="h-6 w-px bg-[#27272A]" />
              <div>
                <div className="text-[#71717A]">OSINT</div>
                <div className="font-mono font-semibold text-[#FAFAFA]">{osintFoundCount}</div>
              </div>
              <div className="h-6 w-px bg-[#27272A]" />
              <div>
                <div className="text-[#71717A]">IPs</div>
                <div className="font-mono font-semibold text-[#FAFAFA]">{data.correlated_ips.length}</div>
              </div>
            </div>

            <button
              type="button"
              onClick={handleExportJson}
              className="no-print inline-flex items-center gap-1.5 rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-2 text-xs font-medium text-[#FAFAFA] transition hover:border-zinc-600 hover:bg-[#18181B]"
            >
              <Download className="h-3.5 w-3.5 text-[#A1A1AA]" />
              Export JSON
            </button>
            <button
              type="button"
              onClick={handlePrint}
              className="no-print inline-flex items-center gap-1.5 rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-2 text-xs font-medium text-[#FAFAFA] transition hover:border-zinc-600 hover:bg-[#18181B]"
            >
              <Printer className="h-3.5 w-3.5 text-[#A1A1AA]" />
              Print Report
            </button>
          </div>
        </div>

        {/* Subtle status strip */}
        <div className="mt-4 flex flex-wrap items-center gap-4 border-t border-[#27272A] pt-3 text-xs text-[#A1A1AA]">
          {exposure.breach_count === 0 && liveBreachHits === 0 ? (
            <span className="inline-flex items-center gap-1.5 text-emerald-400">
              <CheckCircle2 className="h-3.5 w-3.5" />
              No breach exposures found across local or public indexes.
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-rose-400">
              <ShieldAlert className="h-3.5 w-3.5" />
              {liveBreachHits > 0
                ? `${liveBreachHits} live public breach hit(s) discovered`
                : `Observed across ${exposure.unique_sources} indexed source(s)`}
              {exposure.has_password_hashes ? " · Password hashes present" : ""}
            </span>
          )}

          {exposure.secondary_accounts_linked > 0 && (
            <span className="inline-flex items-center gap-1.5 text-amber-400">
              <AlertTriangle className="h-3.5 w-3.5" />
              {exposure.secondary_accounts_linked} secondary Discord account(s) correlated via Hop-2 pivot
            </span>
          )}

          {isUnresolvedUsernameSearch && (
            <span className="inline-flex items-center gap-1.5 text-[#A1A1AA]">
              <Info className="h-3.5 w-3.5 shrink-0 text-amber-400" />
              Discord&apos;s API requires a numeric Snowflake ID to fetch live avatars &amp; creation dates — paste a Discord ID to unlock live Discord profile lookup.
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
