"use client";
import { useState } from "react";
import { queryBlocking, type QueryResponse, type SourceChunk } from "@/lib/api";
import { Search, ChevronDown, ChevronUp, Zap } from "lucide-react";

function SourceCard({ s, i }: { s: SourceChunk; i: number }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="bg-gray-800 border border-gray-700 rounded-lg p-4">
      <button onClick={() => setOpen(!open)} className="w-full flex items-center justify-between text-left">
        <div className="flex items-center gap-3">
          <span className="text-xs bg-indigo-900/60 text-indigo-400 px-2 py-0.5 rounded font-mono">[{i}]</span>
          <span className="text-xs text-gray-400">
            similarity <span className="text-amber-400 font-medium">{(s.similarity * 100).toFixed(1)}%</span>
            {" · "}rerank <span className="text-emerald-400 font-medium">{(s.rerank_score * 100).toFixed(1)}%</span>
          </span>
        </div>
        {open ? <ChevronUp size={14} className="text-gray-500" /> : <ChevronDown size={14} className="text-gray-500" />}
      </button>
      {open && (
        <p className="mt-3 text-xs text-gray-300 leading-relaxed border-t border-gray-700 pt-3 font-mono whitespace-pre-wrap">
          {s.content_preview}
        </p>
      )}
    </div>
  );
}

export default function QueryPage() {
  const [question, setQuestion] = useState("");
  const [topK, setTopK] = useState(5);
  const [rerank, setRerank] = useState(true);
  const [result, setResult] = useState<QueryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setLoading(true); setError(""); setResult(null);
    try {
      setResult(await queryBlocking({ question, top_k: topK, rerank }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Request failed");
    }
    setLoading(false);
  }

  return (
    <div className="p-8 max-w-4xl">
      <h1 className="text-2xl font-bold text-gray-100 mb-1">Query Playground</h1>
      <p className="text-gray-500 text-sm mb-6">Ask a question — see the answer, sources, and full call metadata.</p>

      <form onSubmit={submit} className="bg-gray-900 border border-gray-800 rounded-xl p-5 mb-6">
        <textarea
          value={question}
          onChange={e => setQuestion(e.target.value)}
          rows={3}
          placeholder="What is the refund policy?"
          className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-3 text-sm text-gray-100 placeholder-gray-600 resize-none focus:outline-none focus:ring-1 focus:ring-indigo-500 mb-3"
        />
        <div className="flex items-center gap-4 mb-3">
          <label className="flex items-center gap-2 text-xs text-gray-400">
            Top-K
            <input type="number" min={1} max={10} value={topK} onChange={e => setTopK(Number(e.target.value))}
              className="w-14 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200 text-center" />
          </label>
          <label className="flex items-center gap-2 text-xs text-gray-400 cursor-pointer">
            <input type="checkbox" checked={rerank} onChange={e => setRerank(e.target.checked)} className="accent-indigo-500" />
            Keyword re-rank
          </label>
        </div>
        <button type="submit" disabled={loading || !question.trim()}
          className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors">
          <Search size={14} /> {loading ? "Querying…" : "Ask"}
        </button>
      </form>

      {error && <div className="bg-rose-900/30 border border-rose-800 text-rose-400 text-sm rounded-lg px-4 py-3 mb-4">{error}</div>}

      {result && (
        <div className="space-y-5">
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h2 className="text-xs text-gray-500 uppercase tracking-wide mb-3">Answer</h2>
            <p className="text-gray-100 text-sm leading-relaxed">{result.answer}</p>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              { label: "Latency", value: `${result.latency_ms}ms` },
              { label: "Prompt Tokens", value: result.prompt_tokens },
              { label: "Completion Tokens", value: result.completion_tokens },
              { label: "Cost", value: `$${result.cost_usd.toFixed(6)}` },
            ].map(({ label, value }) => (
              <div key={label} className="bg-gray-900 border border-gray-800 rounded-lg p-3">
                <p className="text-xs text-gray-500 mb-1">{label}</p>
                <p className="text-sm font-semibold text-gray-200">{value}</p>
              </div>
            ))}
          </div>

          <div className="flex items-center gap-2 text-xs text-gray-500">
            <Zap size={12} className={result.embedding_cache_hit ? "text-emerald-400" : "text-gray-600"} />
            Embedding {result.embedding_cache_hit ? <span className="text-emerald-400">cache HIT ($0)</span> : <span className="text-gray-400">cache MISS</span>}
            <span className="ml-2">· Model: <span className="text-indigo-400">{result.model}</span></span>
          </div>

          {result.sources.length > 0 && (
            <div>
              <h2 className="text-xs text-gray-500 uppercase tracking-wide mb-3">Sources ({result.sources.length})</h2>
              <div className="space-y-2">
                {result.sources.map((s, i) => <SourceCard key={s.chunk_id} s={s} i={i + 1} />)}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
