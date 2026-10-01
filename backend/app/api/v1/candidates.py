import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.candidate import Candidate
from app.models.resume import Resume
from app.models.user import User
from app.schemas.candidate import CandidateDetail, CandidateListItem
from app.services.candidates import get_candidate, list_candidates
from app.services.storage import get_storage

router = APIRouter(prefix="/candidates", tags=["candidates"])

_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
}


def _media_type(filename: str) -> str:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    return _MEDIA_TYPES.get(f".{ext}", "application/octet-stream")


@router.get("", response_model=list[CandidateListItem])
async def candidates_list(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[CandidateListItem]:
    return await list_candidates(db, limit, offset)


@router.get("/{candidate_id}", response_model=CandidateDetail)
async def candidate_detail(
    candidate_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> CandidateDetail:
    detail = await get_candidate(db, candidate_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return detail


@router.get("/{candidate_id}/file")
async def candidate_file(
    candidate_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> FileResponse:
    resume = await db.scalar(
        select(Resume).where(Resume.candidate_id == candidate_id, Resume.is_canonical.is_(True))
    )
    if resume is None or not resume.storage_key:
        raise HTTPException(status_code=404, detail="No file for this candidate")

    path = get_storage().path(resume.storage_key)
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found")

    filename = resume.original_filename or "resume"
    return FileResponse(path, media_type=_media_type(filename), filename=filename)


@router.post("/{candidate_id}/reject")
async def candidate_reject(
    candidate_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    candidate = await db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    candidate.is_archived = True
    await db.commit()
    return {"status": "rejected"}

