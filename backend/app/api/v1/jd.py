import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.candidate import Candidate
from app.models.jd import JDShortlist, JobDescription
from app.models.user import User
from app.schemas.jd import JDCreateRequest, JDOut, JDShortlistItem
from app.services.jd import generate_shortlist, parse_jd

router = APIRouter(prefix="/jd", tags=["jd"])


def _jd_out(jd: JobDescription) -> JDOut:
    return JDOut(
        id=jd.id,
        title=jd.title,
        description=jd.description,
        parsed_requirements=jd.parsed_requirements or {},
        created_at=jd.created_at,
    )


@router.post("", response_model=JDOut)
async def create_jd(
    payload: JDCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_active_user),
) -> JDOut:
    """Paste a JD -> extract structured hard/soft requirements with the LLM."""
    try:
        parsed = await parse_jd(payload.text)
    except Exception as exc:  # LLM/JSON failures should not be a bare 500
        raise HTTPException(status_code=502, detail=f"Failed to parse job description: {exc}") from exc

    jd = JobDescription(
        title=parsed.get("title") or "Untitled Job",
        description=payload.text,
        parsed_requirements=parsed,
        created_by=user.id,
    )
    db.add(jd)
    await db.commit()
    await db.refresh(jd)
    return _jd_out(jd)


@router.get("", response_model=list[JDOut])
async def list_jds(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[JDOut]:
    jds = (await db.scalars(select(JobDescription).order_by(JobDescription.created_at.desc()))).all()
    return [_jd_out(jd) for jd in jds]


@router.get("/{jd_id}", response_model=JDOut)
async def get_jd(
    jd_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> JDOut:
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="JD not found")
    return _jd_out(jd)


@router.post("/{jd_id}/shortlist", response_model=list[JDShortlistItem])
async def build_shortlist(
    jd_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[JDShortlistItem]:
    """Hybrid retrieval -> narrowed pool -> grounded scoring -> persisted shortlist."""
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="JD not found")
    try:
        results = await generate_shortlist(db, jd_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Shortlist generation failed: {exc}") from exc
    return [JDShortlistItem(**r) for r in results]


@router.get("/{jd_id}/shortlist", response_model=list[JDShortlistItem])
async def read_shortlist(
    jd_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[JDShortlistItem]:
    """Previously generated (and persisted) shortlist for a JD."""
    if await db.get(JobDescription, jd_id) is None:
        raise HTTPException(status_code=404, detail="JD not found")

    rows = (
        await db.scalars(
            select(JDShortlist)
            .where(JDShortlist.jd_id == jd_id)
            .order_by(JDShortlist.score.desc().nulls_last(), JDShortlist.candidate_id.asc())
        )
    ).all()

    names: dict[uuid.UUID, str | None] = {}
    if rows:
        candidates = (
            await db.scalars(
                select(Candidate).where(Candidate.id.in_([r.candidate_id for r in rows]))
            )
        ).all()
        names = {c.id: c.name for c in candidates}

    return [
        JDShortlistItem(
            candidate_id=row.candidate_id,
            name=names.get(row.candidate_id),
            score=row.score or 0,
            recommendation=row.recommendation or "weak_match",
            reasoning=row.reasoning or "",
            matched_hard=row.matched_hard or [],
            matched_soft=row.matched_soft or [],
            missing=row.missing or [],
            strengths=row.strengths or [],
            weaknesses=row.weaknesses or [],
        )
        for row in rows
    ]
