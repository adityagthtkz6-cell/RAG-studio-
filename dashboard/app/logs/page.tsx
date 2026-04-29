"use client";
import { useEffect, useState, useCallback } from "react";
import { supabase } from "@/lib/supabase";
import { fetchMetrics, type ApiLog } from "@/lib/api";
import { Activity, RefreshCw } from "lucide-react";

export default function LogsPage() {
  const [logs, setLogs] = useState<ApiLog[]>([]);
  const [selected, setSelected] = useState<ApiLog | null>(null);
  const [realtimeOk, setRealtimeOk] = useState(false);

  // Initial load via backend /metrics proxy — always works regardless of RLS
  const loadInitial = useCallback(async () => {
    try {
      const m = await fetchMetrics();
      if (m.recent_logs?.length) setLogs(m.recent_logs as ApiLog[]);
    } catch {}
  }, []);

  useEffect(() => {
    loadInitial();

    // Realtime subscription for new rows — requires anon SELECT grant on api_logs
    // Run infra/sql/0002_rls_anon_read.sql in Supabase to enable this
    const channel = supabase
      .channel("api_logs_live")
      .on("postgres_changes", { event: "INSERT", schema: "public", table: "api_logs" },
        (payload) => {
          setRealtimeOk(true);
          setLogs(prev => [payload.new as ApiLog, ...prev.slice(0, 49)]);
        }
      )
      .subscribe((status) => {
        if (status === "SUBSCRIBED") setRealtimeOk(true);
      });

    // Fallback poll every 10s in case Realtime isn't enabled yet
    const poll = setInterval(loadInitial, 10000);

    return () => { supabase.removeChannel(channel); clearInterval(poll); };
  }, [loadInitial]);

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-2">
          <Activity size={18} className="text-indigo-400" />
          <h1 className="text-2xl font-bold text-gray-100">Live API Logs</h1>
          {realtimeOk
            ? <span className="ml-2 text-xs bg-emerald-900/50 text-emerald-400 px-2 py-0.5 rounded-full">● Realtime</span>
            : <span className="ml-2 text-xs bg-amber-900/50 text-amber-400 px-2 py-0.5 rounded-full">⟳ Polling 10s</span>
          }
        </div>
        <button onClick={loadInitial} className="flex items-center gap-2 text-xs text-gray-400 hover:text-gray-200 bg-gray-800 px-3 py-2 rounded-lg">
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-5 gap-4">
        <div className="col-span-3 bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-gray-800/50">
              <tr className="text-gray-500">
                <th className="text-left px-4 py-3 font-medium">Time</th>
                <th className="text-left px-4 py-3 font-medium">Endpoint</th>
                <th className="text-left px-4 py-3 font-medium">Status</th>
                <th className="text-left px-4 py-3 font-medium">Latency</th>
                <th className="text-left px-4 py-3 font-medium">Cache</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => (
                <tr key={log.id}
                  onClick={() => setSelected(log)}
                  className={`border-t border-gray-800/50 cursor-pointer transition-colors ${selected?.id === log.id ? "bg-indigo-900/20" : "hover:bg-gray-800/30"}`}>
                  <td className="px-4 py-2.5 text-gray-500">{new Date(log.created_at).toLocaleTimeString()}</td>
                  <td className="px-4 py-2.5 font-mono text-indigo-400">{log.endpoint}</td>
                  <td className="px-4 py-2.5">
                    <span className={`px-1.5 py-0.5 rounded font-medium ${log.status_code < 300 ? "bg-emerald-900/50 text-emerald-400" : "bg-rose-900/50 text-rose-400"}`}>
                      {log.status_code}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-gray-300">{log.latency_ms}ms</td>
                  <td className="px-4 py-2.5">
                    {log.cache_hit == null ? <span className="text-gray-600">—</span>
                      : log.cache_hit ? <span className="text-emerald-400">HIT</span>
                      : <span className="text-gray-500">MISS</span>}
                  </td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-600">Waiting for API calls…</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="col-span-2">
          {selected ? (
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5 space-y-4 text-xs sticky top-4">
              <h2 className="text-sm font-semibold text-gray-300">API Inspector</h2>
              <div className="space-y-1 text-gray-400">
                <div className="flex justify-between"><span>Endpoint</span><span className="text-indigo-400 font-mono">{selected.endpoint}</span></div>
                <div className="flex justify-between"><span>Status</span><span className={selected.status_code < 300 ? "text-emerald-400" : "text-rose-400"}>{selected.status_code}</span></div>
                <div className="flex justify-between"><span>Latency</span><span className="text-gray-200">{selected.latency_ms}ms</span></div>
                <div className="flex justify-between"><span>Model</span><span className="text-gray-200">{selected.model ?? "—"}</span></div>
                <div className="flex justify-between"><span>Prompt Tokens</span><span className="text-gray-200">{selected.prompt_tokens ?? "—"}</span></div>
                <div className="flex justify-between"><span>Completion Tokens</span><span className="text-gray-200">{selected.completion_tokens ?? "—"}</span></div>
                <div className="flex justify-between"><span>Embedding Tokens</span><span className="text-gray-200">{selected.embedding_tokens ?? "—"}</span></div>
                <div className="flex justify-between"><span>Cost</span><span className="text-gray-200">{selected.cost_usd != null ? `$${Number(selected.cost_usd).toFixed(6)}` : "—"}</span></div>
                <div className="flex justify-between"><span>Cache</span><span>{selected.cache_hit == null ? "—" : selected.cache_hit ? <span className="text-emerald-400">HIT</span> : <span className="text-gray-500">MISS</span>}</span></div>
              </div>
              {selected.error_message && (
                <div className="bg-rose-900/30 border border-rose-800 rounded-lg p-3 text-rose-400">{selected.error_message}</div>
              )}
              <div>
                <p className="text-gray-500 mb-1">Time</p>
                <p className="text-gray-300">{new Date(selected.created_at).toLocaleString()}</p>
              </div>
            </div>
          ) : (
            <div className="bg-gray-900 border border-gray-800 border-dashed rounded-xl p-8 text-center text-gray-600 text-xs">
              Click a row to inspect the full API call
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
