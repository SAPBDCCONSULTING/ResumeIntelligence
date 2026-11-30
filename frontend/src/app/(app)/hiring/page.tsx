"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import CandidatesPage from "@/app/(app)/candidates/page";
import IngestPage from "@/app/(app)/ingest/page";
import DedupPage from "@/app/(app)/dedup/page";
import EnrichmentPage from "@/app/(app)/enrichment/page";
import ShortlistsPage from "@/app/(app)/shortlists/page";

type HiringTab = "pool" | "ingest" | "duplicates" | "enrichment" | "shortlists";

const TABS: { id: HiringTab; label: string }[] = [
  { id: "pool", label: "Talent pool" },
  { id: "ingest", label: "Ingest" },
  { id: "duplicates", label: "Duplicates" },
  { id: "enrichment", label: "Enrichment" },
  { id: "shortlists", label: "Shortlists" },
];

function HiringContent() {
  const searchParams = useSearchParams();
  const param = searchParams.get("tab") as HiringTab | null;
  const [tab, setTab] = useState<HiringTab>(
    param && TABS.some((t) => t.id === param) ? param : "pool"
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
