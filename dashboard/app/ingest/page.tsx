"use client";
import { useState, useRef, useCallback, DragEvent } from "react";
import { ingestText, ingestFile } from "@/lib/api";
import { Upload, CheckCircle, X, FileText, File, FileSpreadsheet, AlertCircle, Type } from "lucide-react";

type Tab = "text" | "file";
type JobStatus = "pending" | "uploading" | "done" | "error";
type FileJob = { id: string; file: File; title: string; status: JobStatus; result?: Record<string, unknown>; error?: string };

function fmt(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function FileIcon({ name }: { name: string }) {
  const ext = name.split(".").pop()?.toLowerCase();
  if (ext === "pdf")  return <File size={15} className="text-rose-400 shrink-0" />;
  if (ext === "docx") return <FileText size={15} className="text-blue-400 shrink-0" />;
  if (ext === "xlsx" || ext === "xls") return <FileSpreadsheet size={15} className="text-emerald-400 shrink-0" />;
  if (ext === "csv")  return <FileSpreadsheet size={15} className="text-amber-400 shrink-0" />;
  return <File size={15} className="text-gray-400 shrink-0" />;
}

function ResultCard({ result }: { result: Record<string, unknown> }) {
  return (
    <div className="mt-3 bg-emerald-900/20 border border-emerald-800/50 rounded-lg p-3">
      <div className="flex items-center gap-2 text-emerald-400 text-xs font-medium mb-2">
        <CheckCircle size={13} /> Ingested successfully
      </div>
      <div className="grid grid-cols-3 gap-2">
        {Object.entries(result).filter(([k]) => k !== "document_id").map(([k, v]) => (
          <div key={k} className="bg-gray-900/60 rounded p-2">
            <p className="text-xs text-gray-500 mb-0.5">{k.replace(/_/g, " ")}</p>
            <p className="text-xs font-semibold text-gray-200">{String(v)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function IngestPage() {
  const [tab, setTab] = useState<Tab>("file");

  // ── Text tab state ──────────────────────────────────────────
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [textLoading, setTextLoading] = useState(false);
  const [textResult, setTextResult] = useState<Record<string, unknown> | null>(null);
  const [textError, setTextError] = useState("");

  async function submitText(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !content.trim()) return;
    setTextLoading(true); setTextError(""); setTextResult(null);
    try {
      setTextResult(await ingestText({ title, content }));
      setTitle(""); setContent("");
    } catch (err: unknown) {
      setTextError(err instanceof Error ? err.message : "Ingest failed");
    }
    setTextLoading(false);
  }

  // ── File tab state ──────────────────────────────────────────
  const [jobs, setJobs] = useState<FileJob[]>([]);
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const addFiles = useCallback((files: FileList | File[]) => {
    const arr = Array.from(files);
    const newJobs: FileJob[] = arr.map(f => ({
      id: crypto.randomUUID(),
      file: f,
      title: f.name.replace(/\.[^.]+$/, ""),
      status: "pending",
    }));
    setJobs(prev => [...prev, ...newJobs]);
  }, []);

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault(); setDragging(false);
    if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
  }

  function removeJob(id: string) {
    setJobs(prev => prev.filter(j => j.id !== id));
  }

  function updateJob(id: string, patch: Partial<FileJob>) {
    setJobs(prev => prev.map(j => j.id === id ? { ...j, ...patch } : j));
  }

  async function runAll() {
    const pending = jobs.filter(j => j.status === "pending");
    for (const job of pending) {
      updateJob(job.id, { status: "uploading" });
      try {
        const result = await ingestFile(job.title || job.file.name, job.file);
        updateJob(job.id, { status: "done", result });
      } catch (err: unknown) {
        updateJob(job.id, { status: "error", error: err instanceof Error ? err.message : "Failed" });
      }
    }
  }

  const pendingCount = jobs.filter(j => j.status === "pending").length;
  const anyUploading = jobs.some(j => j.status === "uploading");

  return (
    <div className="p-8 max-w-2xl">
      <h1 className="text-2xl font-bold text-gray-100 mb-1">Ingest Document</h1>
      <p className="text-gray-500 text-sm mb-6">Upload files or paste text — chunked, embedded, stored in PGVector.</p>

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-900 border border-gray-800 rounded-lg p-1 mb-5 w-fit">
        {([["file", "Upload File", Upload], ["text", "Paste Text", Type]] as const).map(([id, label, Icon]) => (
          <button key={id} onClick={() => setTab(id)}
            className={`flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-colors
              ${tab === id ? "bg-indigo-600 text-white" : "text-gray-400 hover:text-gray-200"}`}>
            <Icon size={14} />{label}
          </button>
        ))}
      </div>

      {/* ── FILE TAB ── */}
      {tab === "file" && (
        <div className="space-y-4">
          {/* Drop zone */}
          <div
            onDragOver={e => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            onClick={() => fileRef.current?.click()}
            className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors
              ${dragging ? "border-indigo-500 bg-indigo-900/20" : "border-gray-700 hover:border-gray-600 bg-gray-900/50"}`}
          >
            <Upload size={28} className="mx-auto mb-3 text-gray-500" />
            <p className="text-sm text-gray-300 font-medium">Drop files here or click to browse</p>
            <p className="text-xs text-gray-500 mt-1">PDF · Word (.docx) · Excel (.xlsx, .xls) · CSV</p>
            <input ref={fileRef} type="file" multiple accept=".pdf,.docx,.xlsx,.xls,.csv"
              className="hidden" onChange={e => e.target.files && addFiles(e.target.files)} />
          </div>

          {/* Queue */}
          {jobs.length > 0 && (
            <div className="space-y-2">
              {jobs.map(job => (
                <div key={job.id} className="bg-gray-900 border border-gray-800 rounded-xl p-4">
                  <div className="flex items-start gap-3">
                    <FileIcon name={job.file.name} />
                    <div className="flex-1 min-w-0">
                      <input
                        value={job.title}
                        onChange={e => updateJob(job.id, { title: e.target.value })}
                        disabled={job.status !== "pending"}
                        className="w-full bg-gray-800 border border-gray-700 rounded px-3 py-1.5 text-sm text-gray-100 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:opacity-60"
                        placeholder="Document title"
                      />
                      <p className="text-xs text-gray-500 mt-1">{job.file.name} · {fmt(job.file.size)}</p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {job.status === "uploading" && <span className="text-xs text-indigo-400 animate-pulse">Ingesting…</span>}
                      {job.status === "done"      && <CheckCircle size={16} className="text-emerald-400" />}
                      {job.status === "error"     && <AlertCircle size={16} className="text-rose-400" />}
                      {job.status === "pending"   && (
                        <button onClick={() => removeJob(job.id)} className="text-gray-600 hover:text-gray-300">
                          <X size={15} />
                        </button>
                      )}
                    </div>
                  </div>
                  {job.status === "error"  && <p className="text-xs text-rose-400 mt-2 ml-6">{job.error}</p>}
                  {job.status === "done" && job.result && <ResultCard result={job.result} />}
                </div>
              ))}

              <div className="flex items-center justify-between pt-1">
                <button onClick={() => setJobs([])} className="text-xs text-gray-500 hover:text-gray-300">Clear all</button>
                <button onClick={runAll} disabled={pendingCount === 0 || anyUploading}
                  className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors">
                  <Upload size={14} />
                  {anyUploading ? "Ingesting…" : `Ingest ${pendingCount} file${pendingCount !== 1 ? "s" : ""}`}
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── TEXT TAB ── */}
      {tab === "text" && (
        <>
          <form onSubmit={submitText} className="bg-gray-900 border border-gray-800 rounded-xl p-5 space-y-4">
            <div>
              <label className="text-xs text-gray-500 uppercase tracking-wide block mb-1">Document Title</label>
              <input value={title} onChange={e => setTitle(e.target.value)} placeholder="e.g. Refund Policy v2"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-sm text-gray-100 placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-indigo-500" />
            </div>
            <div>
              <label className="text-xs text-gray-500 uppercase tracking-wide block mb-1">Content</label>
              <textarea value={content} onChange={e => setContent(e.target.value)} rows={10}
                placeholder="Paste your document text here…"
                className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-3 text-sm text-gray-100 placeholder-gray-600 resize-none focus:outline-none focus:ring-1 focus:ring-indigo-500 font-mono" />
            </div>
            <button type="submit" disabled={textLoading || !title.trim() || !content.trim()}
              className="flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-medium px-5 py-2 rounded-lg transition-colors">
              <Upload size={14} /> {textLoading ? "Ingesting…" : "Ingest"}
            </button>
          </form>
          {textError && <div className="mt-4 bg-rose-900/30 border border-rose-800 text-rose-400 text-sm rounded-lg px-4 py-3">{textError}</div>}
          {textResult && <div className="mt-4"><ResultCard result={textResult} /></div>}
        </>
      )}
    </div>
  );
}
