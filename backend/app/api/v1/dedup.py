import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.user import User
from app.schemas.merge import MergeSuggestionOut
from app.services.dedup import accept_merge, list_suggestions, reject_merge

router = APIRouter(prefix="/dedup", tags=["dedup"])


@router.get("/suggestions", response_model=list[MergeSuggestionOut])
async def suggestions(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[MergeSuggestionOut]:
    return await list_suggestions(db)


@router.post("/{suggestion_id}/accept")
async def accept(
    suggestion_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_active_user),
) -> dict:
    try:
        await accept_merge(db, suggestion_id, user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "accepted"}


@router.post("/{suggestion_id}/reject")
async def reject(
    suggestion_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_active_user),
) -> dict:
    try:
        await reject_merge(db, suggestion_id, user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "rejected"}
