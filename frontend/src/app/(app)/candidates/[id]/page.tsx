"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Plus, Trash2 } from "lucide-react";
import {
  createAllocation,
  deleteAllocation,
  getCandidate,
  getCandidateFile,
  rejectCandidate,
  updatePerson,
  type CandidateDetail,
} from "@/lib/api";
import ShortlistMenu from "@/components/ShortlistMenu";
import {
  PersonTypeBadge,
  UtilizationBadge,
  UtilizationRing,
} from "@/components/UtilizationBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";

type ProfileTab = "overview" | "skills" | "experience" | "utilization" | "resume";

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
  const [tab, setTab] = useState<ProfileTab>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [fileUrl, setFileUrl] = useState<string | null>(null);
  const [rejected, setRejected] = useState(false);
  const [confirmReject, setConfirmReject] = useState(false);

  const [projectName, setProjectName] = useState("");
  const [roleName, setRoleName] = useState("");
  const [percent, setPercent] = useState("100");
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState("");
  const [addingAlloc, setAddingAlloc] = useState(false);

  const { toast } = useToast();

  async function load() {
    if (!id) return;
    try {
      const detail = await getCandidate(id);
      setC(detail);
    } catch {
      setError("Person not found");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    if (c?.resume_has_file) {
      getCandidateFile(c.id)
        .then(setFileUrl)
        .catch(() => setFileUrl(null));
    }
  }, [c]);

  async function reject(targetId: string) {
    await rejectCandidate(targetId);
    setRejected(true);
    toast("Person archived", "info");
  }

  async function handleAddAllocation(e: React.FormEvent) {
    e.preventDefault();
    if (!c || !projectName.trim()) return;
    setAddingAlloc(true);
    try {
      await createAllocation(c.id, {
        project_name: projectName.trim(),
        role_name: roleName.trim() || undefined,
        percent: parseInt(percent, 10) || 100,
        start_date: startDate,
        end_date: endDate || null,
      });
      setProjectName("");
      setRoleName("");
      setEndDate("");
      toast("Allocation added", "success");
      await load();
    } catch {
      toast("Could not add allocation", "error");
    } finally {
      setAddingAlloc(false);
    }
  }

  async function handleDeleteAllocation(allocId: string) {
    await deleteAllocation(allocId);
    toast("Allocation removed", "info");
    await load();
  }

  async function toggleSilverMedalist() {
    if (!c) return;
    await updatePerson(c.id, { is_silver_medalist: !c.is_silver_medalist });
    toast(
      !c.is_silver_medalist ? "Marked as silver medalist" : "Removed silver medalist tag",
      "info"
    );
    await load();
  }

  if (loading) return <div className="text-slate-400">Loading…</div>;
  if (error || !c) return <div className="text-red-600">{error || "Not found"}</div>;

  const isEmployee = c.person_type === "employee";

  const tabs: { id: ProfileTab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "skills", label: `Skills (${c.skills.length})` },
    { id: "experience", label: `Experience (${c.experiences.length})` },
    ...(isEmployee || (c.allocations?.length ?? 0) > 0
      ? [{ id: "utilization" as const, label: "Availability & Utilization" }]
      : []),
    { id: "resume", label: "Resume / History" },
  ];

  return (
    <div className="space-y-6">
      <div className="rounded-xl border bg-white p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            {isEmployee && c.utilization_pct != null && (
              <UtilizationRing pct={c.utilization_pct} state={c.utilization_state} />
            )}
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-semibold">{c.name ?? "Unknown"}</h1>
                <PersonTypeBadge personType={c.person_type} />
                {isEmployee && (
                  <UtilizationBadge state={c.utilization_state} pct={c.utilization_pct} />
                )}
                {c.is_silver_medalist && <Badge variant="warning">Silver medalist</Badge>}
              </div>
              <p className="mt-1 text-sm text-slate-500">
                {c.designation ? `${c.designation} · ` : ""}
                {c.department ? `${c.department} · ` : ""}
                {c.base_location ?? c.location ?? "—"} · {c.canonical_email ?? "no email"} ·{" "}
                {c.canonical_phone ?? "no phone"}
              </p>
            </div>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2">
            {!isEmployee && (
              <Button variant="outline" size="sm" onClick={toggleSilverMedalist}>
                {c.is_silver_medalist ? "Unmark silver" : "Mark silver medalist"}
              </Button>
            )}
            <ShortlistMenu candidateIds={[c.id]} />
            <button
              onClick={() => setConfirmReject(true)}
              disabled={rejected}
              className="rounded-lg border px-3 py-1.5 text-sm text-red-600 hover:bg-red-50 disabled:opacity-50"
            >
              {rejected ? "Archived" : "Archive"}
            </button>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-2 text-sm">
          {isEmployee ? (
            <>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                Capacity: {c.capacity_fte ?? 1} FTE
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                Project: {c.current_project ?? "Not assigned"}
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                Available from: {c.available_from ?? "Not set"}
              </span>
            </>
          ) : (
            <>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                Stage: {c.pipeline_stage ?? "sourced"}
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                Notice: {c.notice_period_days != null ? `${c.notice_period_days} days` : "unknown"}
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                CTC: {c.current_ctc != null ? `₹${c.current_ctc} LPA` : "unknown"}
              </span>
              <span className="rounded-full bg-slate-100 px-3 py-1">
                Expected: {c.expected_ctc != null ? `₹${c.expected_ctc} LPA` : "unknown"}
              </span>
            </>
          )}
        </div>

        <div className="mt-4 flex flex-wrap gap-1 border-t border-slate-100 pt-3">
          {tabs.map((t) => (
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
      </div>

      {(tab === "overview" || tab === "skills") && (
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
      )}

      {(tab === "overview" || tab === "experience") && (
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
                    {e.start_date ?? "?"} → {e.is_current ? "Present" : e.end_date ?? "?"}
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
      )}

      {tab === "overview" && (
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
      )}

      {tab === "utilization" && (
        <Section title="Availability & Project Allocations">
          <div className="space-y-4">
            {(c.allocations?.length ?? 0) === 0 ? (
              <p className="text-sm text-slate-500">No project allocations recorded — currently on bench.</p>
            ) : (
              <div className="overflow-x-auto rounded-lg border">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 text-left text-slate-500">
                    <tr>
                      <th className="px-3 py-2 font-medium">Project</th>
                      <th className="px-3 py-2 font-medium">Role</th>
                      <th className="px-3 py-2 font-medium">Allocation</th>
                      <th className="px-3 py-2 font-medium">Dates</th>
                      <th className="px-3 py-2" />
                    </tr>
                  </thead>
                  <tbody>
                    {c.allocations?.map((a) => (
                      <tr key={a.id} className="border-t">
                        <td className="px-3 py-2 font-medium">{a.project_name}</td>
                        <td className="px-3 py-2 text-slate-600">{a.role_name ?? "—"}</td>
                        <td className="px-3 py-2 text-slate-600">{a.percent}%</td>
                        <td className="px-3 py-2 text-slate-600">
                          {a.start_date} → {a.end_date ?? "Open-ended"}
                        </td>
                        <td className="px-3 py-2 text-right">
                          <button
                            onClick={() => handleDeleteAllocation(a.id)}
                            className="text-red-600 hover:text-red-800"
                            aria-label="Delete allocation"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <form onSubmit={handleAddAllocation} className="grid gap-2 border-t pt-4 sm:grid-cols-6">
              <Input
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                placeholder="Project name"
                className="sm:col-span-2"
                required
              />
              <Input
                value={roleName}
                onChange={(e) => setRoleName(e.target.value)}
                placeholder="Role"
              />
              <Input
                value={percent}
                onChange={(e) => setPercent(e.target.value)}
                type="number"
                min="1"
                max="200"
                placeholder="%"
                required
              />
              <Input value={startDate} onChange={(e) => setStartDate(e.target.value)} type="date" required />
              <div className="flex gap-2">
                <Input value={endDate} onChange={(e) => setEndDate(e.target.value)} type="date" className="w-full" />
                <Button type="submit" size="sm" disabled={addingAlloc || !projectName.trim()}>
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </div>
            </form>
          </div>
        </Section>
      )}

      {(tab === "overview" || tab === "resume") && (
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
      )}

      <ConfirmDialog
        open={confirmReject}
        title="Archive person?"
        description={`${c.name ?? "This person"} will be archived and removed from search.`}
        confirmLabel="Archive"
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
