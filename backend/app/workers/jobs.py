import logging
import uuid
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.candidate import Candidate
from app.models.resume import Education, Resume, WorkExperience
from app.models.skill import ResumeSkill, Skill
from app.schemas.resume import ParsedResume
from app.services.ocr import extract_text
from app.services.parsing import parse_resume_text
from app.services.skill_normalize import normalize_skill
from app.services.storage import get_storage
from app.services.dedup import run_dedup
from app.services.vector_store import index_resume

logger = logging.getLogger(__name__)


async def parse_resume(ctx: dict, resume_id: str) -> None:
    async with AsyncSessionLocal() as db:
        resume = await db.get(Resume, uuid.UUID(resume_id))
        if resume is None:
            return

        resume.parse_status = "parsing"
        await db.commit()

        try:
            if resume.raw_text:
                text = resume.raw_text
            else:
                storage = get_storage()
                text = extract_text(
                    storage.path(resume.storage_key or ""), resume.original_filename or ""
                )
            resume.raw_text = text

            parsed = await parse_resume_text(text)
            resume.parsed_json = parsed.model_dump()
            resume.parse_status = "done"
            resume.parse_confidence = _confidence(parsed)

            await _upsert_skills(db, resume.id, parsed)
            await _upsert_experience(db, resume.id, parsed)
            await _upsert_education(db, resume.id, parsed)
            await _update_candidate(db, resume.candidate_id, parsed)

            await db.commit()

            # Post-parse steps (best-effort; failures must not flip parse to "failed")
            try:
                await run_dedup(db, resume.candidate_id)
            except Exception:
                logger.exception("dedup failed for resume %s", resume.id)

            try:
                cand = await db.get(Candidate, resume.candidate_id)
                ptype = cand.person_type if cand else "candidate"
                await index_resume(str(resume.id), str(resume.candidate_id), text, person_type=ptype)
            except Exception:
                logger.exception("indexing failed for resume %s", resume.id)
        except Exception:
            resume.parse_status = "failed"
            await db.commit()
            raise


def _confidence(parsed: ParsedResume) -> float:
    score = 0
    if parsed.identity.name:
        score += 1
    if parsed.identity.emails or parsed.identity.phones:
        score += 1
    if parsed.skills:
        score += 1
    if parsed.experience:
        score += 1
    return round(score / 4, 2)


async def _get_or_create_skill_id(db: AsyncSession, name: str) -> uuid.UUID | None:
    # Race-safe get-or-create: atomically insert, fall back to select on conflict.
    stmt = (
        pg_insert(Skill)
        .values(id=uuid.uuid4(), name=name)
        .on_conflict_do_nothing(index_elements=["name"])
        .returning(Skill.id)
    )
    skill_id = await db.scalar(stmt)
    if skill_id is None:
        skill_id = await db.scalar(select(Skill.id).where(Skill.name == name))
    return skill_id


async def _upsert_skills(db: AsyncSession, resume_id: uuid.UUID, parsed: ParsedResume) -> None:
    seen: set[str] = set()
    for item in parsed.skills:
        name = normalize_skill(item.name)
        if not name or name in seen:
            continue
        seen.add(name)
        skill_id = await _get_or_create_skill_id(db, name)
        if skill_id is None:
            continue
        db.add(
            ResumeSkill(
                resume_id=resume_id,
                skill_id=skill_id,
                context=item.context or "claimed",
                years=int(item.years) if item.years else None,
            )
        )


async def _upsert_experience(db: AsyncSession, resume_id: uuid.UUID, parsed: ParsedResume) -> None:
    for item in parsed.experience:
        db.add(
            WorkExperience(
                resume_id=resume_id,
                title=item.title,
                company=item.company,
                company_type=item.company_type,
                location=item.location,
                start_date=_parse_date(item.start_date),
                end_date=_parse_date(item.end_date),
                is_current=item.is_current,
                description=item.description,
            )
        )


async def _upsert_education(db: AsyncSession, resume_id: uuid.UUID, parsed: ParsedResume) -> None:
    for item in parsed.education:
        db.add(
            Education(
                resume_id=resume_id,
                degree=item.degree,
                institute=item.institute,
                year_of_passing=item.year,
            )
        )


async def _update_candidate(
    db: AsyncSession, candidate_id: uuid.UUID, parsed: ParsedResume
) -> None:
    candidate = await db.get(Candidate, candidate_id)
    if candidate is None:
        return
    ident = parsed.identity
    if ident.name and not candidate.name:
        candidate.name = ident.name
    if ident.emails and not candidate.canonical_email:
        candidate.canonical_email = ident.emails[0]
    if ident.phones and not candidate.canonical_phone:
        candidate.canonical_phone = ident.phones[0]
    if ident.location and not candidate.location:
        candidate.location = ident.location

    total = _compute_total_experience(parsed.experience)
    if total is not None:
        candidate.total_experience_years = total


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    v = value.strip().lower()
    if v in {"present", "current", "now", ""}:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    return None


def _compute_total_experience(experiences) -> float | None:
    total_days = 0
    has_any = False
    for e in experiences:
        start = _parse_date(e.start_date)
        if start is None:
            continue
        end = date.today() if e.is_current else _parse_date(e.end_date)
        if end is None or end <= start:
            continue
        has_any = True
        total_days += (end - start).days
    if not has_any:
        return None
    return round(total_days / 365.25, 1)
