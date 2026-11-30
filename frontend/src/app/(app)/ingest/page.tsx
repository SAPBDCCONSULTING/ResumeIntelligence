"use client";

import { useEffect, useRef, useState } from "react";
import { getIngestStatus, ingestFiles, ingestText, type PersonType } from "@/lib/api";
import { useToast } from "@/components/ui/toast";

type Status = "uploading" | "pending" | "parsing" | "done" | "failed" | "error";

type Item = {
  key: string;
  filename: string | null;
  resumeId: string | null;
  status: Status;
  confidence: number | null;
};

const SOURCES = [
  { value: "upload", label: "Upload" },
  { value: "email", label: "Email" },
  { value: "naukri", label: "Naukri" },
  { value: "website", label: "Website" },
  { value: "whatsapp", label: "WhatsApp" },
];

const STATUS_LABEL: Record<Status, string> = {
  uploading: "Uploading…",
  pending: "Queued",
  parsing: "Parsing…",
  done: "Done",
  failed: "Failed",
  error: "Error",
};

export default function IngestPage() {
  const [personType, setPersonType] = useState<PersonType>("candidate");
  const [department, setDepartment] = useState("");
  const [designation, setDesignation] = useState("");
  const [source, setSource] = useState("upload");
  const [items, setItems] = useState<Item[]>([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const [text, setText] = useState("");
  const [textSource, setTextSource] = useState("email");
  const inputRef = useRef<HTMLInputElement>(null);
  const { toast } = useToast();

  async function uploadFiles(files: File[]) {
    if (files.length === 0) return;
    setBusy(true);
    setError("");
    try {
      const results = await ingestFiles(files, source, personType, department.trim() || undefined);
      const newItems: Item[] = results.map((r) => ({
        key: r.resume_id,
        filename: r.filename,
        resumeId: r.resume_id,
        status: "pending",
        confidence: null,
      }));
      setItems((prev) => [...newItems, ...prev]);
      toast(`Uploaded ${newItems.length} ${personType} resume(s)`);
    } catch {
      setError("Upload failed — check the backend is running.");
    } finally {
      setBusy(false);
    }
  }

  async function submitText() {
    if (!text.trim()) return;
    setBusy(true);
    setError("");
    try {
      const r = await ingestText(
        text.trim(),
        textSource,
        personType,
        department.trim() || undefined,
        designation.trim() || undefined
      );
      setItems((prev) => [
        { key: r.id, filename: "(pasted text)", resumeId: r.id, status: "pending", confidence: null },
        ...prev,
      ]);
      setText("");
      toast("Resume queued for parsing");
    } catch {
      setError("Ingest failed.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const active = items.filter((it) => it.resumeId && (it.status === "pending" || it.status === "parsing"));
    if (active.length === 0) return;

    const timer = setTimeout(async () => {
      await Promise.all(
        active.map(async (it) => {
          try {
            const s = await getIngestStatus(it.resumeId!);
            setItems((prev) =>
              prev.map((p) =>
                p.resumeId === it.resumeId
                  ? { ...p, status: s.parse_status as Status, confidence: s.parse_confidence }
                  : p
              )
            );
          } catch {
            setItems((prev) =>
              prev.map((p) => (p.resumeId === it.resumeId ? { ...p, status: "error" } : p))
            );
          }
        })
      );
    }, 1500);

    return () => clearTimeout(timer);
  }, [items]);

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragging(false);
    uploadFiles(Array.from(e.dataTransfer.files));
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Ingest resumes</h1>

      <div className="flex flex-wrap items-center gap-3">
        <span className="text-sm text-slate-500">Record type:</span>
        <div className="flex flex-wrap gap-1">
          {(["candidate", "employee", "alumni"] as const).map((pt) => (
            <button
              key={pt}
              onClick={() => setPersonType(pt)}
              className={`rounded-full px-3 py-1 text-sm capitalize ${
                personType === pt ? "bg-slate-900 text-white" : "border bg-white text-slate-600"
              }`}
            >
              {pt}
            </button>
          ))}
        </div>
        {personType === "employee" && (
          <div className="flex flex-wrap gap-2">
            <input
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="Department (e.g. Engineering)"
              className="rounded-lg border px-2.5 py-1 text-sm"
            />
            <input
              value={designation}
              onChange={(e) => setDesignation(e.target.value)}
              placeholder="Designation"
              className="rounded-lg border px-2.5 py-1 text-sm"
            />
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <span className="text-sm text-slate-500">Source:</span>
        <div className="flex flex-wrap gap-1">
          {SOURCES.map((s) => (
            <button
              key={s.value}
              onClick={() => setSource(s.value)}
              className={`rounded-full px-3 py-1 text-sm ${
                source === s.value ? "bg-slate-900 text-white" : "bg-white text-slate-600 border"
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-xl border-2 border-dashed p-10 text-center transition ${
          dragging ? "border-slate-900 bg-slate-100" : "border-slate-300 bg-white"
        }`}
      >
        <p className="text-sm text-slate-600">
          Drag & drop resumes here, or click to browse (PDF / DOCX / image)
        </p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.doc,.png,.jpg,.jpeg,.txt"
          className="hidden"
          onChange={(e) => {
            if (e.target.files) uploadFiles(Array.from(e.target.files));
            e.target.value = "";
          }}
        />
      </div>
      <div className="rounded-xl border bg-white p-4">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-medium">Paste resume text (simulate Email / WhatsApp)</h2>
          <select
            value={textSource}
            onChange={(e) => setTextSource(e.target.value)}
            className="rounded-lg border px-2 py-1.5 text-sm"
          >
            <option value="email">Email</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="website">Website</option>
          </select>
        </div>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste the raw resume text here…"
          className="min-h-[140px] w-full rounded-lg border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-slate-900"
        />
        <div className="mt-3 flex justify-end">
          <button
            onClick={submitText}
            disabled={busy || !text.trim()}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            Ingest text
          </button>
        </div>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {items.length > 0 && (
        <div className="overflow-hidden rounded-xl border bg-white">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-slate-500">
              <tr>
                <th className="px-4 py-2 font-medium">File</th>
                <th className="px-4 py-2 font-medium">Status</th>
                <th className="px-4 py-2 font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {items.map((it) => (
                <tr key={it.key} className="border-t">
                  <td className="px-4 py-2">{it.filename}</td>
                  <td className="px-4 py-2">
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs ${
                        it.status === "done"
                          ? "bg-green-100 text-green-700"
                          : it.status === "failed" || it.status === "error"
                          ? "bg-red-100 text-red-700"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {STATUS_LABEL[it.status]}
                    </span>
                  </td>
                  <td className="px-4 py-2 text-slate-600">
                    {it.confidence != null ? `${Math.round(it.confidence * 100)}%` : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

