import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.candidate import Candidate
from app.models.resume import Resume
from app.models.user import User
from app.schemas.candidate import (
    CandidateDetail,
    CandidateListItem,
    HireCandidateRequest,
    PipelineStageUpdate,
)
from app.services.candidates import get_candidate, list_candidates
from app.services.storage import get_storage

router = APIRouter(prefix="/candidates", tags=["candidates"])

VALID_STAGES = {"sourced", "screened", "interviewed", "offered", "joined", "rejected"}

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
    person_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[CandidateListItem]:
    return await list_candidates(db, limit, offset, person_type=person_type)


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


@router.patch("/{candidate_id}/stage", response_model=CandidateDetail)
async def candidate_stage_update(
    candidate_id: uuid.UUID,
    payload: PipelineStageUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> CandidateDetail:
    stage = payload.pipeline_stage.strip().lower()
    if stage not in VALID_STAGES:
        raise HTTPException(status_code=400, detail=f"Invalid stage: {stage}")
    candidate = await db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    candidate.pipeline_stage = stage
    if stage == "rejected":
        candidate.is_archived = True
    elif candidate.is_archived:
        candidate.is_archived = False
    await db.commit()
    detail = await get_candidate(db, candidate_id)
    assert detail is not None
    return detail


@router.post("/{candidate_id}/hire", response_model=CandidateDetail)
async def candidate_promote_to_employee(
    candidate_id: uuid.UUID,
    payload: HireCandidateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> CandidateDetail:
    candidate = await db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")

    candidate.person_type = "employee"
    candidate.pipeline_stage = "joined"
    candidate.is_archived = False
    if payload.employee_code:
        candidate.employee_code = payload.employee_code.strip()
    if payload.designation:
        candidate.designation = payload.designation.strip()
    if payload.department:
        candidate.department = payload.department.strip()
    if payload.base_location:
        candidate.base_location = payload.base_location.strip()
        candidate.location = candidate.location or candidate.base_location
    candidate.joining_date = payload.joining_date or candidate.joining_date or date.today()
    candidate.capacity_fte = payload.capacity_fte

    await db.commit()
    detail = await get_candidate(db, candidate_id)
    assert detail is not None
    return detail


@router.post("/{candidate_id}/reject")
async def candidate_reject(
    candidate_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    candidate = await db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    candidate.pipeline_stage = "rejected"
    candidate.is_archived = True
    await db.commit()
    return {"status": "rejected"}
