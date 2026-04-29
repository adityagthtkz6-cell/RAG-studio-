"use client";
import { useEffect, useState, useCallback } from "react";
import { fetchMetrics, type MetricsResponse } from "@/lib/api";
import { Database, Zap, Clock, TrendingUp, RefreshCw } from "lucide-react";

function MetricCard({
  label, value, sub, icon: Icon, color,
}: { label: string; value: string; sub?: string; icon: React.ElementType; color: string }) {
  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-5 flex items-start gap-4">
      <div className={`p-2 rounded-lg ${color}`}>
        <Icon size={20} />
      </div>
      <div>
        <p className="text-xs text-gray-500 uppercase tracking-wide">{label}</p>
        <p className="text-2xl font-bold text-gray-100 mt-0.5">{value}</p>
        {sub && <p className="text-xs text-gray-500 mt-0.5">{sub}</p>}
      </div>
    </div>
  );
}

export default function OverviewPage() {
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try { setMetrics(await fetchMetrics()); } catch {}
    setLoading(false);
  }, []);

  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, [load]);

  const m = metrics;
  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-gray-100">Overview</h1>
          <p className="text-gray-500 text-sm mt-1">Live metrics from api_logs · refreshes every 15s</p>
        </div>
        <button onClick={load} className="flex items-center gap-2 text-xs text-gray-400 hover:text-gray-200 bg-gray-800 px-3 py-2 rounded-lg">
          <RefreshCw size={13} className={loading ? "animate-spin" : ""} /> Refresh
        </button>
      </div>

      {loading && !m ? (
        <div className="text-gray-500 text-sm">Loading…</div>
      ) : m ? (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
            <MetricCard label="Total Queries"    value={m.total_queries.toString()}        icon={Database}   color="bg-indigo-900/50 text-indigo-400" />
            <MetricCard label="Avg Latency"      value={`${m.avg_latency_ms.toFixed(0)}ms`} icon={Clock}    color="bg-amber-900/50 text-amber-400" />
            <MetricCard label="Cache Hit Rate"   value={`${(m.cache_hit_rate * 100).toFixed(0)}%`} icon={Zap} color="bg-emerald-900/50 text-emerald-400" sub="embedding cache" />
            <MetricCard label="Total Cost"       value={`$${m.total_cost_usd.toFixed(6)}`} icon={TrendingUp} color="bg-rose-900/50 text-rose-400" />
          </div>

          <div className="grid grid-cols-3 gap-4 mb-8">
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Embedding Tokens</p>
              <p className="text-xl font-bold">{m.total_embedding_tokens.toLocaleString()}</p>
            </div>
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Prompt Tokens</p>
              <p className="text-xl font-bold">{m.total_prompt_tokens.toLocaleString()}</p>
            </div>
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Completion Tokens</p>
              <p className="text-xl font-bold">{m.total_completion_tokens.toLocaleString()}</p>
            </div>
          </div>

          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h2 className="text-sm font-semibold text-gray-300 mb-4">Recent API Calls</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-gray-500 border-b border-gray-800">
                    <th className="text-left pb-2 font-medium">Time</th>
                    <th className="text-left pb-2 font-medium">Endpoint</th>
                    <th className="text-left pb-2 font-medium">Status</th>
                    <th className="text-left pb-2 font-medium">Latency</th>
                    <th className="text-left pb-2 font-medium">Cache</th>
                    <th className="text-left pb-2 font-medium">Cost</th>
                  </tr>
                </thead>
                <tbody>
                  {m.recent_logs.map((log) => (
                    <tr key={log.id} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                      <td className="py-2 text-gray-500">{new Date(log.created_at).toLocaleTimeString()}</td>
                      <td className="py-2 font-mono text-indigo-400">{log.endpoint}</td>
                      <td className="py-2">
                        <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${log.status_code < 300 ? "bg-emerald-900/50 text-emerald-400" : "bg-rose-900/50 text-rose-400"}`}>
                          {log.status_code}
                        </span>
                      </td>
                      <td className="py-2 text-gray-300">{log.latency_ms}ms</td>
                      <td className="py-2">{log.cache_hit == null ? "—" : log.cache_hit ? <span className="text-emerald-400">HIT</span> : <span className="text-gray-500">MISS</span>}</td>
                      <td className="py-2 text-gray-400">{log.cost_usd != null ? `$${Number(log.cost_usd).toFixed(6)}` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : <div className="text-red-400 text-sm">Failed to load metrics. Is the backend running?</div>}
    </div>
  );
}
