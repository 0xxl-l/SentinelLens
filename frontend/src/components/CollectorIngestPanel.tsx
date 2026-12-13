import React, { useRef, useState } from "react";
import {
  Activity,
  CheckCircle2,
  Database,
  FileUp,
  Layers,
  Loader2,
  Radio,
  Server,
  ShieldCheck,
  UploadCloud,
} from "lucide-react";
import type {
  CollectorStatusResponse,
  IngestResponse,
  ProviderCatalogItem,
  StatsResponse,
} from "../types/intel";
import { ingestDatasetFile } from "../lib/api";
import { formatUtcTimestamp } from "../lib/format";

interface CollectorIngestPanelProps {
  stats: StatsResponse | null;
  collector: CollectorStatusResponse | null;
  providers: ProviderCatalogItem[];
  onRefresh: () => void;
}

export const CollectorIngestPanel: React.FC<CollectorIngestPanelProps> = ({
  stats,
  collector,
  providers,
  onRefresh,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [sourceName, setSourceName] = useState("");
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<IngestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFilePick = (file: File | undefined | null) => {
    if (!file) return;
    setSelectedFile(file);
    setResult(null);
    setError(null);
    if (!sourceName.trim()) {
      const stem = file.name.replace(/\.[^.]+$/, "");
      setSourceName(stem);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setError(null);
    setResult(null);
    try {
      const res = await ingestDatasetFile(selectedFile, sourceName);
      setResult(res);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const collectorStatus = collector?.status ?? "unconfigured";
  const statusPill =
    collectorStatus === "online"
      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
      : collectorStatus === "offline"
      ? "border-rose-500/30 bg-rose-500/10 text-rose-400"
      : "border-amber-500/30 bg-amber-500/10 text-amber-400";

  return (
    <div className="space-y-5">
      {/* Multi-Provider Engine Status */}
      <div className="rounded-xl border border-[#27272A] bg-[#111114] p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-[#FAFAFA]">
            <Layers className="h-4 w-4 text-emerald-400" />
            Active Free &amp; Live Intelligence Providers
          </h3>
          <span className="font-mono text-xs text-emerald-400">
            {providers.filter((p) => p.configured).length} active
          </span>
        </div>

        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {providers
            .filter((p) => p.configured)
            .map((p) => (
              <div
                key={p.provider_id}
                className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-2.5 text-xs"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 font-medium text-[#FAFAFA]">
                    <span className="truncate">{p.name}</span>
                    <span className="rounded border border-[#27272A] px-1 py-0.5 font-mono text-[9px] text-[#71717A]">
                      T{p.tier}
                    </span>
                  </div>
                  <div className="mt-0.5 truncate font-mono text-[10px] text-[#71717A]">
                    {p.supported_types.join(", ")}
                  </div>
                </div>
                <span className="ml-2 shrink-0 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-400">
                  active
                </span>
              </div>
            ))}
        </div>
        {providers.some((p) => !p.configured) && (
          <details className="mt-3 border-t border-[#27272A] pt-2.5 text-xs text-[#71717A]">
            <summary className="cursor-pointer select-none hover:text-[#FAFAFA]">
              Optional Paid Upgrades ({providers.filter((p) => !p.configured).length} unconfigured)
            </summary>
            <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
              {providers
                .filter((p) => !p.configured)
                .map((p) => (
                  <div
                    key={p.provider_id}
                    className="flex items-center justify-between rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-2"
                  >
                    <span className="text-[#A1A1AA]">{p.name}</span>
                    <span className="font-mono text-[10px] text-[#71717A]">optional .env key</span>
                  </div>
                ))}
            </div>
          </details>
        )}
      </div>

      {/* Top Grid: Collector Status + Table Metrics */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-[#27272A] bg-[#111114] p-5">
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-[#FAFAFA]">
              <Radio className="h-4 w-4 text-emerald-400" />
              Discord Gateway Collector
            </h3>
            <span className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] uppercase ${statusPill}`}>
              {collectorStatus}
            </span>
          </div>

          <p className="mt-2 text-xs text-[#A1A1AA]">
            Standalone listener (<code className="text-zinc-300">tools/discord_collector.py</code>) streaming
            username updates, member nick changes, and messages into SQLite WAL storage.
          </p>

          <dl className="mt-4 grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <dt className="text-[#71717A]">Bot Identity</dt>
              <dd className="mt-1 truncate font-mono text-[#FAFAFA]">
                {collector?.bot_tag || "Not connected"}
              </dd>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <dt className="text-[#71717A]">Guilds / Events Written</dt>
              <dd className="mt-1 font-mono text-[#FAFAFA]">
                {collector?.guilds_count ?? 0} guilds · {(collector?.events_written ?? 0).toLocaleString()} events
              </dd>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <dt className="text-[#71717A]">Last Heartbeat</dt>
              <dd className="mt-1 font-mono text-[#FAFAFA]">
                {collector?.last_heartbeat ? formatUtcTimestamp(collector.last_heartbeat) : "Never"}
              </dd>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <dt className="text-[#71717A]">Storage Engine</dt>
              <dd className="mt-1 truncate font-mono text-[11px] text-[#A1A1AA]">
                {collector?.storage_engine || "SQLite (WAL Mode)"}
              </dd>
            </div>
          </dl>
        </div>

        {/* Database Table Counts */}
        <div className="rounded-xl border border-[#27272A] bg-[#111114] p-5">
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-[#FAFAFA]">
              <Database className="h-4 w-4 text-[#A1A1AA]" />
              SQLite Index Health &amp; Table Counts
            </h3>
            <span className="inline-flex items-center gap-1 rounded border border-[#27272A] bg-[#09090B] px-2 py-0.5 font-mono text-[11px] text-emerald-400">
              <Server className="h-3 w-3" /> WAL Mode
            </span>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <div className="text-[#71717A]">breaches</div>
              <div className="mt-1 font-mono text-lg font-semibold text-[#FAFAFA]">
                {(stats?.total_breaches ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <div className="text-[#71717A]">discord_users</div>
              <div className="mt-1 font-mono text-lg font-semibold text-[#FAFAFA]">
                {(stats?.tracked_users ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <div className="text-[#71717A]">username_history</div>
              <div className="mt-1 font-mono text-lg font-semibold text-[#FAFAFA]">
                {(stats?.username_history_count ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <div className="text-[#71717A]">indexed_messages</div>
              <div className="mt-1 font-mono text-lg font-semibold text-[#FAFAFA]">
                {(stats?.indexed_messages_count ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <div className="text-[#71717A]">unique_emails</div>
              <div className="mt-1 font-mono text-lg font-semibold text-[#FAFAFA]">
                {(stats?.unique_emails ?? 0).toLocaleString()}
              </div>
            </div>
            <div className="rounded-lg border border-[#27272A] bg-[#09090B] p-3">
              <div className="text-[#71717A]">unique_ips</div>
              <div className="mt-1 font-mono text-lg font-semibold text-[#FAFAFA]">
                {(stats?.unique_ips ?? 0).toLocaleString()}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Drag & Drop Dataset Uploader */}
      <div className="rounded-xl border border-[#27272A] bg-[#111114] p-5">
        <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="flex items-center gap-2 text-sm font-semibold text-[#FAFAFA]">
              <FileUp className="h-4 w-4 text-[#A1A1AA]" />
              Safe Dataset Ingestion &amp; Normalization
            </h3>
            <p className="mt-1 text-xs text-[#A1A1AA]">
              Strict UTF-8 text-only streaming parser (<code className="text-zinc-300">.csv</code>,{" "}
              <code className="text-zinc-300">.json</code>, <code className="text-zinc-300">.jsonl</code>,{" "}
              <code className="text-zinc-300">.txt</code>). Binaries, NUL bytes, and archives are automatically rejected.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 rounded border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 font-mono text-[11px] text-emerald-400">
            <ShieldCheck className="h-3.5 w-3.5" /> Text-Only Guardrail
          </span>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            handleFilePick(e.dataTransfer.files?.[0]);
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed p-8 text-center transition ${
            dragging
              ? "border-emerald-500 bg-emerald-500/5"
              : "border-[#27272A] bg-[#09090B] hover:border-zinc-500"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.json,.jsonl,.txt"
            className="hidden"
            onChange={(e) => handleFilePick(e.target.files?.[0])}
          />
          <UploadCloud className="mb-3 h-7 w-7 text-[#A1A1AA]" />
          {selectedFile ? (
            <>
              <p className="font-mono text-sm font-medium text-[#FAFAFA]">{selectedFile.name}</p>
              <p className="mt-1 font-mono text-xs text-[#71717A]">
                {(selectedFile.size / 1024).toFixed(1)} KB · Click to replace file
              </p>
            </>
          ) : (
            <>
              <p className="text-sm font-medium text-[#FAFAFA]">
                Drop a UTF-8 CSV, JSON, JSONL, or TXT dataset here, or click to browse
              </p>
              <p className="mt-1 text-xs text-[#71717A]">
                Supported fields: discord_id, email, username, ip_address, password_hash, source, leaked_at
              </p>
            </>
          )}
        </div>

        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label className="mb-1.5 block text-xs font-medium text-[#A1A1AA]">
              Dataset Source Label (optional override)
            </label>
            <input
              type="text"
              value={sourceName}
              onChange={(e) => setSourceName(e.target.value)}
              placeholder="e.g., ForumArchive_2025"
              className="w-full rounded-lg border border-[#27272A] bg-[#09090B] px-3 py-2 font-mono text-xs text-[#FAFAFA] placeholder-[#71717A] focus:border-zinc-500 focus:outline-none"
            />
          </div>

          <button
            type="button"
            disabled={!selectedFile || uploading}
            onClick={handleUpload}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#FAFAFA] px-5 py-2 text-xs font-semibold text-[#09090B] transition hover:bg-zinc-200 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {uploading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Indexing...
              </>
            ) : (
              <>
                <Activity className="h-3.5 w-3.5" />
                Index Dataset
              </>
            )}
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-400">
            Ingestion rejected: {error}
          </div>
        )}

        {result && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-300">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                Indexed <strong className="font-mono">{result.filename}</strong> under source{" "}
                <strong className="font-mono">{result.source}</strong>
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-4 font-mono">
              <span>Processed: {result.rows_processed}</span>
              <span>Inserted: {result.rows_inserted}</span>
              <span>Deduplicated: {result.rows_deduplicated}</span>
              <span>{result.duration_ms} ms</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
