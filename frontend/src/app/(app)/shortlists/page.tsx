"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ListChecks } from "lucide-react";
import {
  exportShortlist,
  getShortlist,
  getShortlists,
  type ShortlistDetail,
  type ShortlistSummary,
} from "@/lib/api";
import { useToast } from "@/components/ui/toast";
import { EmptyState } from "@/components/ui/empty-state";
import { TableSkeleton } from "@/components/ui/skeleton";

export default function ShortlistsPage() {
  const [lists, setLists] = useState<ShortlistSummary[]>([]);
  const [detail, setDetail] = useState<ShortlistDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const { toast } = useToast();

  async function load() {
    setLoading(true);
    try {
      setLists(await getShortlists());
    } catch {
      setError("Failed to load shortlists");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function open(id: string) {
    setDetail(await getShortlist(id));
  }

  async function doExport(id: string) {
    await exportShortlist(id);
    toast("Exported CSV");
  }

  if (loading) {
    return (
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <TableSkeleton rows={4} />
      </div>
    );
  }
  if (error) return <p className="text-sm text-red-600">{error}</p>;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Shortlists</h1>

      {lists.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title="No shortlists yet"
          description="Create a shortlist from Search or Chat, and it'll appear here."
        />
      ) : (
        <div className="space-y-2">
          {lists.map((s) => (
            <div key={s.id} className="flex items-center justify-between rounded-xl border bg-white p-4">
              <button onClick={() => open(s.id)} className="text-left hover:underline">
                <span className="font-medium">{s.name}</span>
                <span className="ml-2 text-sm text-slate-500">{s.count} candidate(s)</span>
              </button>
              <button
                onClick={() => doExport(s.id)}
                className="rounded-lg border px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-50"
              >
                Export CSV
              </button>
            </div>
          ))}
        </div>
      )}

      {detail && (
        <div className="overflow-hidden rounded-xl border bg-white">
          <div className="flex items-center justify-between border-b px-4 py-3">
            <h2 className="font-medium">{detail.name}</h2>
            <button
              onClick={() => doExport(detail.id)}
              className="rounded-lg border px-3 py-1.5 text-sm text-slate-600 hover:bg-slate-50"
            >
              Export CSV
            </button>
          </div>
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-slate-500">
              <tr>
                <th className="px-4 py-2 font-medium">Candidate</th>
                <th className="px-4 py-2 font-medium">Location</th>
                <th className="px-4 py-2 font-medium">Experience</th>
                <th className="px-4 py-2 font-medium">Notice</th>
                <th className="px-4 py-2 font-medium">Skills</th>
              </tr>
            </thead>
            <tbody>
              {detail.candidates.map((c) => (
                <tr key={c.candidate_id} className="border-t">
                  <td className="px-4 py-2">
                    <Link href={`/candidates/${c.candidate_id}`} className="font-medium hover:underline">
                      {c.name ?? "Unknown"}
                    </Link>
                  </td>
                  <td className="px-4 py-2 text-slate-600">{c.location ?? "—"}</td>
                  <td className="px-4 py-2 text-slate-600">
                    {c.total_experience_years != null ? `${c.total_experience_years} yrs` : "—"}
                  </td>
                  <td className="px-4 py-2 text-slate-600">
                    {c.notice_period_days != null ? `${c.notice_period_days} days` : "—"}
                  </td>
                  <td className="px-4 py-2 text-slate-600">{c.skills.slice(0, 6).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

