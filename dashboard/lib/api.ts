// All calls go through /api/proxy/... so the browser never hits localhost:8000 directly.
// This means the Windsurf preview (and any reverse proxy) works without CORS issues.
const BASE = "/api/proxy";
const KEY  = process.env.NEXT_PUBLIC_API_KEY  ?? "";

export type IngestTextPayload = { title: string; content: string };
export type QueryPayload = {
  question: string;
  top_k?: number;
  similarity_threshold?: number;
  rerank?: boolean;
};

export type SourceChunk = {
  chunk_id: string;
  document_id: string;
  chunk_index: number;
  content_preview: string;
  similarity: number;
  rerank_score: number;
};

export type QueryResponse = {
  answer: string;
  sources: SourceChunk[];
  model: string;
  prompt_tokens: number;
  completion_tokens: number;
  embedding_cache_hit: boolean;
  cost_usd: number;
  latency_ms: number;
};

export type MetricsResponse = {
  total_queries: number;
  total_ingests: number;
  avg_latency_ms: number;
  cache_hit_rate: number;
  total_cost_usd: number;
  total_embedding_tokens: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  recent_logs: ApiLog[];
};

export type ApiLog = {
  id: string;
  created_at: string;
  endpoint: string;
  status_code: number;
  latency_ms: number;
  model: string | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  embedding_tokens: number | null;
  cost_usd: number | null;
  cache_hit: boolean | null;
  error_message: string | null;
};

function headers() {
  return { "X-API-Key": KEY, "Content-Type": "application/json" };
}

export async function ingestText(payload: IngestTextPayload) {
  const res = await fetch(`${BASE}/ingest/text`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function ingestFile(title: string, file: File) {
  const form = new FormData();
  form.append("title", title);
  form.append("file", file);
  const res = await fetch(`${BASE}/ingest/file`, {
    method: "POST",
    headers: { "X-API-Key": KEY },  // no Content-Type — browser sets multipart boundary
    body: form,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function queryBlocking(payload: QueryPayload): Promise<QueryResponse> {
  const res = await fetch(`${BASE}/query?stream=false`, {
    method: "POST",
    headers: headers(),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchMetrics(): Promise<MetricsResponse> {
  const res = await fetch(`${BASE}/metrics`, {
    headers: { "X-API-Key": KEY },
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
