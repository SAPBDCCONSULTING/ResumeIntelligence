from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.candidate import Candidate
from app.models.jd import JobDescription
from app.models.merge import MergeSuggestion
from app.models.resume import Resume
from app.models.user import User
from app.services.jd import required_skills
from app.services.skill_normalize import normalize_skill
from app.services.utilization import get_skills_map, get_utilization_board

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
async def stats(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    total_resumes = await db.scalar(select(func.count()).select_from(Resume))
    parsed = await db.scalar(
        select(func.count()).select_from(Resume).where(Resume.parse_status == "done")
    )
    dup_pending = await db.scalar(
        select(func.count()).select_from(MergeSuggestion).where(MergeSuggestion.status == "open")
    )
    total_candidates = await db.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(Candidate.is_archived.is_(False), Candidate.person_type == "candidate")
    )
    total_alumni = await db.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(Candidate.is_archived.is_(False), Candidate.person_type == "alumni")
    )
    noticed = await db.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(
            Candidate.is_archived.is_(False),
            Candidate.person_type == "candidate",
            Candidate.notice_period_days.is_not(None),
        )
    )
    coverage = round((noticed or 0) / total_candidates * 100, 1) if total_candidates else 0.0

    # Talent Platform metrics
    board = await get_utilization_board(db)
    open_jds = (
        await db.scalars(select(JobDescription).where(JobDescription.status == "open"))
    ).all()

    skills_map = await get_skills_map(db)
    internal_skill_set = {normalize_skill(s.skill) for s in skills_map.skills if s.total_people > 0}
    all_required: list[str] = []
    for jd in open_jds:
        parsed_req = jd.parsed_requirements if isinstance(jd.parsed_requirements, dict) else {}
        all_required.extend(required_skills(parsed_req))
    unique_req = {s for s in all_required if s}
    skills_coverage_pct = (
        round(sum(1 for s in unique_req if s in internal_skill_set) / len(unique_req) * 100, 1)
        if unique_req
        else 100.0
    )

    freeing_soon = sorted(
        board.rolling_off,
        key=lambda p: p.rolling_off_date.isoformat() if p.rolling_off_date else "9999-12-31",
    )[:6]

    return {
        "resumes": total_resumes or 0,
        "parsed": parsed or 0,
        "candidates": total_candidates or 0,
        "alumni": total_alumni or 0,
        "duplicates_pending": dup_pending or 0,
        "enrichment_coverage": coverage,
        "employees": board.summary.get("total_employees", 0),
        "bench_count": board.summary.get("bench", 0),
        "allocated_count": board.summary.get("allocated", 0),
        "rolling_off_count": board.summary.get("rolling_off", 0),
        "over_allocated_count": board.summary.get("over_allocated", 0),
        "avg_utilization_pct": board.summary.get("avg_utilization_pct", 0.0),
        "open_roles": len(open_jds),
        "skills_coverage_pct": skills_coverage_pct,
        "freeing_up_soon": [
            {
                "id": str(p.id),
                "name": p.name,
                "designation": p.designation,
                "department": p.department,
                "current_project": p.current_project,
                "utilization_pct": p.utilization_pct,
                "rolling_off_date": p.rolling_off_date.isoformat() if p.rolling_off_date else None,
                "available_from": p.available_from.isoformat() if p.available_from else None,
            }
            for p in freeing_soon
        ],
    }
