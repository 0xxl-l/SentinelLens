import React, { useMemo, useState } from "react";
import { Eye, EyeOff, Filter, Globe, ShieldAlert } from "lucide-react";
import type { BreachRecord, ProviderResult, QueryType } from "../types/intel";
import { maskEmail, maskSecret } from "../lib/format";

interface BreachesTableTabProps {
  breaches: BreachRecord[];
  providerResults?: ProviderResult[];
  onPivotSearch: (query: string, type?: QueryType) => void;
}

const LIVE_BREACH_PROVIDERS = new Set([
  "proxynova_comb",
  "xposedornot",
  "leakcheck",
  "hudsonrock",
  "hibp",
  "snusbase",
]);

export const BreachesTableTab: React.FC<BreachesTableTabProps> = ({
  breaches,
  providerResults = [],
  onPivotSearch,
}) => {
  const [filterText, setFilterText] = useState("");
  const [hopFilter, setHopFilter] = useState<"all" | "1" | "2">("all");
  const [revealAll, setRevealAll] = useState(false);
  const [revealedRows, setRevealedRows] = useState<Record<number, boolean>>({});

  const liveHits = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    const out: {
      providerId: string;
      providerName: string;
      source: string;
      target: string;
      leakedAt: string;
      details: string;
    }[] = [];

    for (const p of providerResults) {
      if (!LIVE_BREACH_PROVIDERS.has(p.provider_id) || p.records.length === 0) continue;
      for (const rec of p.records) {
        const source = String(rec.source || p.name);
        const target = String(rec.email || rec.username || rec.ip_address || "");
        const leakedAt = String(rec.leaked_at || rec.date_compromised || "—");
        const fields = Array.isArray(rec.fields)
          ? (rec.fields as string[]).join(", ")
          : Array.isArray(rec.data_classes)
          ? (rec.data_classes as string[]).join(", ")
          : String(rec.password_indicator || rec.operating_system || rec.domain || "Indexed hit");

        if (
          q &&
          ![p.name, source, target, leakedAt, fields].some((v) => v.toLowerCase().includes(q))
        ) {
          continue;
        }
        out.push({
          providerId: p.provider_id,
          providerName: p.name,
          source,
          target,
          leakedAt,
          details: fields,
        });
      }
    }
    return out;
  }, [providerResults, filterText]);

  const filtered = useMemo(() => {
    const q = filterText.trim().toLowerCase();
    return breaches.filter((b) => {
      if (hopFilter !== "all" && String(b.hop) !== hopFilter) return false;
      if (!q) return true;
      return [b.source, b.email, b.username, b.ip_address, b.discord_id, b.leaked_at]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(q));
    });
  }, [breaches, filterText, hopFilter]);

  const toggleRow = (id: number) => {
    setRevealedRows((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="space-y-4">
      {/* Live Keyless & External Breach Hits (XposedOrNot, LeakCheck Public, Hudson Rock, etc.) */}
      <div className="rounded-xl border border-[#27272A] bg-[#111114]">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#27272A] px-4 py-3">
          <div className="flex items-center gap-2">
            <Globe className="h-4 w-4 text-emerald-400" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#FAFAFA]">
              Live Public &amp; External Breach Feed
            </h3>
          </div>
          <span className="font-mono text-xs text-[#A1A1AA]">
            {liveHits.length} live hit(s)
          </span>
        </div>

        {liveHits.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[#27272A] bg-[#09090B]/60 text-[11px] uppercase tracking-wider text-[#71717A]">
                  <th className="px-4 py-2.5 font-medium">Provider</th>
                  <th className="px-4 py-2.5 font-medium">Breach Source</th>
                  <th className="px-4 py-2.5 font-medium">Target</th>
                  <th className="px-4 py-2.5 font-medium">Exposed Fields / Metadata</th>
                  <th className="px-4 py-2.5 font-medium">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#27272A]/70">
                {liveHits.map((hit, idx) => (
                  <tr key={`${hit.providerId}-${hit.source}-${idx}`} className="transition hover:bg-[#18181B]/70">
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      <span className="rounded border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-400">
                        {hit.providerName}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-medium text-[#FAFAFA] whitespace-nowrap">
                      {hit.source}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-amber-300 whitespace-nowrap">
                      {hit.target ? (
                        <button
                          type="button"
                          onClick={() =>
                            onPivotSearch(hit.target, hit.target.includes("@") ? "email" : "username")
                          }
                          className="hover:underline"
                        >
                          {hit.target}
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-[#A1A1AA] max-w-md truncate" title={hit.details}>
                      {hit.details}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[#A1A1AA] whitespace-nowrap">
                      {hit.leakedAt}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="px-4 py-5 text-xs text-[#71717A]">
            No live external breach hits returned by XposedOrNot, LeakCheck Public, or Hudson Rock for this query.
          </div>
        )}
      </div>

      {/* Local Indexed SQLite Breaches Table */}
      <div className="rounded-xl border border-[#27272A] bg-[#111114]">
        <div className="flex flex-col gap-3 border-b border-[#27272A] p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Filter className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#71717A]" />
              <input
                type="text"
                value={filterText}
                onChange={(e) => setFilterText(e.target.value)}
                placeholder="Filter source, email, IP, username..."
                className="w-64 rounded-lg border border-[#27272A] bg-[#09090B] py-1.5 pl-8 pr-3 text-xs text-[#FAFAFA] placeholder-[#71717A] focus:border-zinc-500 focus:outline-none"
              />
            </div>

            <div className="flex items-center rounded-lg border border-[#27272A] bg-[#09090B] p-0.5 text-xs">
              {(["all", "1", "2"] as const).map((h) => (
                <button
                  key={h}
                  type="button"
                  onClick={() => setHopFilter(h)}
                  className={`rounded-md px-2.5 py-1 transition ${
                    hopFilter === h
                      ? "bg-zinc-800 font-medium text-[#FAFAFA]"
                      : "text-[#A1A1AA] hover:text-[#FAFAFA]"
                  }`}
                >
                  {h === "all" ? "All Hops" : `Hop ${h}`}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="font-mono text-xs text-[#71717A]">
              {filtered.length} / {breaches.length} local record(s)
            </span>
            <button
              type="button"
              onClick={() => setRevealAll((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-1.5 text-xs font-medium text-[#FAFAFA] transition hover:border-zinc-600"
            >
              {revealAll ? (
                <>
                  <EyeOff className="h-3.5 w-3.5 text-[#A1A1AA]" />
                  Mask Sensitive
                </>
              ) : (
                <>
                  <Eye className="h-3.5 w-3.5 text-amber-400" />
                  Reveal Sensitive
                </>
              )}
            </button>
          </div>
        </div>

        {filtered.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-[#27272A] bg-[#09090B]/60 text-[11px] uppercase tracking-wider text-[#71717A]">
                  <th className="px-4 py-3 font-medium">Hop</th>
                  <th className="px-4 py-3 font-medium">Source</th>
                  <th className="px-4 py-3 font-medium">Discord ID</th>
                  <th className="px-4 py-3 font-medium">Username</th>
                  <th className="px-4 py-3 font-medium">Email</th>
                  <th className="px-4 py-3 font-medium">IP Address</th>
                  <th className="px-4 py-3 font-medium">Password Hash</th>
                  <th className="px-4 py-3 font-medium">Leaked Date</th>
                  <th className="px-4 py-3 text-right font-medium">Mask</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#27272A]/70">
                {filtered.map((row) => {
                  const isRevealed = revealAll || Boolean(revealedRows[row.id]);
                  return (
                    <tr key={row.id} className="transition hover:bg-[#18181B]/70">
                      <td className="px-4 py-3 whitespace-nowrap">
                        <span
                          className={`inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium ${
                            row.hop === 1
                              ? "border-rose-500/30 bg-rose-500/10 text-rose-400"
                              : "border-amber-500/30 bg-amber-500/10 text-amber-400"
                          }`}
                        >
                          H{row.hop}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-medium text-[#FAFAFA] whitespace-nowrap">
                        {row.source}
                      </td>
                      <td className="px-4 py-3 font-mono whitespace-nowrap">
                        {row.discord_id ? (
                          <button
                            type="button"
                            onClick={() => onPivotSearch(row.discord_id!, "discord_id")}
                            className="text-zinc-300 hover:text-white hover:underline"
                          >
                            {row.discord_id}
                          </button>
                        ) : (
                          <span className="text-[#71717A]">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono whitespace-nowrap">
                        {row.username ? (
                          <button
                            type="button"
                            onClick={() => onPivotSearch(row.username!, "username")}
                            className="text-[#FAFAFA] hover:underline"
                          >
                            {row.username}
                          </button>
                        ) : (
                          <span className="text-[#71717A]">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono whitespace-nowrap">
                        {row.email ? (
                          <button
                            type="button"
                            onClick={() => onPivotSearch(row.email!, "email")}
                            className="text-amber-300 hover:underline"
                          >
                            {isRevealed ? row.email : maskEmail(row.email)}
                          </button>
                        ) : (
                          <span className="text-[#71717A]">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono whitespace-nowrap">
                        {row.ip_address ? (
                          <button
                            type="button"
                            onClick={() => onPivotSearch(row.ip_address!, "ip")}
                            className="text-rose-300 hover:underline"
                          >
                            {isRevealed ? row.ip_address : maskSecret(row.ip_address, 3)}
                          </button>
                        ) : (
                          <span className="text-[#71717A]">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono text-[#A1A1AA] max-w-[200px] truncate">
                        {row.password_hash ? (
                          isRevealed ? (
                            <span title={row.password_hash}>{row.password_hash}</span>
                          ) : (
                            maskSecret(row.password_hash, 4)
                          )
                        ) : (
                          <span className="text-[#71717A]">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono text-[#A1A1AA] whitespace-nowrap">
                        {row.leaked_at || "—"}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => toggleRow(row.id)}
                          className="rounded border border-[#27272A] bg-[#09090B] p-1 text-[#A1A1AA] transition hover:text-[#FAFAFA]"
                          title={isRevealed ? "Mask row fields" : "Reveal row fields"}
                        >
                          {isRevealed ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center px-4 py-10 text-center">
            <ShieldAlert className="mb-2 h-5 w-5 text-[#71717A]" />
            <p className="text-xs font-medium text-[#FAFAFA]">No local indexed SQLite records</p>
            <p className="mt-1 max-w-lg text-[11px] text-[#71717A]">
              {breaches.length === 0
                ? "Import datasets via Ingestion & Providers or tools/bulk_indexer.py to index local records."
                : "Adjust your filter to view local records."}
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
