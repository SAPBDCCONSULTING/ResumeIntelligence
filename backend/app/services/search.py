import logging
import re
import uuid
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.resume import Resume, WorkExperience
from app.models.skill import ResumeSkill, Skill
from app.schemas.allocation import UtilizationSnapshot
from app.schemas.search import (
    SearchFilters,
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)
from app.services.llm import get_llm
from app.services.skill_normalize import ALIASES, normalize_skill
from app.services.utilization import get_utilization_map
from app.services.vector_store import search_similar_scores

logger = logging.getLogger(__name__)

INTENT_PROMPT = (
    "Extract structured search filters from the talent/recruiter natural-language query. "
    "Return ONLY a valid JSON object with this schema:\n"
    '{"skills": [str], "min_experience_years": number|null, "location": str|null, '
    '"notice_max_days": int|null, "company_type": "startup"|"enterprise"|null, '
    '"education": str|null, "source": str|null, '
    '"person_types": ["employee"|"candidate"|"alumni"], '
    '"utilization_states": ["bench"|"allocated"|"rolling_off"|"over_allocated"], '
    '"availability": "ready_now"|"within_30_days"|null, '
    '"department": str|null, "silver_medalist_only": bool}\n'
    "Rules:\n"
    '- "skills": list the technologies/domains mentioned (e.g. react, python, "us healthcare").\n'
    '- "min_experience_years": numeric minimum years when stated (e.g. "4+ years" -> 4).\n'
    '- "location": the city/region (e.g. "delhi ncr"). null if not mentioned.\n'
    '- "notice_max_days": max notice period in days when stated (e.g. "<30 days" -> 30). "immediate joiner"/"can join immediately"/"short notice" -> 15. null if not mentioned.\n'
    '- "company_type": "startup" or "enterprise" if the query mentions startup/enterprise, else null.\n'
    '- "source": lowercase one of: "upload", "email", "naukri", "website", "whatsapp". null if not mentioned.\n'
    '- "person_types": include "employee" if query mentions internal/employees/staff/bench, "candidate" for external/applicants, "alumni" for alumni/ex-employees. Empty list if unspecified.\n'
    '- "utilization_states": include "bench" if query mentions bench/unallocated/available internally, "rolling_off" if rolling off/freeing up soon, "over_allocated" if overloaded.\n'
    '- "availability": "ready_now" for free now/immediately/on bench, "within_30_days" for free soon/within 30 days. null if not mentioned.\n'
    '- "department": department name if stated (e.g. "engineering", "data"). null if not mentioned.\n'
    '- "silver_medalist_only": true only if query explicitly asks for silver medalists.\n'
    "- Never fabricate; use null or [] for absent fields."
)

_KNOWN_SKILLS = sorted({k for k in ALIASES} | {alias for aliases in ALIASES.values() for alias in aliases}, key=len, reverse=True)


def _fallback_intent(query: str) -> SearchFilters:
    """Deterministic intent parser used when the LLM provider is unavailable."""
    low = query.lower()
    skills: list[str] = []
    for token in _KNOWN_SKILLS:
        if re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", low):
            norm = normalize_skill(token)
            if norm and norm not in skills:
                skills.append(norm)

    min_exp: Optional[float] = None
    exp_m = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|yrs|y)\b", low)
    if exp_m:
        min_exp = float(exp_m.group(1))

    notice_max: Optional[int] = None
    notice_m = re.search(r"(?:<|less than|under|within)\s*(\d+)\s*days?\s*(?:notice)?", low)
    if notice_m:
        notice_max = int(notice_m.group(1))
    elif "immediate" in low:
        notice_max = 15

    person_types: list[str] = []
    if any(w in low for w in ("employee", "employees", "internal", "staff", "bench")):
        person_types.append("employee")
    if any(w in low for w in ("candidate", "candidates", "applicant", "external")):
        person_types.append("candidate")
    if "alumni" in low or "ex-employee" in low:
        person_types.append("alumni")

    util_states: list[str] = []
    if "bench" in low:
        util_states.append("bench")
    if "rolling off" in low or "freeing up" in low:
        util_states.append("rolling_off")
    if "over-allocated" in low or "overallocated" in low:
        util_states.append("over_allocated")

    availability: Optional[str] = None
    if "ready now" in low or "free now" in low or "bench" in low:
        availability = "ready_now"
    elif "within 30" in low or "rolling off" in low:
        availability = "within_30_days"

    location: Optional[str] = None
    for loc in ("delhi ncr", "delhi", "gurgaon", "gurugram", "noida", "bangalore", "bengaluru", "hyderabad", "pune", "remote"):
        if loc in low:
            location = loc
            break

    return SearchFilters(
        skills=skills,
        min_experience_years=min_exp,
        location=location,
        notice_max_days=notice_max,
        person_types=person_types,
        utilization_states=util_states,
        availability=availability,
        silver_medalist_only="silver medalist" in low,
    )


async def extract_intent(query: str) -> SearchFilters:
    if not query.strip():
        return SearchFilters()
    try:
        llm = get_llm()
        raw = await llm.complete_json(INTENT_PROMPT, query)
        return SearchFilters.model_validate(raw)
    except Exception:
        logger.debug("LLM intent extraction unavailable; using deterministic fallback", exc_info=True)
        return _fallback_intent(query)


def _merge(filters: SearchFilters, explicit: SearchFilters) -> SearchFilters:
    skills = list(dict.fromkeys([*filters.skills, *explicit.skills]))
    person_types = (
        explicit.person_types if explicit.person_types else filters.person_types
    )
    util_states = list(dict.fromkeys([*filters.utilization_states, *explicit.utilization_states]))
    return SearchFilters(
        skills=skills,
        min_experience_years=(
            explicit.min_experience_years
            if explicit.min_experience_years is not None
            else filters.min_experience_years
        ),
        location=explicit.location or filters.location,
        notice_max_days=(
            explicit.notice_max_days if explicit.notice_max_days is not None else filters.notice_max_days
        ),
        company_type=explicit.company_type or filters.company_type,
        education=explicit.education or filters.education,
        source=explicit.source or filters.source,
        person_types=person_types,
        utilization_states=util_states,
        availability=explicit.availability or filters.availability,
        department=explicit.department or filters.department,
        pipeline_stage=explicit.pipeline_stage or filters.pipeline_stage,
        silver_medalist_only=explicit.silver_medalist_only or filters.silver_medalist_only,
    )


def _expand_location(loc: str) -> list[str]:
    l = (loc or "").lower().strip()
    if "delhi" in l or "ncr" in l:
        return ["delhi", "new delhi", "gurgaon", "gurugram", "noida", "faridabad", "ghaziabad"]
    if "bangalore" in l or "bengaluru" in l:
        return ["bangalore", "bengaluru"]
    return [l]


def _matches_availability(
    c: Candidate, snap: Optional[UtilizationSnapshot], filters: SearchFilters
) -> bool:
    if filters.utilization_states:
        if c.person_type != "employee" or snap is None or snap.state not in filters.utilization_states:
            return False

    if filters.availability == "ready_now":
        if c.person_type == "employee":
            return snap is not None and snap.state == "bench"
        return c.notice_period_days is not None and c.notice_period_days <= 15

    if filters.availability == "within_30_days":
        today = date.today()
        if c.person_type == "employee":
            if snap is None:
                return False
            if snap.state in ("bench", "rolling_off"):
                return True
            return snap.available_from is not None and snap.available_from <= today + timedelta(days=30)
        return c.notice_period_days is not None and c.notice_period_days <= 30

    return True


async def search(db: AsyncSession, request: SearchRequest) -> SearchResponse:
    intent = await extract_intent(request.query)
    filters = _merge(intent, request.filters)

    semantic: dict[str, float] = {}
    if request.query.strip():
        try:
            for cid, score in await search_similar_scores(request.query, top_k=100):
                semantic[cid] = score
        except Exception:
            logger.debug("Semantic vector search unavailable; continuing with structured ranking", exc_info=True)

    candidates = await _pool(db, filters)
    util_map = await get_utilization_map(
        db, [c for c in candidates if c.person_type == "employee"]
    )

    counts = {"employee": 0, "candidate": 0, "alumni": 0}
    results: list[SearchResultItem] = []

    for c in candidates:
        snap = util_map.get(c.id)
        if not _matches_availability(c, snap, filters):
            continue

        skills = await _skills_for(db, c.id)
        if filters.skills:
            req_norm = [normalize_skill(s) for s in filters.skills if normalize_skill(s)]
            owned_norm = {normalize_skill(s) for s in skills}
            # When querying with explicit skills, require at least one skill or semantic signal unless query is broad
            if req_norm and not any(r in owned_norm for r in req_norm) and semantic.get(str(c.id), 0.0) <= 0.2:
                continue

        counts[c.person_type] = counts.get(c.person_type, 0) + 1

        if filters.person_types and c.person_type not in filters.person_types:
            continue

        results.append(_rank(c, skills, filters, semantic.get(str(c.id), 0.0), snap))

    results.sort(key=lambda r: r.match_score, reverse=True)
    return SearchResponse(results=results[: request.limit], filters=filters, counts=counts)


async def _pool(db: AsyncSession, filters: SearchFilters) -> list[Candidate]:
    conds = [Candidate.is_archived.is_(False)]

    if filters.location:
        locs = _expand_location(filters.location)
        conds.append(
            or_(
                *[Candidate.location.ilike(f"%{x}%") for x in locs],
                *[Candidate.base_location.ilike(f"%{x}%") for x in locs],
            )
        )

    if filters.department:
        conds.append(Candidate.department.ilike(f"%{filters.department.strip()}%"))

    if filters.pipeline_stage:
        conds.append(Candidate.pipeline_stage == filters.pipeline_stage)

    if filters.silver_medalist_only:
        conds.append(Candidate.is_silver_medalist.is_(True))

    if filters.company_type:
        exp_resume_ids = select(WorkExperience.resume_id).where(
            WorkExperience.company_type == filters.company_type
        )
        candidate_ids = select(Resume.candidate_id).where(Resume.id.in_(exp_resume_ids))
        conds.append(Candidate.id.in_(candidate_ids))

    if filters.source:
        resume_cids = select(Resume.candidate_id).where(
            Resume.is_canonical.is_(True),
            Resume.source == filters.source.lower(),
        )
        conds.append(Candidate.id.in_(resume_cids))

    return (await db.scalars(select(Candidate).where(*conds))).all()


async def _skills_for(db: AsyncSession, candidate_id: uuid.UUID) -> list[str]:
    resume = await db.scalar(
        select(Resume).where(Resume.candidate_id == candidate_id, Resume.is_canonical.is_(True))
    )
    if resume is None:
        return []
    names = (
        await db.scalars(
            select(Skill.name)
            .join(ResumeSkill, ResumeSkill.skill_id == Skill.id)
            .where(ResumeSkill.resume_id == resume.id)
        )
    ).all()
    return list(names)


def _rank(
    c: Candidate,
    skills: list[str],
    filters: SearchFilters,
    semantic_score: float,
    snap: Optional[UtilizationSnapshot] = None,
) -> SearchResultItem:
    weights: dict[str, float] = {}
    scores: dict[str, float] = {}
    why: list[str] = []

    if semantic_score > 0:
        weights["semantic"] = 0.35
        scores["semantic"] = round(min(1.0, semantic_score), 2)

    if filters.skills:
        req = [normalize_skill(s) for s in filters.skills if normalize_skill(s)]
        owned = {normalize_skill(s) for s in skills}
        matched = [s for s in req if s in owned]
        coverage = len(matched) / len(req) if req else 0.0
        weights["skills"] = 0.35
        scores["skills"] = round(coverage, 2)
        why.append(f"Skills: {', '.join(matched) if matched else 'none matched'}")

    if filters.min_experience_years is not None:
        exp = float(c.total_experience_years or 0)
        score = min(1.0, exp / filters.min_experience_years) if filters.min_experience_years > 0 else 1.0
        weights["experience"] = 0.20
        scores["experience"] = round(score, 2)
        why.append(f"Experience: {exp} yrs (need {filters.min_experience_years}+)")

    if c.person_type == "employee" and snap is not None:
        weights["availability"] = 0.15
        avail_score = {"bench": 1.0, "rolling_off": 0.75, "allocated": 0.35, "over_allocated": 0.1}[snap.state]
        scores["availability"] = avail_score
        why.append(f"Utilization: {round(snap.utilization_pct)}% ({snap.state.replace('_', ' ')})")
    elif filters.notice_max_days is not None:
        weights["notice"] = 0.10
        if c.notice_period_days is not None:
            s = 1.0 if c.notice_period_days <= filters.notice_max_days else 0.0
            why.append(f"Notice: {c.notice_period_days} days (≤ {filters.notice_max_days})")
        else:
            s = 0.4
            why.append("Notice: unknown")
        scores["notice"] = round(s, 2)

    if filters.location:
        why.append(f"Location: {c.base_location or c.location or 'unknown'}")
    if filters.company_type:
        why.append(f"{filters.company_type.capitalize()} experience")
    if filters.department and c.department:
        why.append(f"Department: {c.department}")
    if filters.source:
        why.append(f"Source: {filters.source}")

    total_w = sum(weights.values())
    overall = sum(weights[k] * scores[k] for k in weights) / total_w if total_w else 1.0

    return SearchResultItem(
        candidate_id=c.id,
        name=c.name,
        location=c.base_location or c.location,
        total_experience_years=float(c.total_experience_years) if c.total_experience_years is not None else None,
        notice_period_days=c.notice_period_days,
        notice_period_source=c.notice_period_source,
        current_ctc=float(c.current_ctc) if c.current_ctc is not None else None,
        expected_ctc=float(c.expected_ctc) if c.expected_ctc is not None else None,
        skills=skills,
        match_score=round(overall * 100, 1),
        sub_scores=scores,
        why=why,
        person_type=c.person_type or "candidate",
        designation=c.designation,
        department=c.department,
        pipeline_stage=c.pipeline_stage,
        is_silver_medalist=bool(c.is_silver_medalist),
        utilization_pct=snap.utilization_pct if snap else None,
        utilization_state=snap.state if snap else None,
        current_project=snap.current_project if snap else c.current_project,
        available_from=snap.available_from if snap else c.available_from,
    )
