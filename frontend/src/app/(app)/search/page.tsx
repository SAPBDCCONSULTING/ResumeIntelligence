"use client";

import { useState } from "react";
import Link from "next/link";
import { Search as SearchIcon, SlidersHorizontal, Trash2 } from "lucide-react";
import {
  rejectCandidate,
  searchCandidates,
  type SearchFiltersInput,
  type SearchResultItem,
} from "@/lib/api";
import ShortlistMenu from "@/components/ShortlistMenu";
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
  "React developers in Delhi NCR with <30 days notice",
  "US Healthcare candidates",
  "Python engineers who worked in a startup",
  "Java developers with 4+ years experience",
];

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
}: {
  r: SearchResultItem;
  selected: boolean;
  onToggle: () => void;
  onReject: () => void;
}) {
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
              <Link href={`/candidates/${r.candidate_id}`} className="text-lg font-semibold hover:underline">
                {r.name ?? "Unknown"}
              </Link>
              <div className="text-sm text-slate-500">
                {r.location ?? "—"} · {r.total_experience_years != null ? `${r.total_experience_years} yrs` : "?"} exp
                {r.notice_period_days != null ? ` · notice ${r.notice_period_days}d` : " · notice ?"}
              </div>
            </div>
            <MatchRing score={r.match_score} />
          </div>

          <ul className="mt-2 space-y-0.5 text-sm text-slate-600">
            {r.why.map((w, i) => (
              <li key={i}>• {w}</li>
            ))}
          </ul>

          {r.skills.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {r.skills.slice(0, 8).map((s) => (
                <span key={s} className="rounded-full bg-slate-100 px-2 py-0.5 text-xs">
                  {s}
                </span>
              ))}
            </div>
          )}

          <div className="mt-3 flex items-center gap-2 border-t pt-3">
            <ShortlistMenu candidateIds={[r.candidate_id]} />
            <Button variant="ghost" size="sm" onClick={onReject} className="text-red-600 hover:bg-red-50">
              <Trash2 className="h-3.5 w-3.5" /> Reject
            </Button>
          </div>
        </div>
      </div>
    </Card>
  );
}

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [showFilters, setShowFilters] = useState(false);
  const [location, setLocation] = useState("");
  const [notice, setNotice] = useState("");
  const [minExp, setMinExp] = useState("");
  const [companyType, setCompanyType] = useState("");
  const [skills, setSkills] = useState("");
  const [source, setSource] = useState("");
  const [results, setResults] = useState<SearchResultItem[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [confirmReject, setConfirmReject] = useState<SearchResultItem | null>(null);
  const { toast } = useToast();

  function buildFilters(): SearchFiltersInput {
    return {
      skills: skills.split(",").map((s) => s.trim()).filter(Boolean),
      min_experience_years: minExp ? parseFloat(minExp) : null,
      location: location || null,
      notice_max_days: notice ? parseInt(notice) : null,
      company_type: companyType || null,
      source: source || null,
      education: null,
    };
  }

  async function run(q?: string) {
    setLoading(true);
    setError("");
    try {
      const res = await searchCandidates(q ?? query, buildFilters());
      setResults(res.results);
      setSelected(new Set());
    } catch {
      setError("Search failed");
    } finally {
      setLoading(false);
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
    toast(`${ids.length} candidate(s) rejected`, "info");
  }

  const hasFilters = Boolean(location || notice || minExp || companyType || skills || source);

  return (
    <div className="space-y-4">
      <div className="text-center">
        <h1 className="text-2xl font-semibold">Smart search</h1>
        <p className="mt-1 text-sm text-slate-500">Describe the candidate you need — in plain English.</p>
      </div>

      <div className="mx-auto max-w-3xl">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && run()}
              placeholder='Try: "React developers in Delhi NCR with <30 days notice"'
              className="h-11 pl-9 text-base"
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
                run(s);
              }}
              className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-600 hover:bg-slate-50"
            >
              {s}
            </button>
          ))}
        </div>

        <div className="mt-4 flex justify-center">
          <button
            onClick={() => setShowFilters((v) => !v)}
            className="flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-900"
          >
            <SlidersHorizontal className="h-4 w-4" />
            Filters {hasFilters && <Badge variant="default">active</Badge>}
          </button>
        </div>
      </div>

      {showFilters && (
        <Card className="mx-auto max-w-3xl p-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
            <div className="col-span-2 md:col-span-1">
              <label className="mb-1 block text-xs font-medium text-slate-500">Location</label>
              <Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Delhi NCR" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Skills</label>
              <Input value={skills} onChange={(e) => setSkills(e.target.value)} placeholder="react, python" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Min years</label>
              <Input value={minExp} onChange={(e) => setMinExp(e.target.value)} placeholder="4" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Notice (days)</label>
              <Input value={notice} onChange={(e) => setNotice(e.target.value)} placeholder="30" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Company</label>
              <Select value={companyType} onChange={(e) => setCompanyType(e.target.value)}>
                <option value="">Any</option>
                <option value="startup">Startup</option>
                <option value="enterprise">Enterprise</option>
              </Select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-500">Source</label>
              <Select value={source} onChange={(e) => setSource(e.target.value)}>
                <option value="">Any</option>
                <option value="upload">Upload</option>
                <option value="email">Email</option>
                <option value="naukri">Naukri</option>
                <option value="website">Website</option>
                <option value="whatsapp">WhatsApp</option>
              </Select>
            </div>
          </div>
        </Card>
      )}

      {error && <p className="text-sm text-red-600">{error}</p>}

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
              Reject selected
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setSelected(new Set())} className="hover:bg-slate-800">
              Clear
            </Button>
          </div>
        </div>
      )}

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
          description="Try broadening your query or removing filters."
        />
      ) : results && results.length > 0 ? (
        <div className="space-y-3">
          <p className="text-sm text-slate-500">{results.length} result(s)</p>
          {results.map((r) => (
            <ResultCard
              key={r.candidate_id}
              r={r}
              selected={selected.has(r.candidate_id)}
              onToggle={() => toggle(r.candidate_id)}
              onReject={() => setConfirmReject(r)}
            />
          ))}
        </div>
      ) : (
        <EmptyState
          icon={SearchIcon}
          title="Search your candidates"
          description="Type a natural-language query above and hit Search."
        />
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
    </div>
  );
}

