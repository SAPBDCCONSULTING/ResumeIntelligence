"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { getCandidate, getCandidateFile, rejectCandidate, type CandidateDetail } from "@/lib/api";
import ShortlistMenu from "@/components/ShortlistMenu";
import { useToast } from "@/components/ui/toast";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border bg-white p-5">
      <h2 className="mb-3 text-sm font-medium text-slate-500">{title}</h2>
      {children}
    </div>
  );
}

function Empty() {
  return <p className="text-sm text-slate-400">Not provided</p>;
}

export default function CandidateProfilePage() {
  const { id } = useParams<{ id: string }>();
  const [c, setC] = useState<CandidateDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [fileUrl, setFileUrl] = useState<string | null>(null);
  const [rejected, setRejected] = useState(false);
  const [confirmReject, setConfirmReject] = useState(false);
  const { toast } = useToast();

  useEffect(() => {
    if (!id) return;
    getCandidate(id)
      .then(setC)
      .catch(() => setError("Candidate not found"))
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    if (c?.resume_has_file) {
      getCandidateFile(c.id)
        .then(setFileUrl)
        .catch(() => setFileUrl(null));
    }
  }, [c]);

  async function reject(id: string) {
    await rejectCandidate(id);
    setRejected(true);
    toast("Candidate rejected", "info");
  }

  if (loading) return <div className="text-slate-400">Loading…</div>;
  if (error || !c) return <div className="text-red-600">{error || "Not found"}</div>;

  return (
    <div className="space-y-6">
      <div className="rounded-xl border bg-white p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold">{c.name ?? "Unknown"}</h1>
            <p className="mt-1 text-sm text-slate-500">
              {c.location ?? "—"} · {c.canonical_email ?? "no email"} · {c.canonical_phone ?? "no phone"}
            </p>
          </div>
          <div className="flex shrink-0 gap-2">
            <ShortlistMenu candidateIds={[c.id]} />
            <button
              onClick={() => setConfirmReject(true)}
              disabled={rejected}
              className="rounded-lg border px-3 py-1.5 text-sm text-red-600 hover:bg-red-50 disabled:opacity-50"
            >
              {rejected ? "Rejected" : "Reject"}
            </button>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-2 text-sm">
          <span className="rounded-full bg-slate-100 px-3 py-1">
            Notice: {c.notice_period_days != null ? `${c.notice_period_days} days` : "unknown"}
          </span>
          <span className="rounded-full bg-slate-100 px-3 py-1">
            CTC: {c.current_ctc != null ? `₹${c.current_ctc} LPA` : "unknown"}
          </span>
          <span className="rounded-full bg-slate-100 px-3 py-1">
            Expected: {c.expected_ctc != null ? `₹${c.expected_ctc} LPA` : "unknown"}
          </span>
        </div>
      </div>

      <Section title="Skills">
        {c.skills.length === 0 ? (
          <Empty />
        ) : (
          <div className="flex flex-wrap gap-2">
            {c.skills.map((s, i) => (
              <span key={i} className="rounded-full bg-slate-100 px-3 py-1 text-sm">
                {s.name}
                {s.context === "used" ? " · used" : ""}
                {s.years ? ` · ${s.years}y` : ""}
              </span>
            ))}
          </div>
        )}
      </Section>

      <Section title="Experience">
        {c.experiences.length === 0 ? (
          <Empty />
        ) : (
          <ol className="space-y-3">
            {c.experiences.map((e, i) => (
              <li key={i} className="rounded-lg border p-3">
                <div className="font-medium">
                  {e.title ?? "Role"} · {e.company ?? "Company"}
                </div>
                <div className="text-xs text-slate-500">
                  {e.start_date ?? "?"} → {e.is_current ? "Present" : (e.end_date ?? "?")}
                  {e.location ? ` · ${e.location}` : ""}
                  {e.company_type ? ` · ${e.company_type}` : ""}
                </div>
                {e.description && (
                  <p className="mt-1 text-sm text-slate-600">{e.description}</p>
                )}
              </li>
            ))}
          </ol>
        )}
      </Section>

      <Section title="Education">
        {c.educations.length === 0 ? (
          <Empty />
        ) : (
          <ul className="space-y-1 text-sm">
            {c.educations.map((e, i) => (
              <li key={i}>
                {e.degree ?? "Degree"} — {e.institute ?? ""}
                {e.year ? ` (${e.year})` : ""}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="Resume">
        {fileUrl ? (
          <iframe
            src={fileUrl}
            title="Resume preview"
            className="h-[70vh] w-full rounded-lg border border-slate-200"
          />
        ) : c.resume_text ? (
          <div className="rounded-lg border border-slate-200 bg-white">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2">
              <div className="text-xs text-slate-400">
                Source: {c.resume_source ?? "—"}
                {c.resume_filename ? ` · ${c.resume_filename}` : ""}
              </div>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500">
                Text preview
              </span>
            </div>
            <pre className="max-h-[70vh] overflow-y-auto whitespace-pre-wrap px-5 py-4 font-[ui-serif,Georgia,'Times New Roman',serif] text-[15px] leading-relaxed text-slate-800">
              {c.resume_text}
            </pre>
          </div>
        ) : (
          <Empty />
        )}
      </Section>

      <ConfirmDialog
        open={confirmReject}
        title="Reject candidate?"
        description={`${c.name ?? "This candidate"} will be archived and removed from search.`}
        confirmLabel="Reject"
        danger
        onClose={() => setConfirmReject(false)}
        onConfirm={() => {
          reject(c.id);
          setConfirmReject(false);
        }}
      />
    </div>
  );
}
