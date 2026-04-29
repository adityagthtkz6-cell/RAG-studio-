"use client";
import { useEffect, useState, useCallback } from "react";
import { fetchMetrics, type ApiLog } from "@/lib/api";
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";

type ChartPoint = { time: string; cost: number; cumulative: number };

function buildChartData(logs: ApiLog[]): ChartPoint[] {
  const sorted = [...logs].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
  let cumulative = 0;
  return sorted.map((log) => {
    const cost = Number(log.cost_usd ?? 0);
    cumulative += cost;
    return {
      time: new Date(log.created_at).toLocaleTimeString(),
      cost: parseFloat(cost.toFixed(6)),
      cumulative: parseFloat(cumulative.toFixed(6)),
    };
  });
}

export default function CostPage() {
  const [data, setData] = useState<ChartPoint[]>([]);
  const [totalCost, setTotalCost] = useState(0);
  const [totalEmbedTok, setTotalEmbedTok] = useState(0);
  const [totalChatTok, setTotalChatTok] = useState(0);

  const load = useCallback(async () => {
    try {
      const m = await fetchMetrics();
      setData(buildChartData(m.recent_logs));
      setTotalCost(m.total_cost_usd);
      setTotalEmbedTok(m.total_embedding_tokens);
      setTotalChatTok(m.total_prompt_tokens + m.total_completion_tokens);
    } catch {}
  }, []);

  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, [load]);

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold text-gray-100 mb-1">Cost Tracker</h1>
      <p className="text-gray-500 text-sm mb-6">Cumulative OpenAI spend across all API calls.</p>

      <div className="grid grid-cols-3 gap-4 mb-8">
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Total Spend</p>
          <p className="text-2xl font-bold text-rose-400">${totalCost.toFixed(6)}</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Embedding Tokens</p>
          <p className="text-2xl font-bold text-indigo-400">{totalEmbedTok.toLocaleString()}</p>
          <p className="text-xs text-gray-600 mt-1">@ $0.02 / 1M tokens</p>
        </div>
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <p className="text-xs text-gray-500 uppercase tracking-wide mb-1">Chat Tokens</p>
          <p className="text-2xl font-bold text-amber-400">{totalChatTok.toLocaleString()}</p>
          <p className="text-xs text-gray-600 mt-1">input $0.15 / output $0.60 per 1M</p>
        </div>
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-xl p-5 mb-6">
        <h2 className="text-sm font-semibold text-gray-300 mb-4">Cumulative Cost Over Time</h2>
        <ResponsiveContainer width="100%" height={240}>
          <AreaChart data={data} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="costGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#f43f5e" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#f43f5e" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
            <XAxis dataKey="time" tick={{ fill: "#6b7280", fontSize: 11 }} />
            <YAxis tick={{ fill: "#6b7280", fontSize: 11 }} tickFormatter={(v) => `$${v}`} />
            <Tooltip
              contentStyle={{ background: "#111827", border: "1px solid #374151", borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: "#9ca3af" }}
              formatter={(v: number) => [`$${v.toFixed(6)}`, "Cumulative cost"]}
            />
            <Area type="monotone" dataKey="cumulative" stroke="#f43f5e" fill="url(#costGrad)" strokeWidth={2} dot={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-gray-300 mb-4">Per-Call Cost</h2>
        <ResponsiveContainer width="100%" height={180}>
          <AreaChart data={data} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="perCallGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
            <XAxis dataKey="time" tick={{ fill: "#6b7280", fontSize: 11 }} />
            <YAxis tick={{ fill: "#6b7280", fontSize: 11 }} tickFormatter={(v) => `$${v}`} />
            <Tooltip
              contentStyle={{ background: "#111827", border: "1px solid #374151", borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: "#9ca3af" }}
              formatter={(v: number) => [`$${v.toFixed(6)}`, "Cost"]}
            />
            <Area type="monotone" dataKey="cost" stroke="#6366f1" fill="url(#perCallGrad)" strokeWidth={2} dot={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
