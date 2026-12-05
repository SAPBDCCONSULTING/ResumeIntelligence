.................................


# Talent Intelligence Platform — Product Direction & Build Plan

> Proposed direction. This is a **pivot + expansion** of the existing Resume Intelligence MVP
> (`MVP.md`). It keeps candidate hiring and adds **internal talent** (employees, skills,
> utilization, availability) + a **chat copilot** over the whole thing.
>
> Goal: one product that answers *"who can do this work?"* — from employees, candidates, and past
> applicants — in a single search, with clean, data-rich UI.

---

## 1. The big idea

Old product: parse external resumes and rank them for a recruiter.
New product: turn **every resume a company has** (employees + candidates + past applicants) into a
searchable, chat-able talent layer.

One sentence pitch:
> *"One search box over all your talent — search internally first, hire externally only when you
> have to."*

---

## 2. Navigation (clean, simple structure)

Keep it **task-based**, not feature-based. Five top items + one floating assistant.

```
Sidebar
├── Dashboard
├── Search          ← the hero (global, unified)
├── People          ← employees (internal)
├── Hiring          ← candidates (external)
└── Roles           ← what we need / demand

Top bar:    global search   ·   profile   ·   settings
Floating:   "Ask" chat button (HR copilot) — available on every page
```

Each top item has a few **context tabs** (not separate sidebar links):

| Top item | Tabs inside |
|---|---|
| **Dashboard** | (single screen) stat cards + charts |
| **Search** | results split into Employees / Candidates / Alumni |
| **People** | Directory · Utilization · Skills map · Succession (later) |
| **Hiring** | Pipeline · Ingest · Talent pool · Duplicates |
| **Roles** | Open roles · (click role →) Internal-first match + hire cost |

Why this works: a user always knows **which of 4 things** they want — look at the dashboard, find a
person, hire someone, fill a need. Everything else lives *inside* those buckets.

---

## 3. UI principles (keep it simple + data-rich)

1. **One global search everywhere.** Like Google — the top bar searches employees, candidates, and
   alumni at once, results come back segmented.
2. **One profile for any person.** An employee and a candidate look the same; employees just get
   extra tabs (availability, utilization).
3. **Status pills, not raw numbers.** `Bench` / `Allocated` / `Over-allocated`, `Ready now` /
   `Rolling off`, `Low/Med/High risk` — colour-coded, glanceable.
4. **Show "unknown" honestly.** Never fake a number; show "—" or "not set".
5. **Fewer clicks.** Search → preview card → act (staff / shortlist / schedule). No deep menus.
6. **Data-rich but calm.** One donut for utilization, one bar for skills coverage, compact tables.
   No dashboards that need a manual to read.

---

## 4. Utilization — how we compute it

Utilization = **how much of a person's working capacity is assigned to actual work**.

### Formula

```
Utilization %  =  ( sum of active project allocations % )  ÷  capacity
```

- **Capacity** = how much the person can work. Default **1 FTE = 100%**. Part-time = 0.5, etc.
  Stored on the employee profile.
- **Allocation** = an assignment: `{ person, project, role, percent, start date, end date }`.
  Percent is how much of their time that project takes (e.g. 100% = fully staffed there).

### States (how we show it)

| State | Rule | Meaning |
|---|---|---|
| 🟢 **Bench (available)** | utilization < 25% (or no allocation) | free to be staffed |
| 🔵 **Allocated** | 25–100% | on work |
| 🔴 **Over-allocated** | > 100% | stretched — flag it |
| 🟡 **Rolling off** | allocated now, but assignment ends within 30 days | freeing up soon |

Also track two simple fields per person:
- **Available from** — the date they can actually start new work.
- **Current project** — what they're on now (drives the "roll off" signal).

### Where the data comes from (v1 → later)

- **v1 (today, simple):** a manager adds an allocation manually ("Rahul is on Project X at 100%
  till March"), or imports a CSV. No timesheets needed.
- **Later:** integrate a timesheet / resource tool (ResourceGuru, Replicon, Mavenlink) or calendar
  so it updates automatically.

### Honest note (important)
Utilization is **only as good as the allocation data**. In v1 we keep it trivial — "on project / on
bench / date they free up" — which is enough to demo and sell, and easy to upgrade later. We will
**not** pretend to have timesheets we don't have.

---

## 5. Features — what we change / keep / add

### Keep as-is (already built, reuse it)
- Login & auth (JWT, roles)
- Resume ingest (upload + paste text) + background parsing
- Skill normalization
- Duplicate detection + merge
- Search & ranking (semantic + filters + "why matched")
- Chat
- Shortlists

### Add (new)
| Feature | What | Why it matters |
|---|---|---|
| **Employee profile** | employment fields: employee id, designation, department, manager, joining date, FTE/capacity, base location, current project | the core of the internal side |
| **Allocation + utilization** | assignments model + util %/state | the concrete operational use-case |
| **Availability** | "available from" + "rolling off" + "bench" | answers "who can start now" |
| **Pipeline stages** | candidate moves Sourced → Interviewed → Offered → Joined | turns a list into a hiring CRM |
| **Talent pool / alumni** | keep past applicants & ex-employees searchable, mark "silver medalists" | cheaper than cold sourcing |
| **Roles / demand** | create an open role + JD; see **internal matches first**, then external | the money-saving hook |
| **Skills gap** | compare skills we have vs. skills roles need | proves strategic value |
| **HR copilot** | chat over people data ("who's bench + knows Python + free by March?") | the wow factor |

### Modify (small changes to existing)
- **Search** → make it unified (employees + candidates + alumni), segment results.
- **Profile** → add utilization/availability tab; one profile serves both employee and candidate.
- **Dashboard** → replace recruiter widgets with: employees, bench count, utilization %, open roles,
  skills coverage, "freeing up soon" list.
- **Enrichment (notice/CTC)** → keep for candidates; for employees extend it to "confirm your
  availability / current project".

---

## 6. How the screens look (short)

- **Dashboard** — 4 stat cards (Employees, On bench, Utilization %, Open roles) · utilization donut
  · skills-coverage bar · list of "people freeing up soon".
- **Search** — big bar on top; as you type, results appear in tabs: *Employees (12) · Candidates (3)
  · Alumni (1)*; left facet panel (skills, location, availability, util, experience, notice/CTC).
- **People → Utilization** — kanban-style columns: `Bench` / `Allocated` / `Over-allocated`, each
  card shows name, role, current project, util %, "free from".
- **Profile** — header with name, role, department, a **utilization ring** + availability pill ·
  tabs: Overview · Skills · Experience/Projects · Availability & Utilization · Resume/History.
- **Roles** — list of open roles; opening one shows two columns: *"Match internally"* (employees
  ranked by fit) and *"Hire externally"* (candidates), plus a cost hint (hire vs redeploy).

---

## 7. Recommended build order

1. **Employee + profile** — extend ingest/parser to accept employee records.
2. **Unified search** — index employees + alumni alongside candidates.
3. **Utilization + availability** — allocations model, calculation, the Utilization screen.
4. **Roles + internal-first matching** — the "search internally first" flow.
5. **HR copilot** — chat over employee/utilization/skills data.
6. **Skills gap + attrition risk** — strategic upsell (later).

---

## 8. Data/model changes (technical summary)

Keep it minimal. New tables:

- `allocation` — person, project (name or id), role, `percent` (0–100), `start_date`, `end_date`
  (null = open-ended).
- `role` (demand) — title, department, JD text, status, required skills.
- `employee` fields (on the existing `candidate`, or a new `employee` entity) — employee_id,
  designation, department, manager_id, joining_date, `capacity` (FTE), base_location, current_project.

Existing tables already cover: users, candidates/resumes, skills, dedup, enrichment, shortlists.
Utilization is **derived** (computed from `allocation` + `capacity`) — we do not need to store it,
just calculate and display it live.

---
