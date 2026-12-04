import { getToken } from "./auth";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface Me {
  id: string;
  email: string;
  name: string;
  role: string;
}

export interface ResumeOut {
  id: string;
  candidate_id: string;
  source: string;
  original_filename: string | null;
  parse_status: string;
  parse_confidence: number | null;
}

export type PersonType = "employee" | "candidate" | "alumni";
export type UtilizationState = "bench" | "allocated" | "rolling_off" | "over_allocated";

export interface AllocationOut {
  id: string;
  person_id: string;
  project_name: string;
  role_name: string | null;
  percent: number;
  start_date: string;
  end_date: string | null;
  notes: string | null;
  created_at: string | null;
}

export interface CandidateListItem {
  id: string;
  name: string | null;
  location: string | null;
  total_experience_years: number | null;
  notice_period_days: number | null;
  notice_period_source: string | null;
  skills: string[];
  person_type?: PersonType | string;
  pipeline_stage?: string | null;
  is_silver_medalist?: boolean;
  available_from?: string | null;
  employee_code?: string | null;
  designation?: string | null;
  department?: string | null;
  capacity_fte?: number | null;
  current_project?: string | null;
  utilization_pct?: number | null;
  utilization_state?: UtilizationState | null;
}

export interface SkillDetail {
  name: string;
  context: string;
  years: number | null;
}

export interface ExperienceDetail {
  title: string | null;
  company: string | null;
  company_type: string | null;
  location: string | null;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
  description: string | null;
}

export interface EducationDetail {
  degree: string | null;
  institute: string | null;
  year: number | null;
}

export interface CandidateDetail {
  id: string;
  name: string | null;
  location: string | null;
  canonical_email: string | null;
  canonical_phone: string | null;
  current_ctc: number | null;
  expected_ctc: number | null;
  notice_period_days: number | null;
  notice_period_source: string | null;
  total_experience_years: number | null;
  skills: SkillDetail[];
  experiences: ExperienceDetail[];
  educations: EducationDetail[];
  resume_text: string | null;
  resume_source: string | null;
  resume_filename: string | null;
  resume_id: string | null;
  resume_has_file: boolean;
  person_type?: PersonType | string;
  pipeline_stage?: string | null;
  is_silver_medalist?: boolean;
  available_from?: string | null;
  employee_code?: string | null;
  designation?: string | null;
  department?: string | null;
  manager_id?: string | null;
  joining_date?: string | null;
  capacity_fte?: number;
  base_location?: string | null;
  current_project?: string | null;
  utilization_pct?: number | null;
  utilization_state?: UtilizationState | null;
  rolling_off_date?: string | null;
  allocations?: AllocationOut[];
}

async function authFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(`${API_URL}${path}`, { ...init, headers });
}

// Lightweight in-memory cache so tab switches don't re-fetch the same lists.
const _cache = new Map<string, { data: unknown; at: number }>();
const CACHE_TTL = 60_000;

export function invalidateCache(): void {
  _cache.clear();
}

async function cachedJson<T>(path: string): Promise<T> {
  const now = Date.now();
  const hit = _cache.get(path);
  if (hit && now - hit.at < CACHE_TTL) return hit.data as T;
  const res = await authFetch(path);
  if (!res.ok) throw new Error("Fetch failed");
  const data = (await res.json()) as T;
  _cache.set(path, { data, at: now });
  return data;
}

export async function login(
  email: string,
  password: string
): Promise<{ access_token: string }> {
  const res = await fetch(`${API_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error("Login failed");
  return res.json();
}

export async function getMe(token: string): Promise<Me> {
  const res = await fetch(`${API_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Unauthorized");
  return res.json();
}

export async function ingestFiles(
  files: File[],
  source: string,
  personType: PersonType = "candidate",
  department?: string
): Promise<{ resume_id: string; filename: string | null }[]> {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  const params = new URLSearchParams({ source, person_type: personType });
  if (department) params.set("department", department);
  const res = await authFetch(`/api/v1/ingest/bulk?${params.toString()}`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error("Upload failed");
  const data = await res.json();
  invalidateCache();
  return data.results;
}

export async function ingestText(
  text: string,
  source: string,
  personType: PersonType = "candidate",
  department?: string,
  designation?: string
): Promise<ResumeOut> {
  const res = await authFetch("/api/v1/ingest/text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      source,
      person_type: personType,
      department: department || null,
      designation: designation || null,
    }),
  });
  if (!res.ok) throw new Error("Ingest failed");
  invalidateCache();
  return res.json();
}

export async function getIngestStatus(resumeId: string): Promise<ResumeOut> {
  const res = await authFetch(`/api/v1/ingest/${resumeId}`);
  if (!res.ok) throw new Error("Status fetch failed");
  return res.json();
}

export async function getCandidates(): Promise<CandidateListItem[]> {
  return cachedJson<CandidateListItem[]>("/api/v1/candidates?limit=200");
}

export async function getCandidate(id: string): Promise<CandidateDetail> {
  return cachedJson<CandidateDetail>(`/api/v1/candidates/${id}`);
}

export async function getCandidateFile(id: string): Promise<string> {
  const res = await authFetch(`/api/v1/candidates/${id}/file`);
  if (!res.ok) throw new Error("File fetch failed");
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function rejectCandidate(id: string): Promise<void> {
  const res = await authFetch(`/api/v1/candidates/${id}/reject`, { method: "POST" });
  if (!res.ok) throw new Error("Reject failed");
  invalidateCache();
}

export async function createShortlist(name: string, candidateIds: string[]): Promise<ShortlistSummary> {
  const res = await authFetch("/api/v1/shortlists", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, candidate_ids: candidateIds }),
  });
  if (!res.ok) throw new Error("Create failed");
  invalidateCache();
  return res.json();
}

export async function addCandidateToShortlist(shortlistId: string, candidateId: string): Promise<void> {
  const res = await authFetch(`/api/v1/shortlists/${shortlistId}/candidates`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ candidate_id: candidateId }),
  });
  if (!res.ok) throw new Error("Add failed");
  invalidateCache();
}

export interface DedupCandidateSummary {
  id: string;
  name: string | null;
  location: string | null;
  email: string | null;
  phone: string | null;
  skills: string[];
}

export interface MergeSuggestion {
  id: string;
  confidence: number;
  reasons: string[];
  status: string;
  candidate_a: DedupCandidateSummary;
  candidate_b: DedupCandidateSummary;
}

export async function getDedupSuggestions(): Promise<MergeSuggestion[]> {
  return cachedJson<MergeSuggestion[]>("/api/v1/dedup/suggestions");
}

export async function acceptMerge(id: string): Promise<void> {
  const res = await authFetch(`/api/v1/dedup/${id}/accept`, { method: "POST" });
  if (!res.ok) throw new Error("Accept failed");
  invalidateCache();
}

export async function rejectMerge(id: string): Promise<void> {
  const res = await authFetch(`/api/v1/dedup/${id}/reject`, { method: "POST" });
  if (!res.ok) throw new Error("Reject failed");
  invalidateCache();
}

export interface EnrichmentCandidate {
  id: string;
  name: string | null;
  location: string | null;
  notice_period_days: number | null;
  current_ctc: number | null;
  expected_ctc: number | null;
  missing_fields: string[];
  nudged: boolean;
}

export async function getEnrichmentPending(): Promise<EnrichmentCandidate[]> {
  return cachedJson<EnrichmentCandidate[]>("/api/v1/enrichment/pending");
}

export async function sendNudge(id: string, channel: string): Promise<void> {
  const res = await authFetch(`/api/v1/enrichment/${id}/nudge`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ channel }),
  });
  if (!res.ok) throw new Error("Nudge failed");
  invalidateCache();
}

export async function applyReply(id: string, field: string, value: string): Promise<void> {
  const res = await authFetch(`/api/v1/enrichment/${id}/reply`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ field, value }),
  });
  if (!res.ok) throw new Error("Reply failed");
  invalidateCache();
}

export interface SearchFiltersInput {
  skills: string[];
  min_experience_years: number | null;
  location: string | null;
  notice_max_days: number | null;
  company_type: string | null;
  education: string | null;
  source: string | null;
  person_types?: string[];
  utilization_states?: string[];
  availability?: string | null;
  department?: string | null;
  pipeline_stage?: string | null;
  silver_medalist_only?: boolean;
}

export interface SearchResultItem {
  candidate_id: string;
  name: string | null;
  location: string | null;
  total_experience_years: number | null;
  notice_period_days: number | null;
  notice_period_source: string | null;
  current_ctc: number | null;
  expected_ctc: number | null;
  skills: string[];
  match_score: number;
  sub_scores: Record<string, number>;
  why: string[];
  person_type?: PersonType | string;
  designation?: string | null;
  department?: string | null;
  pipeline_stage?: string | null;
  is_silver_medalist?: boolean;
  utilization_pct?: number | null;
  utilization_state?: UtilizationState | null;
  current_project?: string | null;
  available_from?: string | null;
}

export interface SearchResponse {
  results: SearchResultItem[];
  filters: SearchFiltersInput;
  counts?: { employee: number; candidate: number; alumni: number; [k: string]: number };
}

export async function searchCandidates(
  query: string,
  filters: SearchFiltersInput
): Promise<SearchResponse> {
  const res = await authFetch("/api/v1/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, filters, limit: 40 }),
  });
  if (!res.ok) throw new Error("Search failed");
  return res.json();
}

export interface ChatResponse {
  reply: string;
  candidates: SearchResultItem[];
  action: string | null;
  detail: string | null;
}

export async function sendChat(sessionId: string, message: string): Promise<ChatResponse> {
  const res = await authFetch("/api/v1/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
  if (!res.ok) throw new Error("Chat failed");
  return res.json();
}

export interface ShortlistCandidate {
  candidate_id: string;
  name: string | null;
  location: string | null;
  total_experience_years: number | null;
  notice_period_days: number | null;
  skills: string[];
  note: string | null;
  rating: number | null;
}

export interface ShortlistSummary {
  id: string;
  name: string;
  created_at: string | null;
  count: number;
}

export interface ShortlistDetail {
  id: string;
  name: string;
  candidates: ShortlistCandidate[];
}

export async function getShortlists(): Promise<ShortlistSummary[]> {
  return cachedJson<ShortlistSummary[]>("/api/v1/shortlists");
}

export async function getShortlist(id: string): Promise<ShortlistDetail> {
  return cachedJson<ShortlistDetail>(`/api/v1/shortlists/${id}`);
}

export async function exportShortlist(id: string): Promise<void> {
  const res = await authFetch(`/api/v1/shortlists/${id}/export`);
  if (!res.ok) throw new Error("Export failed");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `shortlist-${id}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export interface JDRequirement {
  type: string;
  value: string;
  detail: string | null;
}

export interface ParsedJD {
  title: string;
  summary: string;
  hard_requirements: JDRequirement[];
  soft_requirements: JDRequirement[];
}

export interface JobDescription {
  id: string;
  title: string;
  description: string;
  parsed_requirements: ParsedJD;
  department?: string | null;
  status?: string;
  target_start_date?: string | null;
  redeploy_cost_hint?: string | null;
  hire_cost_hint?: string | null;
  created_at: string | null;
}

export interface JDShortlistItem {
  candidate_id: string;
  name: string | null;
  person_type?: PersonType | string;
  designation?: string | null;
  department?: string | null;
  location?: string | null;
  utilization_pct?: number | null;
  utilization_state?: UtilizationState | null;
  available_from?: string | null;
  current_project?: string | null;
  notice_period_days?: number | null;
  is_silver_medalist?: boolean;
  score: number;
  recommendation: "strong_match" | "good_match" | "potential_match" | "weak_match" | string;
  reasoning: string;
  matched_hard: string[];
  matched_soft: string[];
  missing: string[];
  strengths: string[];
  weaknesses: string[];
}

export interface RoleSkillsGapItem {
  skill: string;
  required_type: "hard" | "soft";
  internal_total: number;
  internal_bench: number;
  internal_rolling_off: number;
  covered_internally: boolean;
}

export interface RoleSkillsGapResponse {
  jd_id: string;
  coverage_pct: number;
  hard_coverage_pct: number;
  items: RoleSkillsGapItem[];
}

export interface RoleMatchResponse {
  jd_id: string;
  internal_matches: JDShortlistItem[];
  external_matches: JDShortlistItem[];
  skills_gap: RoleSkillsGapResponse | null;
  redeploy_cost_hint: string | null;
  hire_cost_hint: string | null;
}

async function jdFetch(path: string, init?: RequestInit): Promise<Response> {
  const res = await authFetch(path, init);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  return res;
}

export async function getJDs(): Promise<JobDescription[]> {
  const res = await jdFetch("/api/v1/roles");
  return res.json();
}

export async function createJD(
  text: string,
  extra?: {
    title?: string;
    department?: string;
    target_start_date?: string;
    redeploy_cost_hint?: string;
    hire_cost_hint?: string;
  }
): Promise<JobDescription> {
  const res = await jdFetch("/api/v1/roles", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, ...extra }),
  });
  invalidateCache();
  return res.json();
}

export async function updateRole(
  roleId: string,
  payload: { status?: string; department?: string; title?: string }
): Promise<JobDescription> {
  const res = await jdFetch(`/api/v1/roles/${roleId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  invalidateCache();
  return res.json();
}

export async function matchRole(roleId: string): Promise<RoleMatchResponse> {
  const res = await jdFetch(`/api/v1/roles/${roleId}/match`, { method: "POST" });
  return res.json();
}

export async function getRoleMatches(roleId: string): Promise<RoleMatchResponse> {
  const res = await jdFetch(`/api/v1/roles/${roleId}/match`);
  return res.json();
}

export async function generateJDShortlist(jdId: string): Promise<JDShortlistItem[]> {
  const res = await jdFetch(`/api/v1/jd/${jdId}/shortlist`, { method: "POST" });
  return res.json();
}

export async function getJDShortlist(jdId: string): Promise<JDShortlistItem[]> {
  const res = await jdFetch(`/api/v1/jd/${jdId}/shortlist`);
  return res.json();
}

export async function updateCandidateStage(
  candidateId: string,
  pipelineStage: string
): Promise<CandidateDetail> {
  const res = await jdFetch(`/api/v1/candidates/${candidateId}/stage`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pipeline_stage: pipelineStage }),
  });
  invalidateCache();
  return res.json();
}

export async function hireCandidate(
  candidateId: string,
  payload: {
    employee_code?: string;
    designation?: string;
    department?: string;
    base_location?: string;
    capacity_fte?: number;
  }
): Promise<CandidateDetail> {
  const res = await jdFetch(`/api/v1/candidates/${candidateId}/hire`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  invalidateCache();
  return res.json();
}

export interface FreeingSoonItem {
  id: string;
  name: string | null;
  designation: string | null;
  department: string | null;
  current_project: string | null;
  utilization_pct: number;
  rolling_off_date: string | null;
  available_from: string | null;
}

export interface Stats {
  resumes: number;
  parsed: number;
  candidates: number;
  alumni?: number;
  duplicates_pending: number;
  enrichment_coverage: number;
  employees?: number;
  bench_count?: number;
  allocated_count?: number;
  rolling_off_count?: number;
  over_allocated_count?: number;
  avg_utilization_pct?: number;
  open_roles?: number;
  skills_coverage_pct?: number;
  freeing_up_soon?: FreeingSoonItem[];
}

export async function getStats(): Promise<Stats> {
  return cachedJson<Stats>("/api/v1/stats");
}

// ---- People, Allocations & Utilization ----

export interface UtilizationPersonCard {
  id: string;
  name: string | null;
  employee_code: string | null;
  designation: string | null;
  department: string | null;
  location: string | null;
  capacity_fte: number;
  utilization_pct: number;
  state: UtilizationState;
  current_project: string | null;
  available_from: string | null;
  rolling_off_date: string | null;
  skills: string[];
  active_allocations: AllocationOut[];
}

export interface UtilizationBoard {
  bench: UtilizationPersonCard[];
  allocated: UtilizationPersonCard[];
  rolling_off: UtilizationPersonCard[];
  over_allocated: UtilizationPersonCard[];
  summary: {
    total_employees: number;
    bench: number;
    allocated: number;
    rolling_off: number;
    over_allocated: number;
    avg_utilization_pct: number;
  };
}

export interface SkillsMapItem {
  skill: string;
  total_people: number;
  bench_count: number;
  rolling_off_count: number;
  allocated_count: number;
  departments: Record<string, number>;
}

export interface SkillsMapResponse {
  total_employees: number;
  departments: string[];
  skills: SkillsMapItem[];
}

export interface PersonCreateInput {
  name: string;
  email?: string;
  phone?: string;
  location?: string;
  person_type?: PersonType;
  employee_code?: string;
  designation?: string;
  department?: string;
  capacity_fte?: number;
  total_experience_years?: number;
  skills?: string[];
  resume_text?: string;
}

export interface AllocationCreateInput {
  project_name: string;
  role_name?: string;
  percent: number;
  start_date: string;
  end_date?: string | null;
  notes?: string;
}

export interface CSVImportResult {
  created: number;
  updated: number;
  allocations_created: number;
  errors: string[];
}

export async function getPeople(params?: {
  person_type?: string;
  department?: string;
  utilization_state?: string;
}): Promise<CandidateListItem[]> {
  const qs = new URLSearchParams();
  if (params?.person_type) qs.set("person_type", params.person_type);
  if (params?.department) qs.set("department", params.department);
  if (params?.utilization_state) qs.set("utilization_state", params.utilization_state);
  const q = qs.toString();
  return cachedJson<CandidateListItem[]>(`/api/v1/people${q ? `?${q}` : ""}`);
}

export async function createPerson(payload: PersonCreateInput): Promise<CandidateDetail> {
  const res = await authFetch("/api/v1/people", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to create person");
  invalidateCache();
  return res.json();
}

export async function updatePerson(
  personId: string,
  payload: Record<string, unknown>
): Promise<CandidateDetail> {
  const res = await authFetch(`/api/v1/people/${personId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to update person");
  invalidateCache();
  return res.json();
}

export async function importPeopleCsv(file: File): Promise<CSVImportResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await authFetch("/api/v1/people/import", { method: "POST", body: form });
  if (!res.ok) throw new Error("CSV import failed");
  invalidateCache();
  return res.json();
}

export async function getUtilizationBoard(department?: string): Promise<UtilizationBoard> {
  const q = department ? `?department=${encodeURIComponent(department)}` : "";
  return cachedJson<UtilizationBoard>(`/api/v1/people/utilization${q}`);
}

export async function getSkillsMap(department?: string): Promise<SkillsMapResponse> {
  const q = department ? `?department=${encodeURIComponent(department)}` : "";
  return cachedJson<SkillsMapResponse>(`/api/v1/people/skills-map${q}`);
}

export async function createAllocation(
  personId: string,
  payload: AllocationCreateInput
): Promise<AllocationOut> {
  const res = await authFetch(`/api/v1/people/${personId}/allocations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to add allocation");
  invalidateCache();
  return res.json();
}

export async function deleteAllocation(allocationId: string): Promise<void> {
  const res = await authFetch(`/api/v1/allocations/${allocationId}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to remove allocation");
  invalidateCache();
}

