import React, { useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Globe,
  KeyRound,
  Layers,
  ShieldAlert,
} from "lucide-react";
import type { ProviderResult, ProviderStatus, UsernameOsintProbe } from "../types/intel";

interface ProviderIntelTabProps {
  providerResults: ProviderResult[];
}

const STATUS_BADGE: Record<ProviderStatus, { cls: string; label: string }> = {
  active: {
    cls: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
    label: "Active",
  },
  not_configured: {
    cls: "border-zinc-700 bg-zinc-900 text-[#A1A1AA]",
    label: "Optional Key",
  },
  rate_limited: {
    cls: "border-amber-500/30 bg-amber-500/10 text-amber-400",
    label: "Rate Limited",
  },
  error: {
    cls: "border-rose-500/30 bg-rose-500/10 text-rose-400",
    label: "Error",
  },
  unsupported: {
    cls: "border-[#27272A] bg-[#09090B] text-[#71717A]",
    label: "N/A for Query",
  },
};

export const ProviderIntelTab: React.FC<ProviderIntelTabProps> = ({ providerResults }) => {
  const [showOptionalPaid, setShowOptionalPaid] = useState(false);

  const activeOrRelevantProviders = providerResults.filter((p) => p.status !== "not_configured");
  const unconfiguredPaidProviders = providerResults.filter((p) => p.status === "not_configured");

  const usernameOsint = providerResults.find((p) => p.provider_id === "username_osint");
  const osintProbes = (usernameOsint?.metadata?.results as UsernameOsintProbe[] | undefined) ?? [];

  const liveBreachProviders = providerResults.filter(
    (p) =>
      ["proxynova_comb", "xposedornot", "leakcheck", "hudsonrock", "hibp", "snusbase"].includes(
        p.provider_id
      ) && p.status !== "not_configured"
  );

  return (
    <div className="space-y-5">
      {/* Active Free & Configured Providers Matrix */}
      <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
            <Layers className="h-3.5 w-3.5 text-emerald-400" />
            Live OSINT &amp; Breach Providers
          </h3>
          <span className="font-mono text-[11px] text-[#71717A]">
            {activeOrRelevantProviders.filter((p) => p.status === "active").length} active
          </span>
        </div>

        <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 lg:grid-cols-3">
          {activeOrRelevantProviders.map((p) => {
            const st = STATUS_BADGE[p.status];
            return (
              <div
                key={p.provider_id}
                className="flex flex-col justify-between rounded-lg border border-[#27272A] bg-[#09090B] p-3 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-1.5 font-medium text-[#FAFAFA]">
                      <span>{p.name}</span>
                      <span className="rounded border border-[#27272A] px-1 py-0.5 font-mono text-[9px] text-[#71717A]">
                        T{p.tier}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-[#A1A1AA]">{p.message || "Executed"}</p>
                  </div>
                  <span className={`shrink-0 rounded-full border px-2 py-0.5 font-mono text-[10px] ${st.cls}`}>
                    {st.label}
                  </span>
                </div>

                <div className="mt-2.5 flex items-center justify-between border-t border-[#27272A]/60 pt-2 font-mono text-[10px] text-[#71717A]">
                  <span>{p.provider_id}</span>
                  <span>
                    {p.latency_ms > 0 ? `${p.latency_ms}ms` : "—"}
                    {p.cached ? " · cached" : ""}
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Collapsible Optional Paid Providers */}
        {unconfiguredPaidProviders.length > 0 && (
          <div className="mt-4 border-t border-[#27272A] pt-3">
            <button
              type="button"
              onClick={() => setShowOptionalPaid((v) => !v)}
              className="inline-flex items-center gap-1.5 text-xs text-[#71717A] transition hover:text-[#FAFAFA]"
            >
              {showOptionalPaid ? (
                <ChevronDown className="h-3.5 w-3.5" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" />
              )}
              <KeyRound className="h-3 w-3" />
              <span>
                Optional Paid Upgrades ({unconfiguredPaidProviders.length} not configured)
              </span>
            </button>

            {showOptionalPaid && (
              <div className="mt-2.5 grid grid-cols-1 gap-2 md:grid-cols-2">
                {unconfiguredPaidProviders.map((p) => (
                  <div
                    key={p.provider_id}
                    className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-2 text-xs"
                  >
                    <div>
                      <div className="font-medium text-[#A1A1AA]">{p.name}</div>
                      <div className="text-[11px] text-[#71717A]">{p.message}</div>
                    </div>
                    <span className="rounded border border-[#27272A] px-2 py-0.5 font-mono text-[10px] text-[#71717A]">
                      Optional
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Live Username OSINT Scanner */}
      <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
            <Globe className="h-3.5 w-3.5 text-emerald-400" />
            Live Username OSINT Scanner (17 Public Platforms)
          </h3>
          {usernameOsint?.status === "active" && (
            <span className="font-mono text-xs text-emerald-400">
              {String(usernameOsint.metadata?.found_count ?? 0)} /{" "}
              {String(usernameOsint.metadata?.checked_count ?? 0)} matched
            </span>
          )}
        </div>

        {osintProbes.length > 0 ? (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {osintProbes.map((probe) => {
              const isFound = probe.status === "found";
              const isLimited = probe.status === "rate_limited";
              return (
                <a
                  key={probe.platform}
                  href={probe.url}
                  target="_blank"
                  rel="noreferrer"
                  className={`flex items-center justify-between rounded-lg border px-3 py-2 text-xs transition ${
                    isFound
                      ? "border-emerald-500/35 bg-emerald-500/5 hover:border-emerald-500/60"
                      : "border-[#27272A] bg-[#09090B] opacity-75 hover:opacity-100"
                  }`}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-[#FAFAFA]">{probe.platform}</span>
                      <span className="rounded bg-zinc-900 px-1.5 py-0.5 font-mono text-[9px] text-[#71717A]">
                        {probe.category}
                      </span>
                    </div>
                    <div className="mt-0.5 font-mono text-[10px] text-[#71717A]">
                      {probe.http_status ? `HTTP ${probe.http_status}` : "timeout"} · {probe.latency_ms}ms
                    </div>
                  </div>

                  <div className="ml-2 flex shrink-0 items-center gap-1.5">
                    {isFound ? (
                      <span className="inline-flex items-center gap-1 font-mono text-[10px] text-emerald-400">
                        <CheckCircle2 className="h-3 w-3" /> Found
                      </span>
                    ) : isLimited ? (
                      <span className="font-mono text-[10px] text-amber-400">429/403</span>
                    ) : (
                      <span className="font-mono text-[10px] text-[#71717A]">Absent</span>
                    )}
                    <ExternalLink className="h-3 w-3 text-[#71717A]" />
                  </div>
                </a>
              );
            })}
          </div>
        ) : (
          <p className="text-xs text-[#71717A]">
            {usernameOsint?.message || "No username handle was available to scan across public platforms."}
          </p>
        )}
      </div>

      {/* Live External Breach & Stealer Results */}
      <div className="rounded-xl border border-[#27272A] bg-[#111114] p-4">
        <h3 className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[#A1A1AA]">
          <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
          Live Public Breach &amp; Stealer Feed
        </h3>

        <div className="space-y-3">
          {liveBreachProviders.map((prov) => (
            <div
              key={prov.provider_id}
              className="rounded-lg border border-[#27272A] bg-[#09090B] p-3.5 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-[#FAFAFA]">{prov.name}</span>
                <span className="font-mono text-[11px] text-[#A1A1AA]">{prov.message}</span>
              </div>

              {prov.records.length > 0 && (
                <div className="mt-3 space-y-2 border-t border-[#27272A] pt-2.5">
                  {prov.records.slice(0, 10).map((rec, idx) => (
                    <div
                      key={idx}
                      className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#27272A]/80 bg-[#111114] px-3 py-2 font-mono text-[11px]"
                    >
                      <span className="text-rose-300">{String(rec.source || prov.name)}</span>
                      <span className="text-[#A1A1AA]">
                        {String(
                          rec.email ||
                            rec.password_indicator ||
                            rec.leaked_at ||
                            rec.date_compromised ||
                            rec.operating_system ||
                            rec.ip_address ||
                            "Indexed hit"
                        )}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
