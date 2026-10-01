from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.candidate import Candidate
from app.models.enrichment import EnrichmentEvent
from app.models.merge import MergeSuggestion
from app.models.resume import Resume
from app.models.user import User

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
        select(func.count()).select_from(Candidate).where(Candidate.is_archived.is_(False))
    )
    noticed = await db.scalar(
        select(func.count())
        .select_from(Candidate)
        .where(Candidate.is_archived.is_(False), Candidate.notice_period_days.is_not(None))
    )
    coverage = round((noticed or 0) / total_candidates * 100, 1) if total_candidates else 0.0

    return {
        "resumes": total_resumes or 0,
        "parsed": parsed or 0,
        "candidates": total_candidates or 0,
        "duplicates_pending": dup_pending or 0,
        "enrichment_coverage": coverage,
    }
