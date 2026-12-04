"""Live utilization calculation and project allocation CRUD."""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allocation import Allocation
from app.models.candidate import Candidate
from app.models.resume import Resume
from app.models.skill import ResumeSkill, Skill
from app.schemas.allocation import (
    AllocationCreate,
    AllocationOut,
    AllocationUpdate,
    SkillsMapItem,
    SkillsMapResponse,
    UtilizationBoard,
    UtilizationPersonCard,
    UtilizationSnapshot,
    UtilizationState,
)

ROLLING_OFF_WINDOW_DAYS = 30
BENCH_THRESHOLD_PCT = 25.0


def compute_utilization(
    allocations: Iterable[Allocation],
    capacity_fte: float | None = 1.0,
    as_of: Optional[date] = None,
    fallback_project: Optional[str] = None,
    fallback_available_from: Optional[date] = None,
) -> UtilizationSnapshot:
    """Compute live utilization %, state, current project, and availability date.

    Utilization % = sum(active project allocation %) / capacity_fte.
    States:
      - bench: utilization < 25%
      - over_allocated: utilization > 100%
      - rolling_off: 25-100% and an active assignment ends within 30 days
      - allocated: 25-100% and not rolling off
    """
    today = as_of or date.today()
    cap = float(capacity_fte) if capacity_fte is not None and float(capacity_fte) > 0 else 1.0

    active = [
        a
        for a in allocations
        if a.start_date <= today and (a.end_date is None or a.end_date >= today)
    ]
    active.sort(key=lambda a: (-a.percent, a.start_date))

    total_pct = sum(a.percent for a in active)
    util_pct = round(total_pct / cap, 1)

    rolling_cutoff = today + timedelta(days=ROLLING_OFF_WINDOW_DAYS)
    rolling_allocs = [
        a for a in active if a.end_date is not None and a.end_date <= rolling_cutoff
    ]
    rolling_off_date = min((a.end_date for a in rolling_allocs), default=None)

    if util_pct > 100.0:
        state: UtilizationState = "over_allocated"
    elif util_pct < BENCH_THRESHOLD_PCT:
        state = "bench"
    elif rolling_allocs:
        state = "rolling_off"
    else:
        state = "allocated"

    if active:
        projects = list(dict.fromkeys(a.project_name for a in active if a.project_name))
        current_project = ", ".join(projects) if projects else fallback_project
    else:
        current_project = fallback_project

    available_from = _derive_available_from(
        active=active,
        cap=cap,
        util_pct=util_pct,
        today=today,
        fallback=fallback_available_from,
    )

    return UtilizationSnapshot(
        utilization_pct=util_pct,
        state=state,
        current_project=current_project,
        available_from=available_from,
        rolling_off_date=rolling_off_date,
        active_allocations=[AllocationOut.model_validate(a) for a in active],
    )


def _derive_available_from(
    active: list[Allocation],
    cap: float,
    util_pct: float,
    today: date,
    fallback: Optional[date],
) -> Optional[date]:
    if util_pct < BENCH_THRESHOLD_PCT:
        if fallback and fallback > today:
            return fallback
        return today

    # If any active allocation is open-ended (no end_date), we cannot promise a roll-off date.
    if any(a.end_date is None for a in active):
        return fallback

    # Step through end dates chronologically until remaining utilization falls below bench threshold.
    end_dates = sorted({a.end_date for a in active if a.end_date is not None})
    for end_d in end_dates:
        candidate_date = end_d + timedelta(days=1)
        remaining_pct = sum(
            a.percent for a in active if a.end_date is not None and a.end_date >= candidate_date
        )
        if (remaining_pct / cap) < BENCH_THRESHOLD_PCT:
            return candidate_date

    return fallback


async def get_utilization_map(
    db: AsyncSession,
    people: Iterable[Candidate],
    as_of: Optional[date] = None,
) -> dict[uuid.UUID, UtilizationSnapshot]:
    """Batch-load allocations for the given people and compute utilization snapshots."""
    people_list = list(people)
    if not people_list:
        return {}

    ids = [p.id for p in people_list]
    rows = (
        await db.scalars(
            select(Allocation)
            .where(Allocation.person_id.in_(ids))
            .order_by(Allocation.start_date.desc())
        )
    ).all()

    by_person: dict[uuid.UUID, list[Allocation]] = defaultdict(list)
    for row in rows:
        by_person[row.person_id].append(row)

    return {
        p.id: compute_utilization(
            by_person.get(p.id, []),
            capacity_fte=float(p.capacity_fte) if p.capacity_fte is not None else 1.0,
            as_of=as_of,
            fallback_project=p.current_project,
            fallback_available_from=p.available_from,
        )
        for p in people_list
    }


async def _skills_by_person(
    db: AsyncSession, person_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[str]]:
    if not person_ids:
        return {}
    rows = (
        await db.execute(
            select(Resume.candidate_id, Skill.name)
            .join(ResumeSkill, ResumeSkill.resume_id == Resume.id)
            .join(Skill, Skill.id == ResumeSkill.skill_id)
            .where(Resume.candidate_id.in_(person_ids), Resume.is_canonical.is_(True))
        )
    ).all()
    out: dict[uuid.UUID, list[str]] = defaultdict(list)
    for cid, skill_name in rows:
        out[cid].append(skill_name)
    return out


async def get_utilization_board(
    db: AsyncSession,
    department: Optional[str] = None,
    as_of: Optional[date] = None,
) -> UtilizationBoard:
    """Group active employees into utilization buckets for the Utilization Kanban board."""
    conds = [Candidate.is_archived.is_(False), Candidate.person_type == "employee"]
    if department:
        conds.append(Candidate.department.ilike(f"%{department.strip()}%"))

    employees = (
        await db.scalars(select(Candidate).where(*conds).order_by(Candidate.name.asc()))
    ).all()

    util_map = await get_utilization_map(db, employees, as_of=as_of)
    skills_map = await _skills_by_person(db, [e.id for e in employees])

    board = UtilizationBoard()
    pcts: list[float] = []

    for emp in employees:
        snap = util_map[emp.id]
        pcts.append(snap.utilization_pct)
        card = UtilizationPersonCard(
            id=emp.id,
            name=emp.name,
            employee_code=emp.employee_code,
            designation=emp.designation,
            department=emp.department,
            location=emp.base_location or emp.location,
            capacity_fte=float(emp.capacity_fte or 1.0),
            utilization_pct=snap.utilization_pct,
            state=snap.state,
            current_project=snap.current_project,
            available_from=snap.available_from,
            rolling_off_date=snap.rolling_off_date,
            skills=skills_map.get(emp.id, []),
            active_allocations=snap.active_allocations,
        )
        getattr(board, snap.state).append(card)

    avg_util = round(sum(pcts) / len(pcts), 1) if pcts else 0.0
    board.summary = {
        "total_employees": len(employees),
        "bench": len(board.bench),
        "allocated": len(board.allocated),
        "rolling_off": len(board.rolling_off),
        "over_allocated": len(board.over_allocated),
        "avg_utilization_pct": avg_util,
    }
    return board


async def get_skills_map(
    db: AsyncSession,
    department: Optional[str] = None,
    as_of: Optional[date] = None,
) -> SkillsMapResponse:
    """Summarize internal employee skills along with availability counts per skill."""
    conds = [Candidate.is_archived.is_(False), Candidate.person_type == "employee"]
    if department:
        conds.append(Candidate.department.ilike(f"%{department.strip()}%"))

    employees = (await db.scalars(select(Candidate).where(*conds))).all()
    if not employees:
        return SkillsMapResponse(total_employees=0)

    util_map = await get_utilization_map(db, employees, as_of=as_of)
    skills_map = await _skills_by_person(db, [e.id for e in employees])

    departments = sorted({e.department for e in employees if e.department})
    agg: dict[str, dict] = {}

    for emp in employees:
        snap = util_map[emp.id]
        dept = emp.department or "Unassigned"
        for sk in set(skills_map.get(emp.id, [])):
            bucket = agg.setdefault(
                sk,
                {
                    "total_people": 0,
                    "bench_count": 0,
                    "rolling_off_count": 0,
                    "allocated_count": 0,
                    "departments": defaultdict(int),
                },
            )
            bucket["total_people"] += 1
            bucket["departments"][dept] += 1
            if snap.state == "bench":
                bucket["bench_count"] += 1
            elif snap.state == "rolling_off":
                bucket["rolling_off_count"] += 1
            else:
                bucket["allocated_count"] += 1

    items = [
        SkillsMapItem(
            skill=sk,
            total_people=data["total_people"],
            bench_count=data["bench_count"],
            rolling_off_count=data["rolling_off_count"],
            allocated_count=data["allocated_count"],
            departments=dict(data["departments"]),
        )
        for sk, data in agg.items()
    ]
    items.sort(key=lambda item: (-item.total_people, -item.bench_count, item.skill))

    return SkillsMapResponse(
        total_employees=len(employees),
        departments=departments,
        skills=items,
    )


async def _sync_person_project_summary(db: AsyncSession, person: Candidate) -> None:
    """Keep cached current_project / available_from in sync with live allocations."""
    allocs = (
        await db.scalars(select(Allocation).where(Allocation.person_id == person.id))
    ).all()
    snap = compute_utilization(
        allocs,
        capacity_fte=float(person.capacity_fte) if person.capacity_fte is not None else 1.0,
    )
    person.current_project = snap.current_project
    if snap.available_from is not None:
        person.available_from = snap.available_from


async def create_allocation(
    db: AsyncSession, person_id: uuid.UUID, payload: AllocationCreate
) -> Allocation:
    person = await db.get(Candidate, person_id)
    if person is None or person.is_archived:
        raise ValueError("Person not found")
    if payload.end_date is not None and payload.end_date < payload.start_date:
        raise ValueError("end_date cannot be before start_date")

    alloc = Allocation(
        person_id=person_id,
        project_name=payload.project_name.strip(),
        role_name=payload.role_name.strip() if payload.role_name else None,
        percent=payload.percent,
        start_date=payload.start_date,
        end_date=payload.end_date,
        notes=payload.notes,
    )
    db.add(alloc)
    await db.flush()
    await _sync_person_project_summary(db, person)
    await db.commit()
    await db.refresh(alloc)
    return alloc


async def update_allocation(
    db: AsyncSession, allocation_id: uuid.UUID, payload: AllocationUpdate
) -> Allocation:
    alloc = await db.get(Allocation, allocation_id)
    if alloc is None:
        raise ValueError("Allocation not found")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if isinstance(v, str):
            v = v.strip() or None
        setattr(alloc, k, v)

    if alloc.end_date is not None and alloc.end_date < alloc.start_date:
        raise ValueError("end_date cannot be before start_date")

    person = await db.get(Candidate, alloc.person_id)
    await db.flush()
    if person is not None:
        await _sync_person_project_summary(db, person)
    await db.commit()
    await db.refresh(alloc)
    return alloc


async def delete_allocation(db: AsyncSession, allocation_id: uuid.UUID) -> None:
    alloc = await db.get(Allocation, allocation_id)
    if alloc is None:
        raise ValueError("Allocation not found")
    person = await db.get(Candidate, alloc.person_id)
    await db.delete(alloc)
    await db.flush()
    if person is not None:
        await _sync_person_project_summary(db, person)
    await db.commit()
