import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.resume import Education, Resume, WorkExperience
from app.models.skill import ResumeSkill, Skill
from app.schemas.candidate import (
    CandidateDetail,
    CandidateListItem,
    EducationDetail,
    ExperienceDetail,
    SkillDetail,
)


async def list_candidates(
    db: AsyncSession, limit: int = 50, offset: int = 0
) -> list[CandidateListItem]:
    candidates = (
        await db.scalars(
            select(Candidate)
            .where(Candidate.is_archived.is_(False))
            .order_by(Candidate.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()

    items: list[CandidateListItem] = []
    for c in candidates:
        items.append(
            CandidateListItem(
                id=c.id,
                name=c.name,
                location=c.location,
                total_experience_years=c.total_experience_years,
                notice_period_days=c.notice_period_days,
                notice_period_source=c.notice_period_source,
                skills=await _skill_names(db, c.id),
            )
        )
    return items


async def get_candidate(
    db: AsyncSession, candidate_id: uuid.UUID
) -> CandidateDetail | None:
    c = await db.get(Candidate, candidate_id)
    if c is None:
        return None

    resume = await db.scalar(
        select(Resume).where(Resume.candidate_id == c.id, Resume.is_canonical.is_(True))
    )

    skills: list[SkillDetail] = []
    experiences: list[ExperienceDetail] = []
    educations: list[EducationDetail] = []

    if resume is not None:
        skill_rows = (
            await db.execute(
                select(Skill.name, ResumeSkill.context, ResumeSkill.years)
                .join(ResumeSkill, ResumeSkill.skill_id == Skill.id)
                .where(ResumeSkill.resume_id == resume.id)
            )
        ).all()
        skills = [SkillDetail(name=n, context=ctx, years=y) for n, ctx, y in skill_rows]

        exp_rows = (
            await db.scalars(
                select(WorkExperience)
                .where(WorkExperience.resume_id == resume.id)
                .order_by(WorkExperience.start_date)
            )
        ).all()
        experiences = [
            ExperienceDetail(
                title=e.title,
                company=e.company,
                company_type=e.company_type,
                location=e.location,
                start_date=e.start_date.isoformat() if e.start_date else None,
                end_date=e.end_date.isoformat() if e.end_date else None,
                is_current=e.is_current,
                description=e.description,
            )
            for e in exp_rows
        ]

        edu_rows = (
            await db.scalars(select(Education).where(Education.resume_id == resume.id))
        ).all()
        educations = [
            EducationDetail(degree=e.degree, institute=e.institute, year=e.year_of_passing)
            for e in edu_rows
        ]

    return CandidateDetail(
        id=c.id,
        name=c.name,
        location=c.location,
        canonical_email=c.canonical_email,
        canonical_phone=c.canonical_phone,
        current_ctc=c.current_ctc,
        expected_ctc=c.expected_ctc,
        notice_period_days=c.notice_period_days,
        notice_period_source=c.notice_period_source,
        total_experience_years=c.total_experience_years,
        skills=skills,
        experiences=experiences,
        educations=educations,
        resume_text=resume.raw_text if resume else None,
        resume_source=resume.source if resume else None,
        resume_filename=resume.original_filename if resume else None,
        resume_id=resume.id if resume else None,
        resume_has_file=bool(resume and resume.storage_key),
    )


async def _skill_names(db: AsyncSession, candidate_id: uuid.UUID) -> list[str]:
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
