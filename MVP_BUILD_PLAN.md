# MVP Build Plan — AI Resume Intelligence System

> Companion to `MVP.md` (scope) and `V2.md` (roadmap). This is the **execution plan** for building the MVP as a polished, demo-ready product. Everything — code, UI, data, and demo flow — is structured and organized from day one.

## 1. Goal & demo objective
Build a working, demo-ready MVP that proves the core claim: **resume screening drops from ~3 days to ~10 minutes.** The demo must impress in ~10 minutes and cover the full loop: **ingest → parse → enrich → dedup → search/rank → chat → shortlist/export.**

Demo success criteria (measurable during the demo):
- Bulk-ingest 50+ mixed resumes (PDF/DOCX/image) and see them parsed into structured records.
- See duplicates suggested + merged (human-confirmed).
- See notice-period/CTC enrichment (nudge → response).
- Run a natural-language search and get ranked results with "why matched" citations.
- Use multi-turn chat to narrow candidates and take an action (shortlist/export).

## 2. Guiding principles
- **Human-in-the-loop** everywhere: no auto-reject, merges are confirmed, enrichments are self-declared.
- **Grounded output:** every AI answer/search result cites source resume lines; no hallucinated facts.
- **Clean, layered code:** FastAPI services / SQLAlchemy models / Pydantic schemas / React components — clear boundaries, no god-objects.
- **Provider-agnostic AI:** LLM/embedding/OCR behind abstractions so OpenAI ↔ local (Ollama) swaps via env config without code changes.
- **Demo-first polish:** a real design system (shadcn/ui + Tailwind), loading/empty/error states, seeded demo data + runbook.
- **Everything reproducible:** `docker compose up` + `make seed` = a running demo.

## 3. Tech stack (chosen + rationale)
| Layer | Choice | Why |
|---|---|---|
| Backend | Python 3.11 + FastAPI + Uvicorn | Async, typed, first-class Pydantic validation, strong AI ecosystem |
| Validation/config | Pydantic v2 + pydantic-settings | Schema-validated parse output + env config |
| ORM/DB | SQLAlchemy 2.0 (async) + Alembic + PostgreSQL 16 | Mature, migrations, JSONB for parsed data |
| Queue | Redis + arq (async task queue) | Lightweight async jobs vs Celery's weight |
| Vector DB | Qdrant (Docker) | Self-hosted, no API key, fast semantic search |
| Keyword search | Postgres FTS (`tsvector`) + faceted SQL filters | Exact/keyword recall + structured filters |
| LLM | OpenAI (default) ↔ Ollama (local) via abstraction | Quality + offline option; cheap model for parse, strong for chat/rank |
| Embeddings | OpenAI `text-embedding-3-small` ↔ local sentence-transformers | Same abstraction |
| OCR | pdfplumber/pypdf (text PDFs) + Tesseract (image/scan fallback) | Free & local; Google Vision later for handwriting |
| Storage | Local volume via `StorageBackend` interface (S3/MinIO later) | Zero extra infra, swappable |
| Frontend | Next.js (App Router) + TypeScript + Tailwind + shadcn/ui | Fast, polished components, great DX |
| Data fetching | TanStack Query + typed API client | Caching, loading/error states |
| Chat streaming | Server-Sent Events (SSE) from FastAPI | Simple, real-time token stream |
| Tests | pytest + ruff + mypy | Backend correctness for parse/dedup/rank |

## 4. Architecture overview
```
[Browser: Next.js UI]
        │ REST + SSE
        ▼
[FastAPI API layer] ── auth, validation, orchestration
        │
        ├── [Services]  parsing · dedup · enrichment · search · ranking · chat · llm · embeddings · storage
        │
        ├── [Postgres]  candidates, resumes, skills, merges, enrichment, shortlists, users
        ├── [Qdrant]    resume-chunk vectors (semantic)
        ├── [Redis+arq] background jobs (parse, embed, enrich, dedup)
        ├── [Storage]   original resume files (local volume)
        └── [LLM/Embeddings]  OpenAI or local Ollama (swappable)
```
## 5. Repository structure (monorepo)
```
jobRepository/
├── README.md
├── MVP_BUILD_PLAN.md            # this file
├── docker-compose.yml           # postgres, redis, qdrant, backend, frontend
├── Makefile                     # make dev / seed / test / up / down
├── .env.example                 # OPENAI_API_KEY, QDRANT_URL, etc.
├── backend/
│   ├── pyproject.toml
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── alembic/                 # migrations
│   ├── app/
│   │   ├── main.py              # app factory + startup (migrate, seed check)
│   │   ├── config.py            # pydantic-settings
│   │   ├── api/
│   │   │   ├── deps.py          # DB session, current user, services
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       ├── auth.py
│   │   │       ├── ingest.py
│   │   │       ├── candidates.py
│   │   │       ├── search.py
│   │   │       ├── chat.py
│   │   │       ├── dedup.py
│   │   │       ├── enrichment.py
│   │   │       ├── shortlists.py
│   │   │       └── stats.py
│   │   ├── core/                # security (JWT), logging, exceptions
│   │   ├── db/                  # session, base, init
│   │   ├── models/              # SQLAlchemy models (one file per entity)
│   │   ├── schemas/             # Pydantic request/response + parsed-resume schema
│   │   ├── services/
│   │   │   ├── ingestion.py
│   │   │   ├── parsing.py       # extract → structured JSON (+confidence)
│   │   │   ├── dedup.py         # blocking + similarity → suggestions
│   │   │   ├── enrichment.py    # nudge + capture
│   │   │   ├── search.py        # hybrid retrieval + RRF fusion
│   │   │   ├── ranking.py       # weighted scoring + sub-scores
│   │   │   ├── chat.py          # intent → tools → grounded answer
│   │   │   ├── embeddings.py
│   │   │   ├── llm.py           # provider abstraction (OpenAI/Ollama)
│   │   │   ├── ocr.py
│   │   │   ├── storage.py       # local/S3 backend
│   │   │   └── export.py        # CSV/XLSX
│   │   ├── workers/             # arq jobs: parse_resume, embed_resume, run_enrichment, run_dedup
│   │   └── tests/               # fixtures, unit + integration
│   ├── scripts/
│   │   ├── seed.py              # demo user + sample resumes + enrichment
│   │   └── generate_samples.py  # build synthetic resumes
│   └── eval/                    # labeled dataset + parse/rank metrics
├── frontend/
│   ├── package.json
│   ├── next.config.js
│   ├── tailwind.config.ts
│   ├── components.json          # shadcn/ui
│   └── src/
│       ├── app/                 # routes: login, dashboard, ingest, candidates, search, chat, dedup, enrichment, shortlists
│       ├── components/          # ui (shadcn) + domain components
│       ├── lib/                 # api client, types, utils
│       └── hooks/               # useSearch, useChat, useCandidates
└── data/                        # sample resumes + seed artifacts (gitignored bulk)
```

## 6. Data model
Primary keys are UUIDs. All tables have `created_at` / `updated_at`.

- **user** — id, email (unique), password_hash, name, role ('recruiter'), is_active
- **candidate** — id, canonical_email, canonical_phone, name, location, total_experience_years, current_ctc, expected_ctc, notice_period_days, notice_period_source ('self-declared' | 'profile'), last_active_at, is_archived
- **resume** — id, candidate_id FK, source ('email' | 'upload' | 'naukri' | 'website' | 'whatsapp'), original_filename, storage_key, raw_text, parsed_json (JSONB), parse_status ('pending' | 'parsing' | 'done' | 'failed'), parse_confidence (0–1), is_canonical, submitted_at
- **work_experience** — id, resume_id FK, title, company, company_type ('startup' | 'enterprise' | 'unknown'), location, start_date, end_date, is_current, description
- **education** — id, resume_id FK, degree, institute, year_of_passing
- **skill** — id, name (normalized, unique) — seed taxonomy
- **resume_skill** — id, resume_id FK, skill_id FK, context ('claimed' | 'used'), years (nullable)
- **enrichment_event** — id, candidate_id FK, field ('notice_period' | 'current_ctc' | 'expected_ctc'), value, source ('self-declared' | 'profile'), channel ('email' | 'whatsapp'), status ('sent' | 'responded' | 'expired'), sent_at, responded_at
- **merge_suggestion** — id, candidate_a_id, candidate_b_id, confidence (0–1), reason (JSONB: matched email/phone/name/skills), status ('open' | 'accepted' | 'rejected'), reviewed_by FK, reviewed_at
- **merge_log** — id, from_candidate_id, to_candidate_id, confirmed_by FK, merged_at (audit + undo)
- **shortlist** — id, name, created_by FK, created_at
- **shortlist_candidate** — id, shortlist_id FK, candidate_id FK, note, rating (1–5), added_at

**Qdrant collection `resume_chunks`:**
- vectors: chunk embedding (e.g., 1536-d)
- payload: resume_id, candidate_id, chunk_text, kind ('skills' | 'experience' | 'summary'), skill names (normalized)

**Why JSONB `parsed_json` + normalized tables?** Keep the full structured parse in JSONB for fidelity/debugging, while mirroring search-critical fields (skills, experience, education) into normalized tables for fast faceted filtering.
## 7. Core pipelines

### 7.1 Ingestion & parsing
1. Upload/file received → store original via `storage` → create `resume` (status `pending`).
2. Enqueue `parse_resume` job (arq).
3. Worker: extract text (pdfplumber for PDF text layer; OCR/Tesseract if no text layer or image).
4. `llm.structured_extract(text, schema)` → validated Pydantic `ParsedResume` with per-field confidence.
5. Upsert skills (normalize via alias map + taxonomy), work_experience, education.
6. Chunk resume text → embed → upsert to Qdrant.
7. Set `parse_status=done`, `parse_confidence`. On failure → `failed` + surfaced in UI.
8. Trigger dedup check for the new candidate (async).

**Parsing schema (Pydantic, validated):** identity{name, emails[], phones[], location}, summary, skills[{name, context, years?}], experience[{title, company, company_type, location, start, end, is_current, description}], education[{degree, institute, year}], certifications[], links[].

### 7.2 Dedup (human-confirmed)
1. **Blocking** candidates by normalized phone / normalized email / (name + company) — pairs within the same block are scored.
2. **Similarity** = weighted: exact normalized email/phone (strong) + fuzzy name (rapidfuzz) + skill overlap (Jaccard) → `confidence` + `reason`.
3. Above threshold → `merge_suggestion` (open). Below → ignore.
4. UI shows side-by-side diff; recruiter **accepts** (merge into canonical candidate, write `merge_log`, mark other resumes non-canonical) or **rejects**.
5. **Never auto-merge.**

### 7.3 Enrichment (notice period / CTC)
1. After parse, detect missing `notice_period` / `current_ctc` / `expected_ctc`.
2. Queue candidate → `enrichment_event` (status `sent`, channel email | whatsapp).
3. **Demo mode:** "send nudge" is simulated (no real SMS/email); a "candidate reply" action marks `responded` with a chosen value. Real channels sit behind the same interface (later).
4. Responses update the canonical `candidate` fields with `source=self-declared`.
5. Recruiter filters show an "unknown" bucket (per `MVP.md` §6) — never silently dropped.

### 7.4 Search & ranking
1. Query = natural language + optional facets (location, notice, CTC, experience, skills).
2. **Hybrid retrieval:** Qdrant semantic (embedding) + Postgres FTS (tsvector over text) + SQL faceted filters, fused with **RRF** (reciprocal rank fusion).
3. **Ranking:** weighted score (skills 40 · experience 25 · location/notice 15 · education 10 · tools 10, configurable per query). Each criterion returns a sub-score + cited evidence (resume lines / parsed fields).
4. Unknown notice/CTC: excluded from notice/CTC scoring, shown as "unknown".
5. Return ranked list with per-candidate `match_score`, `sub_scores`, `why_matched[]`.

### 7.5 Chat (multi-turn, tool-using)
1. Maintain conversation (session stored in Redis or `chat_message` table).
2. LLM produces a structured **intent**: a search spec (facets + semantic text) and/or an **action** (`shortlist`, `export`, `compare`, `get_candidate`).
3. Execute tool(s) via the same `search` / `ranking` / `shortlist` services.
4. LLM composes a **grounded** answer citing candidate names + resume lines; confidence; "no result" when nothing matches.
5. Stream tokens via **SSE**; inline candidate cards + action buttons are rendered from a structured payload (not just free text).
6. Tools are deterministic; the LLM only selects arguments + phrasing (limits hallucination).

## 8. API surface (v1)
| Method | Path | Purpose |
|---|---|---|
| POST | /auth/login | JWT login |
| POST | /ingest | multipart upload (1 file) → job |
| POST | /ingest/bulk | multi-file upload → jobs |
| POST | /ingest/text | paste resume text (simulates email/WhatsApp ingest) |
| GET | /ingest/{id} | job status |
| GET | /candidates | list + filters + pagination |
| GET | /candidates/{id} | full profile (canonical + versions + timeline + skills) |
| POST | /search | hybrid search + ranking (NL + facets) |
| POST | /chat | SSE streaming chat (multi-turn) |
| GET | /dedup/suggestions | open merge suggestions |
| POST | /dedup/{id}/accept | merge (human-confirmed) |
| POST | /dedup/{id}/reject | dismiss |
| POST | /enrichment/{candidate_id}/nudge | send/simulate nudge |
| POST | /enrichment/{candidate_id}/reply | simulate candidate response |
| GET · POST | /shortlists | list / create |
| POST | /shortlists/{id}/candidates | add candidate (note/rating) |
| GET | /shortlists/{id}/export | CSV/XLSX download |
| GET | /stats | dashboard counts + coverage |
## 9. Frontend / UI
Design system: **shadcn/ui + Tailwind**, light theme, recruiter-friendly layout (sidebar nav + top bar). Every page has loading, empty, and error states.

Screens:
1. **Login** — email/password (seeded user), JWT stored, protected routes.
2. **Dashboard** — stat cards (Resumes, Parsed, Duplicates pending, Enrichment coverage, Time-to-shortlist) + recent activity + quick actions (Ingest, Search, Chat).
3. **Ingest** — drag-and-drop multi-file (PDF/DOCX/PNG/JPG), source selector, live parse progress list, per-file status/confidence; "Paste resume text" box to simulate email/WhatsApp sources.
4. **Candidates** — facet sidebar (Skills, Location, Notice period, CTC range, Experience, Education) + sortable table; search bar; match-score column.
5. **Candidate profile** — header (name/contact/location/notice/CTC + enrichment badge), tabs: Overview (summary + skills claimed vs used), Experience timeline, Education, Resumes (all versions + which is canonical + "view original"), and "Why matched" evidence.
6. **Search** — natural-language input + facet chips; ranked cards with match %, sub-score breakdown, and highlighted cited lines.
7. **Chat** — chat panel with streaming bubbles; candidate cards inline; action buttons (Shortlist / Export / Open profile); citations under each answer.
8. **Duplicates** — list of merge suggestions (confidence % + matched-on reasons) → side-by-side diff modal → Accept / Reject.
9. **Enrichment** — queue of candidates missing notice/CTC; "Send nudge" (simulate) + "Mark reply" + coverage bar.
10. **Shortlists** — list + detail (candidate rows with note/rating) + "Export CSV/XLSX".
11. **Settings** — minimal: LLM provider/model + API keys (or env), storage toggle (demo).

Reusable components: `CandidateCard`, `MatchScoreRing`, `WhyMatched`, `FacetSidebar`, `SkillTag`, `Timeline`, `MergeDiff`, `ChatMessage`, `EnrichmentBadge`, `UploadDropzone`, `StatCard`.

## 10. Demo script (10 minutes)
1. Login → Dashboard (shows seeded stats).
2. **Ingest:** drag-drop ~60 sample resumes → watch them parse live (progress + confidence).
3. Open a **candidate profile** → structured skills/timeline + notice/CTC enrichment badge.
4. **Duplicates:** show 2–3 merge suggestions → accept one (side-by-side diff).
5. **Enrichment:** candidates missing notice/CTC → "send nudge" → "mark reply" → filter now works.
6. **Search:** "4+ years React developers in Delhi NCR who worked in a startup and have <30 days notice" → ranked results with match % + why.
7. **Chat:** "Which candidates know US Healthcare billing?" → follow-up "and which are immediate joiners?" → "shortlist them".
8. **Shortlist → Export CSV.**
9. Recap: time-to-shortlist stat (before/after).

## 11. Environment & local setup
- `docker compose up` → postgres, redis, qdrant, backend, frontend.
- `make migrate` (alembic upgrade head) — also runs on startup.
- `make seed` → creates demo user + generates ~60 sample resumes + enrichment events + a few duplicates.
- `make dev` → hot-reload backend (uvicorn --reload) + frontend (next dev) for development.
- `.env`: OPENAI_API_KEY (or LLM_PROVIDER=ollama + OLLAMA_URL), DATABASE_URL, QDRANT_URL, REDIS_URL, JWT_SECRET, STORAGE_DIR.
- Provider switch: set `LLM_PROVIDER=openai|ollama`, `EMBEDDING_PROVIDER=openai|local` — no code change.

## 12. Sample / seed data strategy
- Generate ~60 synthetic-but-realistic Indian resumes via a script, with controlled variation:
  - Skills: React/Node, Java/Spring, Python/Django, QA, DevOps, Data (for varied demo queries).
  - Locations: Delhi NCR (Gurgaon/Noida/Faridabad), Bangalore, Hyderabad, Pune, Remote.
  - Experience: 1–12 yrs; a few with startup vs enterprise company_type.
  - Notice/CTC: intentionally **absent** on most resumes (to demo enrichment); a few pre-filled.
  - **Duplicates:** 3–4 personas each with 2 resumes (different phone/email/spelling) to demo dedup.
  - Gaps/overlaps in work history to demo timeline insights.
- Deterministic seed (fixed random seed) so demos are reproducible.

## 13. Testing & evaluation
- **Unit:** parsing (fixtures per format), skill normalization, dedup similarity, ranking weights, chat intent parsing.
- **Integration:** upload → parse → embed → search round-trip (test DB + test Qdrant collection).
- **Eval harness:** `eval/` with ~20 labeled resumes → field-level F1 (name/phone/email/skills/experience) and `recall@k` for ranking. Run in CI.
- **Lint/type:** ruff + mypy (backend); eslint + tsc (frontend).
- **UI smoke:** minimal (Playwright optional) — login → ingest → search happy path.
## 14. Task breakdown & phases (ordered, with dependencies)

**Phase 0 — Scaffolding (Day 1)**
- [ ] Monorepo + docker-compose (postgres/redis/qdrant/backend/frontend)
- [ ] Backend: FastAPI app factory, config, health, DB session, Alembic init, first migration (all models)
- [ ] Frontend: Next.js + Tailwind + shadcn/ui, layout + auth (login) + routing
- [ ] CI: lint + typecheck + pytest skeleton
- ✅ AC: `docker compose up` boots; login page renders; `/health` green.

**Phase 1 — Ingestion + Parsing (Day 2–3)**
- [ ] Storage backend + file upload + text extraction (pdfplumber + OCR fallback)
- [ ] LLM abstraction (OpenAI/Ollama) + `ParsedResume` schema + structured extraction + confidence
- [ ] arq worker: parse job → upsert skills/experience/education → embed → Qdrant
- [ ] Ingest UI (dropzone, paste-text, progress/status)
- ✅ AC: upload a PDF/DOCX/image → candidate created, structured profile shown, searchable.

**Phase 2 — Dedup (Day 3)**
- [ ] Blocking + similarity + merge_suggestion + accept/reject + merge_log
- [ ] Duplicates UI (list + side-by-side diff)
- ✅ AC: seed duplicates appear; accept merges correctly.

**Phase 3 — Enrichment (Day 3–4)**
- [ ] Missing-field detection + enrichment_event + nudge/simulate + reply
- [ ] Enrichment UI (queue, send nudge, mark reply, coverage)
- ✅ AC: notice/CTC captured and filters reflect it; unknown bucket works.

**Phase 4 — Search + Ranking (Day 4–5)**
- [ ] Hybrid retrieval (Qdrant + Postgres FTS + facets) + RRF fusion
- [ ] Weighted ranking + sub-scores + citations ("why matched")
- [ ] Search UI (NL input + facets + ranked cards)
- ✅ AC: demo query returns correct top-5 with cited reasons.

**Phase 5 — Chat (Day 5–6)**
- [ ] Chat intent parsing → tools (search/compare/shortlist/export/get_candidate)
- [ ] Grounded answer + SSE streaming + candidate cards/actions
- [ ] Chat UI
- ✅ AC: multi-turn demo (US Healthcare billing → immediate joiners → shortlist) works.

**Phase 6 — Shortlist/Export + Dashboard + Polish (Day 6–7)**
- [ ] Shortlists (create/add/note/rating) + CSV/XLSX export
- [ ] Dashboard stats + time-to-shortlist
- [ ] Demo seed (60 resumes, duplicates, enrichment) + runbook
- [ ] Polish: loading/empty/error states, responsive, accessibility
- ✅ AC: full 10-min demo runs end-to-end without errors.

## 15. Decisions & assumptions (confirm these)
| # | Decision | Chosen default |
|---|---|---|
| 1 | LLM/embedding provider | OpenAI (confirmed) with **Ollama fallback** behind an abstraction |
| 2 | WhatsApp/email/Naukri integrations | **Simulated** in MVP behind a channel interface (real BSP later) |
| 3 | Auth model | Multiple recruiter accounts + admin role; JWT login |
| 4 | Sample data | ~60 synthetic Indian resumes, deterministic seed |
| 5 | Deployment | Local Docker Compose for the demo (cloud URL optional later) |
| 6 | File storage | Local volume behind `StorageBackend` (S3/MinIO later) |
| 7 | Async engine | arq + Redis (lightweight vs Celery) |
| 8 | Frontend | Next.js App Router + shadcn/ui + TanStack Query |

## 16. Resolved decisions (confirmed)
1. **LLM provider** — OpenAI (API key provided).
2. **WhatsApp/email** — simulated in the MVP (behind a channel interface).
3. **Auth** — multiple recruiter accounts + an admin role (admin manages users).
4. **Sample resumes** — synthetic (generated by seed script).
5. **Deployment** — local `docker compose up` for the demo.

## 17. Definition of done (demo checklist)
- [ ] `docker compose up && make seed` → running app
- [ ] Bulk ingest 50+ mixed files → parsed profiles
- [ ] Dedup: suggestions → human accept
- [ ] Enrichment: nudge → reply → filters
- [ ] Search: NL query → ranked + why-matched citations
- [ ] Chat: multi-turn + action (shortlist) + export
- [ ] No unhandled errors on the happy path; all screens have loading/empty/error states
- [ ] Backend tests + eval harness green




