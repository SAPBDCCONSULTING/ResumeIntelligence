"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { Plus, Upload, Users } from "lucide-react";
import {
  createAllocation,
  createPerson,
  getPeople,
  getSkillsMap,
  getUtilizationBoard,
  importPeopleCsv,
  type CandidateListItem,
  type SkillsMapResponse,
  type UtilizationBoard,
  type UtilizationPersonCard,
} from "@/lib/api";
import { UtilizationBadge } from "@/components/UtilizationBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { TableSkeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";

type Tab = "directory" | "utilization" | "skills";

function initials(name?: string | null) {
  if (!name) return "?";
  return name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function AllocationCard({
  person,
  onStaff,
}: {
  person: UtilizationPersonCard;
  onStaff: (person: UtilizationPersonCard) => void;
}) {
  return (
    <Card className="p-3.5">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <Link
            href={`/people/${person.id}`}
            className="block truncate text-sm font-semibold text-slate-900 hover:underline"
          >
            {person.name ?? "Unknown"}
          </Link>
          <p className="truncate text-xs text-slate-500">
            {person.designation ?? "—"}
            {person.department ? ` · ${person.department}` : ""}
          </p>
        </div>
        <UtilizationBadge state={person.state} pct={person.utilization_pct} />
      </div>

      <div className="mt-2.5 space-y-1 text-xs text-slate-600">
        <div>
          <span className="text-slate-400">Project:</span>{" "}
          {person.current_project ?? <span className="text-slate-400">Not assigned</span>}
        </div>
        <div>
          <span className="text-slate-400">Free from:</span>{" "}
          {person.available_from ?? <span className="text-slate-400">Not set</span>}
          {person.rolling_off_date && (
            <span className="ml-1.5 text-amber-700">(ends {person.rolling_off_date})</span>
          )}
        </div>
      </div>

      {person.skills.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {person.skills.slice(0, 4).map((s) => (
            <span key={s} className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700">
              {s}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 border-t border-slate-100 pt-2">
        <Button variant="outline" size="sm" onClick={() => onStaff(person)} className="w-full">
          <Plus className="h-3.5 w-3.5" /> Assign allocation
        </Button>
      </div>
    </Card>
  );
}

export default function PeoplePage() {
  const [tab, setTab] = useState<Tab>("directory");
  const [people, setPeople] = useState<CandidateListItem[]>([]);
  const [board, setBoard] = useState<UtilizationBoard | null>(null);
  const [skillsMap, setSkillsMap] = useState<SkillsMapResponse | null>(null);
  const [departmentFilter, setDepartmentFilter] = useState("");
  const [searchFilter, setSearchFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Add employee modal
  const [showAdd, setShowAdd] = useState(false);
  const [empName, setEmpName] = useState("");
  const [empEmail, setEmpEmail] = useState("");
  const [empCode, setEmpCode] = useState("");
  const [empDesignation, setEmpDesignation] = useState("");
  const [empDept, setEmpDept] = useState("");
  const [empLocation, setEmpLocation] = useState("");
  const [empCapacity, setEmpCapacity] = useState("1.0");
  const [empSkills, setEmpSkills] = useState("");
  const [savingEmp, setSavingEmp] = useState(false);

  // Add allocation modal
  const [allocTarget, setAllocTarget] = useState<{ id: string; name: string | null } | null>(null);
  const [projectName, setProjectName] = useState("");
  const [roleName, setRoleName] = useState("");
  const [allocPct, setAllocPct] = useState("100");
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState("");
  const [savingAlloc, setSavingAlloc] = useState(false);

  const csvInputRef = useRef<HTMLInputElement>(null);
  const { toast } = useToast();

  async function loadAll(dept?: string) {
    setLoading(true);
    setError("");
    try {
      const [p, b, s] = await Promise.all([
        getPeople({ person_type: "employee", department: dept || undefined }),
        getUtilizationBoard(dept || undefined),
        getSkillsMap(dept || undefined),
      ]);
      setPeople(p);
      setBoard(b);
      setSkillsMap(s);
    } catch {
      setError("Failed to load people data");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll(departmentFilter);
  }, [departmentFilter]);

  const departments = useMemo(() => {
    const set = new Set<string>();
    people.forEach((p) => {
      if (p.department) set.add(p.department);
    });
    skillsMap?.departments.forEach((d) => set.add(d));
    return Array.from(set).sort();
  }, [people, skillsMap]);

  const filteredPeople = useMemo(() => {
    const q = searchFilter.trim().toLowerCase();
    if (!q) return people;
    return people.filter(
      (p) =>
        (p.name ?? "").toLowerCase().includes(q) ||
        (p.designation ?? "").toLowerCase().includes(q) ||
        (p.current_project ?? "").toLowerCase().includes(q) ||
        p.skills.some((s) => s.toLowerCase().includes(q))
    );
  }, [people, searchFilter]);

  async function handleCreateEmployee(e: React.FormEvent) {
    e.preventDefault();
    if (!empName.trim()) return;
    setSavingEmp(true);
    try {
      await createPerson({
        name: empName.trim(),
        email: empEmail.trim() || undefined,
        employee_code: empCode.trim() || undefined,
        designation: empDesignation.trim() || undefined,
        department: empDept.trim() || undefined,
        location: empLocation.trim() || undefined,
        capacity_fte: parseFloat(empCapacity) || 1.0,
        skills: empSkills
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        person_type: "employee",
      });
      toast("Employee added", "success");
      setShowAdd(false);
      setEmpName("");
      setEmpEmail("");
      setEmpCode("");
      setEmpDesignation("");
      setEmpDept("");
      setEmpLocation("");
      setEmpSkills("");
      await loadAll(departmentFilter);
    } catch {
      toast("Failed to add employee", "error");
    } finally {
      setSavingEmp(false);
    }
  }

  async function handleCreateAllocation(e: React.FormEvent) {
    e.preventDefault();
    if (!allocTarget || !projectName.trim()) return;
    setSavingAlloc(true);
    try {
      await createAllocation(allocTarget.id, {
        project_name: projectName.trim(),
        role_name: roleName.trim() || undefined,
        percent: parseInt(allocPct, 10) || 100,
        start_date: startDate,
        end_date: endDate || null,
      });
      toast(`Assigned ${allocTarget.name ?? "employee"} to ${projectName.trim()}`, "success");
      setAllocTarget(null);
      setProjectName("");
      setRoleName("");
      setAllocPct("100");
      setEndDate("");
      await loadAll(departmentFilter);
    } catch {
      toast("Failed to save allocation", "error");
    } finally {
      setSavingAlloc(false);
    }
  }

  async function handleCsvUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    try {
      const res = await importPeopleCsv(file);
      toast(
        `CSV imported: ${res.created} created, ${res.updated} updated, ${res.allocations_created} allocations`,
        "success"
      );
      await loadAll(departmentFilter);
    } catch {
      toast("CSV import failed", "error");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">People</h1>
          <p className="mt-1 text-sm text-slate-500">
            Internal directory, project utilization, and live skills coverage.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            ref={csvInputRef}
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            onChange={handleCsvUpload}
          />
          <Button variant="outline" size="sm" onClick={() => csvInputRef.current?.click()}>
            <Upload className="h-3.5 w-3.5" /> Import CSV
          </Button>
          <Button size="sm" onClick={() => setShowAdd(true)}>
            <Plus className="h-3.5 w-3.5" /> Add employee
          </Button>
        </div>
      </div>

      {/* Tabs & shared department filter */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-2">
        <div className="flex gap-1">
          {(
            [
              { id: "directory", label: `Directory (${people.length})` },
              {
                id: "utilization",
                label: `Utilization (${board?.summary.avg_utilization_pct ?? 0}%)`,
              },
              { id: "skills", label: `Skills map (${skillsMap?.skills.length ?? 0})` },
            ] as const
          ).map((t) => (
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

        <div className="flex items-center gap-2">
          {tab === "directory" && (
            <Input
              value={searchFilter}
              onChange={(e) => setSearchFilter(e.target.value)}
              placeholder="Filter name, skill, project…"
              className="h-8 w-52"
            />
          )}
          <Select
            value={departmentFilter}
            onChange={(e) => setDepartmentFilter(e.target.value)}
            className="h-8 text-xs"
          >
            <option value="">All departments</option>
            {departments.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </Select>
        </div>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {loading ? (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
          <TableSkeleton rows={6} />
        </div>
      ) : people.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No employees yet"
          description="Add employees manually or import a CSV with columns: name, email, employee_code, designation, department, location, capacity_fte, skills, project_name, allocation_percent, start_date, end_date."
          action={
            <Button size="sm" onClick={() => setShowAdd(true)}>
              <Plus className="h-3.5 w-3.5" /> Add first employee
            </Button>
          }
        />
      ) : tab === "directory" ? (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-sm">
            <thead className="border-b bg-slate-50 text-left text-slate-500">
              <tr>
                <th className="px-4 py-2 font-medium">Employee</th>
                <th className="px-4 py-2 font-medium">Department</th>
                <th className="px-4 py-2 font-medium">Utilization</th>
                <th className="px-4 py-2 font-medium">Current project</th>
                <th className="px-4 py-2 font-medium">Available from</th>
                <th className="px-4 py-2 font-medium">Skills</th>
                <th className="px-4 py-2" />
              </tr>
            </thead>
            <tbody>
              {filteredPeople.map((p) => (
                <tr key={p.id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/50">
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-2.5">
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-xs font-semibold text-slate-700">
                        {initials(p.name)}
                      </div>
                      <div>
                        <Link href={`/people/${p.id}`} className="font-medium text-slate-900 hover:underline">
                          {p.name ?? "Unknown"}
                        </Link>
                        <div className="text-xs text-slate-500">
                          {p.designation ?? "—"}
                          {p.location ? ` · ${p.location}` : ""}
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-slate-600">{p.department ?? "—"}</td>
                  <td className="px-4 py-2.5">
                    <UtilizationBadge state={p.utilization_state} pct={p.utilization_pct} />
                  </td>
                  <td className="px-4 py-2.5 text-slate-600">{p.current_project ?? "—"}</td>
                  <td className="px-4 py-2.5 text-slate-600">{p.available_from ?? "Not set"}</td>
                  <td className="px-4 py-2.5 text-slate-600">
                    {p.skills.slice(0, 4).join(", ") || "—"}
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setAllocTarget({ id: p.id, name: p.name ?? null })}
                    >
                      Staff
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : tab === "utilization" && board ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card className="p-3">
              <div className="text-xs text-slate-500">Bench (&lt;25%)</div>
              <div className="mt-1 text-xl font-semibold text-green-700">{board.bench.length}</div>
            </Card>
            <Card className="p-3">
              <div className="text-xs text-slate-500">Rolling off (≤30d)</div>
              <div className="mt-1 text-xl font-semibold text-amber-700">{board.rolling_off.length}</div>
            </Card>
            <Card className="p-3">
              <div className="text-xs text-slate-500">Allocated (25–100%)</div>
              <div className="mt-1 text-xl font-semibold text-blue-700">{board.allocated.length}</div>
            </Card>
            <Card className="p-3">
              <div className="text-xs text-slate-500">Over-allocated (&gt;100%)</div>
              <div className="mt-1 text-xl font-semibold text-red-700">{board.over_allocated.length}</div>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-4">
            {(
              [
                { key: "bench", title: "Bench", badge: "success", items: board.bench },
                { key: "rolling_off", title: "Rolling off (≤30d)", badge: "warning", items: board.rolling_off },
                { key: "allocated", title: "Allocated", badge: "info", items: board.allocated },
                { key: "over_allocated", title: "Over-allocated", badge: "danger", items: board.over_allocated },
              ] as const
            ).map((col) => (
              <div key={col.key} className="space-y-2.5 rounded-xl bg-slate-100/70 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-slate-700">{col.title}</span>
                  <Badge variant={col.badge}>{col.items.length}</Badge>
                </div>
                {col.items.length === 0 ? (
                  <p className="py-6 text-center text-xs text-slate-400">None</p>
                ) : (
                  <div className="space-y-2.5">
                    {col.items.map((person) => (
                      <AllocationCard
                        key={person.id}
                        person={person}
                        onStaff={(p) => setAllocTarget({ id: p.id, name: p.name })}
                      />
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead className="border-b bg-slate-50 text-left text-slate-500">
              <tr>
                <th className="px-4 py-2 font-medium">Skill</th>
                <th className="px-4 py-2 font-medium">Employees</th>
                <th className="px-4 py-2 font-medium">On bench</th>
                <th className="px-4 py-2 font-medium">Rolling off</th>
                <th className="px-4 py-2 font-medium">Coverage</th>
              </tr>
            </thead>
            <tbody>
              {(skillsMap?.skills ?? []).map((item) => {
                const pct =
                  skillsMap && skillsMap.total_employees > 0
                    ? Math.round((item.total_people / skillsMap.total_employees) * 100)
                    : 0;
                return (
                  <tr key={item.skill} className="border-b border-slate-100 last:border-0">
                    <td className="px-4 py-2.5 font-medium capitalize">{item.skill}</td>
                    <td className="px-4 py-2.5 text-slate-600">{item.total_people}</td>
                    <td className="px-4 py-2.5">
                      <Badge variant={item.bench_count > 0 ? "success" : "default"}>
                        {item.bench_count}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge variant={item.rolling_off_count > 0 ? "warning" : "default"}>
                        {item.rolling_off_count}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <div className="h-2 w-28 overflow-hidden rounded-full bg-slate-100">
                          <div className="h-full bg-slate-900" style={{ width: `${pct}%` }} />
                        </div>
                        <span className="text-xs text-slate-500">{pct}%</span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}

      {/* Add Employee Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <Card className="w-full max-w-lg p-5">
            <h2 className="text-lg font-semibold">Add employee</h2>
            <form onSubmit={handleCreateEmployee} className="mt-3 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Full name *</label>
                  <Input value={empName} onChange={(e) => setEmpName(e.target.value)} required className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Employee ID</label>
                  <Input value={empCode} onChange={(e) => setEmpCode(e.target.value)} placeholder="EMP-101" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Email</label>
                  <Input value={empEmail} onChange={(e) => setEmpEmail(e.target.value)} type="email" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Designation</label>
                  <Input value={empDesignation} onChange={(e) => setEmpDesignation(e.target.value)} placeholder="Senior Engineer" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Department</label>
                  <Input value={empDept} onChange={(e) => setEmpDept(e.target.value)} placeholder="Engineering" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Base location</label>
                  <Input value={empLocation} onChange={(e) => setEmpLocation(e.target.value)} placeholder="Bangalore" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Capacity (FTE)</label>
                  <Input value={empCapacity} onChange={(e) => setEmpCapacity(e.target.value)} type="number" step="0.1" min="0.1" max="2" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Skills (comma separated)</label>
                  <Input value={empSkills} onChange={(e) => setEmpSkills(e.target.value)} placeholder="Python, FastAPI, React" className="w-full" />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setShowAdd(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={savingEmp || !empName.trim()}>
                  {savingEmp ? "Saving…" : "Create employee"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* Assign Allocation Modal */}
      {allocTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <Card className="w-full max-w-md p-5">
            <h2 className="text-lg font-semibold">Assign allocation — {allocTarget.name ?? "Employee"}</h2>
            <form onSubmit={handleCreateAllocation} className="mt-3 space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-500">Project name *</label>
                <Input value={projectName} onChange={(e) => setProjectName(e.target.value)} placeholder="Core Platform v2" required className="w-full" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Role</label>
                  <Input value={roleName} onChange={(e) => setRoleName(e.target.value)} placeholder="Tech Lead" className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Allocation %</label>
                  <Input value={allocPct} onChange={(e) => setAllocPct(e.target.value)} type="number" min="1" max="200" required className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">Start date *</label>
                  <Input value={startDate} onChange={(e) => setStartDate(e.target.value)} type="date" required className="w-full" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-500">End date (optional)</label>
                  <Input value={endDate} onChange={(e) => setEndDate(e.target.value)} type="date" className="w-full" />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <Button type="button" variant="outline" onClick={() => setAllocTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={savingAlloc || !projectName.trim()}>
                  {savingAlloc ? "Saving…" : "Assign"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
