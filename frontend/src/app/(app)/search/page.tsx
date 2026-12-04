"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Plus, Search as SearchIcon, SlidersHorizontal, Trash2 } from "lucide-react";
import {
  createAllocation,
  rejectCandidate,
  searchCandidates,
  type SearchFiltersInput,
  type SearchResultItem,
} from "@/lib/api";
import ShortlistMenu from "@/components/ShortlistMenu";
import { PersonTypeBadge, UtilizationBadge } from "@/components/UtilizationBadge";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { useToast } from "@/components/ui/toast";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";

const SUGGESTIONS = [
  "Bench employees who know Python",
  "React developers in Delhi NCR with <30 days notice",
  "Employees rolling off within 30 days",
  "Java developers with 4+ years experience",
];

type SegmentTab = "all" | "employee" | "candidate" | "alumni";

function MatchRing({ score }: { score: number }) {
  const r = 20;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score)) / 100;
  const color = score >= 70 ? "#16a34a" : score >= 40 ? "#d97706" : "#dc2626";
  return (
    <div className="relative h-14 w-14 shrink-0">
      <svg viewBox="0 0 48 48" className="h-14 w-14 -rotate-90">
        <circle cx="24" cy="24" r={r} fill="none" stroke="#e2e8f0" strokeWidth="5" />
        <circle
          cx="24"
          cy="24"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - pct)}
        />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center text-xs font-bold" style={{ color }}>
        {Math.round(score)}
      </div>
    </div>
  );
}

function ResultCard({
  r,
  selected,
  onToggle,
  onReject,
  onStaff,
}: {
  r: SearchResultItem;
  selected: boolean;
  onToggle: () => void;
  onReject: () => void;
  onStaff: () => void;
}) {
  const isEmployee = r.person_type === "employee";
  const profileHref = isEmployee ? `/people/${r.candidate_id}` : `/candidates/${r.candidate_id}`;
  return (
    <Card className="p-4">
      <div className="flex items-start gap-4">
        <input
          type="checkbox"
          checked={selected}
          onChange={onToggle}
          className="mt-1 h-4 w-4 accent-slate-900"
        />
        <div className="flex-1">
          <div className="flex items-start justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <Link href={profileHref} className="text-lg font-semibold hover:underline">
                  {r.name ?? "Unknown"}
                </Link>
                <PersonTypeBadge personType={r.person_type} />
                {isEmployee && (
                  <UtilizationBadge state={r.utilization_state} pct={r.utilization_pct} />
                )}
                {r.is_silver_medalist && <Badge variant="warning">Silver medalist</Badge>}
              </div>
              <div className="mt-0.5 text-sm text-slate-500">
                {r.designation ? `${r.designation} · ` : ""}
                {r.department ? `${r.department} · ` : ""}
                {r.location ?? "—"} · {r.total_experience_years != null ? `${r.total_experience_years} yrs` : "?"} exp
                {isEmployee
                  ? r.available_from
                    ? ` · free ${r.available_from}`
                    : " · availability not set"
                  : r.notice_period_days != null
                  ? ` · notice ${r.notice_period_days}d`
                  : " · notice unknown"}
              </div>
            </div>
            <MatchRing score={r.match_score} />
          </div>

          {r.why.length > 0 && (
            <ul className="mt-2 space-y-0.5 text-sm text-slate-600">
              {r.why.map((w, i) => (
                <li key={i}>• {w}</li>
              ))}
            </ul>
          )}

          {r.skills.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {r.skills.slice(0, 8).map((s) => (
                <span key={s} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">
                  {s}
                </span>
              ))}
            </div>
          )}

          <div className="mt-3 flex flex-wrap items-center gap-2 border-t pt-3">
            {isEmployee ? (
              <Button variant="outline" size="sm" onClick={onStaff}>
                <Plus className="h-3.5 w-3.5" /> Staff to project
              </Button>
            ) : (
              <ShortlistMenu candidateIds={[r.candidate_id]} />
            )}
            <Link
              href={profileHref}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              View profile
            </Link>
            {!isEmployee && (
              <Button variant="ghost" size="sm" onClick={onReject} className="text-red-600 hover:bg-red-50">
                <Trash2 className="h-3.5 w-3.5" /> Reject
              </Button>
            )}
          </div>
        </div>
      </div>
    </Card>
  );
}

function SearchPageContent() {
  const searchParams = useSearchParams();
  const initialQ = searchParams.get("q") ?? "";

  const [query, setQuery] = useState(initialQ);
  const [segment, setSegment] = useState<SegmentTab>("all");
  const [showFilters, setShowFilters] = useState(true);
  const [location, setLocation] = useState("");
  const [notice, setNotice] = useState("");
  const [minExp, setMinExp] = useState("");
  const [companyType, setCompanyType] = useState("");
  const [skills, setSkills] = useState("");
  const [source, setSource] = useState("");
  const [availability, setAvailability] = useState("");
  const [utilState, setUtilState] = useState("");
  const [department, setDepartment] = useState("");
  const [silverOnly, setSilverOnly] = useState(false);

  const [results, setResults] = useState<SearchResultItem[] | null>(null);
  const [counts, setCounts] = useState<{ employee: number; candidate: number; alumni: number }>({
    employee: 0,
    candidate: 0,
    alumni: 0,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [confirmReject, setConfirmReject] = useState<SearchResultItem | null>(null);

  const [staffTarget, setStaffTarget] = useState<SearchResultItem | null>(null);
  const [projectName, setProjectName] = useState("");
  const [allocPct, setAllocPct] = useState("100");
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState("");
  const [staffing, setStaffing] = useState(false);

  const { toast } = useToast();

  function buildFilters(seg: SegmentTab = segment): SearchFiltersInput {
    return {
      skills: skills.split(",").map((s) => s.trim()).filter(Boolean),
      min_experience_years: minExp ? parseFloat(minExp) : null,
      location: location || null,
      notice_max_days: notice ? parseInt(notice, 10) : null,
      company_type: companyType || null,
      source: source || null,
      education: null,
      person_types: seg === "all" ? [] : [seg],
      utilization_states: utilState ? [utilState] : [],
      availability: availability || null,
      department: department || null,
      silver_medalist_only: silverOnly,
    };
  }

  async function run(q?: string, seg: SegmentTab = segment) {
    setLoading(true);
    setError("");
    try {
      const res = await searchCandidates(q ?? query, buildFilters(seg));
      setResults(res.results);
      if (res.counts) {
        setCounts({
          employee: res.counts.employee ?? 0,
          candidate: res.counts.candidate ?? 0,
          alumni: res.counts.alumni ?? 0,
        });
      }
      setSelected(new Set());
    } catch {
      setError("Search failed");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const qParam = searchParams.get("q");
    if (qParam != null) {
      setQuery(qParam);
      void run(qParam, segment);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  function changeSegment(next: SegmentTab) {
    setSegment(next);
    if (results !== null || query.trim()) {
      void run(query, next);
    }
  }

  function toggle(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function reject(id: string) {
    await rejectCandidate(id);
    setResults((prev) => (prev ? prev.filter((r) => r.candidate_id !== id) : prev));
    setSelected((prev) => {
      const n = new Set(prev);
      n.delete(id);
      return n;
    });
    toast("Candidate rejected", "info");
  }

  async function rejectSelected() {
    const ids = Array.from(selected);
    for (const id of ids) await rejectCandidate(id);
    setResults((prev) => (prev ? prev.filter((r) => !selected.has(r.candidate_id)) : prev));
    setSelected(new Set());
    toast(`${ids.length} person(s) archived`, "info");
  }

  async function handleStaff(e: React.FormEvent) {
    e.preventDefault();
    if (!staffTarget || !projectName.trim()) return;
    setStaffing(true);
    try {
      await createAllocation(staffTarget.candidate_id, {
        project_name: projectName.trim(),
        percent: parseInt(allocPct, 10) || 100,
        start_date: startDate,
        end_date: endDate || null,
      });
      toast(`Staffed ${staffTarget.name ?? "employee"} on ${projectName.trim()}`, "success");
      setStaffTarget(null);
      setProjectName("");
      setEndDate("");
      await run(query, segment);
    } catch {
      toast("Failed to assign allocation", "error");
    } finally {
      setStaffing(false);
    }
  }

  const totalCount = counts.employee + counts.candidate + counts.alumni;
  const hasFilters = Boolean(
    location || notice || minExp || companyType || skills || source || availability || utilState || department || silverOnly
  );

  return (
    <div className="space-y-4">
      <div className="text-center">
        <h1 className="text-2xl font-semibold">Unified talent search</h1>
        <p className="mt-1 text-sm text-slate-500">
          Search internally first across employees, external candidates, and alumni in one query.
        </p>
      </div>

      <div className="mx-auto max-w-3xl">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && run()}
              placeholder='Try: "Bench employees who know Python" or "React in Delhi NCR"'
              className="h-11 w-full pl-9 text-base"
            />
          </div>
          <Button onClick={() => run()} disabled={loading} className="h-11 px-5">
            {loading ? "Searching…" : "Search"}
          </Button>
        </div>

        <div className="mt-3 flex flex-wrap justify-center gap-2">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => {
                setQuery(s);
                void run(s, segment);
              }}
              className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-600 hover:bg-slate-50"
            >
              {s}
            </button>
          ))}
        </div>

        <div className="mt-3 flex items-center justify-between border-b border-slate-200 pt-2">
          <div className="flex gap-1">
            {(
              [
                { id: "all", label: `All (${totalCount})` },
                { id: "employee", label: `Employees (${counts.employee})` },
                { id: "candidate", label: `Candidates (${counts.candidate})` },
                { id: "alumni", label: `Alumni (${counts.alumni})` },
              ] as const
            ).map((t) => (
              <button
                key={t.id}
                onClick={() => changeSegment(t.id)}
                className={`border-b-2 px-3 py-2 text-sm font-medium ${
                  segment === t.id
                    ? "border-slate-900 text-slate-900"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <button
            onClick={() => setShowFilters((v) => !v)}
            className="flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Facets {hasFilters && <Badge variant="default">active</Badge>}
          </button>
        </div>
      </div>

      <div className={`grid gap-4 ${showFilters ? "lg:grid-cols-[260px_minmax(0,1fr)]" : ""}`}>
        {showFilters && (
          <Card className="h-fit space-y-3 p-4">
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Facets</div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Skills</label>
              <Input value={skills} onChange={(e) => setSkills(e.target.value)} placeholder="react, python" className="w-full" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Availability</label>
              <Select value={availability} onChange={(e) => setAvailability(e.target.value)} className="w-full">
                <option value="">Any</option>
                <option value="ready_now">Ready now (bench / ≤15d)</option>
                <option value="within_30_days">Free within 30 days</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Utilization state</label>
              <Select value={utilState} onChange={(e) => setUtilState(e.target.value)} className="w-full">
                <option value="">Any</option>
                <option value="bench">Bench</option>
                <option value="rolling_off">Rolling off</option>
                <option value="allocated">Allocated</option>
                <option value="over_allocated">Over-allocated</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Location</label>
              <Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Bangalore, Delhi NCR" className="w-full" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Department</label>
              <Input value={department} onChange={(e) => setDepartment(e.target.value)} placeholder="Engineering" className="w-full" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Min yrs</label>
                <Input value={minExp} onChange={(e) => setMinExp(e.target.value)} placeholder="4" className="w-full" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Notice ≤</label>
                <Input value={notice} onChange={(e) => setNotice(e.target.value)} placeholder="30" className="w-full" />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Company type</label>
              <Select value={companyType} onChange={(e) => setCompanyType(e.target.value)} className="w-full">
                <option value="">Any</option>
                <option value="startup">Startup</option>
                <option value="enterprise">Enterprise</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Source</label>
              <Select value={source} onChange={(e) => setSource(e.target.value)} className="w-full">
                <option value="">Any</option>
                <option value="hris">HRIS</option>
                <option value="upload">Upload</option>
                <option value="email">Email</option>
                <option value="naukri">Naukri</option>
                <option value="website">Website</option>
                <option value="whatsapp">WhatsApp</option>
              </Select>
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-600">
              <input
                type="checkbox"
                checked={silverOnly}
                onChange={(e) => setSilverOnly(e.target.checked)}
                className="accent-slate-900"
              />
              Silver medalists only
            </label>
            <Button size="sm" onClick={() => run()} className="w-full">
              Apply facets
            </Button>
          </Card>
        )}

        <div className="space-y-3">
          {error && <p className="text-sm text-red-600">{error}</p>}

          {loading ? (
            <div className="space-y-3">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-40" />
              ))}
            </div>
          ) : results && results.length === 0 ? (
            <EmptyState
              icon={SearchIcon}
              title="No matches"
              description="Try broadening your query, switching segment tabs, or clearing facets."
            />
          ) : results && results.length > 0 ? (
            <div className="space-y-3">
              <p className="text-sm text-slate-500">{results.length} result(s) shown</p>
              {results.map((r) => (
                <ResultCard
                  key={r.candidate_id}
                  r={r}
                  selected={selected.has(r.candidate_id)}
                  onToggle={() => toggle(r.candidate_id)}
                  onReject={() => setConfirmReject(r)}
                  onStaff={() => setStaffTarget(r)}
                />
              ))}
            </div>
          ) : (
            <EmptyState
              icon={SearchIcon}
              title="Search all talent"
              description="Search employees, external candidates, and alumni together using natural language or facets."
            />
          )}
        </div>
      </div>

      {selected.size > 0 && (
        <div className="sticky bottom-4 z-20 mx-auto flex max-w-3xl items-center justify-between rounded-xl bg-slate-900 px-4 py-3 text-white shadow-lg">
          <span className="text-sm">{selected.size} selected</span>
          <div className="flex gap-2">
            <ShortlistMenu
              candidateIds={Array.from(selected)}
              label="Shortlist selected"
              buttonClassName="border-slate-600 text-white hover:bg-slate-800"
            />
            <Button variant="ghost" size="sm" onClick={rejectSelected} className="text-red-300 hover:bg-slate-800">
              Archive selected
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setSelected(new Set())} className="hover:bg-slate-800">
              Clear
            </Button>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={!!confirmReject}
        title="Reject candidate?"
        description={`${confirmReject?.name ?? "This candidate"} will be archived and removed from search.`}
        confirmLabel="Reject"
        danger
        onClose={() => setConfirmReject(null)}
        onConfirm={() => {
          if (confirmReject) reject(confirmReject.candidate_id);
          setConfirmReject(null);
        }}
      />

      {staffTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <Card className="w-full max-w-md p-5">
            <h2 className="text-lg font-semibold">Staff {staffTarget.name ?? "employee"}</h2>
            <form onSubmit={handleStaff} className="mt-3 space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Project name *</label>
                <Input value={projectName} onChange={(e) => setProjectName(e.target.value)} required className="w-full" />
              </div>
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Percent</label>
                  <Input value={allocPct} onChange={(e) => setAllocPct(e.target.value)} type="number" min="1" max="200" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Start</label>
                  <Input value={startDate} onChange={(e) => setStartDate(e.target.value)} type="date" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">End</label>
                  <Input value={endDate} onChange={(e) => setEndDate(e.target.value)} type="date" className="w-full" />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setStaffTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={staffing || !projectName.trim()}>
                  {staffing ? "Saving…" : "Assign"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<div className="space-y-3"><Skeleton className="h-24" /><Skeleton className="h-40" /></div>}>
      <SearchPageContent />
    </Suspense>
  );
}
