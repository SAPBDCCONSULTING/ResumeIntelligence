import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.resume import Resume, WorkExperience
from app.models.skill import ResumeSkill, Skill
from app.schemas.search import (
    SearchFilters,
    SearchRequest,
    SearchResponse,
    SearchResultItem,
)
from app.services.llm import get_llm
from app.services.skill_normalize import normalize_skill
from app.services.vector_store import search_similar_scores


INTENT_PROMPT = (
    "Extract structured search filters from the recruiter's natural-language query. "
    "Return ONLY a valid JSON object with this schema:\n"
    '{"skills": [str], "min_experience_years": number|null, "location": str|null, '
    '"notice_max_days": int|null, "company_type": "startup"|"enterprise"|null, "education": str|null, "source": str|null}\n'
    "Rules:\n"
    '- "skills": list the technologies/domains mentioned (e.g. react, python, "us healthcare").\n'
    '- "min_experience_years": numeric minimum years when stated (e.g. "4+ years" -> 4).\n'
    '- "location": the city/region (e.g. "delhi ncr"). null if not mentioned.\n'
    '- "notice_max_days": max notice period in days when stated (e.g. "<30 days" -> 30). "immediate joiner"/"can join immediately"/"short notice" -> 15. null if not mentioned.\n'
    '- "company_type": "startup" or "enterprise" if the query mentions startup/enterprise, else null.\n'
    '- "source": where the candidate came from, lowercase one of: "upload", "email", "naukri", "website", "whatsapp" (e.g. "from naukri", "applied via website"). null if not mentioned.\n'
    "- Never fabricate; use null for absent fields."
)


async def extract_intent(query: str) -> SearchFilters:
    if not query.strip():
        return SearchFilters()
    llm = get_llm()
    raw = await llm.complete_json(INTENT_PROMPT, query)
    return SearchFilters.model_validate(raw)


def _merge(filters: SearchFilters, explicit: SearchFilters) -> SearchFilters:
    skills = list(dict.fromkeys([*filters.skills, *explicit.skills]))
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
    )


def _expand_location(loc: str) -> list[str]:
    l = (loc or "").lower().strip()
    if "delhi" in l or "ncr" in l:
        return ["delhi", "new delhi", "gurgaon", "gurugram", "noida", "faridabad", "ghaziabad"]
    if "bangalore" in l or "bengaluru" in l:
        return ["bangalore", "bengaluru"]
    return [l]


async def search(db: AsyncSession, request: SearchRequest) -> SearchResponse:
    intent = await extract_intent(request.query)
    filters = _merge(intent, request.filters)

    semantic: dict[str, float] = {}
    if request.query.strip():
        for cid, score in await search_similar_scores(request.query, top_k=100):
            semantic[cid] = score

    candidates = await _pool(db, filters)

    results: list[SearchResultItem] = []
    for c in candidates:
        skills = await _skills_for(db, c.id)
        results.append(_rank(c, skills, filters, semantic.get(str(c.id), 0.0)))

    results.sort(key=lambda r: r.match_score, reverse=True)
    return SearchResponse(results=results[: request.limit], filters=filters)


async def _pool(db: AsyncSession, filters: SearchFilters) -> list[Candidate]:
    conds = [Candidate.is_archived.is_(False)]

    if filters.location:
        locs = _expand_location(filters.location)
        conds.append(or_(*[Candidate.location.ilike(f"%{x}%") for x in locs]))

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


def _rank(c: Candidate, skills: list[str], filters: SearchFilters, semantic_score: float) -> SearchResultItem:
    weights: dict[str, float] = {}
    scores: dict[str, float] = {}
    why: list[str] = []

    if semantic_score > 0:
        weights["semantic"] = 0.35
        scores["semantic"] = round(min(1.0, semantic_score), 2)

    if filters.skills:
        req = [normalize_skill(s) for s in filters.skills]
        matched = [s for s in req if s in skills]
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

    if filters.notice_max_days is not None:
        weights["notice"] = 0.10
        if c.notice_period_days is not None:
            s = 1.0 if c.notice_period_days <= filters.notice_max_days else 0.0
            why.append(f"Notice: {c.notice_period_days} days (≤ {filters.notice_max_days})")
        else:
            s = 0.4
            why.append("Notice: unknown")
        scores["notice"] = round(s, 2)

    if filters.location:
        why.append(f"Location: {c.location or 'unknown'}")
    if filters.company_type:
        why.append(f"{filters.company_type.capitalize()} experience")
    if filters.source:
        why.append(f"Source: {filters.source}")

    total_w = sum(weights.values())
    overall = sum(weights[k] * scores[k] for k in weights) / total_w if total_w else 1.0

    return SearchResultItem(
        candidate_id=c.id,
        name=c.name,
        location=c.location,
        total_experience_years=float(c.total_experience_years) if c.total_experience_years is not None else None,
        notice_period_days=c.notice_period_days,
        notice_period_source=c.notice_period_source,
        current_ctc=float(c.current_ctc) if c.current_ctc is not None else None,
        expected_ctc=float(c.expected_ctc) if c.expected_ctc is not None else None,
        skills=skills,
        match_score=round(overall * 100, 1),
        sub_scores=scores,
        why=why,
    )

