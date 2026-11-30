"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowRight, UserCheck } from "lucide-react";
import {
  getPeople,
  hireCandidate,
  updateCandidateStage,
  type CandidateListItem,
} from "@/lib/api";
import CandidatesPage from "@/app/(app)/candidates/page";
import IngestPage from "@/app/(app)/ingest/page";
import DedupPage from "@/app/(app)/dedup/page";
import EnrichmentPage from "@/app/(app)/enrichment/page";
import ShortlistsPage from "@/app/(app)/shortlists/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { TableSkeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";

type HiringTab = "pipeline" | "pool" | "ingest" | "duplicates" | "enrichment" | "shortlists";

const TABS: { id: HiringTab; label: string }[] = [
  { id: "pipeline", label: "Pipeline" },
  { id: "pool", label: "Talent pool" },
  { id: "ingest", label: "Ingest" },
  { id: "duplicates", label: "Duplicates" },
  { id: "enrichment", label: "Enrichment" },
  { id: "shortlists", label: "Shortlists" },
];

const STAGES = [
  { id: "sourced", label: "Sourced" },
  { id: "screened", label: "Screened" },
  { id: "interviewed", label: "Interviewed" },
  { id: "offered", label: "Offered" },
  { id: "joined", label: "Joined" },
] as const;

function PipelineBoard() {
  const [candidates, setCandidates] = useState<CandidateListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [promoteTarget, setPromoteTarget] = useState<CandidateListItem | null>(null);
  const [designation, setDesignation] = useState("");
  const [department, setDepartment] = useState("Engineering");
  const [empCode, setEmpCode] = useState("");
  const [promoting, setPromoting] = useState(false);
  const { toast } = useToast();

  async function load() {
    setLoading(true);
    try {
      setCandidates(await getPeople({ person_type: "candidate" }));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function moveStage(id: string, nextStage: string) {
    await updateCandidateStage(id, nextStage);
    setCandidates((prev) =>
      prev.map((c) => (c.id === id ? { ...c, pipeline_stage: nextStage } : c))
    );
    toast(`Moved to ${nextStage}`, "info");
  }

  async function handlePromote(e: React.FormEvent) {
    e.preventDefault();
    if (!promoteTarget) return;
    setPromoting(true);
    try {
      await hireCandidate(promoteTarget.id, {
        designation: designation.trim() || undefined,
        department: department.trim() || undefined,
        employee_code: empCode.trim() || undefined,
      });
      toast(`${promoteTarget.name ?? "Candidate"} promoted to Employee`, "success");
      setPromoteTarget(null);
      setDesignation("");
      setEmpCode("");
      await load();
    } catch {
      toast("Failed to convert candidate to employee", "error");
    } finally {
      setPromoting(false);
    }
  }

  if (loading) {
    return (
      <div className="overflow-hidden rounded-xl border bg-white">
        <TableSkeleton rows={4} />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-semibold">Hiring pipeline</h2>
        <p className="text-sm text-slate-500">
          Advance external candidates through stages and convert joined hires into internal employees.
        </p>
      </div>

      <div className="grid gap-3 lg:grid-cols-5">
        {STAGES.map((stage, idx) => {
          const items = candidates.filter(
            (c) => (c.pipeline_stage || "sourced") === stage.id
          );
          const nextStage = STAGES[idx + 1]?.id;
          return (
            <div key={stage.id} className="space-y-2 rounded-xl bg-slate-100/70 p-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  {stage.label}
                </span>
                <Badge>{items.length}</Badge>
              </div>
              {items.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-400">Empty</p>
              ) : (
                <div className="space-y-2">
                  {items.map((c) => (
                    <Card key={c.id} className="p-3">
                      <Link
                        href={`/candidates/${c.id}`}
                        className="block truncate text-sm font-semibold hover:underline"
                      >
                        {c.name ?? "Unknown"}
                      </Link>
                      <div className="mt-0.5 text-xs text-slate-500">
                        {c.location ?? "—"} ·{" "}
                        {c.total_experience_years != null ? `${c.total_experience_years}y` : "?"}
                        {c.notice_period_days != null ? ` · ${c.notice_period_days}d` : ""}
                      </div>
                      {c.skills.length > 0 && (
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {c.skills.slice(0, 3).map((s) => (
                            <span
                              key={s}
                              className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600"
                            >
                              {s}
                            </span>
                          ))}
                        </div>
                      )}
                      <div className="mt-2.5 flex flex-wrap gap-1 border-t border-slate-100 pt-2">
                        {nextStage && (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => moveStage(c.id, nextStage)}
                            className="w-full"
                          >
                            Move to {nextStage} <ArrowRight className="h-3 w-3" />
                          </Button>
                        )}
                        {(stage.id === "offered" || stage.id === "joined") && (
                          <Button
                            size="sm"
                            onClick={() => setPromoteTarget(c)}
                            className="w-full"
                          >
                            <UserCheck className="h-3 w-3" /> Convert to employee
                          </Button>
                        )}
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {promoteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <Card className="w-full max-w-md p-5">
            <h3 className="text-lg font-semibold">
              Convert {promoteTarget.name ?? "candidate"} to Employee
            </h3>
            <form onSubmit={handlePromote} className="mt-3 space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Designation</label>
                <Input
                  value={designation}
                  onChange={(e) => setDesignation(e.target.value)}
                  placeholder="Senior Backend Engineer"
                  className="w-full"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Department</label>
                  <Input
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    className="w-full"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Employee ID</label>
                  <Input
                    value={empCode}
                    onChange={(e) => setEmpCode(e.target.value)}
                    placeholder="EMP-201"
                    className="w-full"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setPromoteTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={promoting}>
                  {promoting ? "Saving…" : "Promote to employee"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}

function HiringContent() {
  const searchParams = useSearchParams();
  const param = searchParams.get("tab") as HiringTab | null;
  const [tab, setTab] = useState<HiringTab>(
    param && TABS.some((t) => t.id === param) ? param : "pipeline"
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-1 border-b border-slate-200 pb-2">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === t.id
                ? "bg-slate-900 text-white"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "pipeline" && <PipelineBoard />}
      {tab === "pool" && <CandidatesPage />}
      {tab === "ingest" && <IngestPage />}
      {tab === "duplicates" && <DedupPage />}
      {tab === "enrichment" && <EnrichmentPage />}
      {tab === "shortlists" && <ShortlistsPage />}
    </div>
  );
}

export default function HiringPage() {
  return (
    <Suspense fallback={<div className="text-sm text-slate-400">Loading…</div>}>
      <HiringContent />
    </Suspense>
  );
}
