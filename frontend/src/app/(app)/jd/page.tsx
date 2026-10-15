"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { FileSearch, RefreshCw, Sparkles, Wand2 } from "lucide-react";
import {
  createJD,
  generateJDShortlist,
  getJDs,
  getJDShortlist,
  type JDShortlistItem,
  type JobDescription,
} from "@/lib/api";
import ShortlistMenu from "@/components/ShortlistMenu";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";

const RECOMMENDATIONS: Record<string, { label: string; variant: "success" | "info" | "warning" | "danger" }> = {
  strong_match: { label: "Strong match", variant: "success" },
  good_match: { label: "Good match", variant: "info" },
  potential_match: { label: "Potential match", variant: "warning" },
  weak_match: { label: "Weak match", variant: "danger" },
};

function ScoreRing({ score }: { score: number }) {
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
        <span key={item} className={`rounded-full px-2 py-0.5 text-xs font-medium ${styles[tone]}`}>
          {item}
        </span>
      ))}
    </div>
  );
}

function ResultCard({ item }: { item: JDShortlistItem }) {
  const rec = RECOMMENDATIONS[item.recommendation] ?? RECOMMENDATIONS.weak_match;
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={`/candidates/${item.candidate_id}`}
              className="text-lg font-semibold hover:underline"
            >
              {item.name ?? "Unknown candidate"}
            </Link>
            <Badge variant={rec.variant}>{rec.label}</Badge>
          </div>
          <p className="mt-1 text-sm leading-relaxed text-slate-600">{item.reasoning}</p>
        </div>
        <ScoreRing score={item.score} />
      </div>

      <div className="mt-3 space-y-2">
        <div>
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Meets (must-haves)
          </p>
          <Chips items={item.matched_hard} tone="good" />
        </div>
        {item.matched_soft.length > 0 && (
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
              Nice-to-haves
            </p>
            <Chips items={item.matched_soft} tone="soft" />
          </div>
        )}
        <div>
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
            Missing
          </p>
          {item.missing.length ? (
            <Chips items={item.missing} tone="bad" />
          ) : (
            <p className="text-xs text-slate-500">Nothing missing</p>
          )}
        </div>
      </div>

      {(item.strengths.length > 0 || item.weaknesses.length > 0) && (
        <div className="mt-3 grid gap-3 border-t pt-3 text-sm sm:grid-cols-2">
          <div>
            <p className="mb-1 text-xs font-semibold text-green-700">Strengths</p>
            <ul className="space-y-0.5 text-slate-600">
              {item.strengths.map((s) => (
                <li key={s}>• {s}</li>
              ))}
            </ul>
          </div>
          <div>
            <p className="mb-1 text-xs font-semibold text-red-600">Weaknesses</p>
            <ul className="space-y-0.5 text-slate-600">
              {item.weaknesses.map((w) => (
                <li key={w}>• {w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <div className="mt-3 border-t pt-3">
        <ShortlistMenu candidateIds={[item.candidate_id]} />
      </div>
    </Card>
  );
}

export default function JDPage() {
  const [jds, setJds] = useState<JobDescription[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [creating, setCreating] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [loadingJds, setLoadingJds] = useState(true);
  const [results, setResults] = useState<JDShortlistItem[] | null>(null);
  const [resultsLoaded, setResultsLoaded] = useState(false);
  const [error, setError] = useState("");
  const { toast } = useToast();

  const selected = jds.find((j) => j.id === selectedId) ?? null;

  async function loadPersisted(jdId: string) {
    setResults(null);
    setResultsLoaded(false);
    try {
      const saved = await getJDShortlist(jdId);
      setResults(saved);
      setResultsLoaded(true);
    } catch {
      setResultsLoaded(true);
    }
  }

  useEffect(() => {
    getJDs()
      .then((list) => {
        setJds(list);
        if (list.length) {
          setSelectedId(list[0].id);
          void loadPersisted(list[0].id);
        }
      })
      .catch(() => setError("Could not load job descriptions"))
      .finally(() => setLoadingJds(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function selectJd(id: string) {
    setSelectedId(id);
    setError("");
    void loadPersisted(id);
  }

  async function handleCreate() {
    if (text.trim().length < 30) return;
    setCreating(true);
    setError("");
    try {
      const jd = await createJD(text.trim());
      setJds((prev) => [jd, ...prev]);
      setSelectedId(jd.id);
      setText("");
      setResults(null);
      setResultsLoaded(false);
      toast(`Parsed “${jd.title}”`, "success");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to parse the job description");
    } finally {
      setCreating(false);
    }
  }

  async function handleGenerate() {
    if (!selectedId) return;
    setGenerating(true);
    setError("");
    try {
      const ranked = await generateJDShortlist(selectedId);
      setResults(ranked);
      setResultsLoaded(true);
      toast(`Shortlisted ${ranked.length} candidate(s)`, "success");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Shortlist generation failed");
    } finally {
      setGenerating(false);
    }
  }

  const hard = selected?.parsed_requirements?.hard_requirements ?? [];
  const soft = selected?.parsed_requirements?.soft_requirements ?? [];

  return (
    <div className="space-y-4">
      <div className="text-center">
        <h1 className="text-2xl font-semibold">JD → shortlist</h1>
        <p className="mt-1 text-sm text-slate-500">
          Paste a job description. We extract must-haves vs nice-to-haves, run hybrid retrieval, and
          explain every score — only the narrowed pool is scored, never the whole database.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
        {/* --- Left: paste + saved JDs --- */}
        <div className="space-y-4">
          <Card className="p-4">
            <h2 className="mb-2 text-sm font-semibold text-slate-700">New job description</h2>
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              rows={9}
              placeholder={
                "We are hiring a Senior Backend Engineer with 5+ years…\nMust have: Python, FastAPI, PostgreSQL.\nNice to have: Docker, AWS.\nLocation: Bangalore."
              }
              className="w-full resize-y rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-slate-900"
            />
            <div className="mt-2 flex items-center justify-between">
              <span className="text-xs text-slate-400">{text.trim().length}/30 chars</span>
              <Button
                onClick={handleCreate}
                disabled={creating || text.trim().length < 30}
                className="h-9"
              >
                {creating ? (
                  <>
                    <Sparkles className="h-4 w-4 animate-pulse" /> Parsing…
                  </>
                ) : (
                  <>
                    <Wand2 className="h-4 w-4" /> Parse &amp; save
                  </>
                )}
              </Button>
            </div>
          </Card>

          <Card className="p-2">
            <p className="px-2 py-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
              Saved JDs
            </p>
            {loadingJds ? (
              <div className="space-y-2 p-2">
                <Skeleton className="h-8" />
                <Skeleton className="h-8" />
              </div>
            ) : jds.length === 0 ? (
              <p className="p-2 text-sm text-slate-500">
                No JDs yet — paste one above to get started.
              </p>
            ) : (
              <ul className="space-y-1">
                {jds.map((jd) => (
                  <li key={jd.id}>
                    <button
                      onClick={() => selectJd(jd.id)}
                      className={`w-full rounded-lg px-3 py-2 text-left text-sm font-medium ${
                        jd.id === selectedId
                          ? "bg-slate-900 text-white"
                          : "text-slate-600 hover:bg-slate-100"
                      }`}
                    >
                      {jd.title}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        {/* --- Right: requirements + shortlist --- */}
        <div className="space-y-4">
          {error && <p className="text-sm text-red-600">{error}</p>}

          {!selected ? (
            <EmptyState
              icon={FileSearch}
              title="No job description selected"
              description="Paste a JD on the left and we will extract its requirements."
            />
          ) : (
            <>
              <Card className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold">{selected.title}</h2>
                    {selected.parsed_requirements?.summary && (
                      <p className="mt-1 text-sm text-slate-600">
                        {selected.parsed_requirements.summary}
                      </p>
                    )}
                  </div>
                  <Button onClick={handleGenerate} disabled={generating} size="sm" className="h-9">
                    {generating ? (
                      <>
                        <RefreshCw className="h-4 w-4 animate-spin" /> Scoring…
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-4 w-4" />
                        {resultsLoaded && results?.length ? "Regenerate shortlist" : "Generate shortlist"}
                      </>
                    )}
                  </Button>
                </div>

                <div className="mt-3 space-y-2">
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Must-haves
                    </p>
                    <Chips items={hard.map((r) => r.value)} tone="good" />
                  </div>
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Nice-to-haves
                    </p>
                    <Chips items={soft.map((r) => r.value)} tone="soft" />
                  </div>
                </div>

                <details className="mt-3 border-t pt-2">
                  <summary className="cursor-pointer text-xs font-medium text-slate-500">
                    Raw JD
                  </summary>
                  <p className="mt-2 whitespace-pre-wrap text-sm text-slate-600">
                    {selected.description}
                  </p>
                </details>
              </Card>

              {generating ? (
                <div className="space-y-3">
                  {Array.from({ length: 3 }).map((_, i) => (
                    <Skeleton key={i} className="h-48" />
                  ))}
                </div>
              ) : resultsLoaded && results && results.length > 0 ? (
                <div className="space-y-3">
                  <p className="text-sm text-slate-500">
                    {results.length} candidate(s) scored and ranked
                  </p>
                  {results.map((r) => (
                    <ResultCard key={r.candidate_id} item={r} />
                  ))}
                </div>
              ) : resultsLoaded ? (
                <EmptyState
                  icon={FileSearch}
                  title="No shortlist yet"
                  description="Hit “Generate shortlist” to run hybrid retrieval and score the narrowed pool."
                />
              ) : null}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
