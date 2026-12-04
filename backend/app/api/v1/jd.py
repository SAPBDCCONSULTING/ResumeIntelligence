import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.models.jd import JobDescription
from app.models.user import User
from app.schemas.jd import (
    JDCreateRequest,
    JDOut,
    JDShortlistItem,
    RoleMatchResponse,
    RoleSkillsGapResponse,
    RoleUpdateRequest,
)
from app.services.jd import (
    compute_role_skills_gap,
    generate_shortlist,
    get_segmented_shortlist,
    parse_jd,
)

router = APIRouter(prefix="/jd", tags=["jd"])
roles_router = APIRouter(prefix="/roles", tags=["roles"])


def _jd_out(jd: JobDescription) -> JDOut:
    return JDOut(
        id=jd.id,
        title=jd.title,
        description=jd.description,
        parsed_requirements=jd.parsed_requirements or {},
        department=jd.department,
        status=jd.status,
        target_start_date=jd.target_start_date,
        redeploy_cost_hint=jd.redeploy_cost_hint,
        hire_cost_hint=jd.hire_cost_hint,
        created_at=jd.created_at,
    )


async def _create_role(
    payload: JDCreateRequest,
    db: AsyncSession,
    user: User,
) -> JDOut:
    try:
        parsed = await parse_jd(payload.text)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to parse job description: {exc}") from exc

    jd = JobDescription(
        title=payload.title or parsed.get("title") or "Untitled Job",
        description=payload.text,
        parsed_requirements=parsed,
        department=payload.department,
        status=payload.status,
        target_start_date=payload.target_start_date,
        redeploy_cost_hint=payload.redeploy_cost_hint,
        hire_cost_hint=payload.hire_cost_hint,
        created_by=user.id,
    )
    db.add(jd)
    await db.commit()
    await db.refresh(jd)
    return _jd_out(jd)


async def _list_roles(
    db: AsyncSession,
    status: Optional[str] = None,
    department: Optional[str] = None,
) -> list[JDOut]:
    conds = []
    if status:
        conds.append(JobDescription.status == status)
    if department:
        conds.append(JobDescription.department.ilike(f"%{department.strip()}%"))
    jds = (
        await db.scalars(
            select(JobDescription).where(*conds).order_by(JobDescription.created_at.desc())
        )
    ).all()
    return [_jd_out(jd) for jd in jds]


@router.post("", response_model=JDOut)
async def create_jd(
    payload: JDCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_active_user),
) -> JDOut:
    return await _create_role(payload, db, user)


@router.get("", response_model=list[JDOut])
async def list_jds(
    status: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[JDOut]:
    return await _list_roles(db, status=status, department=department)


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
    try:
        segmented = await get_segmented_shortlist(db, jd_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    combined = [*segmented.internal_matches, *segmented.external_matches]
    combined.sort(key=lambda x: (-x.score, str(x.candidate_id)))
    return combined


# ---- Roles API (Internal-First + External Matching & Skills Gap) ----

@roles_router.post("", response_model=JDOut)
async def create_role(
    payload: JDCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_active_user),
) -> JDOut:
    return await _create_role(payload, db, user)


@roles_router.get("", response_model=list[JDOut])
async def list_roles(
    status: Optional[str] = Query(None),
    department: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> list[JDOut]:
    return await _list_roles(db, status=status, department=department)


@roles_router.get("/{jd_id}", response_model=JDOut)
async def get_role(
    jd_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> JDOut:
    return await get_jd(jd_id, db, _)


@roles_router.patch("/{jd_id}", response_model=JDOut)
async def update_role(
    jd_id: uuid.UUID,
    payload: RoleUpdateRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> JDOut:
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="Role not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(jd, k, v)
    await db.commit()
    await db.refresh(jd)
    return _jd_out(jd)


@roles_router.post("/{jd_id}/match", response_model=RoleMatchResponse)
async def match_role(
    jd_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> RoleMatchResponse:
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="Role not found")
    try:
        await generate_shortlist(db, jd_id)
        return await get_segmented_shortlist(db, jd_id)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Role matching failed: {exc}") from exc


@roles_router.get("/{jd_id}/match", response_model=RoleMatchResponse)
async def get_role_matches(
    jd_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> RoleMatchResponse:
    try:
        return await get_segmented_shortlist(db, jd_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@roles_router.get("/{jd_id}/skills-gap", response_model=RoleSkillsGapResponse)
async def get_role_skills_gap(
    jd_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_active_user),
) -> RoleSkillsGapResponse:
    jd = await db.get(JobDescription, jd_id)
    if jd is None:
        raise HTTPException(status_code=404, detail="Role not found")
    return await compute_role_skills_gap(db, jd)
