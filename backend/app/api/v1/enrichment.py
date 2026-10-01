import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.user import User
from app.schemas.enrichment import EnrichmentCandidate, NudgeRequest, ReplyRequest
from app.services.enrichment import apply_reply, list_pending, send_nudge

router = APIRouter(prefix="/enrichment", tags=["enrichment"])


@router.get("/pending", response_model=list[EnrichmentCandidate])
async def pending(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[EnrichmentCandidate]:
    return await list_pending(db)


@router.post("/{candidate_id}/nudge")
async def nudge(
    candidate_id: uuid.UUID,
    payload: NudgeRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    try:
        await send_nudge(db, candidate_id, payload.channel)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"status": "sent"}


@router.post("/{candidate_id}/reply")
async def reply(
    candidate_id: uuid.UUID,
    payload: ReplyRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    try:
        await apply_reply(db, candidate_id, payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "saved"}
