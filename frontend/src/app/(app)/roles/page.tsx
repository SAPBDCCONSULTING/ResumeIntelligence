"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { FileSearch, Plus, RefreshCw, Sparkles, Wand2 } from "lucide-react";
import {
  createAllocation,
  createJD,
  getJDs,
  getRoleMatches,
  matchRole,
  updateRole,
  type JDShortlistItem,
  type JobDescription,
  type RoleMatchResponse,
} from "@/lib/api";
import ShortlistMenu from "@/components/ShortlistMenu";
import { PersonTypeBadge, UtilizationBadge } from "@/components/UtilizationBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";

const RECOMMENDATIONS: Record<
  string,
  { label: string; variant: "success" | "info" | "warning" | "danger" }
> = {
  strong_match: { label: "Strong match", variant: "success" },
  good_match: { label: "Good match", variant: "info" },
  potential_match: { label: "Potential match", variant: "warning" },
  weak_match: { label: "Weak match", variant: "danger" },
};

function ScoreRing({ score }: { score: number }) {
  const r = 18;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score)) / 100;
  const color = score >= 70 ? "#16a34a" : score >= 40 ? "#d97706" : "#dc2626";
  return (
    <div className="relative h-12 w-12 shrink-0">
      <svg viewBox="0 0 44 44" className="h-12 w-12 -rotate-90">
        <circle cx="22" cy="22" r={r} fill="none" stroke="#e2e8f0" strokeWidth="4" />
        <circle
          cx="22"
          cy="22"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - pct)}
        />
      </svg>
      <div
        className="absolute inset-0 flex items-center justify-center text-xs font-bold"
        style={{ color }}
      >
        {Math.round(score)}
      </div>
    </div>
  );
}

function Chips({ items, tone }: { items: string[]; tone: "good" | "soft" | "bad" }) {
  if (!items.length) return null;
  const styles = {
    good: "bg-green-100 text-green-800",
    soft: "bg-blue-100 text-blue-800",
    bad: "bg-red-100 text-red-700",
  } as const;
  return (
    <div className="flex flex-wrap gap-1">
      {items.map((item) => (
        <span key={item} className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${styles[tone]}`}>
          {item}
        </span>
      ))}
    </div>
  );
}

function MatchCard({
  item,
  onStaff,
}: {
  item: JDShortlistItem;
  onStaff?: (item: JDShortlistItem) => void;
}) {
  const rec = RECOMMENDATIONS[item.recommendation] ?? RECOMMENDATIONS.weak_match;
  const isEmp = item.person_type === "employee";
  const href = isEmp ? `/people/${item.candidate_id}` : `/candidates/${item.candidate_id}`;

  return (
    <Card className="p-3.5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <Link href={href} className="text-sm font-semibold hover:underline">
              {item.name ?? "Unknown"}
            </Link>
            <Badge variant={rec.variant}>{rec.label}</Badge>
            {isEmp ? (
              <UtilizationBadge state={item.utilization_state} pct={item.utilization_pct} />
            ) : (
              <PersonTypeBadge personType={item.person_type} />
            )}
            {item.is_silver_medalist && <Badge variant="warning">Silver</Badge>}
          </div>
          <div className="mt-0.5 text-xs text-slate-500">
            {item.designation ? `${item.designation} · ` : ""}
            {item.location ?? "—"}
            {isEmp
              ? item.available_from
                ? ` · free ${item.available_from}`
                : " · availability not set"
              : item.notice_period_days != null
              ? ` · notice ${item.notice_period_days}d`
              : " · notice unknown"}
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{item.reasoning}</p>
        </div>
        <ScoreRing score={item.score} />
      </div>

      <div className="mt-2.5 space-y-1.5">
        {item.matched_hard.length > 0 && <Chips items={item.matched_hard} tone="good" />}
        {item.matched_soft.length > 0 && <Chips items={item.matched_soft} tone="soft" />}
        {item.missing.length > 0 && <Chips items={item.missing} tone="bad" />}
      </div>

      <div className="mt-2.5 flex items-center gap-2 border-t border-slate-100 pt-2">
        {isEmp && onStaff ? (
          <Button variant="outline" size="sm" onClick={() => onStaff(item)}>
            <Plus className="h-3.5 w-3.5" /> Assign to role
          </Button>
        ) : (
          <ShortlistMenu candidateIds={[item.candidate_id]} />
        )}
      </div>
    </Card>
  );
}

export default function RolesPage() {
  const [roles, setRoles] = useState<JobDescription[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [deptInput, setDeptInput] = useState("");
  const [creating, setCreating] = useState(false);
  const [matching, setMatching] = useState(false);
  const [loadingRoles, setLoadingRoles] = useState(true);
  const [matchData, setMatchData] = useState<RoleMatchResponse | null>(null);
  const [error, setError] = useState("");

  // Assign internal match modal
  const [staffTarget, setStaffTarget] = useState<JDShortlistItem | null>(null);
  const [allocPct, setAllocPct] = useState("100");
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState("");
  const [assigning, setAssigning] = useState(false);

  const { toast } = useToast();

  const selected = roles.find((r) => r.id === selectedId) ?? null;

  async function loadMatches(id: string) {
    setMatchData(null);
    try {
      const data = await getRoleMatches(id);
      setMatchData(data);
    } catch {
      /* role may not have matches yet */
    }
  }

  useEffect(() => {
    getJDs()
      .then((list) => {
        setRoles(list);
        if (list.length) {
          setSelectedId(list[0].id);
          void loadMatches(list[0].id);
        }
      })
      .catch(() => setError("Could not load roles"))
      .finally(() => setLoadingRoles(false));
  }, []);

  function selectRole(id: string) {
    setSelectedId(id);
    setError("");
    void loadMatches(id);
  }

  async function handleCreate() {
    if (text.trim().length < 30) return;
    setCreating(true);
    setError("");
    try {
      const role = await createJD(text.trim(), {
        department: deptInput.trim() || undefined,
      });
      setRoles((prev) => [role, ...prev]);
      setSelectedId(role.id);
      setText("");
      setDeptInput("");
      toast(`Created role “${role.title}”`, "success");
      await loadMatches(role.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to parse role JD");
    } finally {
      setCreating(false);
    }
  }

  async function handleRunMatch() {
    if (!selectedId) return;
    setMatching(true);
    setError("");
    try {
      const data = await matchRole(selectedId);
      setMatchData(data);
      toast(
        `Matched ${data.internal_matches.length} internal & ${data.external_matches.length} external`,
        "success"
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Matching failed");
    } finally {
      setMatching(false);
    }
  }

  async function handleStatusChange(status: string) {
    if (!selectedId) return;
    const updated = await updateRole(selectedId, { status });
    setRoles((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
    toast(`Role marked ${status}`, "info");
  }

  async function handleAssign(e: React.FormEvent) {
    e.preventDefault();
    if (!staffTarget || !selected) return;
    setAssigning(true);
    try {
      await createAllocation(staffTarget.candidate_id, {
        project_name: selected.title,
        role_name: selected.title,
        percent: parseInt(allocPct, 10) || 100,
        start_date: startDate,
        end_date: endDate || null,
      });
      toast(`Assigned ${staffTarget.name ?? "employee"} to ${selected.title}`, "success");
      setStaffTarget(null);
      await loadMatches(selected.id);
    } catch {
      toast("Failed to assign employee", "error");
    } finally {
      setAssigning(false);
    }
  }

  const hard = selected?.parsed_requirements?.hard_requirements ?? [];
  const soft = selected?.parsed_requirements?.soft_requirements ?? [];
  const gap = matchData?.skills_gap;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">Roles &amp; demand</h1>
        <p className="mt-1 text-sm text-slate-500">
          Search internally first, inspect skills gaps, and fall back to external candidates only when needed.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)]">
        {/* Left: create + saved roles */}
        <div className="space-y-4">
          <Card className="p-4">
            <h2 className="mb-2 text-sm font-semibold text-slate-700">New open role</h2>
            <Input
              value={deptInput}
              onChange={(e) => setDeptInput(e.target.value)}
              placeholder="Department (e.g. Engineering)"
              className="mb-2 w-full"
            />
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={7}
              placeholder={
                "Paste job description…\nSenior Backend Engineer (5+ yrs)\nMust have: Python, FastAPI, PostgreSQL.\nNice to have: Docker, AWS."
              }
              className="w-full resize-y rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
            <div className="mt-2 flex items-center justify-between">
              <span className="text-xs text-slate-400">{text.trim().length}/30 chars</span>
              <Button
                onClick={handleCreate}
                disabled={creating || text.trim().length < 30}
                size="sm"
              >
                {creating ? (
                  <>
                    <Sparkles className="h-3.5 w-3.5 animate-pulse" /> Parsing…
                  </>
                ) : (
                  <>
                    <Wand2 className="h-3.5 w-3.5" /> Create role
                  </>
                )}
              </Button>
            </div>
          </Card>

          <Card className="p-2">
            <p className="px-2 py-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
              Roles ({roles.length})
            </p>
            {loadingRoles ? (
              <div className="space-y-2 p-2">
                <Skeleton className="h-8" />
                <Skeleton className="h-8" />
              </div>
            ) : roles.length === 0 ? (
              <p className="p-2 text-sm text-slate-500">No roles yet — create one above.</p>
            ) : (
              <ul className="space-y-1">
                {roles.map((role) => (
                  <li key={role.id}>
                    <button
                      onClick={() => selectRole(role.id)}
                      className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium ${
                        role.id === selectedId
                          ? "bg-slate-900 text-white"
                          : "text-slate-600 hover:bg-slate-100"
                      }`}
                    >
                      <span className="truncate">{role.title}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] uppercase ${
                          role.id === selectedId
                            ? "bg-white/20 text-white"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {role.status ?? "open"}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        {/* Right: role detail + skills gap + internal vs external */}
        <div className="space-y-4">
          {error && <p className="text-sm text-red-600">{error}</p>}

          {!selected ? (
            <EmptyState
              icon={FileSearch}
              title="No role selected"
              description="Select or create a role on the left to match internal and external talent."
            />
          ) : (
            <>
              <Card className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-lg font-semibold">{selected.title}</h2>
                      {selected.department && <Badge>{selected.department}</Badge>}
                    </div>
                    {selected.parsed_requirements?.summary && (
                      <p className="mt-1 text-sm text-slate-600">
                        {selected.parsed_requirements.summary}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <Select
                      value={selected.status ?? "open"}
                      onChange={(e) => handleStatusChange(e.target.value)}
                      className="h-9 text-xs"
                    >
                      <option value="open">Open</option>
                      <option value="on_hold">On hold</option>
                      <option value="filled">Filled</option>
                      <option value="closed">Closed</option>
                    </Select>
                    <Button onClick={handleRunMatch} disabled={matching} size="sm" className="h-9">
                      {matching ? (
                        <>
                          <RefreshCw className="h-3.5 w-3.5 animate-spin" /> Matching…
                        </>
                      ) : (
                        <>
                          <Sparkles className="h-3.5 w-3.5" /> Match talent
                        </>
                      )}
                    </Button>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-4">
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Must-haves
                    </p>
                    <Chips items={hard.map((r) => r.value)} tone="good" />
                  </div>
                  {soft.length > 0 && (
                    <div>
                      <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
                        Nice-to-haves
                      </p>
                      <Chips items={soft.map((r) => r.value)} tone="soft" />
                    </div>
                  )}
                </div>

                {gap && gap.items.length > 0 && (
                  <div className="mt-4 border-t border-slate-100 pt-3">
                    <div className="mb-1.5 flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-600">
                        Internal skills coverage ({gap.hard_coverage_pct}% of must-haves)
                      </span>
                      <span className="text-slate-400">Bench / rolling-off availability</span>
                    </div>
                    <div className="mb-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full bg-green-600 transition-all"
                        style={{ width: `${gap.hard_coverage_pct}%` }}
                      />
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {gap.items.map((it) => (
                        <span
                          key={`${it.required_type}-${it.skill}`}
                          className={`rounded-full px-2.5 py-0.5 text-xs ${
                            it.internal_bench > 0 || it.internal_rolling_off > 0
                              ? "bg-green-100 text-green-800"
                              : it.covered_internally
                              ? "bg-blue-100 text-blue-800"
                              : "bg-red-100 text-red-700"
                          }`}
                        >
                          {it.skill}: {it.internal_total} internal ({it.internal_bench} bench,{" "}
                          {it.internal_rolling_off} rolling off)
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {matchData && (
                  <div className="mt-3 grid gap-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600 sm:grid-cols-2">
                    <div>
                      <span className="font-semibold text-green-700">Redeploy internally:</span>{" "}
                      {matchData.redeploy_cost_hint}
                    </div>
                    <div>
                      <span className="font-semibold text-slate-700">Hire externally:</span>{" "}
                      {matchData.hire_cost_hint}
                    </div>
                  </div>
                )}
              </Card>

              {matching ? (
                <div className="grid gap-4 lg:grid-cols-2">
                  <Skeleton className="h-56" />
                  <Skeleton className="h-56" />
                </div>
              ) : matchData ? (
                <div className="grid gap-4 lg:grid-cols-2">
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-700">
                        Match internally ({matchData.internal_matches.length})
                      </h3>
                      <span className="text-xs text-slate-400">Employees first</span>
                    </div>
                    {matchData.internal_matches.length === 0 ? (
                      <Card className="p-4 text-sm text-slate-500">
                        No internal employee matches generated yet. Click “Match talent”.
                      </Card>
                    ) : (
                      matchData.internal_matches.map((item) => (
                        <MatchCard
                          key={item.candidate_id}
                          item={item}
                          onStaff={(it) => setStaffTarget(it)}
                        />
                      ))
                    )}
                  </div>

                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-slate-700">
                        Hire externally ({matchData.external_matches.length})
                      </h3>
                      <span className="text-xs text-slate-400">Candidates &amp; alumni</span>
                    </div>
                    {matchData.external_matches.length === 0 ? (
                      <Card className="p-4 text-sm text-slate-500">
                        No external matches generated yet. Click “Match talent”.
                      </Card>
                    ) : (
                      matchData.external_matches.map((item) => (
                        <MatchCard key={item.candidate_id} item={item} />
                      ))
                    )}
                  </div>
                </div>
              ) : null}
            </>
          )}
        </div>
      </div>

      {staffTarget && selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <Card className="w-full max-w-md p-5">
            <h2 className="text-lg font-semibold">
              Assign {staffTarget.name ?? "employee"} to {selected.title}
            </h2>
            <form onSubmit={handleAssign} className="mt-3 space-y-3">
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Percent</label>
                  <Input
                    value={allocPct}
                    onChange={(e) => setAllocPct(e.target.value)}
                    type="number"
                    min="1"
                    max="200"
                    className="w-full"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Start</label>
                  <Input
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    type="date"
                    className="w-full"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">End</label>
                  <Input
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    type="date"
                    className="w-full"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setStaffTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={assigning}>
                  {assigning ? "Saving…" : "Confirm assignment"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
