import type {
  CollectorStatusResponse,
  IPIntelResponse,
  IngestResponse,
  ProviderCatalogItem,
  QueryType,
  SearchResponse,
  StatsResponse,
} from "../types/intel";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (data?.detail) detail = String(data.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function fetchStats(): Promise<StatsResponse> {
  const res = await fetch(apiUrl("/api/v1/stats"));
  return handleResponse<StatsResponse>(res);
}

export async function fetchProviders(): Promise<ProviderCatalogItem[]> {
  const res = await fetch(apiUrl("/api/v1/providers"));
  return handleResponse<ProviderCatalogItem[]>(res);
}

export async function searchIntel(query: string, type: QueryType = "auto"): Promise<SearchResponse> {
  const params = new URLSearchParams({ q: query, type });
  const res = await fetch(apiUrl(`/api/v1/search?${params.toString()}`));
  return handleResponse<SearchResponse>(res);
}

export async function fetchIpIntel(ipAddress: string): Promise<IPIntelResponse> {
  const res = await fetch(apiUrl(`/api/v1/ip/${encodeURIComponent(ipAddress)}`));
  return handleResponse<IPIntelResponse>(res);
}

export async function fetchCollectorStatus(): Promise<CollectorStatusResponse> {
  const res = await fetch(apiUrl("/api/v1/collector/status"));
  return handleResponse<CollectorStatusResponse>(res);
}

export async function ingestDatasetFile(file: File, source?: string): Promise<IngestResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (source && source.trim()) {
    formData.append("source", source.trim());
  }
  const res = await fetch(apiUrl("/api/v1/ingest"), {
    method: "POST",
    body: formData,
  });
  return handleResponse<IngestResponse>(res);
}
