from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.resume import Resume
from app.services.storage import get_storage
from app.workers.queue import enqueue_parse


async def create_ingestion(
    db: AsyncSession,
    filename: str,
    content: bytes,
    source: str,
    person_type: str = "candidate",
    designation: Optional[str] = None,
    department: Optional[str] = None,
    employee_code: Optional[str] = None,
) -> Resume:
    storage = get_storage()
    storage_key = storage.save(filename, content)

    candidate = Candidate(
        person_type=person_type,
        pipeline_stage="joined" if person_type == "employee" else "sourced",
        designation=designation,
        department=department,
        employee_code=employee_code,
    )
    db.add(candidate)
    await db.flush()

    resume = Resume(
        candidate_id=candidate.id,
        source=source,
        original_filename=filename,
        storage_key=storage_key,
        parse_status="pending",
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)

    await enqueue_parse(str(resume.id))
    return resume


async def create_text_ingestion(
    db: AsyncSession,
    text: str,
    source: str,
    person_type: str = "candidate",
    designation: Optional[str] = None,
    department: Optional[str] = None,
    employee_code: Optional[str] = None,
) -> Resume:
    candidate = Candidate(
        person_type=person_type,
        pipeline_stage="joined" if person_type == "employee" else "sourced",
        designation=designation,
        department=department,
        employee_code=employee_code,
    )
    db.add(candidate)
    await db.flush()

    resume = Resume(
        candidate_id=candidate.id,
        source=source,
        original_filename=None,
        storage_key=None,
        raw_text=text,
        parse_status="pending",
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)

    await enqueue_parse(str(resume.id))
    return resume
