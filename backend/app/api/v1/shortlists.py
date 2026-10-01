import csv
import io
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.user import User
from app.schemas.shortlist import AddCandidateRequest, ShortlistCreate, ShortlistDetail, ShortlistOut
from app.services.shortlist import add_candidate, create_shortlist, get_shortlist, list_shortlists

router = APIRouter(prefix="/shortlists", tags=["shortlists"])


@router.get("", response_model=list[ShortlistOut])
async def shortlists_list(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[ShortlistOut]:
    return await list_shortlists(db)


@router.post("", response_model=ShortlistOut)
async def shortlists_create(
    payload: ShortlistCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_active_user),
) -> ShortlistOut:
    sl = await create_shortlist(db, payload.name, user.id, payload.candidate_ids)
    return ShortlistOut(id=sl.id, name=sl.name, created_at=sl.created_at, count=len(payload.candidate_ids))


@router.get("/{shortlist_id}", response_model=ShortlistDetail)
async def shortlist_detail(
    shortlist_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> ShortlistDetail:
    detail = await get_shortlist(db, shortlist_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Shortlist not found")
    return detail


@router.post("/{shortlist_id}/candidates")
async def shortlist_add(
    shortlist_id: uuid.UUID,
    payload: AddCandidateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    await add_candidate(db, shortlist_id, payload.candidate_id, payload.note, payload.rating)
    return {"status": "added"}


@router.get("/{shortlist_id}/export")
async def shortlist_export(
    shortlist_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> Response:
    detail = await get_shortlist(db, shortlist_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Shortlist not found")

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Name", "Location", "Experience", "Notice(days)", "Skills", "Note", "Rating"])
    for c in detail.candidates:
        w.writerow(
            [
                c.name or "",
                c.location or "",
                c.total_experience_years or "",
                c.notice_period_days or "",
                "; ".join(c.skills),
                c.note or "",
                c.rating or "",
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=shortlist-{shortlist_id}.csv"},
    )
