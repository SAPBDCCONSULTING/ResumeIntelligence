"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Briefcase,
  FileSearch,
  Layers,
  Search,
  Users,
} from "lucide-react";
import { getStats, type Stats } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

function UtilizationDonut({
  bench,
  rollingOff,
  allocated,
  overAllocated,
  avgPct,
}: {
  bench: number;
  rollingOff: number;
  allocated: number;
  overAllocated: number;
  avgPct: number;
}) {
  const total = bench + rollingOff + allocated + overAllocated;
  const r = 34;
  const circ = 2 * Math.PI * r;
  const segments = [
    { label: "Bench", count: bench, color: "#16a34a" },
    { label: "Rolling off", count: rollingOff, color: "#d97706" },
    { label: "Allocated", count: allocated, color: "#2563eb" },
    { label: "Over-allocated", count: overAllocated, color: "#dc2626" },
  ];

  let offset = 0;
  return (
    <div className="flex flex-wrap items-center gap-6">
      <div className="relative h-28 w-28 shrink-0">
        <svg viewBox="0 0 96 96" className="h-28 w-28 -rotate-90">
          <circle cx="48" cy="48" r={r} fill="none" stroke="#e2e8f0" strokeWidth="10" />
          {total > 0 &&
            segments.map((seg) => {
              const frac = seg.count / total;
              const dash = frac * circ;
              const currentOffset = offset;
              offset += dash;
              if (seg.count === 0) return null;
              return (
                <circle
                  key={seg.label}
                  cx="48"
                  cy="48"
                  r={r}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth="10"
                  strokeDasharray={`${dash} ${circ - dash}`}
                  strokeDashoffset={-currentOffset}
                />
              );
            })}
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-base font-extrabold text-ink">{Math.round(avgPct)}%</span>
          <span className="text-[10px] font-medium text-ink-soft">avg util</span>
        </div>
      </div>

      <div className="grid flex-1 grid-cols-2 gap-2 text-xs">
        {segments.map((seg) => (
          <div
            key={seg.label}
            className="flex items-center justify-between rounded-xl bg-surface-muted px-2.5 py-2"
          >
            <span className="flex items-center gap-1.5 font-medium text-ink-muted">
              <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: seg.color }} />
              {seg.label}
            </span>
            <span className="font-bold text-ink">{seg.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getStats().then(setStats).catch(() => setError("Failed to load stats"));
  }, []);

  if (error) return <p className="text-sm text-red-600">{error}</p>;

  const statCards = stats
    ? [
        { label: "Employees", value: stats.employees ?? 0, icon: Users, href: "/people" },
        { label: "On bench", value: stats.bench_count ?? 0, icon: Layers, href: "/people" },
        {
          label: "Utilization",
          value: `${Math.round(stats.avg_utilization_pct ?? 0)}%`,
          icon: Activity,
          href: "/people",
        },
        { label: "Open roles", value: stats.open_roles ?? 0, icon: FileSearch, href: "/roles" },
      ]
    : [];

  const freeingSoon = stats?.freeing_up_soon ?? [];
  const coveragePct = stats?.skills_coverage_pct ?? 100;

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-brand-600">Overview</p>
        <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
          Talent overview
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-ink-muted">
          Search internally first across employees, utilization, open roles, and external hiring.
        </p>
      </div>

      {stats ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {statCards.map((s) => {
            const Icon = s.icon;
            return (
              <Link key={s.label} href={s.href}>
                <Card className="p-4 transition hover:-translate-y-0.5 hover:shadow-float">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-ink-muted">{s.label}</span>
                    <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                      <Icon className="h-4 w-4" />
                    </span>
                  </div>
                  <div className="mt-2 text-2xl font-extrabold tracking-tight text-ink">{s.value}</div>
                </Card>
              </Link>
            );
          })}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-24 rounded-2xl" />
          ))}
        </div>
      )}

      {stats && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-5">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-bold text-ink">Workforce utilization</h2>
              <Link
                href="/people"
                className="text-xs font-semibold text-brand-600 transition hover:text-brand-700"
              >
                Open board →
              </Link>
            </div>
            <UtilizationDonut
              bench={stats.bench_count ?? 0}
              rollingOff={stats.rolling_off_count ?? 0}
              allocated={stats.allocated_count ?? 0}
              overAllocated={stats.over_allocated_count ?? 0}
              avgPct={stats.avg_utilization_pct ?? 0}
            />
          </Card>

          <Card className="flex flex-col justify-between p-5">
            <div>
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-ink">Open-role skills coverage</h2>
                <Link
                  href="/roles"
                  className="text-xs font-semibold text-brand-600 transition hover:text-brand-700"
                >
                  Inspect gaps →
                </Link>
              </div>
              <div className="mt-4 flex items-end gap-2">
                <span className="text-3xl font-extrabold tracking-tight text-brand-600">
                  {coveragePct}%
                </span>
                <span className="pb-1 text-xs font-medium text-ink-muted">
                  of mandatory role skills covered internally
                </span>
              </div>
              <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-brand-50">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-brand-600 to-cyan-400 transition-all"
                  style={{ width: `${coveragePct}%` }}
                />
              </div>
            </div>

            <div className="mt-5 grid grid-cols-3 gap-2 border-t border-slate-100 pt-4 text-xs">
              <div>
                <div className="font-medium text-ink-soft">External pool</div>
                <div className="mt-0.5 text-sm font-bold text-ink">{stats.candidates}</div>
              </div>
              <div>
                <div className="font-medium text-ink-soft">Alumni</div>
                <div className="mt-0.5 text-sm font-bold text-ink">{stats.alumni ?? 0}</div>
              </div>
              <div>
                <div className="font-medium text-ink-soft">Duplicates open</div>
                <div className="mt-0.5 text-sm font-bold text-ink">{stats.duplicates_pending}</div>
              </div>
            </div>
          </Card>
        </div>
      )}

      <Card className="p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-bold text-ink">Freeing up soon (next 30 days)</h2>
          <Link
            href="/people"
            className="text-xs font-semibold text-brand-600 transition hover:text-brand-700"
          >
            View all →
          </Link>
        </div>
        {freeingSoon.length === 0 ? (
          <p className="text-sm text-ink-soft">No employees rolling off in the next 30 days.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {freeingSoon.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div>
                  <Link
                    href={`/people/${p.id}`}
                    className="text-sm font-bold text-ink transition hover:text-brand-700"
                  >
                    {p.name ?? "Unknown"}
                  </Link>
                  <div className="mt-0.5 text-xs text-ink-muted">
                    {p.designation ?? "—"}
                    {p.department ? ` · ${p.department}` : ""}
                    {p.current_project ? ` · ${p.current_project}` : ""}
                  </div>
                </div>
                <Badge variant="warning">
                  {Math.round(p.utilization_pct)}% · ends {p.rolling_off_date ?? "soon"}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <div className="flex flex-wrap gap-2">
        <Link
          href="/search"
          className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-cta transition hover:bg-brand-700"
        >
          <Search className="h-4 w-4" /> Unified search
        </Link>
        <Link
          href="/people"
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-ink-muted shadow-card transition hover:border-brand-200 hover:bg-brand-50 hover:text-brand-700"
        >
          <Users className="h-4 w-4" /> People &amp; utilization
        </Link>
        <Link
          href="/roles"
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-ink-muted shadow-card transition hover:border-brand-200 hover:bg-brand-50 hover:text-brand-700"
        >
          <FileSearch className="h-4 w-4" /> Open roles
        </Link>
        <Link
          href="/hiring"
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-ink-muted shadow-card transition hover:border-brand-200 hover:bg-brand-50 hover:text-brand-700"
        >
          <Briefcase className="h-4 w-4" /> Hiring pipeline
        </Link>
      </div>
    </div>
  );
}
