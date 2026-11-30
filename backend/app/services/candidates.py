import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allocation import Allocation
from app.models.candidate import Candidate
from app.models.resume import Education, Resume, WorkExperience
from app.models.skill import ResumeSkill, Skill
from app.schemas.allocation import AllocationOut
from app.schemas.candidate import (
    CandidateDetail,
    CandidateListItem,
    EducationDetail,
    ExperienceDetail,
    SkillDetail,
)
from app.services.utilization import compute_utilization, get_utilization_map


async def list_candidates(
    db: AsyncSession,
    limit: int = 50,
    offset: int = 0,
    person_type: str | None = None,
) -> list[CandidateListItem]:
    conds = [Candidate.is_archived.is_(False)]
    if person_type:
        conds.append(Candidate.person_type == person_type)

    candidates = (
        await db.scalars(
            select(Candidate)
            .where(*conds)
            .order_by(Candidate.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()

    util_map = await get_utilization_map(
        db, [c for c in candidates if c.person_type == "employee"]
    )

    items: list[CandidateListItem] = []
    for c in candidates:
        snap = util_map.get(c.id)
        items.append(
            CandidateListItem(
                id=c.id,
                name=c.name,
                location=c.base_location or c.location,
                total_experience_years=c.total_experience_years,
                notice_period_days=c.notice_period_days,
                notice_period_source=c.notice_period_source,
                skills=await _skill_names(db, c.id),
                person_type=c.person_type,
                pipeline_stage=c.pipeline_stage,
                is_silver_medalist=c.is_silver_medalist,
                available_from=snap.available_from if snap else c.available_from,
                employee_code=c.employee_code,
                designation=c.designation,
                department=c.department,
                capacity_fte=float(c.capacity_fte) if c.capacity_fte is not None else 1.0,
                current_project=snap.current_project if snap else c.current_project,
                utilization_pct=snap.utilization_pct if snap else None,
                utilization_state=snap.state if snap else None,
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

    alloc_rows = (
        await db.scalars(
            select(Allocation)
            .where(Allocation.person_id == c.id)
            .order_by(Allocation.start_date.desc())
        )
    ).all()

    snap = None
    if c.person_type == "employee" or alloc_rows:
        snap = compute_utilization(
            alloc_rows,
            capacity_fte=float(c.capacity_fte) if c.capacity_fte is not None else 1.0,
            fallback_project=c.current_project,
            fallback_available_from=c.available_from,
        )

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
        person_type=c.person_type,
        pipeline_stage=c.pipeline_stage,
        is_silver_medalist=c.is_silver_medalist,
        available_from=snap.available_from if snap else c.available_from,
        employee_code=c.employee_code,
        designation=c.designation,
        department=c.department,
        manager_id=c.manager_id,
        joining_date=c.joining_date,
        capacity_fte=float(c.capacity_fte) if c.capacity_fte is not None else 1.0,
        base_location=c.base_location,
        current_project=snap.current_project if snap else c.current_project,
        utilization_pct=snap.utilization_pct if snap else None,
        utilization_state=snap.state if snap else None,
        rolling_off_date=snap.rolling_off_date if snap else None,
        allocations=[AllocationOut.model_validate(a) for a in alloc_rows],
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
