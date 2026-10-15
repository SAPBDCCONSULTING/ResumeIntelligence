"""Job Description parsing, candidate scoring, and shortlist generation service.

Pipeline:

    JD text
      -> structured requirements (LLM, JSON-only prompt)
      -> hybrid retrieval: Qdrant semantic similarity + cheap Postgres signals
      -> narrowed candidate pool
      -> LLM scoring of the narrowed pool ONLY (never the whole table)
      -> grounded explanations persisted as JDShortlist rows
"""

import json
import logging
import re
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.jd import JDShortlist, JobDescription
from app.models.resume import Education, Resume, WorkExperience
from app.models.skill import ResumeSkill, Skill
from app.services.llm import get_llm
from app.services.skill_normalize import normalize_skill
from app.services.vector_store import search_similar_scores

logger = logging.getLogger(__name__)

# How many candidates the retriever keeps after fusing Qdrant + Postgres signals.
RETRIEVAL_POOL = 30
# Hard cap on how many candidates are ever sent to the LLM for scoring.
SCORING_POOL = 15
# How many neighbours are pulled from Qdrant before fusing.
SEMANTIC_TOP_K = 100

_YEARS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:\+|plus)?\s*(?:years|yrs)", re.IGNORECASE)


# ---------------------------------------------------------------------------
# LLM Prompt Templates
# ---------------------------------------------------------------------------

JD_PARSING_PROMPT = """\
You are an expert technical recruiter. Analyze the following job description \
and extract structured requirements.

Output ONLY valid JSON matching this exact schema:
{
    "title": "Cleaned job title (string)",
    "summary": "2-3 sentence summary of the role (string)",
    "hard_requirements": [
        {"type": "skill|experience|education|certification|domain", "value": "requirement name", "detail": "brief context"}
    ],
    "soft_requirements": [
        {"type": "skill|experience|location|domain", "value": "requirement name", "detail": "brief context"}
    ]
}

Rules:
- "hard_requirements" are strict/mandatory requirements that should heavily penalize a candidate if missing.
- "soft_requirements" are nice-to-haves or preferences that should improve ranking but not exclude candidates.
- For experience, the "value" should be the number (e.g. "5"), "detail" should explain (e.g. "minimum 5 years").
- For skills, the "value" should be the technology/tool name.
- Do not invent requirements not mentioned in the JD.
"""

JD_SCORING_PROMPT = """\
You are an expert technical recruiter evaluating a candidate against a job description.

You MUST base your evaluation ONLY on the candidate information provided below. \
Do NOT invent or assume any facts about the candidate that are not explicitly stated.

Evaluate the candidate strictly against the requirements. Output ONLY valid JSON:
{
    "score": <integer 0-100>,
    "recommendation": "strong_match|good_match|potential_match|weak_match",
    "reasoning": "2-3 sentences explaining the score, citing specific evidence from the candidate profile.",
    "matched_hard": ["list of hard requirements the candidate clearly meets"],
    "matched_soft": ["list of soft/nice-to-have requirements the candidate meets"],
    "missing": ["list of important requirements the candidate does NOT meet"],
    "strengths": ["notable strengths relevant to this role, citing evidence"],
    "weaknesses": ["notable gaps or concerns, citing evidence"]
}

Scoring guidelines:
- 80-100 (strong_match): Meets nearly all hard requirements plus several soft.
- 60-79 (good_match): Meets most hard requirements with minor gaps.
- 40-59 (potential_match): Meets some hard requirements but has notable gaps.
- 0-39 (weak_match): Missing many hard requirements.
- A missing hard requirement should reduce the score significantly.
- A missing soft requirement should reduce the score only slightly.
"""


# ---------------------------------------------------------------------------
# Requirement helpers
#
# Requirements are stored in the LLM schema ({type, value, detail}), but we
# also tolerate legacy plain-string entries so older/seeded JDs keep working.
# ---------------------------------------------------------------------------

def normalize_requirement(raw: Any) -> dict:
    """Coerce one requirement into {"type", "value", "detail"}."""
    if isinstance(raw, dict):
        value = str(raw.get("value") or "").strip()
        rtype = str(raw.get("type") or "skill").strip() or "skill"
        detail = raw.get("detail")
        return {"type": rtype.lower(), "value": value, "detail": str(detail).strip() if detail else None}
    return {"type": "skill", "value": str(raw or "").strip(), "detail": None}


def normalize_requirements(raw: Any) -> list[dict]:
    """Coerce a list of requirements, dropping empty entries."""
    if not isinstance(raw, (list, tuple)):
        return []
    return [r for r in (normalize_requirement(item) for item in raw) if r["value"]]


def _requirements(parsed: dict, key: str) -> list[dict]:
    return normalize_requirements((parsed or {}).get(key))


def required_skills(parsed: dict) -> list[str]:
    """Normalized skill names from the hard requirements."""
    return [
        normalize_skill(r["value"])
        for r in _requirements(parsed, "hard_requirements")
        if r["type"] == "skill"
    ]


def nice_to_have_skills(parsed: dict) -> list[str]:
    return [
        normalize_skill(r["value"])
        for r in _requirements(parsed, "soft_requirements")
        if r["type"] == "skill"
    ]


def min_experience_years(parsed: dict) -> Optional[float]:
    """Strictest minimum years of experience mentioned anywhere in the JD."""
    best: Optional[float] = None
    for r in _requirements(parsed, "hard_requirements") + _requirements(parsed, "soft_requirements"):
        years: Optional[float] = None
        if r["type"] == "experience":
            digits = re.sub(r"[^0-9.]", "", r["value"])
            if digits:
                try:
                    years = float(digits)
                except ValueError:
                    years = None
        if years is None:
            match = _YEARS_RE.search(f"{r['value']} {r['detail'] or ''}")
            if match:
                years = float(match.group(1))
        if years is not None and (best is None or years > best):
            best = years
    return best


def target_locations(parsed: dict) -> list[str]:
    """Lowercased location preferences (only explicit `location` requirements)."""
    return [
        r["value"].lower().strip()
        for r in _requirements(parsed, "hard_requirements") + _requirements(parsed, "soft_requirements")
        if r["type"] == "location" and r["value"].strip()
    ]


def build_search_query(jd: JobDescription, parsed: dict) -> str:
    """Flatten the JD into one text query for Qdrant."""
    parts: list[str] = [jd.title or "", (parsed or {}).get("summary", "")]
    for key in ("hard_requirements", "soft_requirements"):
        for r in _requirements(parsed, key):
            parts.append(r["value"])
            parts.append(r["detail"] or "")
    return " ".join(p for p in parts if p)


# ---------------------------------------------------------------------------
# JD Parsing
# ---------------------------------------------------------------------------

async def parse_jd(text: str) -> dict:
    """Parse a raw job description into structured requirements using the LLM."""
    llm = get_llm()
    parsed = await llm.complete_json(JD_PARSING_PROMPT, text)
    if not isinstance(parsed, dict):
        parsed = {}
    # Ensure expected keys exist (and are of the expected type)
    parsed.setdefault("title", "Untitled Job")
    parsed.setdefault("summary", "")
    parsed["hard_requirements"] = normalize_requirements(parsed.get("hard_requirements"))
    parsed["soft_requirements"] = normalize_requirements(parsed.get("soft_requirements"))
    return parsed


# ---------------------------------------------------------------------------
# Candidate Summary Builder
# ---------------------------------------------------------------------------

async def build_candidate_summary(db: AsyncSession, candidate: Candidate) -> str:
    """Build a grounded text summary of a candidate from stored data."""
    parts: list[str] = []
    parts.append(f"Name: {candidate.name or 'Unknown'}")
    parts.append(f"Location: {candidate.location or 'Not specified'}")
    parts.append(
        f"Total Experience: {candidate.total_experience_years or 'Unknown'} years"
    )
    if candidate.notice_period_days is not None:
        parts.append(f"Notice Period: {candidate.notice_period_days} days")
    if candidate.current_ctc is not None:
        parts.append(f"Current CTC: {candidate.current_ctc} LPA")
    if candidate.expected_ctc is not None:
        parts.append(f"Expected CTC: {candidate.expected_ctc} LPA")

    # Skills
    resume = await db.scalar(
        select(Resume).where(
            Resume.candidate_id == candidate.id,
            Resume.is_canonical.is_(True),
        )
    )
    skills: list[str] = []
    if resume:
        names = (
            await db.scalars(
                select(Skill.name)
                .join(ResumeSkill, ResumeSkill.skill_id == Skill.id)
                .where(ResumeSkill.resume_id == resume.id)
            )
        ).all()
        skills = list(names)
    parts.append(f"Skills: {', '.join(skills) if skills else 'None listed'}")

    # Work experience
    if resume:
        experiences = (
            await db.scalars(
                select(WorkExperience).where(WorkExperience.resume_id == resume.id)
            )
        ).all()
        if experiences:
            parts.append("\nWork Experience:")
            for exp in experiences:
                title = exp.title or "Unknown Role"
                company = exp.company or "Unknown Company"
                ctype = f" ({exp.company_type})" if exp.company_type else ""
                loc = f", {exp.location}" if exp.location else ""
                dates = ""
                if exp.start_date:
                    end = "Present" if exp.is_current else (str(exp.end_date) if exp.end_date else "Unknown")
                    dates = f" [{exp.start_date} to {end}]"
                parts.append(f"  - {title} at {company}{ctype}{loc}{dates}")
                if exp.description:
                    parts.append(f"    {exp.description[:200]}")

        # Education
        educations = (
            await db.scalars(
                select(Education).where(Education.resume_id == resume.id)
            )
        ).all()
        if educations:
            parts.append("\nEducation:")
            for edu in educations:
                degree = edu.degree or "Unknown Degree"
                institute = edu.institute or "Unknown Institute"
                year = f", {edu.year_of_passing}" if edu.year_of_passing else ""
                parts.append(f"  - {degree}, {institute}{year}")

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Candidate Scoring
# ---------------------------------------------------------------------------

async def score_candidate_vs_jd(jd_requirements: dict, candidate_summary: str) -> dict:
    """Score a single candidate against JD requirements using the LLM."""
    llm = get_llm()
    prompt = (
        f"Job Requirements:\n{json.dumps(jd_requirements, indent=2)}\n\n"
        f"Candidate Profile:\n{candidate_summary}"
    )
    scored = await llm.complete_json(JD_SCORING_PROMPT, prompt)
    if not isinstance(scored, dict):
        scored = {}

    # Normalize and validate
    try:
        score = max(0, min(100, int(scored.get("score", 0))))
    except (TypeError, ValueError):
        score = 0
    recommendation = scored.get("recommendation", "weak_match")
    if recommendation not in ("strong_match", "good_match", "potential_match", "weak_match"):
        if score >= 80:
            recommendation = "strong_match"
        elif score >= 60:
            recommendation = "good_match"
        elif score >= 40:
            recommendation = "potential_match"
        else:
            recommendation = "weak_match"

    def _str_list(key: str) -> list[str]:
        value = scored.get(key, [])
        if not isinstance(value, (list, tuple)):
            return []
        return [str(v) for v in value if v]

    return {
        "score": score,
        "recommendation": recommendation,
        "reasoning": str(scored.get("reasoning", "")),
        "matched_hard": _str_list("matched_hard"),
        "matched_soft": _str_list("matched_soft"),
        "missing": _str_list("missing"),
        "strengths": _str_list("strengths"),
        "weaknesses": _str_list("weaknesses"),
    }


# ---------------------------------------------------------------------------
# Hybrid Retrieval (Qdrant semantic + Postgres deterministic)
# ---------------------------------------------------------------------------

async def _semantic_scores(query: str) -> dict[str, float]:
    """Qdrant similarity scores keyed by candidate id. Degrades to {} if unavailable."""
    if not query.strip():
        return {}
    try:
        results = await search_similar_scores(query, top_k=SEMANTIC_TOP_K)
    except Exception:
        logger.warning("Semantic retrieval unavailable; using Postgres-only narrowing", exc_info=True)
        return {}
    return {cid: max(0.0, min(1.0, score)) for cid, score in results}


async def _skills_for(db: AsyncSession, candidate_id: uuid.UUID) -> set[str]:
    resume = await db.scalar(
        select(Resume).where(Resume.candidate_id == candidate_id, Resume.is_canonical.is_(True))
    )
    if resume is None:
        return set()
    names = (
        await db.scalars(
            select(Skill.name)
            .join(ResumeSkill, ResumeSkill.skill_id == Skill.id)
            .where(ResumeSkill.resume_id == resume.id)
        )
    ).all()
    return {normalize_skill(n) for n in names}


def _coverage(required: list[str], owned: set[str]) -> float:
    if not required:
        return 0.0
    return sum(1 for r in required if r and r in owned) / len(required)


def _deterministic_score(
    candidate: Candidate,
    skills: set[str],
    hard_skills: list[str],
    soft_skills: list[str],
    min_exp: Optional[float],
    locations: list[str],
) -> Optional[float]:
    """Cheap, LLM-free fit score in [0, 1]; None when the JD has no such signal."""
    weights: dict[str, float] = {}
    scores: dict[str, float] = {}

    if hard_skills or soft_skills:
        weights["skills"] = 0.6
        scores["skills"] = (
            0.75 * _coverage(hard_skills, skills) + 0.25 * _coverage(soft_skills, skills)
        )

    if min_exp is not None and min_exp > 0:
        weights["experience"] = 0.3
        if candidate.total_experience_years is None:
            scores["experience"] = 0.4  # unknown, neither punish nor reward
        else:
            scores["experience"] = min(1.0, float(candidate.total_experience_years) / min_exp)

    if locations:
        weights["location"] = 0.1
        loc = (candidate.location or "").lower()
        scores["location"] = 1.0 if any(l in loc for l in locations) else 0.2

    if not weights:
        return None
    total = sum(weights.values())
    return sum(weights[k] * scores[k] for k in weights) / total


async def narrow_candidates(
    db: AsyncSession, jd: JobDescription, parsed: dict
) -> list[Candidate]:
    """Hybrid retrieval: fuse Qdrant semantics with Postgres-side signals.

    Returns at most RETRIEVAL_POOL candidates, best fit first. Never calls an LLM.
    """
    candidates = (
        await db.scalars(
            select(Candidate).where(Candidate.is_archived.is_(False))
        )
    ).all()
    if not candidates:
        return []

    semantic = await _semantic_scores(build_search_query(jd, parsed))

    hard_skills = required_skills(parsed)
    soft_skills = nice_to_have_skills(parsed)
    min_exp = min_experience_years(parsed)
    locations = target_locations(parsed)

    ranked: list[tuple[float, Candidate]] = []
    for candidate in candidates:
        det = _deterministic_score(
            candidate,
            await _skills_for(db, candidate.id),
            hard_skills,
            soft_skills,
            min_exp,
            locations,
        )
        sem = semantic.get(str(candidate.id))
        if det is None and sem is None:
            fused = 0.0
        elif det is None:
            fused = sem or 0.0
        elif sem is None:
            fused = det
        else:
            fused = 0.5 * det + 0.5 * sem
        ranked.append((fused, candidate))

    # Stable order: fused fit first, then candidates Qdrant never saw (score 0.0)
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [candidate for _, candidate in ranked[:RETRIEVAL_POOL]]


# ---------------------------------------------------------------------------
# Shortlist Generation (main orchestration)
# ---------------------------------------------------------------------------

async def generate_shortlist(db: AsyncSession, jd_id: uuid.UUID) -> list[dict]:
    """Generate a ranked shortlist of candidates for a JD.

    Flow:
    1. Load JD and parsed requirements.
    2. Hybrid retrieval (Qdrant + Postgres) -> narrowed pool.
    3. LLM scoring of at most SCORING_POOL candidates.
    4. Persist JDShortlist records.
    5. Return results sorted by score.
    """
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise ValueError(f"JD {jd_id} not found")

    parsed = jd.parsed_requirements if isinstance(jd.parsed_requirements, dict) else {}

    # Steps 1-2: narrow the pool without any LLM involvement.
    candidates = await narrow_candidates(db, jd, parsed)

    # Step 3: score only the narrowed pool with the LLM.
    results = []
    for candidate in candidates[:SCORING_POOL]:
        try:
            summary = await build_candidate_summary(db, candidate)
            scored = await score_candidate_vs_jd(parsed, summary)
        except Exception:
            logger.exception("Failed to score candidate %s for JD %s", candidate.id, jd_id)
            continue

        # Step 4: upsert JDShortlist record
        existing = await db.scalar(
            select(JDShortlist).where(
                JDShortlist.jd_id == jd_id,
                JDShortlist.candidate_id == candidate.id,
            )
        )
        if existing:
            existing.score = scored["score"]
            existing.recommendation = scored["recommendation"]
            existing.reasoning = scored["reasoning"]
            existing.matched_hard = scored["matched_hard"]
            existing.matched_soft = scored["matched_soft"]
            existing.missing = scored["missing"]
            existing.strengths = scored["strengths"]
            existing.weaknesses = scored["weaknesses"]
            existing.status = "done"
        else:
            db.add(
                JDShortlist(
                    jd_id=jd_id,
                    candidate_id=candidate.id,
                    score=scored["score"],
                    recommendation=scored["recommendation"],
                    reasoning=scored["reasoning"],
                    matched_hard=scored["matched_hard"],
                    matched_soft=scored["matched_soft"],
                    missing=scored["missing"],
                    strengths=scored["strengths"],
                    weaknesses=scored["weaknesses"],
                    status="done",
                )
            )

        results.append(
            {
                "candidate_id": candidate.id,
                "name": candidate.name,
                **scored,
            }
        )

    if candidates[:SCORING_POOL] and not results:
        # Everything failed (typically an LLM outage) — surface it instead of
        # returning a silently empty shortlist.
        raise RuntimeError(
            f"Scoring failed for all {min(len(candidates), SCORING_POOL)} candidate(s); "
            "nothing was shortlisted"
        )

    await db.commit()

    # Step 5: best fit first; ties broken deterministically so a generate ->
    # read-back round trip returns the exact same order (see GET .../shortlist).
    results.sort(key=lambda x: (-x["score"], str(x["candidate_id"])))
    return results
