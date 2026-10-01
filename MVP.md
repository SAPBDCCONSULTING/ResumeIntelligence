# AI Resume Intelligence System — MVP Scope & Specification

> Version: MVP (Phase 1). Companion doc: `V2.md` (post-pilot roadmap).

## 1. Overview
The MVP is the smallest system that proves the core claim — **resume screening time drops from ~3 days to ~10 minutes** — while remaining accurate enough for a real recruiter to trust. It is a **human-in-the-loop** product: AI parses, dedups, ranks and explains; humans confirm merges and make the final call. **No automated rejections.**

Core loop:
**Ingest → Parse → Enrich → Dedup → Search/Rank → Explain → Shortlist/Export**

## 2. Assumptions
- **Primary market:** India (hence `Notice Period` and `CTC` are first-class fields).
- **Buyer:** a recruitment/staffing agency or an in-house TA team — single organization at first, multi-tenant later.
- **Scale:** ~10k–50k resumes in MVP; a handful of recruiters; latency budget is seconds for search, minutes–hours for batch parsing.
- **Consent:** candidates consent at upload/outreach (see §9).
- **External ATS integrations are deferred to V2.** MVP ingests via email, manual upload, Naukri/LinkedIn export, website form, and WhatsApp.

## 3. Problems the MVP solves
| # | Problem | MVP solution |
|---|---|---|
| 1 | Resumes scattered across Drive / Email / Naukri | One searchable repository with a canonical candidate record |
| 2 | Same candidate, 3 different resumes | Human-confirmed dedup with confidence scores |
| 3 | Manual filtering takes 3–4 days per role | Natural-language + faceted search with ranked results |
| 4 | Good resumes missed due to keyword mismatch | Semantic (hybrid) retrieval + skill normalization |
| 5 | Notice period / CTC never stated on resumes | Auto **enrichment loop** (§6), not extraction |

## 4. Scope

**In scope (MVP):**
- Multi-source ingestion (email, upload, Naukri/LinkedIn export, website form, WhatsApp)
- PDF / DOCX / image(OCR) / text parsing → structured JSON with per-field confidence
- Missing-field enrichment for Notice Period, Current CTC, Expected CTC (§6)
- Suggested de-duplication (human-confirmed)
- Basic skill normalization (aliases + taxonomy mapping)
- Natural-language + faceted search, weighted 0–100 match with explanation
- Chat with resumes: multi-turn Q&A, cross-candidate comparison, and actions from chat, grounded with citations (§5.9)
- Shortlist + notes + CSV/XLSX export
- Basic compliance: consent, deletion, retention, RBAC, PII encryption

**Out of scope (deferred to V2):**
- Talent pool / passive re-engagement, pipeline/lifecycle, outreach campaigns
- ATS & job-board integrations (Greenhouse/Lever/Workday/Naukri API)
- Auto-JD → filters (advanced), bias masking, analytics dashboard
- Feedback-loop learning, multi-language parsing, salary benchmarking

## 5. Features (detailed spec)

### 5.1 Central ingestion
- **Sources:**
  - Email — a dedicated inbox + forwarded resumes; parse attachments (PDF/DOCX) and inline text.
  - Manual upload — drag-and-drop, batch upload.
  - Naukri / LinkedIn export — CSV/XLS import.
  - Website form — candidate self-submission (optionally with the enrichment form).
  - WhatsApp — via a Business Service Provider (e.g., Twilio / WhatsApp Business API); handle both attachments and resume text pasted in chat.
- **Formats:** PDF (text layer), DOC/DOCX, images (JPG/PNG) via OCR, plain text.
- **Storage:** original file (object storage), extracted text, and parsed JSON kept together for auditability.
- **Failure queue:** unparseable/low-quality files are flagged for manual review, never silently dropped.

### 5.2 Parsing & structuring (hybrid pipeline)
1. **Text extraction** — PDF text layer first; OCR fallback for scanned/image PDFs and handwriting.
2. **Structured extraction** — rule-based extraction + LLM extraction into a **fixed JSON schema** (validated with Pydantic/JSON-schema).
3. **Per-field confidence + validation** — phone/email format, year ranges, etc. Low-confidence fields are surfaced to the recruiter, not trusted blindly.

**Extracted fields:**
- Identity: name, phone, email, location, LinkedIn/GitHub/portfolio links
- Skills: list of skills (with context flag — see §5.5)
- Experience: total years, work history (title, company, start, end, description)
- Education: degree, institute, year of passing
- Tools & technologies, certifications
- **Notice Period & CTC are NOT extracted** — they are usually absent from resumes; they are **collected** via enrichment (§5.3 / §6).

### 5.3 Missing-field enrichment (Notice Period / CTC)
See §6 for the full design. In short: post-parse, missing critical fields trigger an automated email/WhatsApp nudge; the response is stored as a structured, self-declared field.
### 5.4 De-duplication (suggested merges)
- **Blocking:** group candidate records by normalized phone, normalized email, or (name + company).
- **Similarity:** fuzzy name match, normalized phone/email, skill overlap → pairwise score.
- **Output:** *suggested* merges with a confidence score and side-by-side diff.
- **Human-in-the-loop:** recruiter confirms/declines. **Never auto-merge** — a false merge (two different people combined) is worse than a duplicate.
- **Merge log:** every merge is recorded for audit and undo.

### 5.5 Skill normalization (basic)
- Alias/synonym map: `React.js = ReactJS = React`; case/space/punctuation normalization.
- Map skills to a **seed taxonomy** so search is consistent.
- Version awareness (basic): `React 16` vs `React 18` kept as distinct tokens, flagged rather than collapsed.
- **Context flag:** skill listed in the "Skills" section (claimed) vs. appearing in a job description (used). Search can weight "used" higher.

### 5.6 Smart search & ranking
- **Query types:**
  - Natural language: *"4+ years React developers in Delhi NCR who worked in a startup and have <30 days notice."*
  - Structured/faceted filters: years, location, notice period, CTC range, skills, education.
- **Retrieval:** hybrid — BM25 keyword + vector/embedding similarity — combined with faceted filters on structured fields.
- **Scoring:** weighted 0–100 match, with **configurable weights** per role, e.g.:
  - Skills 40 · Experience 25 · Location/Notice 15 · Education 10 · Tools 10
- **Unknown values:** a candidate with no notice period is shown as **"Unknown — nudge pending"** and is *not* silently excluded (see §6.4).

### 5.7 Explainability (why matched)
- Every ranked result shows **per-criterion sub-scores** and the **cited resume lines** that triggered the match.
- Explanations are **grounded** — they link to actual extracted text, never free-form LLM claims (prevents hallucinated reasons).

### 5.8 Shortlist & export
- Save candidates to a shortlist, add recruiter notes/ratings, export CSV/XLSX.

### 5.9 Chat with resumes
- A conversational assistant over the same retrieval + structured data as §5.6 — *"Which candidates know US Healthcare billing?"*
- **Natural-language queries:** *"Show me React devs with notice < 30 days"*, *"Which candidates have 4+ years and worked in a startup?"*
- **Multi-turn conversation:** follow-up questions that refine the previous result ("…and which of those are immediate joiners?").
- **Cross-candidate comparison:** *"Compare the top 5 on React depth and notice period."*
- **Actions from chat:** *"Shortlist everyone with notice < 15 days"*, *"Export these as CSV"*, *"Add a note to Ankit"* — delegates to §5.8.
- **RAG with grounding:** every answer is generated from retrieved resume text + structured fields, with **citations to the source resume lines** and a confidence score.
- **Constrained to the corpus:** the chat cannot invent candidates or facts — if nothing matches, it honestly says **"no matching candidates found."**
- **Transparency:** every step (filters applied, candidates considered) is shown so the recruiter can verify, not just trust.

## 6. Notice Period & CTC — the core design problem
**Reality:** resumes almost never state current CTC, expected CTC, or notice period. Naukri profiles sometimes include expected salary; notice period is almost always missing.

**Design principle:** *Don't extract what isn't there, and don't guess.* Title+location→CTC inference is inaccurate and bias-prone; notice period simply cannot be inferred. Treat "not provided" as a valid, honest state and **collect** the data instead.

**The enrichment loop:**
1. **Detect gaps** — after parsing, flag missing critical fields (notice period, current CTC, expected CTC).
2. **Auto-nudge** — send an automated message:
   - Email with one-click options (Notice: <15 / 15–30 / 30–60 / 60–90 days; CTC/expected as free text or ranges).
   - WhatsApp with quick-reply buttons (if a number is present).
3. **Capture** — store the response as a structured, timestamped field with `source = self-declared`.
4. **Recruiter filtering** — when a recruiter filters "notice < 30 days":
   - Matching candidates appear normally.
   - Unknown-notice candidates appear separately as **"Unknown — nudge sent/pending"** (default: excluded, but recruiter can toggle to include).
5. **Optional candidate-side form** — at upload (faster) or post-upload nudge, the candidate fills notice/CTC directly.
6. **Where a source provides it** — Naukri/LinkedIn API fields (expected salary, occasionally notice) are parsed and stored with a source label.

**What we never do:** present an inferred CTC as fact. (V2 can optionally show a market benchmark range, clearly labeled "benchmark, not candidate's CTC" — see `V2.md` §3.10.)
## 7. Data model (high level)
| Entity | Key fields |
|---|---|
| `candidate` | id, canonical fields, merged_from[], created/updated |
| `resume` | id, candidate_id, source, file_url, parsed_json, parse_confidence, is_canonical |
| `work_history` / `education` / `skills` | parsed snapshots tied to a resume |
| `enrichment_event` | field, value, source, status, timestamp |
| `merge_log` | from_ids, to_id, confidence, confirmed_by, timestamp |
| `shortlist` / `note` | recruiter state |

## 8. Tech stack
- **Backend:** Python (FastAPI) or Node.js
- **Datastores:** Postgres (structured records) + Qdrant/Pinecone (vectors) + S3 (files)
- **Extraction:** pypdf/pdfplumber + OCR (Tesseract / Google Vision for handwriting) + LLM (cheaper model for bulk parsing; stronger model for ranking/explanation)
- **Search:** hybrid BM25 + embeddings + faceted filters
- **Outreach:** transactional email (SES) + WhatsApp BSP
- **Frontend:** React/Next.js — a simple recruiter web app

## 9. Compliance & security (MVP)
- **Consent** captured at upload/outreach; **deletion (RTBF)** endpoint; **retention policy**; **access logs**.
- **PII encryption** at rest and in transit; **RBAC** (recruiter/admin).
- **Human-in-the-loop** — the AI never makes a final hire/reject decision.
- **Neutral language** — no "fake detection" or "job-hopping" judgment labels; use neutral **"timeline & consistency insights"** (facts, not verdicts).

## 10. Success metrics & evaluation
- **Parse accuracy:** field-level precision/recall/F1 on a labeled benchmark set (target high before pilot).
- **Dedup:** precision/recall; **zero false merges** is the acceptance bar.
- **Ranking:** recall@k, NDCG, and **recruiter acceptance rate** of top results.
- **Enrichment:** % of candidates with notice period/CTC captured within 48h.
- **Time-to-shortlist:** measured before vs. after for the same role.

## 11. Delivery phases
- **Phase 0 — Benchmark:** build a labeled resume dataset + field schema; define metrics.
- **Phase 1 — Ingest + Parse:** reach parse accuracy target on the benchmark.
- **Phase 2 — Enrich + Dedup:** enrichment loop + human-confirmed merges.
- **Phase 3 — Search/Rank/Explain + Export:** natural-language + faceted search, scoring, explanations, shortlist.
- **Phase 4 — Pilot:** run with one real recruiter; tune; measure against §10.

## 12. Risks & mitigations
| Risk | Mitigation |
|---|---|
| Parse errors poison everything downstream | Per-field confidence + human review + benchmark gate |
| False merges | Human-confirmed merges only; audit/undo log |
| Bias / compliance exposure | Consent, deletion, RBAC, human-in-the-loop, neutral labels, no auto-reject |
| LLM hallucination in explanation/chat | Grounded, cited answers; corpus-constrained; "no result" fallback |
| Poor OCR on scans/handwriting | OCR fallback + manual review queue |

## 13. Known issues & edge cases (to design for)
- **Date/experience parsing:** "Present", overlapping jobs, internships vs full-time, gaps.
- **Location normalization:** "Delhi NCR" = Gurgaon/Noida/Faridabad; remote and relocation flags.
- **Stale data:** a 2021 resume understates experience → show "resume as of" date (V2 adds refresh nudge).
- **Duplicate applications:** same candidate applying to multiple roles → link to one canonical record.
- **Handwriting / low-quality scans / regional languages** → OCR fallback; regional languages deferred to V2.
- **Multi-recruiter conflicts** on the same candidate → single canonical record + per-recruiter notes.
- **Cost at scale** → caching embeddings, batch parsing, model tiering.


