"""Job Description / Role parsing, internal-first candidate scoring, and skills-gap service.

Pipeline:

    JD text
      -> structured requirements (LLM, JSON-only prompt, with deterministic fallback when unconfigured)
      -> hybrid retrieval: Qdrant semantic similarity + Postgres deterministic signals
      -> segmented narrowed pools (internal employees first, external candidates/alumni second)
      -> grounded scoring of the narrowed pools ONLY (never the whole table)
      -> persisted JDShortlist rows + RoleMatchResponse (internal vs external + skills gap)
"""

import json
import logging
import re
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.candidate import Candidate
from app.models.jd import JDShortlist, JobDescription
from app.models.resume import Education, Resume, WorkExperience
from app.models.skill import ResumeSkill, Skill
from app.schemas.allocation import UtilizationSnapshot
from app.schemas.jd import (
    JDShortlistItem,
    RoleMatchResponse,
    RoleSkillsGapItem,
    RoleSkillsGapResponse,
)
from app.services.llm import get_llm
from app.services.skill_normalize import ALIASES, normalize_skill
from app.services.utilization import get_skills_map, get_utilization_map
from app.services.vector_store import search_similar_scores

logger = logging.getLogger(__name__)

# Narrowing caps before LLM scoring
RETRIEVAL_POOL = 30
INTERNAL_SCORING_CAP = 10
EXTERNAL_SCORING_CAP = 15
SCORING_POOL = 15
SEMANTIC_TOP_K = 100

_YEARS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:\+|plus)?\s*(?:years|yrs)", re.IGNORECASE)
_KNOWN_SKILLS = sorted(
    {k for k in ALIASES}
    | {alias for aliases in ALIASES.values() for alias in aliases}
    | {"fastapi", "next.js", "nextjs", "tailwind css", "redux", "qdrant", "redis", "graphql", "mongodb", "terraform", "nlp", "llm"},
    key=len,
    reverse=True,
)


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
You are an expert technical recruiter evaluating a person against a job description.

You MUST base your evaluation ONLY on the profile information provided below. \
Do NOT invent or assume any facts about the person that are not explicitly stated.

Evaluate strictly against the requirements. Output ONLY valid JSON:
{
    "score": <integer 0-100>,
    "recommendation": "strong_match|good_match|potential_match|weak_match",
    "reasoning": "2-3 sentences explaining the score, citing specific evidence from the profile.",
    "matched_hard": ["list of hard requirements clearly met"],
    "matched_soft": ["list of soft/nice-to-have requirements met"],
    "missing": ["list of important requirements NOT met"],
    "strengths": ["notable strengths relevant to this role, citing evidence"],
    "weaknesses": ["notable gaps or availability/notice concerns, citing evidence"]
}

Scoring guidelines:
- 80-100 (strong_match): Meets nearly all hard requirements plus several soft.
- 60-79 (good_match): Meets most hard requirements with minor gaps.
- 40-59 (potential_match): Meets some hard requirements but has notable gaps.
- 0-39 (weak_match): Missing many hard requirements.
- A missing hard requirement should reduce the score significantly.
- A missing soft requirement should reduce the score only slightly.
"""


def _is_llm_unconfigured() -> bool:
    s = get_settings()
    return s.llm_provider == "openai" and (
        not s.openai_api_key or s.openai_api_key == "sk-your-key-here"
    )


def _deterministic_parse_jd(text: str) -> dict:
    """Fallback JD parser when no LLM API key is configured."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    title = lines[0][:80] if lines else "Untitled Role"
    low = text.lower()

    found_skills: list[str] = []
    for tok in _KNOWN_SKILLS:
        if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", low):
            norm = normalize_skill(tok)
            if norm and norm not in found_skills:
                found_skills.append(norm)

    hard: list[dict] = []
    soft: list[dict] = []

    exp_m = _YEARS_RE.search(text)
    if exp_m:
        yrs = exp_m.group(1)
        hard.append({"type": "experience", "value": yrs, "detail": f"minimum {yrs} years"})

    nice_idx = low.find("nice to have")
    if nice_idx == -1:
        nice_idx = low.find("preferred")

    for sk in found_skills:
        pos = low.find(sk)
        item = {"type": "skill", "value": sk.title() if len(sk) > 3 else sk.upper(), "detail": None}
        if nice_idx != -1 and pos > nice_idx:
            soft.append(item)
        else:
            hard.append(item)

    return {
        "title": title,
        "summary": " ".join(lines[:2])[:240],
        "hard_requirements": hard,
        "soft_requirements": soft,
    }


def _deterministic_score_candidate(
    jd_requirements: dict,
    candidate_summary: str,
    candidate: Optional[Candidate] = None,
    skills: Optional[set[str]] = None,
    snap: Optional[UtilizationSnapshot] = None,
) -> dict:
    """Grounded deterministic scorer used when LLM credentials are absent."""
    hard_reqs = _requirements(jd_requirements, "hard_requirements")
    soft_reqs = _requirements(jd_requirements, "soft_requirements")

    owned = skills or set()
    if not owned:
        m = re.search(r"^Skills:\s*(.+)$", candidate_summary, re.MULTILINE)
        if m and m.group(1).lower() != "none listed":
            owned = {normalize_skill(s) for s in m.group(1).split(",") if s.strip()}

    exp_years = (
        float(candidate.total_experience_years)
        if candidate and candidate.total_experience_years is not None
        else None
    )
    if exp_years is None:
        m = re.search(r"Total Experience:\s*(\d+(?:\.\d+)?)", candidate_summary)
        if m:
            exp_years = float(m.group(1))

    cand_loc = (candidate.base_location or candidate.location or "").lower() if candidate else ""
    if not cand_loc:
        m = re.search(r"^Location:\s*(.+)$", candidate_summary, re.MULTILINE)
        if m:
            cand_loc = m.group(1).lower()

    matched_hard: list[str] = []
    matched_soft: list[str] = []
    missing: list[str] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    hard_hits = 0
    for r in hard_reqs:
        label = r["value"]
        if r["type"] == "skill":
            if normalize_skill(label) in owned:
                matched_hard.append(label)
                hard_hits += 1
            else:
                missing.append(label)
        elif r["type"] == "experience":
            req_yrs = min_experience_years({"hard_requirements": [r], "soft_requirements": []}) or 0
            if exp_years is not None and exp_years >= req_yrs:
                matched_hard.append(f"{label}+ yrs experience")
                hard_hits += 1
                strengths.append(f"Has {exp_years} years experience (meets {req_yrs}+ requirement)")
            else:
                missing.append(f"{label}+ yrs experience")
                weaknesses.append(f"Experience ({exp_years or 'unknown'} yrs) below {req_yrs}+ yrs")
        elif r["type"] == "location":
            if label.lower() in cand_loc:
                matched_hard.append(label)
                hard_hits += 1
            else:
                missing.append(label)
        else:
            if label.lower() in candidate_summary.lower():
                matched_hard.append(label)
                hard_hits += 1
            else:
                missing.append(label)

    soft_hits = 0
    for r in soft_reqs:
        label = r["value"]
        if r["type"] == "skill":
            if normalize_skill(label) in owned:
                matched_soft.append(label)
                soft_hits += 1
        elif r["type"] == "location":
            if label.lower() in cand_loc:
                matched_soft.append(label)
                soft_hits += 1
        elif label.lower() in candidate_summary.lower():
            matched_soft.append(label)
            soft_hits += 1

    hard_ratio = hard_hits / len(hard_reqs) if hard_reqs else 1.0
    soft_ratio = soft_hits / len(soft_reqs) if soft_reqs else 0.0
    score = round(hard_ratio * 80 + soft_ratio * 20)

    if snap is not None and snap.state in ("bench", "rolling_off"):
        strengths.append(
            f"Internal availability: {snap.state.replace('_', ' ')} ({round(snap.utilization_pct)}% utilized)"
        )
    elif snap is not None and snap.state == "over_allocated":
        weaknesses.append(f"Currently over-allocated ({round(snap.utilization_pct)}%)")

    if matched_hard:
        strengths.insert(0, f"Matches hard requirements: {', '.join(matched_hard)}")
    if missing:
        weaknesses.insert(0, f"Missing requirements: {', '.join(missing)}")

    rec = _recommendation_for_score(score)
    reasoning = (
        f"Meets {hard_hits}/{len(hard_reqs)} mandatory requirements and "
        f"{soft_hits}/{len(soft_reqs)} preferred requirements based on stored profile data."
    )
    return {
        "score": max(0, min(100, score)),
        "recommendation": rec,
        "reasoning": reasoning,
        "matched_hard": matched_hard,
        "matched_soft": matched_soft,
        "missing": missing,
        "strengths": strengths,
        "weaknesses": weaknesses,
    }


def _recommendation_for_score(score: int) -> str:
    if score >= 80:
        return "strong_match"
    if score >= 60:
        return "good_match"
    if score >= 40:
        return "potential_match"
    return "weak_match"


# ---------------------------------------------------------------------------
# Requirement helpers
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
    try:
        llm = get_llm()
        parsed = await llm.complete_json(JD_PARSING_PROMPT, text)
    except Exception:
        if _is_llm_unconfigured():
            logger.info("LLM unconfigured; using deterministic JD parser fallback")
            return _deterministic_parse_jd(text)
        raise

    if not isinstance(parsed, dict):
        parsed = {}
    parsed.setdefault("title", "Untitled Job")
    parsed.setdefault("summary", "")
    parsed["hard_requirements"] = normalize_requirements(parsed.get("hard_requirements"))
    parsed["soft_requirements"] = normalize_requirements(parsed.get("soft_requirements"))
    return parsed


# ---------------------------------------------------------------------------
# Candidate Summary Builder
# ---------------------------------------------------------------------------

async def build_candidate_summary(
    db: AsyncSession,
    candidate: Candidate,
    utilization: Optional[UtilizationSnapshot] = None,
) -> str:
    """Build a grounded text summary of a person (employee or candidate) from stored data."""
    parts: list[str] = []
    parts.append(f"Name: {candidate.name or 'Unknown'}")
    parts.append(f"Person Type: {candidate.person_type}")
    if candidate.designation:
        parts.append(f"Designation: {candidate.designation}")
    if candidate.department:
        parts.append(f"Department: {candidate.department}")
    parts.append(f"Location: {candidate.base_location or candidate.location or 'Not specified'}")
    parts.append(
        f"Total Experience: {candidate.total_experience_years if candidate.total_experience_years is not None else 'Unknown'} years"
    )

    if candidate.person_type == "employee" and utilization is not None:
        parts.append(
            f"Utilization: {round(utilization.utilization_pct)}% ({utilization.state.replace('_', ' ')})"
        )
        parts.append(f"Current Project: {utilization.current_project or 'None'}")
        parts.append(
            f"Available From: {utilization.available_from.isoformat() if utilization.available_from else 'Not set'}"
        )
    else:
        if candidate.notice_period_days is not None:
            parts.append(f"Notice Period: {candidate.notice_period_days} days")
        if candidate.current_ctc is not None:
            parts.append(f"Current CTC: {candidate.current_ctc} LPA")
        if candidate.expected_ctc is not None:
            parts.append(f"Expected CTC: {candidate.expected_ctc} LPA")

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

async def score_candidate_vs_jd(
    jd_requirements: dict,
    candidate_summary: str,
    candidate: Optional[Candidate] = None,
    skills: Optional[set[str]] = None,
    utilization: Optional[UtilizationSnapshot] = None,
) -> dict:
    """Score a single person against JD requirements using the LLM (with unconfigured fallback)."""
    prompt = (
        f"Job Requirements:\n{json.dumps(jd_requirements, indent=2)}\n\n"
        f"Candidate Profile:\n{candidate_summary}"
    )
    try:
        llm = get_llm()
        scored = await llm.complete_json(JD_SCORING_PROMPT, prompt)
    except Exception:
        if _is_llm_unconfigured():
            logger.info("LLM unconfigured; using deterministic grounded scorer fallback")
            return _deterministic_score_candidate(
                jd_requirements, candidate_summary, candidate=candidate, skills=skills, snap=utilization
            )
        raise

    if not isinstance(scored, dict):
        scored = {}

    try:
        score = max(0, min(100, int(scored.get("score", 0))))
    except (TypeError, ValueError):
        score = 0
    recommendation = scored.get("recommendation", "weak_match")
    if recommendation not in ("strong_match", "good_match", "potential_match", "weak_match"):
        recommendation = _recommendation_for_score(score)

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
    snap: Optional[UtilizationSnapshot] = None,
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
        weights["experience"] = 0.25
        if candidate.total_experience_years is None:
            scores["experience"] = 0.4
        else:
            scores["experience"] = min(1.0, float(candidate.total_experience_years) / min_exp)

    if locations:
        weights["location"] = 0.1
        loc = (getattr(candidate, "base_location", None) or getattr(candidate, "location", None) or "").lower()
        scores["location"] = 1.0 if any(l in loc for l in locations) else 0.2

    if getattr(candidate, "person_type", None) == "employee" and snap is not None:
        weights["availability"] = 0.15
        scores["availability"] = {
            "bench": 1.0,
            "rolling_off": 0.8,
            "allocated": 0.35,
            "over_allocated": 0.1,
        }[snap.state]

    if not weights:
        return None
    total = sum(weights.values())
    return sum(weights[k] * scores[k] for k in weights) / total


async def narrow_candidates(
    db: AsyncSession,
    jd: JobDescription,
    parsed: dict,
    person_types: Optional[set[str]] = None,
    limit: int = RETRIEVAL_POOL,
) -> list[Candidate]:
    """Hybrid retrieval: fuse Qdrant semantics with Postgres-side signals.

    Returns at most `limit` candidates, best fit first. Never calls an LLM.
    """
    conds = [Candidate.is_archived.is_(False)]
    if person_types:
        conds.append(Candidate.person_type.in_(list(person_types)))

    candidates = (await db.scalars(select(Candidate).where(*conds))).all()
    if not candidates:
        return []

    semantic = await _semantic_scores(build_search_query(jd, parsed))
    util_map = await get_utilization_map(
        db, [c for c in candidates if c.person_type == "employee"]
    )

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
            snap=util_map.get(candidate.id),
        )
        sem = semantic.get(str(candidate.id))
        if det is None and sem is None:
            fused = 0.0
        elif det is None:
            fused = sem or 0.0
        elif sem is None:
            fused = det
        else:
            fused = 0.55 * det + 0.45 * sem
        ranked.append((fused, candidate))

    ranked.sort(key=lambda item: item[0], reverse=True)
    return [candidate for _, candidate in ranked[:limit]]


# ---------------------------------------------------------------------------
# Skills Gap Analysis (Role vs Internal Workforce)
# ---------------------------------------------------------------------------

def build_role_skills_gap(
    jd_id: uuid.UUID,
    parsed: dict,
    skills_map: Any,
) -> RoleSkillsGapResponse:
    """Compute skills coverage comparing role requirements against internal skills map."""
    hard = [s for s in required_skills(parsed) if s]
    soft = [s for s in nice_to_have_skills(parsed) if s and s not in hard]

    by_skill = {normalize_skill(item.skill): item for item in skills_map.skills}

    items: list[RoleSkillsGapItem] = []
    for sk in hard:
        hit = by_skill.get(sk)
        items.append(
            RoleSkillsGapItem(
                skill=sk,
                required_type="hard",
                internal_total=hit.total_people if hit else 0,
                internal_bench=hit.bench_count if hit else 0,
                internal_rolling_off=hit.rolling_off_count if hit else 0,
                covered_internally=bool(hit and hit.total_people > 0),
            )
        )
    for sk in soft:
        hit = by_skill.get(sk)
        items.append(
            RoleSkillsGapItem(
                skill=sk,
                required_type="soft",
                internal_total=hit.total_people if hit else 0,
                internal_bench=hit.bench_count if hit else 0,
                internal_rolling_off=hit.rolling_off_count if hit else 0,
                covered_internally=bool(hit and hit.total_people > 0),
            )
        )

    hard_items = [i for i in items if i.required_type == "hard"]
    hard_cov = (
        round(sum(1 for i in hard_items if i.covered_internally) / len(hard_items) * 100, 1)
        if hard_items
        else 100.0
    )
    total_cov = (
        round(sum(1 for i in items if i.covered_internally) / len(items) * 100, 1)
        if items
        else 100.0
    )
    return RoleSkillsGapResponse(
        jd_id=jd_id,
        coverage_pct=total_cov,
        hard_coverage_pct=hard_cov,
        items=items,
    )


async def compute_role_skills_gap(db: AsyncSession, jd: JobDescription) -> RoleSkillsGapResponse:
    parsed = jd.parsed_requirements if isinstance(jd.parsed_requirements, dict) else {}
    skills_map = await get_skills_map(db)
    return build_role_skills_gap(jd.id, parsed, skills_map)


# ---------------------------------------------------------------------------
# Shortlist Generation (internal-first + external)
# ---------------------------------------------------------------------------

def _to_shortlist_item(
    candidate: Candidate,
    scored: dict,
    snap: Optional[UtilizationSnapshot] = None,
) -> JDShortlistItem:
    return JDShortlistItem(
        candidate_id=candidate.id,
        name=candidate.name,
        person_type=candidate.person_type or "candidate",
        designation=candidate.designation,
        department=candidate.department,
        location=candidate.base_location or candidate.location,
        utilization_pct=snap.utilization_pct if snap else None,
        utilization_state=snap.state if snap else None,
        available_from=snap.available_from if snap else candidate.available_from,
        current_project=snap.current_project if snap else candidate.current_project,
        notice_period_days=candidate.notice_period_days,
        is_silver_medalist=bool(candidate.is_silver_medalist),
        **scored,
    )


async def generate_shortlist(db: AsyncSession, jd_id: uuid.UUID) -> list[dict]:
    """Generate a ranked shortlist for a JD across internal employees and external talent.

    Narrows internal employees and external candidates/alumni separately without an LLM,
    then scores only the narrowed pools with grounded summaries.
    """
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise ValueError(f"JD {jd_id} not found")

    parsed = jd.parsed_requirements if isinstance(jd.parsed_requirements, dict) else {}

    internal_pool = await narrow_candidates(
        db, jd, parsed, person_types={"employee"}, limit=INTERNAL_SCORING_CAP
    )
    external_pool = await narrow_candidates(
        db, jd, parsed, person_types={"candidate", "alumni"}, limit=EXTERNAL_SCORING_CAP
    )
    selected_pool = internal_pool + external_pool
    if not selected_pool:
        return []

    util_map = await get_utilization_map(db, internal_pool)

    results = []
    for candidate in selected_pool:
        snap = util_map.get(candidate.id)
        try:
            skills = await _skills_for(db, candidate.id)
            summary = await build_candidate_summary(db, candidate, utilization=snap)
            scored = await score_candidate_vs_jd(
                parsed, summary, candidate=candidate, skills=skills, utilization=snap
            )
        except Exception:
            logger.exception("Failed to score candidate %s for JD %s", candidate.id, jd_id)
            continue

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
                    matched_hard=scored["matched_hard"] or [],
                    matched_soft=scored["matched_soft"] or [],
                    missing=scored["missing"] or [],
                    strengths=scored["strengths"] or [],
                    weaknesses=scored["weaknesses"] or [],
                    status="done",
                )
            )

        results.append(_to_shortlist_item(candidate, scored, snap).model_dump())

    if selected_pool and not results:
        raise RuntimeError(
            f"Scoring failed for all {len(selected_pool)} person(s); nothing was shortlisted"
        )

    await db.commit()
    results.sort(key=lambda x: (-x["score"], str(x["candidate_id"])))
    return results


async def get_segmented_shortlist(db: AsyncSession, jd_id: uuid.UUID) -> RoleMatchResponse:
    """Return persisted JD matches split into internal employees and external talent + skills gap."""
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise ValueError(f"JD {jd_id} not found")

    rows = (
        await db.scalars(
            select(JDShortlist)
            .where(JDShortlist.jd_id == jd_id)
            .order_by(JDShortlist.score.desc().nulls_last(), JDShortlist.candidate_id.asc())
        )
    ).all()

    cand_map: dict[uuid.UUID, Candidate] = {}
    if rows:
        cands = (
            await db.scalars(
                select(Candidate).where(Candidate.id.in_([r.candidate_id for r in rows]))
            )
        ).all()
        cand_map = {c.id: c for c in cands}

    util_map = await get_utilization_map(
        db, [c for c in cand_map.values() if c.person_type == "employee"]
    )

    internal_matches: list[JDShortlistItem] = []
    external_matches: list[JDShortlistItem] = []

    for row in rows:
        c = cand_map.get(row.candidate_id)
        if c is None:
            continue
        snap = util_map.get(c.id)
        item = JDShortlistItem(
            candidate_id=c.id,
            name=c.name,
            person_type=c.person_type or "candidate",
            designation=c.designation,
            department=c.department,
            location=c.base_location or c.location,
            utilization_pct=snap.utilization_pct if snap else None,
            utilization_state=snap.state if snap else None,
            available_from=snap.available_from if snap else c.available_from,
            current_project=snap.current_project if snap else c.current_project,
            notice_period_days=c.notice_period_days,
            is_silver_medalist=bool(c.is_silver_medalist),
            score=row.score or 0,
            recommendation=row.recommendation or "weak_match",
            reasoning=row.reasoning or "",
            matched_hard=row.matched_hard or [],
            matched_soft=row.matched_soft or [],
            missing=row.missing or [],
            strengths=row.strengths or [],
            weaknesses=row.weaknesses or [],
        )
        if c.person_type == "employee":
            internal_matches.append(item)
        else:
            external_matches.append(item)

    # For internal matches, break score ties by favoring bench/rolling_off employees
    state_priority = {"bench": 0, "rolling_off": 1, "allocated": 2, "over_allocated": 3}
    internal_matches.sort(
        key=lambda m: (
            -m.score,
            state_priority.get(m.utilization_state or "allocated", 4),
            str(m.candidate_id),
        )
    )

    skills_gap = await compute_role_skills_gap(db, jd)
    return RoleMatchResponse(
        jd_id=jd.id,
        internal_matches=internal_matches,
        external_matches=external_matches,
        skills_gap=skills_gap,
        redeploy_cost_hint=jd.redeploy_cost_hint
        or "Internal redeployment: zero agency/sourcing fee and faster onboarding.",
        hire_cost_hint=jd.hire_cost_hint
        or "External hire: typical sourcing + notice-period ramp (30–60 days).",
    )
