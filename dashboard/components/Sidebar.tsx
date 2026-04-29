"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutDashboard, Search, Upload, Activity, Zap } from "lucide-react";

const nav = [
  { href: "/",          label: "Overview",   icon: LayoutDashboard },
  { href: "/query",     label: "Playground", icon: Search },
  { href: "/ingest",    label: "Ingest",     icon: Upload },
  { href: "/logs",      label: "Live Logs",  icon: Activity },
  { href: "/cost",      label: "Cost",       icon: Zap },
];

export default function Sidebar() {
  const path = usePathname();
  return (
    <aside className="w-56 bg-gray-900 border-r border-gray-800 flex flex-col py-6 px-3 gap-1 shrink-0">
      <div className="px-3 mb-6">
        <span className="text-xs font-bold tracking-widest text-indigo-400 uppercase">RAG Studio</span>
      </div>
      {nav.map(({ href, label, icon: Icon }) => {
        const active = path === href;
        return (
          <Link
            key={href}
            href={href}
            className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors
              ${active ? "bg-indigo-600 text-white" : "text-gray-400 hover:bg-gray-800 hover:text-gray-100"}`}
          >
            <Icon size={16} />
            {label}
          </Link>
        );
      })}
    </aside>
  );
}
