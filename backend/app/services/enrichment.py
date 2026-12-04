import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate
from app.models.enrichment import EnrichmentEvent
from app.schemas.enrichment import EnrichmentCandidate, ReplyRequest


def _missing(c: Candidate) -> list[str]:
    missing: list[str] = []
    if c.person_type == "employee":
        if c.available_from is None:
            missing.append("availability")
        if not c.current_project:
            missing.append("current_project")
        return missing

    if c.notice_period_days is None:
        missing.append("notice_period")
    if c.current_ctc is None:
        missing.append("current_ctc")
    if c.expected_ctc is None:
        missing.append("expected_ctc")
    return missing


async def list_pending(db: AsyncSession) -> list[EnrichmentCandidate]:
    candidates = (
        await db.scalars(
            select(Candidate)
            .where(
                Candidate.is_archived.is_(False),
                (
                    (Candidate.person_type != "employee")
                    & (
                        Candidate.notice_period_days.is_(None)
                        | Candidate.current_ctc.is_(None)
                        | Candidate.expected_ctc.is_(None)
                    )
                )
                | (
                    (Candidate.person_type == "employee")
                    & (Candidate.available_from.is_(None) | Candidate.current_project.is_(None))
                ),
            )
            .order_by(Candidate.created_at.desc())
        )
    ).all()

    out: list[EnrichmentCandidate] = []
    for c in candidates:
        nudged = (
            await db.scalar(
                select(EnrichmentEvent.id)
                .where(EnrichmentEvent.candidate_id == c.id, EnrichmentEvent.status == "sent")
                .limit(1)
            )
        ) is not None
        out.append(
            EnrichmentCandidate(
                id=c.id,
                name=c.name,
                location=c.base_location or c.location,
                person_type=c.person_type,
                notice_period_days=c.notice_period_days,
                current_ctc=c.current_ctc,
                expected_ctc=c.expected_ctc,
                available_from=c.available_from.isoformat() if c.available_from else None,
                current_project=c.current_project,
                missing_fields=_missing(c),
                nudged=nudged,
            )
        )
    return out


async def send_nudge(db: AsyncSession, candidate_id: uuid.UUID, channel: str) -> None:
    c = await db.get(Candidate, candidate_id)
    if c is None:
        raise ValueError("Candidate not found")

    now = datetime.now(timezone.utc)
    for field in _missing(c):
        existing = await db.scalar(
            select(EnrichmentEvent).where(
                EnrichmentEvent.candidate_id == c.id,
                EnrichmentEvent.field == field,
                EnrichmentEvent.status == "sent",
            )
        )
        if existing is None:
            db.add(
                EnrichmentEvent(
                    candidate_id=c.id,
                    field=field,
                    channel=channel,
                    status="sent",
                    sent_at=now,
                )
            )
    await db.commit()


async def apply_reply(db: AsyncSession, candidate_id: uuid.UUID, payload: ReplyRequest) -> None:
    c = await db.get(Candidate, candidate_id)
    if c is None:
        raise ValueError("Candidate not found")

    field = payload.field
    value = payload.value.strip()

    if field == "notice_period":
        try:
            c.notice_period_days = int(value)
        except ValueError:
            raise ValueError("Notice period must be a number of days")
        c.notice_period_source = "self-declared"
    elif field in ("current_ctc", "expected_ctc"):
        try:
            dec = Decimal(value)
        except InvalidOperation:
            raise ValueError("CTC must be a number (in LPA)")
        setattr(c, field, dec)
    elif field == "availability":
        try:
            c.available_from = date.fromisoformat(value)
        except ValueError:
            raise ValueError("Availability must be an ISO date (YYYY-MM-DD)")
    elif field == "current_project":
        if not value:
            raise ValueError("Project name cannot be empty")
        c.current_project = value
    else:
        raise ValueError("Unknown field")

    event = await db.scalar(
        select(EnrichmentEvent)
        .where(
            EnrichmentEvent.candidate_id == c.id,
            EnrichmentEvent.field == field,
            EnrichmentEvent.status == "sent",
        )
        .order_by(EnrichmentEvent.created_at.desc())
    )
    if event is not None:
        event.status = "responded"
        event.value = value
        event.source = "self-declared"
        event.responded_at = datetime.now(timezone.utc)

    await db.commit()
