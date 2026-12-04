"use client";

import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import {
  applyReply,
  getEnrichmentPending,
  sendNudge,
  type EnrichmentCandidate,
} from "@/lib/api";
import { useToast } from "@/components/ui/toast";
import { EmptyState } from "@/components/ui/empty-state";
import { TableSkeleton } from "@/components/ui/skeleton";

const FIELD_LABEL: Record<string, string> = {
  notice_period: "Notice period (days)",
  current_ctc: "Current CTC (LPA)",
  expected_ctc: "Expected CTC (LPA)",
  availability: "Available from (YYYY-MM-DD)",
  current_project: "Current project",
};

function Row({ c, onReload }: { c: EnrichmentCandidate; onReload: () => void }) {
  const [field, setField] = useState(c.missing_fields[0] ?? "notice_period");
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const { toast } = useToast();

  async function nudge() {
    setBusy(true);
    await sendNudge(c.id, "email");
    setBusy(false);
    toast("Nudge sent", "info");
    onReload();
  }

  async function reply() {
    if (!value.trim()) return;
    setBusy(true);
    await applyReply(c.id, field, value.trim());
    setValue("");
    setBusy(false);
    toast("Reply saved");
    onReload();
  }

  return (
    <tr className="border-t">
      <td className="px-4 py-3">
        <div className="font-medium">{c.name ?? "Unknown"}</div>
        <div className="text-xs text-slate-500">{c.location ?? "—"}</div>
      </td>
      <td className="px-4 py-3">
        <div className="flex flex-wrap gap-1">
          {c.missing_fields.map((f) => (
            <span key={f} className="rounded-full bg-amber-100 px-2 py-0.5 text-xs text-amber-700">
              {FIELD_LABEL[f]}
            </span>
          ))}
          {c.missing_fields.length === 0 && <span className="text-xs text-green-600">Complete</span>}
        </div>
      </td>
      <td className="px-4 py-3">
        {c.nudged ? (
          <span className="text-xs text-slate-400">Nudged</span>
        ) : (
          <button
            onClick={nudge}
            disabled={busy}
            className="rounded-lg border px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-50"
          >
            Send nudge
          </button>
        )}
      </td>
      <td className="px-4 py-3">
        {c.missing_fields.length === 0 ? (
          <span className="text-xs text-slate-400">—</span>
        ) : (
          <div className="flex items-center gap-2">
            <select
              value={field}
              onChange={(e) => setField(e.target.value)}
              className="rounded-lg border px-2 py-1.5 text-sm"
            >
              {c.missing_fields.map((f) => (
                <option key={f} value={f}>
                  {FIELD_LABEL[f]}
                </option>
              ))}
            </select>
            <input
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder={
                field === "notice_period"
                  ? "30"
                  : field === "availability"
                  ? "2026-12-15"
                  : field === "current_project"
                  ? "Project X"
                  : "12.5"
              }
              className="w-32 rounded-lg border px-2 py-1.5 text-sm"
            />
            <button
              onClick={reply}
              disabled={busy || !value.trim()}
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-sm text-white hover:bg-slate-800 disabled:opacity-50"
            >
              Save
            </button>
          </div>
        )}
      </td>
    </tr>
  );
}

export default function EnrichmentPage() {
  const [items, setItems] = useState<EnrichmentCandidate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    try {
      setItems(await getEnrichmentPending());
    } catch {
      setError("Failed to load");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  if (loading) {
    return (
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <TableSkeleton rows={5} />
      </div>
    );
  }
  if (error) return <p className="text-sm text-red-600">{error}</p>;

  if (items.length === 0) {
    return (
      <EmptyState
        icon={Sparkles}
        title="All caught up"
        description="Every candidate has notice period and CTC filled in. Nice work!"
      />
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">Enrichment</h1>
        <p className="mt-1 text-sm text-slate-500">
          Candidates missing notice period or CTC. Send a (simulated) nudge, then save their reply.
        </p>
      </div>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b bg-slate-50 text-left text-slate-500">
            <tr>
              <th className="px-4 py-2 font-medium">Candidate</th>
              <th className="px-4 py-2 font-medium">Missing</th>
              <th className="px-4 py-2 font-medium">Nudge</th>
              <th className="px-4 py-2 font-medium">Simulate reply</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => (
              <Row key={c.id} c={c} onReload={load} />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

