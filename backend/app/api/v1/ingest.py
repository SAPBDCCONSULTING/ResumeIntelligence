import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.resume import Resume
from app.models.user import User
from app.schemas.resume import IngestTextRequest, ResumeOut
from app.services.ingestion import create_ingestion, create_text_ingestion

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("", status_code=202, response_model=ResumeOut)
async def ingest_file(
    file: UploadFile = File(...),
    source: str = "upload",
    person_type: Literal["candidate", "employee", "alumni"] = Query("candidate"),
    designation: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    employee_code: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> Resume:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")
    return await create_ingestion(
        db,
        file.filename or "resume",
        content,
        source,
        person_type=person_type,
        designation=designation,
        department=department,
        employee_code=employee_code,
    )


@router.post("/bulk", status_code=202)
async def ingest_bulk(
    files: list[UploadFile] = File(...),
    source: str = "upload",
    person_type: Literal["candidate", "employee", "alumni"] = Query("candidate"),
    department: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    results = []
    for file in files:
        content = await file.read()
        if not content:
            continue
        resume = await create_ingestion(
            db,
            file.filename or "resume",
            content,
            source,
            person_type=person_type,
            department=department,
        )
        results.append({"resume_id": str(resume.id), "filename": file.filename})
    return {"results": results}


@router.post("/text", status_code=202, response_model=ResumeOut)
async def ingest_text(
    payload: IngestTextRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> Resume:
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Empty text")
    return await create_text_ingestion(
        db,
        payload.text.strip(),
        payload.source,
        person_type=payload.person_type,
        designation=payload.designation,
        department=payload.department,
        employee_code=payload.employee_code,
    )


@router.get("/{resume_id}", response_model=ResumeOut)
async def ingest_status(
    resume_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> Resume:
    resume = await db.get(Resume, resume_id)
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume
