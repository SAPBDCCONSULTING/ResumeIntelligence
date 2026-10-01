"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Clock,
  FileText,
  GitMerge,
  MessageSquare,
  Search,
  Sparkles,
  Upload,
  Users,
} from "lucide-react";
import { getCandidates, getStats, type CandidateListItem, type Stats } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [recent, setRecent] = useState<CandidateListItem[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    getStats().then(setStats).catch(() => setError("Failed to load stats"));
    getCandidates().then((c) => setRecent(c.slice(0, 5))).catch(() => {});
  }, []);

  if (error) return <p className="text-sm text-red-600">{error}</p>;

  const statCards = stats
    ? [
        { label: "Resumes", value: stats.resumes, icon: FileText, href: "/ingest" },
        { label: "Candidates", value: stats.candidates, icon: Users, href: "/candidates" },
        { label: "Duplicates pending", value: stats.duplicates_pending, icon: GitMerge, href: "/dedup" },
        { label: "Enrichment coverage", value: `${stats.enrichment_coverage}%`, icon: Sparkles, href: "/enrichment" },
      ]
    : [];

  const steps = stats
    ? [
        { label: "Ingest resumes", done: stats.resumes > 0, href: "/ingest" },
        { label: "Review duplicates", done: stats.candidates > 0, href: "/dedup" },
        { label: "Enrich notice & CTC", done: stats.enrichment_coverage > 0, href: "/enrichment" },
        { label: "Search & shortlist", done: false, href: "/search" },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <p className="mt-1 text-sm text-slate-500">Your candidate pipeline at a glance.</p>
      </div>

      {stats ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {statCards.map((s) => {
            const Icon = s.icon;
            return (
              <Link key={s.label} href={s.href}>
                <Card className="p-4 transition hover:shadow-md">
                  <div className="flex items-center justify-between">
                    <span className="text-sm text-slate-500">{s.label}</span>
                    <Icon className="h-4 w-4 text-slate-400" />
                  </div>
                  <div className="mt-1 text-2xl font-semibold">{s.value}</div>
                </Card>
              </Link>
            );
          })}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-5">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-slate-400" />
            <h2 className="text-sm font-medium text-slate-500">Screening speed</h2>
          </div>
          <div className="mt-3 flex items-end gap-3">
            <div className="text-3xl font-semibold">~10 min</div>
            <div className="pb-1 text-sm text-slate-400 line-through">3–4 days</div>
          </div>
          <p className="mt-1 text-xs text-slate-500">per role, with AI ranking & smart search.</p>
        </Card>

        <Card className="p-5">
          <h2 className="text-sm font-medium text-slate-500">Getting started</h2>
          <ul className="mt-3 space-y-2">
            {steps.map((s) => (
              <li key={s.label}>
                <Link href={s.href} className="flex items-center gap-2 text-sm">
                  {s.done ? (
                    <CheckCircle2 className="h-4 w-4 text-green-600" />
                  ) : (
                    <span className="h-4 w-4 rounded-full border border-slate-300" />
                  )}
                  <span className={s.done ? "text-slate-400 line-through" : "text-slate-700"}>
                    {s.label}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="mb-3 text-sm font-medium text-slate-500">Recently added</h2>
        {recent.length === 0 ? (
          <p className="text-sm text-slate-400">No candidates yet.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {recent.map((c) => (
              <li key={c.id} className="flex items-center justify-between py-2">
                <Link href={`/candidates/${c.id}`} className="text-sm font-medium hover:underline">
                  {c.name ?? "Unknown"}
                </Link>
                <span className="text-xs text-slate-400">
                  {c.location ?? "—"} · {c.total_experience_years ?? "?"} yrs
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="flex flex-wrap gap-2">
        <Link
          href="/ingest"
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800"
        >
          <Upload className="h-4 w-4" /> Ingest resumes
        </Link>
        <Link
          href="/search"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <Search className="h-4 w-4" /> Smart search
        </Link>
        <Link
          href="/chat"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <MessageSquare className="h-4 w-4" /> Chat
        </Link>
      </div>
    </div>
  );
}


