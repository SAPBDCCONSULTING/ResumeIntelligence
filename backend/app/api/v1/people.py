import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.user import User
from app.schemas.allocation import (
    AllocationCreate,
    AllocationOut,
    AllocationUpdate,
    SkillsMapResponse,
    UtilizationBoard,
)
from app.schemas.candidate import CandidateDetail, CandidateListItem
from app.schemas.people import CSVImportResult, PersonCreateRequest, PersonUpdateRequest
from app.services.candidates import get_candidate
from app.services.people import create_person, import_people_csv, list_people, update_person
from app.services.utilization import (
    create_allocation,
    delete_allocation,
    get_skills_map,
    get_utilization_board,
    update_allocation,
)

router = APIRouter(tags=["people"])


@router.get("/people", response_model=list[CandidateListItem])
async def people_list(
    person_type: str = Query("employee", pattern="^(employee|candidate|alumni|all)$"),
    department: Optional[str] = None,
    utilization_state: Optional[str] = Query(
        None, pattern="^(bench|allocated|rolling_off|over_allocated)$"
    ),
    limit: int = Query(200, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[CandidateListItem]:
    return await list_people(
        db,
        person_type=person_type,
        department=department,
        utilization_state=utilization_state,
        limit=limit,
        offset=offset,
    )


@router.post("/people", response_model=CandidateDetail, status_code=201)
async def people_create(
    payload: PersonCreateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> CandidateDetail:
    person = await create_person(db, payload)
    detail = await get_candidate(db, person.id)
    assert detail is not None
    return detail


@router.post("/people/import", response_model=CSVImportResult)
async def people_import_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> CSVImportResult:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty CSV file")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    return await import_people_csv(db, text)


@router.get("/people/utilization", response_model=UtilizationBoard)
async def people_utilization(
    department: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> UtilizationBoard:
    return await get_utilization_board(db, department=department)


@router.get("/people/skills-map", response_model=SkillsMapResponse)
async def people_skills_map(
    department: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> SkillsMapResponse:
    return await get_skills_map(db, department=department)


@router.patch("/people/{person_id}", response_model=CandidateDetail)
async def people_update(
    person_id: uuid.UUID,
    payload: PersonUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> CandidateDetail:
    try:
        await update_person(db, person_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    detail = await get_candidate(db, person_id)
    assert detail is not None
    return detail


@router.post("/people/{person_id}/allocations", response_model=AllocationOut, status_code=201)
async def add_allocation(
    person_id: uuid.UUID,
    payload: AllocationCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> AllocationOut:
    try:
        alloc = await create_allocation(db, person_id, payload)
    except ValueError as exc:
        msg = str(exc)
        raise HTTPException(status_code=404 if "not found" in msg.lower() else 400, detail=msg) from exc
    return AllocationOut.model_validate(alloc)


@router.patch("/allocations/{allocation_id}", response_model=AllocationOut)
async def edit_allocation(
    allocation_id: uuid.UUID,
    payload: AllocationUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> AllocationOut:
    try:
        alloc = await update_allocation(db, allocation_id, payload)
    except ValueError as exc:
        msg = str(exc)
        raise HTTPException(status_code=404 if "not found" in msg.lower() else 400, detail=msg) from exc
    return AllocationOut.model_validate(alloc)


@router.delete("/allocations/{allocation_id}")
async def remove_allocation(
    allocation_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> dict:
    try:
        await delete_allocation(db, allocation_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted"}
