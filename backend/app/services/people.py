"""People (employees & alumni) management, manual creation, and CSV import."""

import csv
import io
import logging
import re
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allocation import Allocation
from app.models.candidate import Candidate
from app.models.resume import Resume
from app.models.skill import ResumeSkill, Skill
from app.schemas.candidate import CandidateListItem
from app.schemas.people import CSVImportResult, PersonCreateRequest, PersonUpdateRequest
from app.services.skill_normalize import normalize_skill
from app.services.utilization import _sync_person_project_summary, get_utilization_map
from app.services.vector_store import index_resume

logger = logging.getLogger(__name__)


def _parse_date_opt(raw: str | None) -> Optional[date]:
    v = (raw or "").strip()
    if not v:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%Y-%m"):
        try:
            return datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    return None


def _parse_decimal_opt(raw: str | None) -> Optional[Decimal]:
    v = (raw or "").strip()
    if not v:
        return None
    try:
        return Decimal(v)
    except InvalidOperation:
        return None


async def _get_or_create_skill_id(db: AsyncSession, name: str) -> Optional[uuid.UUID]:
    stmt = (
        pg_insert(Skill)
        .values(id=uuid.uuid4(), name=name)
        .on_conflict_do_nothing(index_elements=["name"])
        .returning(Skill.id)
    )
    skill_id = await db.scalar(stmt)
    if skill_id is None:
        skill_id = await db.scalar(select(Skill.id).where(Skill.name == name))
    return skill_id


async def _ensure_skills(db: AsyncSession, person: Candidate, skills: list[str], resume_text: Optional[str] = None) -> Resume:
    resume = await db.scalar(
        select(Resume).where(Resume.candidate_id == person.id, Resume.is_canonical.is_(True))
    )
    if resume is None:
        summary_text = resume_text or _synthesize_profile_text(person, skills)
        resume = Resume(
            candidate_id=person.id,
            source="hris" if person.person_type == "employee" else "upload",
            raw_text=summary_text,
            parse_status="done",
            parse_confidence=1.0,
            is_canonical=True,
        )
        db.add(resume)
        await db.flush()
    elif resume_text:
        resume.raw_text = resume_text

    existing_skill_ids = set(
        (
            await db.scalars(
                select(ResumeSkill.skill_id).where(ResumeSkill.resume_id == resume.id)
            )
        ).all()
    )

    for raw_skill in skills:
        norm = normalize_skill(raw_skill)
        if not norm:
            continue
        skill_id = await _get_or_create_skill_id(db, norm)
        if skill_id is None or skill_id in existing_skill_ids:
            continue
        existing_skill_ids.add(skill_id)
        db.add(
            ResumeSkill(
                resume_id=resume.id,
                skill_id=skill_id,
                context="claimed",
            )
        )
    return resume


def _synthesize_profile_text(person: Candidate, skills: list[str]) -> str:
    lines = [person.name or "Unknown"]
    if person.designation or person.department:
        lines.append(f"{person.designation or ''} · {person.department or ''}".strip(" ·"))
    if person.base_location or person.location:
        lines.append(f"Location: {person.base_location or person.location}")
    if person.total_experience_years is not None:
        lines.append(f"Experience: {person.total_experience_years} years")
    if skills:
        lines.append(f"Skills: {', '.join(skills)}")
    return "\n".join(lines)


async def _best_effort_index(resume: Resume, person: Candidate) -> None:
    if not resume.raw_text:
        return
    try:
        await index_resume(
            str(resume.id),
            str(person.id),
            resume.raw_text,
            person_type=person.person_type,
        )
    except Exception:
        logger.debug("Vector indexing skipped/unavailable for person %s", person.id, exc_info=True)


async def list_people(
    db: AsyncSession,
    person_type: Optional[str] = "employee",
    department: Optional[str] = None,
    utilization_state: Optional[str] = None,
    limit: int = 200,
    offset: int = 0,
) -> list[CandidateListItem]:
    conds = [Candidate.is_archived.is_(False)]
    if person_type and person_type != "all":
        conds.append(Candidate.person_type == person_type)
    if department:
        conds.append(Candidate.department.ilike(f"%{department.strip()}%"))

    people = (
        await db.scalars(
            select(Candidate)
            .where(*conds)
            .order_by(Candidate.name.asc().nulls_last(), Candidate.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    ).all()

    util_map = await get_utilization_map(db, people)

    # Batch-load canonical skills
    person_ids = [p.id for p in people]
    skills_by_person: dict[uuid.UUID, list[str]] = {pid: [] for pid in person_ids}
    if person_ids:
        rows = (
            await db.execute(
                select(Resume.candidate_id, Skill.name)
                .join(ResumeSkill, ResumeSkill.resume_id == Resume.id)
                .join(Skill, Skill.id == ResumeSkill.skill_id)
                .where(Resume.candidate_id.in_(person_ids), Resume.is_canonical.is_(True))
            )
        ).all()
        for pid, sname in rows:
            skills_by_person[pid].append(sname)

    items: list[CandidateListItem] = []
    for p in people:
        snap = util_map.get(p.id)
        if utilization_state and snap and snap.state != utilization_state:
            continue
        items.append(
            CandidateListItem(
                id=p.id,
                name=p.name,
                location=p.base_location or p.location,
                total_experience_years=p.total_experience_years,
                notice_period_days=p.notice_period_days,
                notice_period_source=p.notice_period_source,
                skills=skills_by_person.get(p.id, []),
                person_type=p.person_type or "candidate",
                pipeline_stage=p.pipeline_stage,
                is_silver_medalist=bool(p.is_silver_medalist),
                available_from=snap.available_from if snap else p.available_from,
                employee_code=p.employee_code,
                designation=p.designation,
                department=p.department,
                capacity_fte=float(p.capacity_fte) if p.capacity_fte is not None else 1.0,
                current_project=snap.current_project if snap else p.current_project,
                utilization_pct=snap.utilization_pct if snap else None,
                utilization_state=snap.state if snap else None,
            )
        )
    return items


async def create_person(db: AsyncSession, payload: PersonCreateRequest) -> Candidate:
    person = Candidate(
        name=payload.name.strip(),
        canonical_email=payload.email.strip() if payload.email else None,
        canonical_phone=payload.phone.strip() if payload.phone else None,
        location=payload.location or payload.base_location,
        base_location=payload.base_location or payload.location,
        person_type=payload.person_type,
        pipeline_stage="joined" if payload.person_type == "employee" else "sourced",
        employee_code=payload.employee_code.strip() if payload.employee_code else None,
        designation=payload.designation.strip() if payload.designation else None,
        department=payload.department.strip() if payload.department else None,
        manager_id=payload.manager_id,
        joining_date=payload.joining_date,
        capacity_fte=payload.capacity_fte,
        available_from=payload.available_from,
        total_experience_years=payload.total_experience_years,
    )
    db.add(person)
    await db.flush()

    resume = await _ensure_skills(db, person, payload.skills, payload.resume_text)
    await db.commit()
    await db.refresh(person)

    await _best_effort_index(resume, person)
    return person


async def update_person(
    db: AsyncSession, person_id: uuid.UUID, payload: PersonUpdateRequest
) -> Candidate:
    person = await db.get(Candidate, person_id)
    if person is None:
        raise ValueError("Person not found")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if isinstance(v, str):
            v = v.strip() or None
        setattr(person, k, v)

    await db.commit()
    await db.refresh(person)
    return person


def _split_skills(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [s.strip() for s in re.split(r"[,;|]", raw) if s.strip()]


async def import_people_csv(db: AsyncSession, csv_text: str) -> CSVImportResult:
    """Import employees and optional active allocations from a clean CSV schema.

    Default columns:
      name, email, phone, employee_code, designation, department, location,
      capacity_fte, joining_date, total_experience_years, skills,
      project_name, role_name, allocation_percent, start_date, end_date
    """
    result = CSVImportResult()
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        result.errors.append("Empty CSV or missing header row")
        return result

    to_index: list[tuple[Resume, Candidate]] = []

    for row_num, raw_row in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
        name = row.get("name") or row.get("full_name") or ""
        if not name:
            result.errors.append(f"Row {row_num}: missing name")
            continue

        emp_code = row.get("employee_code") or None
        email = row.get("email") or None

        existing: Optional[Candidate] = None
        if emp_code:
            existing = await db.scalar(
                select(Candidate).where(Candidate.employee_code == emp_code)
            )
        if existing is None and email:
            existing = await db.scalar(
                select(Candidate).where(Candidate.canonical_email == email)
            )

        cap = _parse_decimal_opt(row.get("capacity_fte")) or Decimal("1.00")
        if cap <= 0:
            cap = Decimal("1.00")
        ptype = row.get("person_type") or "employee"
        if ptype not in ("employee", "candidate", "alumni"):
            ptype = "employee"

        loc = row.get("location") or row.get("base_location") or None

        if existing is None:
            person = Candidate(
                name=name,
                canonical_email=email,
                canonical_phone=row.get("phone") or None,
                location=loc,
                base_location=row.get("base_location") or loc,
                person_type=ptype,
                pipeline_stage="joined" if ptype == "employee" else "sourced",
                employee_code=emp_code,
                designation=row.get("designation") or None,
                department=row.get("department") or None,
                joining_date=_parse_date_opt(row.get("joining_date")),
                capacity_fte=cap,
                total_experience_years=_parse_decimal_opt(
                    row.get("total_experience_years") or row.get("experience_years")
                ),
                available_from=_parse_date_opt(row.get("available_from")),
            )
            db.add(person)
            await db.flush()
            result.created += 1
        else:
            person = existing
            person.name = name
            if email:
                person.canonical_email = email
            if row.get("phone"):
                person.canonical_phone = row["phone"]
            if loc:
                person.location = loc
                person.base_location = row.get("base_location") or loc
            if emp_code:
                person.employee_code = emp_code
            if row.get("designation"):
                person.designation = row["designation"]
            if row.get("department"):
                person.department = row["department"]
            if row.get("capacity_fte"):
                person.capacity_fte = cap
            person.person_type = ptype
            result.updated += 1

        skills = _split_skills(row.get("skills"))
        if skills:
            resume = await _ensure_skills(db, person, skills)
            to_index.append((resume, person))

        project_name = row.get("project_name") or row.get("current_project") or ""
        pct_raw = row.get("allocation_percent") or row.get("percent") or ""
        if project_name and pct_raw:
            try:
                pct = int(float(pct_raw))
            except ValueError:
                result.errors.append(f"Row {row_num}: invalid allocation_percent '{pct_raw}'")
                pct = 0
            if 1 <= pct <= 200:
                start_d = _parse_date_opt(row.get("start_date")) or date.today()
                end_d = _parse_date_opt(row.get("end_date"))
                dup_alloc = await db.scalar(
                    select(Allocation).where(
                        Allocation.person_id == person.id,
                        Allocation.project_name == project_name,
                        Allocation.start_date == start_d,
                    )
                )
                if dup_alloc is None:
                    db.add(
                        Allocation(
                            person_id=person.id,
                            project_name=project_name,
                            role_name=row.get("role_name") or None,
                            percent=pct,
                            start_date=start_d,
                            end_date=end_d,
                        )
                    )
                    await db.flush()
                    await _sync_person_project_summary(db, person)
                    result.allocations_created += 1

    await db.commit()

    for resume, person in to_index:
        await _best_effort_index(resume, person)

    return result
