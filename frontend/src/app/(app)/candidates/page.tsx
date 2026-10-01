"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowDown, ArrowUp, Trash2, Users } from "lucide-react";
import { getCandidates, rejectCandidate, type CandidateListItem } from "@/lib/api";
import ShortlistMenu from "@/components/ShortlistMenu";
import { TableSkeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";

function initials(name?: string | null) {
  if (!name) return "?";
  return name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

type SortKey = "name" | "location" | "total_experience_years" | "notice_period_days";

export default function CandidatesPage() {
  const [candidates, setCandidates] = useState<CandidateListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("name");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [confirmReject, setConfirmReject] = useState<CandidateListItem | null>(null);
  const { toast } = useToast();

  useEffect(() => {
    getCandidates()
      .then(setCandidates)
      .catch(() => setError("Failed to load candidates"))
      .finally(() => setLoading(false));
  }, []);

  const sorted = useMemo(() => {
    const arr = [...candidates];
    arr.sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      const cmp =
        typeof av === "number" && typeof bv === "number" ? av - bv : String(av).localeCompare(String(bv));
      return sortDir === "asc" ? cmp : -cmp;
    });
    return arr;
  }, [candidates, sortKey, sortDir]);

  function toggleSort(key: SortKey) {
    if (sortKey === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortKey(key);
      setSortDir("asc");
    }
  }

  async function reject(id: string) {
    await rejectCandidate(id);
    setCandidates((prev) => prev.filter((c) => c.id !== id));
    toast("Candidate rejected", "info");
  }

  function SortHeader({ label, k }: { label: string; k: SortKey }) {
    const active = sortKey === k;
    return (
      <th className="px-4 py-2 font-medium">
        <button onClick={() => toggleSort(k)} className="flex items-center gap-1 hover:text-slate-900">
          {label}
          {active && (sortDir === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
        </button>
      </th>
    );
  }

  if (loading) {
    return (
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <TableSkeleton rows={6} />
      </div>
    );
  }

  if (error) return <p className="text-sm text-red-600">{error}</p>;

  if (candidates.length === 0) {
    return (
      <EmptyState
        icon={Users}
        title="No candidates yet"
        description="Ingest resumes and they'll appear here, parsed and searchable."
        action={
          <Link
            href="/ingest"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            Ingest resumes
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">Candidates</h1>
        <p className="mt-1 text-sm text-slate-500">{candidates.length} candidate(s)</p>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b bg-slate-50 text-left text-slate-500">
            <tr>
              <th className="w-10 px-4 py-2" />
              <SortHeader label="Name" k="name" />
              <SortHeader label="Location" k="location" />
              <SortHeader label="Experience" k="total_experience_years" />
              <SortHeader label="Notice" k="notice_period_days" />
              <th className="px-4 py-2 font-medium">Skills</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody>
            {sorted.map((c) => (
              <tr key={c.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/50">
                <td className="px-4 py-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-200 text-xs font-semibold text-slate-700">
                    {initials(c.name)}
                  </div>
                </td>
                <td className="px-4 py-2.5">
                  <Link href={`/candidates/${c.id}`} className="font-medium text-slate-900 hover:underline">
                    {c.name ?? "Unknown"}
                  </Link>
                </td>
                <td className="px-4 py-2.5 text-slate-600">{c.location ?? "—"}</td>
                <td className="px-4 py-2.5 text-slate-600">
                  {c.total_experience_years != null ? `${c.total_experience_years} yrs` : "—"}
                </td>
                <td className="px-4 py-2.5 text-slate-600">
                  {c.notice_period_days != null ? `${c.notice_period_days} days` : "—"}
                </td>
                <td className="px-4 py-2.5 text-slate-600">{c.skills.slice(0, 4).join(", ")}</td>
                <td className="px-4 py-2.5">
                  <div className="flex items-center justify-end gap-1.5">
                    <ShortlistMenu candidateIds={[c.id]} />
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setConfirmReject(c)}
                      className="text-red-600 hover:bg-red-50"
                      aria-label="Reject"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ConfirmDialog
        open={!!confirmReject}
        title="Reject candidate?"
        description={`${confirmReject?.name ?? "This candidate"} will be archived and removed from search.`}
        confirmLabel="Reject"
        danger
        onClose={() => setConfirmReject(null)}
        onConfirm={() => {
          if (confirmReject) reject(confirmReject.id);
          setConfirmReject(null);
        }}
      />
    </div>
  );
}

