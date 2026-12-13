import React, { useEffect, useState } from "react";
import { Globe, Loader2, MapPin, Network, RefreshCw } from "lucide-react";
import type { CorrelatedIP, IPIntelResponse, QueryType } from "../types/intel";
import { fetchIpIntel } from "../lib/api";

interface IPIntelligenceTabProps {
  ips: CorrelatedIP[];
  preEnriched?: Record<string, IPIntelResponse>;
  onPivotSearch: (query: string, type?: QueryType) => void;
}

export const IPIntelligenceTab: React.FC<IPIntelligenceTabProps> = ({
  ips,
  preEnriched,
  onPivotSearch,
}) => {
  const [geoMap, setGeoMap] = useState<Record<string, IPIntelResponse>>(() => preEnriched ?? {});
  const [loadingMap, setLoadingMap] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (preEnriched && Object.keys(preEnriched).length > 0) {
      setGeoMap((prev) => ({ ...preEnriched, ...prev }));
    }
  }, [preEnriched]);

  const resolveIp = async (ip: string) => {
    setLoadingMap((prev) => ({ ...prev, [ip]: true }));
    try {
      const info = await fetchIpIntel(ip);
      setGeoMap((prev) => ({ ...prev, [ip]: info }));
    } catch {
      // Keep UI resilient if GeoIP fails
    } finally {
      setLoadingMap((prev) => ({ ...prev, [ip]: false }));
    }
  };

  useEffect(() => {
    ips.slice(0, 12).forEach((item) => {
      if (!geoMap[item.ip_address] && !preEnriched?.[item.ip_address] && !loadingMap[item.ip_address]) {
        void resolveIp(item.ip_address);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ips, preEnriched]);

  if (ips.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-[#27272A] bg-[#111114] px-4 py-14 text-center">
        <Globe className="mb-2 h-6 w-6 text-[#71717A]" />
        <p className="text-sm font-medium text-[#FAFAFA]">No correlated IP addresses discovered</p>
        <p className="mt-1 max-w-lg text-xs text-[#71717A]">
          No direct or secondary-hop IP addresses were observed in local SQLite records or external stealer logs for this query.
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {ips.map((item) => {
        const geo = geoMap[item.ip_address];
        const isLoading = Boolean(loadingMap[item.ip_address]);

        return (
          <div
            key={item.ip_address}
            className="flex flex-col justify-between rounded-xl border border-[#27272A] bg-[#111114] p-4"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onPivotSearch(item.ip_address, "ip")}
                      className="font-mono text-base font-semibold text-[#FAFAFA] hover:underline"
                    >
                      {item.ip_address}
                    </button>
                    <span
                      className={`rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium ${
                        item.hop === 1
                          ? "border-rose-500/30 bg-rose-500/10 text-rose-400"
                          : "border-amber-500/30 bg-amber-500/10 text-amber-400"
                      }`}
                    >
                      {item.hop === 1 ? "Direct · Hop 1" : "Correlated · Hop 2"}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-[#71717A]">
                    {item.occurrences} observation(s) across {item.sources.length} source(s)
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => void resolveIp(item.ip_address)}
                  disabled={isLoading}
                  className="rounded-lg border border-[#27272A] bg-[#09090B] p-1.5 text-[#A1A1AA] transition hover:text-[#FAFAFA] disabled:opacity-50"
                  title="Refresh ASN / GeoIP"
                >
                  {isLoading ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <RefreshCw className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>

              {/* GeoIP & ASN metadata */}
              <div className="mt-3 rounded-lg border border-[#27272A] bg-[#09090B] p-3 text-xs">
                {isLoading && !geo ? (
                  <div className="flex items-center gap-2 text-[#71717A]">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Resolving ASN &amp; GeoIP metadata...
                  </div>
                ) : geo ? (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="inline-flex items-center gap-1.5 text-[#FAFAFA]">
                        <MapPin className="h-3.5 w-3.5 text-emerald-400" />
                        {[geo.city, geo.region, geo.country].filter(Boolean).join(", ") ||
                          "Location unavailable"}
                      </span>
                      {geo.country_code && (
                        <span className="rounded border border-[#27272A] px-1.5 py-0.5 font-mono text-[10px] text-[#A1A1AA]">
                          {geo.country_code}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5 text-[#A1A1AA]">
                      <Network className="h-3.5 w-3.5 text-[#71717A]" />
                      <span className="truncate">{geo.isp || geo.org || "Unknown ISP"}</span>
                    </div>

                    {/* Network classification flags */}
                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                          geo.proxy
                            ? "border-rose-500/30 bg-rose-500/10 text-rose-400"
                            : "border-[#27272A] bg-[#111114] text-[#71717A]"
                        }`}
                      >
                        Proxy/VPN: {geo.proxy === null || geo.proxy === undefined ? "—" : geo.proxy ? "Yes" : "No"}
                      </span>
                      <span
                        className={`rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                          geo.hosting
                            ? "border-amber-500/30 bg-amber-500/10 text-amber-400"
                            : "border-[#27272A] bg-[#111114] text-[#71717A]"
                        }`}
                      >
                        Hosting/DC: {geo.hosting === null || geo.hosting === undefined ? "—" : geo.hosting ? "Yes" : "No"}
                      </span>
                      {geo.timezone && (
                        <span className="rounded border border-[#27272A] bg-[#111114] px-1.5 py-0.5 font-mono text-[10px] text-[#A1A1AA]">
                          {geo.timezone}
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-[#71717A]">
                      <span className="font-mono">{geo.asn || "ASN N/A"}</span>
                      <span className="font-mono">
                        {geo.provider}
                        {geo.cached ? " · cached" : ""}
                      </span>
                    </div>

                    {/* Shodan InternetDB Ports / Hostnames / CVEs */}
                    {((geo.ports && geo.ports.length > 0) ||
                      (geo.hostnames && geo.hostnames.length > 0) ||
                      (geo.vulns && geo.vulns.length > 0)) && (
                      <div className="mt-2 space-y-1.5 border-t border-[#27272A]/70 pt-2 text-[10px]">
                        {geo.ports && geo.ports.length > 0 && (
                          <div className="flex flex-wrap items-center gap-1">
                            <span className="text-[#71717A]">Open Ports:</span>
                            {geo.ports.map((port) => (
                              <span
                                key={port}
                                className="rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 font-mono text-emerald-400"
                              >
                                {port}
                              </span>
                            ))}
                          </div>
                        )}
                        {geo.hostnames && geo.hostnames.length > 0 && (
                          <div className="flex flex-wrap items-center gap-1">
                            <span className="text-[#71717A]">Hostnames:</span>
                            {geo.hostnames.slice(0, 4).map((hn) => (
                              <span
                                key={hn}
                                className="rounded border border-[#27272A] bg-[#111114] px-1.5 py-0.5 font-mono text-[#A1A1AA]"
                              >
                                {hn}
                              </span>
                            ))}
                          </div>
                        )}
                        {geo.vulns && geo.vulns.length > 0 && (
                          <div className="flex flex-wrap items-center gap-1">
                            <span className="text-rose-400">CVEs:</span>
                            {geo.vulns.slice(0, 5).map((cve) => (
                              <span
                                key={cve}
                                className="rounded border border-rose-500/30 bg-rose-500/10 px-1.5 py-0.5 font-mono text-rose-400"
                              >
                                {cve}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="text-[#71717A]">Metadata pending lookup.</div>
                )}
              </div>
            </div>

            {/* Linked context pills */}
            <div className="mt-3 space-y-2 border-t border-[#27272A] pt-3 text-[11px]">
              {item.linked_emails.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[#71717A]">Emails:</span>
                  {item.linked_emails.map((em) => (
                    <button
                      key={em}
                      type="button"
                      onClick={() => onPivotSearch(em, "email")}
                      className="rounded border border-[#27272A] bg-[#09090B] px-1.5 py-0.5 font-mono text-amber-300 hover:border-zinc-600"
                    >
                      {em}
                    </button>
                  ))}
                </div>
              )}

              {item.linked_discord_ids.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[#71717A]">Discord IDs:</span>
                  {item.linked_discord_ids.map((did) => (
                    <button
                      key={did}
                      type="button"
                      onClick={() => onPivotSearch(did, "discord_id")}
                      className="rounded border border-[#27272A] bg-[#09090B] px-1.5 py-0.5 font-mono text-zinc-300 hover:border-zinc-600"
                    >
                      {did}
                    </button>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[#71717A]">Sources:</span>
                {item.sources.map((src) => (
                  <span
                    key={src}
                    className="rounded bg-zinc-800/80 px-1.5 py-0.5 font-mono text-zinc-300"
                  >
                    {src}
                  </span>
                ))}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
};
