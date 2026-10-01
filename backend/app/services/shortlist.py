import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.resume import Resume
from app.models.shortlist import Shortlist, ShortlistCandidate
from app.models.skill import ResumeSkill, Skill
from app.schemas.shortlist import ShortlistCandidateOut, ShortlistDetail, ShortlistOut


async def create_shortlist(
    db: AsyncSession, name: str, created_by: uuid.UUID, candidate_ids: list[uuid.UUID]
) -> Shortlist:
    sl = Shortlist(name=name, created_by=created_by)
    db.add(sl)
    await db.flush()
    for cid in candidate_ids:
        existing = await db.scalar(
            select(ShortlistCandidate).where(
                ShortlistCandidate.shortlist_id == sl.id,
                ShortlistCandidate.candidate_id == cid,
            )
        )
        if existing is None:
            db.add(ShortlistCandidate(shortlist_id=sl.id, candidate_id=cid))
    await db.commit()
    await db.refresh(sl)
    return sl


async def list_shortlists(db: AsyncSession) -> list[ShortlistOut]:
    sls = (await db.scalars(select(Shortlist).order_by(Shortlist.created_at.desc()))).all()
    out: list[ShortlistOut] = []
    for sl in sls:
        count = len(
            (await db.scalars(select(ShortlistCandidate).where(ShortlistCandidate.shortlist_id == sl.id))).all()
        )
        out.append(ShortlistOut(id=sl.id, name=sl.name, created_at=sl.created_at, count=count))
    return out


async def get_shortlist(db: AsyncSession, shortlist_id: uuid.UUID) -> ShortlistDetail | None:
    sl = await db.get(Shortlist, shortlist_id)
    if sl is None:
        return None
    rows = (await db.scalars(select(ShortlistCandidate).where(ShortlistCandidate.shortlist_id == sl.id))).all()
    cands: list[ShortlistCandidateOut] = []
    for r in rows:
        c = await db.get(Candidate, r.candidate_id)
        cands.append(
            ShortlistCandidateOut(
                candidate_id=r.candidate_id,
                name=c.name if c else None,
                location=c.location if c else None,
                total_experience_years=float(c.total_experience_years) if c and c.total_experience_years is not None else None,
                notice_period_days=c.notice_period_days if c else None,
                skills=await _skills(db, r.candidate_id),
                note=r.note,
                rating=r.rating,
            )
        )
    return ShortlistDetail(id=sl.id, name=sl.name, candidates=cands)


async def add_candidate(
    db: AsyncSession,
    shortlist_id: uuid.UUID,
    candidate_id: uuid.UUID,
    note: str | None,
    rating: int | None,
) -> None:
    existing = await db.scalar(
        select(ShortlistCandidate).where(
            ShortlistCandidate.shortlist_id == shortlist_id,
            ShortlistCandidate.candidate_id == candidate_id,
        )
    )
    if existing is None:
        db.add(
            ShortlistCandidate(
                shortlist_id=shortlist_id, candidate_id=candidate_id, note=note, rating=rating
            )
        )
        await db.commit()


async def _skills(db: AsyncSession, candidate_id: uuid.UUID) -> list[str]:
    resume = await db.scalar(
        select(Resume).where(Resume.candidate_id == candidate_id, Resume.is_canonical.is_(True))
    )
    if resume is None:
        return []
    names = (
        await db.scalars(
            select(Skill.name)
            .join(ResumeSkill, ResumeSkill.skill_id == Skill.id)
            .where(ResumeSkill.resume_id == resume.id)
        )
    ).all()
    return list(names)
