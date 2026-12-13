import { useCallback, useEffect, useRef, useState } from "react";
import {
  Database,
  Globe,
  History,
  Layers,
  Network,
  Search,
  Shield,
  ShieldAlert,
} from "lucide-react";
import type {
  CollectorStatusResponse,
  ProviderCatalogItem,
  QueryType,
  SearchResponse,
  StatsResponse,
} from "./types/intel";
import { fetchCollectorStatus, fetchProviders, fetchStats, searchIntel } from "./lib/api";
import { SearchHero } from "./components/SearchHero";
import { ProfileHeader } from "./components/ProfileHeader";
import { OverviewTimelineTab } from "./components/OverviewTimelineTab";
import { BreachesTableTab } from "./components/BreachesTableTab";
import { IPIntelligenceTab } from "./components/IPIntelligenceTab";
import { CorrelationGraphTab } from "./components/CorrelationGraphTab";
import { ProviderIntelTab } from "./components/ProviderIntelTab";
import { ProviderConfigBanner } from "./components/ProviderConfigBanner";
import { CollectorIngestPanel } from "./components/CollectorIngestPanel";

type AppView = "investigate" | "collector";
type ResultTab = "overview" | "breaches" | "ip" | "providers" | "graph";

export function App() {
  const [view, setView] = useState<AppView>("investigate");
  const [query, setQuery] = useState("");
  const [queryType, setQueryType] = useState<QueryType>("auto");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [stats, setStats] = useState<StatsResponse | null>(null);
  const [collectorStatus, setCollectorStatus] = useState<CollectorStatusResponse | null>(null);
  const [providerCatalog, setProviderCatalog] = useState<ProviderCatalogItem[]>([]);
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null);
  const [activeTab, setActiveTab] = useState<ResultTab>("overview");
  const searchSeqRef = useRef(0);

  const loadMetadata = useCallback(async () => {
    try {
      const [s, c, p] = await Promise.all([
        fetchStats(),
        fetchCollectorStatus(),
        fetchProviders(),
      ]);
      setStats(s);
      setCollectorStatus(c);
      setProviderCatalog(p);
    } catch {
      // Keep UI operational even during transient startup
    }
  }, []);

  useEffect(() => {
    void loadMetadata();
  }, [loadMetadata]);

  const executeSearch = useCallback(
    async (overrideQuery?: string, overrideType?: QueryType) => {
      const targetQuery = (overrideQuery ?? query).trim();
      const targetType = overrideType ?? queryType;
      if (!targetQuery) return;

      const seq = ++searchSeqRef.current;
      setView("investigate");
      setQuery(targetQuery);
      setQueryType(targetType);
      setLoading(true);
      setError(null);

      try {
        const res = await searchIntel(targetQuery, targetType);
        if (seq === searchSeqRef.current) {
          setSearchResult(res);
        }
      } catch (err) {
        if (seq === searchSeqRef.current) {
          setError(err instanceof Error ? err.message : "Failed to execute search");
        }
      } finally {
        if (seq === searchSeqRef.current) {
          setLoading(false);
        }
      }
    },
    [query, queryType]
  );

  const handlePivotSearch = useCallback(
    (pivotQuery: string, pivotType: QueryType = "auto") => {
      void executeSearch(pivotQuery, pivotType);
    },
    [executeSearch]
  );

  const resetToHome = () => {
    setSearchResult(null);
    setError(null);
    setView("investigate");
  };

  const activeProvidersCount = providerCatalog.filter((p) => p.configured).length;

  return (
    <div className="flex min-h-screen flex-col bg-[#09090B] text-[#FAFAFA]">
      {/* Minimalist Top Bar */}
      <header className="no-print sticky top-0 z-30 border-b border-[#27272A] bg-[#09090B]/90 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6">
          <button
            type="button"
            onClick={resetToHome}
            className="flex items-center gap-2.5 text-left transition hover:opacity-85"
          >
            <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#27272A] bg-[#111114]">
              <Shield className="h-4 w-4 text-emerald-400" />
            </div>
            <div>
              <span className="text-sm font-semibold tracking-tight text-[#FAFAFA]">
                SentinelLens
              </span>
              <span className="ml-2 hidden rounded border border-[#27272A] bg-[#111114] px-1.5 py-0.5 font-mono text-[10px] text-[#71717A] sm:inline">
                OSINT // v2.0
              </span>
            </div>
          </button>

          <nav className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setView("investigate")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                view === "investigate"
                  ? "border border-[#27272A] bg-[#111114] text-[#FAFAFA]"
                  : "text-[#A1A1AA] hover:text-[#FAFAFA]"
              }`}
            >
              <Search className="h-3.5 w-3.5" />
              Investigate
            </button>
            <button
              type="button"
              onClick={() => {
                setView("collector");
                void loadMetadata();
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                view === "collector"
                  ? "border border-[#27272A] bg-[#111114] text-[#FAFAFA]"
                  : "text-[#A1A1AA] hover:text-[#FAFAFA]"
              }`}
            >
              <Database className="h-3.5 w-3.5" />
              Ingestion &amp; Providers
            </button>
          </nav>

          <div className="hidden items-center gap-3 font-mono text-[11px] text-[#A1A1AA] md:flex">
            {providerCatalog.length > 0 && (
              <span className="rounded border border-[#27272A] bg-[#111114] px-2 py-0.5 text-[10px]">
                {activeProvidersCount}/{providerCatalog.length} providers
              </span>
            )}
            <span className="inline-flex items-center gap-1.5">
              <span className={`h-2 w-2 rounded-full ${stats ? "bg-emerald-500" : "bg-amber-500"}`} />
              {stats ? `${stats.total_breaches.toLocaleString()} indexed` : "connecting..."}
            </span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {view === "collector" ? (
          <div className="space-y-4">
            <div className="border-b border-[#27272A] pb-4">
              <h1 className="text-xl font-semibold text-[#FAFAFA]">
                Data Ingestion, Providers &amp; Collector Control
              </h1>
              <p className="mt-1 text-xs text-[#A1A1AA]">
                Monitor active Tier 1/2 intelligence providers, Discord Gateway collection, and safely ingest UTF-8 datasets.
              </p>
            </div>
            <CollectorIngestPanel
              stats={stats}
              collector={collectorStatus}
              providers={providerCatalog}
              onRefresh={() => void loadMetadata()}
            />
          </div>
        ) : (
          <div className="space-y-6">
            <div className="no-print">
              <SearchHero
                query={query}
                onQueryChange={setQuery}
                queryType={queryType}
                onQueryTypeChange={setQueryType}
                onSubmit={(q, t) => void executeSearch(q, t)}
                loading={loading}
                stats={stats}
                compact={Boolean(searchResult)}
              />
            </div>

            {error && (
              <div className="mx-auto max-w-3xl rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-400">
                {error}
              </div>
            )}

            {searchResult && (
              <div className="space-y-4">
                <ProfileHeader data={searchResult} />

                <ProviderConfigBanner
                  providerResults={searchResult.provider_results}
                  pivotSummary={searchResult.pivot_summary}
                />

                {/* Investigation View Tabs */}
                <div className="no-print flex flex-wrap items-center gap-1.5 border-b border-[#27272A] pb-3">
                  <button
                    type="button"
                    onClick={() => setActiveTab("overview")}
                    className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "overview"
                        ? "border-zinc-600 bg-[#18181B] text-[#FAFAFA]"
                        : "border-transparent text-[#A1A1AA] hover:border-[#27272A] hover:text-[#FAFAFA]"
                    }`}
                  >
                    <History className="h-3.5 w-3.5" />
                    Overview &amp; Timeline
                    <span className="rounded bg-[#09090B] px-1.5 py-0.5 font-mono text-[10px] text-[#71717A]">
                      {searchResult.username_history.length}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveTab("breaches")}
                    className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "breaches"
                        ? "border-zinc-600 bg-[#18181B] text-[#FAFAFA]"
                        : "border-transparent text-[#A1A1AA] hover:border-[#27272A] hover:text-[#FAFAFA]"
                    }`}
                  >
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Breaches &amp; Leaks
                    <span className="rounded bg-[#09090B] px-1.5 py-0.5 font-mono text-[10px] text-[#71717A]">
                      {searchResult.breaches.length +
                        searchResult.provider_results
                          .filter((p) =>
                            [
                              "proxynova_comb",
                              "xposedornot",
                              "leakcheck",
                              "hudsonrock",
                              "hibp",
                              "snusbase",
                            ].includes(p.provider_id)
                          )
                          .reduce((acc, p) => acc + p.records.length, 0)}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveTab("ip")}
                    className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "ip"
                        ? "border-zinc-600 bg-[#18181B] text-[#FAFAFA]"
                        : "border-transparent text-[#A1A1AA] hover:border-[#27272A] hover:text-[#FAFAFA]"
                    }`}
                  >
                    <Globe className="h-3.5 w-3.5" />
                    IP Intelligence
                    <span className="rounded bg-[#09090B] px-1.5 py-0.5 font-mono text-[10px] text-[#71717A]">
                      {searchResult.correlated_ips.length}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveTab("providers")}
                    className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "providers"
                        ? "border-zinc-600 bg-[#18181B] text-[#FAFAFA]"
                        : "border-transparent text-[#A1A1AA] hover:border-[#27272A] hover:text-[#FAFAFA]"
                    }`}
                  >
                    <Layers className="h-3.5 w-3.5" />
                    Live Providers &amp; OSINT
                    <span className="rounded bg-[#09090B] px-1.5 py-0.5 font-mono text-[10px] text-emerald-400">
                      {searchResult.provider_results.filter((p) => p.status === "active").length}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveTab("graph")}
                    className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "graph"
                        ? "border-zinc-600 bg-[#18181B] text-[#FAFAFA]"
                        : "border-transparent text-[#A1A1AA] hover:border-[#27272A] hover:text-[#FAFAFA]"
                    }`}
                  >
                    <Network className="h-3.5 w-3.5" />
                    Correlation Graph
                    <span className="rounded bg-[#09090B] px-1.5 py-0.5 font-mono text-[10px] text-[#71717A]">
                      {searchResult.graph.nodes.length}
                    </span>
                  </button>
                </div>

                {/* Tab Panels */}
                {activeTab === "overview" && (
                  <OverviewTimelineTab data={searchResult} onPivotSearch={handlePivotSearch} />
                )}
                {activeTab === "breaches" && (
                  <BreachesTableTab
                    breaches={searchResult.breaches}
                    providerResults={searchResult.provider_results}
                    onPivotSearch={handlePivotSearch}
                  />
                )}
                {activeTab === "ip" && (
                  <IPIntelligenceTab
                    ips={searchResult.correlated_ips}
                    preEnriched={searchResult.ip_enrichment}
                    onPivotSearch={handlePivotSearch}
                  />
                )}
                {activeTab === "providers" && (
                  <ProviderIntelTab providerResults={searchResult.provider_results} />
                )}
                {activeTab === "graph" && (
                  <CorrelationGraphTab
                    graph={searchResult.graph}
                    graphKey={searchResult.query}
                    onPivotSearch={handlePivotSearch}
                  />
                )}
              </div>
            )}
          </div>
        )}
      </main>

      <footer className="no-print border-t border-[#27272A] py-4 text-center text-xs text-[#71717A]">
        <a
          href="https://github.com/0xxl-l"
          target="_blank"
          rel="noreferrer"
          className="transition hover:text-[#FAFAFA]"
        >
          SentinelLens · Built by <span className="font-mono text-[#A1A1AA]">0xxl-l</span>
        </a>
      </footer>
    </div>
  );
}

export default App;
