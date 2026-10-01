"use client";

import { useEffect, useState } from "react";
import { GitMerge } from "lucide-react";
import {
  acceptMerge,
  getDedupSuggestions,
  rejectMerge,
  type DedupCandidateSummary,
  type MergeSuggestion,
} from "@/lib/api";
import { useToast } from "@/components/ui/toast";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { TableSkeleton } from "@/components/ui/skeleton";

function CandidateSide({ title, c }: { title: string; c: DedupCandidateSummary }) {
  return (
    <div className="flex-1 rounded-lg border p-4">
      <div className="text-xs font-medium uppercase text-slate-400">{title}</div>
      <div className="mt-1 font-semibold">{c.name ?? "Unknown"}</div>
      <div className="text-sm text-slate-500">{c.location ?? "—"}</div>
      <div className="text-sm text-slate-500">{c.email ?? "no email"}</div>
      <div className="text-sm text-slate-500">{c.phone ?? "no phone"}</div>
      <div className="mt-2 flex flex-wrap gap-1">
        {c.skills.slice(0, 8).map((s) => (
          <span key={s} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">
            {s}
          </span>
        ))}
      </div>
    </div>
  );
}

export default function DedupPage() {
  const [items, setItems] = useState<MergeSuggestion[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmMerge, setConfirmMerge] = useState<MergeSuggestion | null>(null);
  const { toast } = useToast();

  async function load() {
    setLoading(true);
    try {
      setItems(await getDedupSuggestions());
    } catch {
      setError("Failed to load duplicates");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function onAccept(id: string) {
    await acceptMerge(id);
    toast("Candidates merged");
    load();
  }

  async function onReject(id: string) {
    await rejectMerge(id);
    toast("Suggestion dismissed", "info");
    load();
  }

  if (loading) {
    return (
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <TableSkeleton rows={3} />
      </div>
    );
  }
  if (error) return <p className="text-sm text-red-600">{error}</p>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">Duplicate candidates</h1>
        <p className="mt-1 text-sm text-slate-500">
          We detect when the same person appears across multiple resumes.
        </p>
      </div>

      {items.length === 0 ? (
        <EmptyState
          icon={GitMerge}
          title="No duplicates detected"
          description="Duplicates appear when the same candidate has multiple resumes. Ingest more resumes to see merge suggestions."
        />
      ) : (
        items.map((s) => (
          <div key={s.id} className="rounded-xl border bg-white p-4">
            <div className="mb-3 flex items-center gap-3">
              <span
                className={`rounded-full px-3 py-1 text-xs font-medium ${
                  s.confidence >= 0.8
                    ? "bg-red-100 text-red-700"
                    : "bg-amber-100 text-amber-700"
                }`}
              >
                {Math.round(s.confidence * 100)}% match
              </span>
              <span className="text-xs text-slate-500">
                Matched on: {s.reasons.join(", ")}
              </span>
            </div>
            <div className="flex gap-4">
              <CandidateSide title="Candidate A" c={s.candidate_a} />
              <CandidateSide title="Candidate B" c={s.candidate_b} />
            </div>
            <div className="mt-3 flex gap-2">
              <button
                onClick={() => setConfirmMerge(s)}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-800"
              >
                Merge
              </button>
              <button
                onClick={() => onReject(s.id)}
                className="rounded-lg border px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
              >
                Not a duplicate
              </button>
            </div>
          </div>
        ))
      )}

      <ConfirmDialog
        open={!!confirmMerge}
        title="Merge these candidates?"
        description="This combines the two candidates into one record. This cannot be undone."
        confirmLabel="Merge"
        danger
        onClose={() => setConfirmMerge(null)}
        onConfirm={() => {
          if (confirmMerge) onAccept(confirmMerge.id);
          setConfirmMerge(null);
        }}
      />
    </div>
  );
}

