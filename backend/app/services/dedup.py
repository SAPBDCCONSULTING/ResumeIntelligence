import re
import uuid
from datetime import datetime, timezone

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.merge import MergeLog, MergeSuggestion
from app.models.resume import Resume
from app.models.skill import ResumeSkill, Skill
from app.schemas.merge import DedupCandidateSummary, MergeSuggestionOut


def _norm_email(e: str | None) -> str:
    return (e or "").strip().lower()


def _norm_phone(p: str | None) -> str:
    digits = re.sub(r"\D", "", p or "")
    if digits.startswith("91") and len(digits) > 10:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) > 10:
        digits = digits[1:]
    return digits


def _name_sim(a: str | None, b: str | None) -> float:
    if not a or not b:
        return 0.0
    return fuzz.token_sort_ratio(a.lower(), b.lower()) / 100.0


def _jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


async def _candidate_skills(db: AsyncSession, candidate_id: uuid.UUID) -> list[str]:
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


def _similarity(
    a: Candidate, b: Candidate, a_skills: list[str], b_skills: list[str]
) -> tuple[bool, float, list[str]]:
    email_match = (
        bool(a.canonical_email and b.canonical_email)
        and _norm_email(a.canonical_email) == _norm_email(b.canonical_email)
    )
    phone_match = (
        bool(a.canonical_phone and b.canonical_phone)
        and _norm_phone(a.canonical_phone) == _norm_phone(b.canonical_phone)
    )
    name_sim = _name_sim(a.name, b.name)
    skill_overlap = _jaccard(a_skills, b_skills)

    reasons: list[str] = []
    if email_match:
        reasons.append("email")
    if phone_match:
        reasons.append("phone")
    if name_sim >= 0.85:
        reasons.append("name")
    if skill_overlap >= 0.4:
        reasons.append("skills")

    if email_match or phone_match:
        confidence = (0.9 if (email_match and phone_match) else 0.72) + 0.05 * name_sim
        should_create = True
    elif name_sim >= 0.85 and skill_overlap >= 0.4:
        confidence = 0.55 + 0.25 * name_sim + 0.15 * skill_overlap
        should_create = True
    else:
        confidence = 0.0
        should_create = False

    return should_create, round(min(1.0, confidence), 2), reasons


async def run_dedup(db: AsyncSession, candidate_id: uuid.UUID) -> list[MergeSuggestion]:
    candidate = await db.get(Candidate, candidate_id)
    if candidate is None:
        return []

    others = (
        await db.scalars(
            select(Candidate).where(
                Candidate.id != candidate_id, Candidate.is_archived.is_(False)
            )
        )
    ).all()

    a_skills = await _candidate_skills(db, candidate_id)
    created: list[MergeSuggestion] = []

    for other in others:
        other_skills = await _candidate_skills(db, other.id)
        should_create, confidence, reasons = _similarity(
            candidate, other, a_skills, other_skills
        )
        if not should_create:
            continue

        ca, cb = sorted((candidate.id, other.id))
        existing = await db.scalar(
            select(MergeSuggestion).where(
                MergeSuggestion.candidate_a_id == ca,
                MergeSuggestion.candidate_b_id == cb,
                MergeSuggestion.status == "open",
            )
        )
        if existing is None:
            sug = MergeSuggestion(
                candidate_a_id=ca,
                candidate_b_id=cb,
                confidence=confidence,
                reason={"matched": reasons},
                status="open",
            )
            db.add(sug)
            created.append(sug)

    await db.commit()
    return created


async def list_suggestions(db: AsyncSession) -> list[MergeSuggestionOut]:
    sugs = (
        await db.scalars(
            select(MergeSuggestion)
            .where(MergeSuggestion.status == "open")
            .order_by(MergeSuggestion.confidence.desc())
        )
    ).all()

    out: list[MergeSuggestionOut] = []
    for sug in sugs:
        a = await db.get(Candidate, sug.candidate_a_id)
        b = await db.get(Candidate, sug.candidate_b_id)
        if a is None or b is None:
            continue
        out.append(
            MergeSuggestionOut(
                id=sug.id,
                confidence=sug.confidence,
                reasons=(sug.reason or {}).get("matched", []),
                status=sug.status,
                candidate_a=await _summary(db, a),
                candidate_b=await _summary(db, b),
            )
        )
    return out


async def _summary(db: AsyncSession, c: Candidate) -> DedupCandidateSummary:
    return DedupCandidateSummary(
        id=c.id,
        name=c.name,
        location=c.location,
        email=c.canonical_email,
        phone=c.canonical_phone,
        skills=await _candidate_skills(db, c.id),
    )


async def _count_resumes(db: AsyncSession, candidate_id: uuid.UUID) -> int:
    rows = (await db.scalars(select(Resume).where(Resume.candidate_id == candidate_id))).all()
    return len(rows)


async def accept_merge(db: AsyncSession, suggestion_id: uuid.UUID, user_id: uuid.UUID) -> None:
    sug = await db.get(MergeSuggestion, suggestion_id)
    if sug is None or sug.status != "open":
        raise ValueError("Suggestion is not open")

    a = await db.get(Candidate, sug.candidate_a_id)
    b = await db.get(Candidate, sug.candidate_b_id)
    if a is None or b is None:
        raise ValueError("Candidate missing")

    keep, remove = (b, a) if (await _count_resumes(db, b.id) >= await _count_resumes(db, a.id)) else (a, b)

    resumes = (await db.scalars(select(Resume).where(Resume.candidate_id == remove.id))).all()
    for r in resumes:
        r.candidate_id = keep.id
        r.is_canonical = False

    canonical = await db.scalar(
        select(Resume).where(Resume.candidate_id == keep.id, Resume.is_canonical.is_(True))
    )
    if canonical is None and resumes:
        resumes[0].is_canonical = True

    for field in (
        "canonical_email",
        "canonical_phone",
        "name",
        "location",
        "current_ctc",
        "expected_ctc",
        "notice_period_days",
        "notice_period_source",
        "total_experience_years",
    ):
        if getattr(keep, field) in (None, "") and getattr(remove, field) not in (None, ""):
            setattr(keep, field, getattr(remove, field))

    remove.is_archived = True
    now = datetime.now(timezone.utc)
    db.add(MergeLog(from_candidate_id=remove.id, to_candidate_id=keep.id, confirmed_by=user_id, merged_at=now))
    sug.status = "accepted"
    sug.reviewed_by = user_id
    sug.reviewed_at = now
    await db.commit()


async def reject_merge(db: AsyncSession, suggestion_id: uuid.UUID, user_id: uuid.UUID) -> None:
    sug = await db.get(MergeSuggestion, suggestion_id)
    if sug is None or sug.status != "open":
        raise ValueError("Suggestion is not open")
    sug.status = "rejected"
    sug.reviewed_by = user_id
    sug.reviewed_at = datetime.now(timezone.utc)
    await db.commit()

