import uuid
from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class JobDescription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "job_description"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_requirements: Mapped[Optional[dict]] = mapped_column(JSONB)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("user.id"))

    # Roles / demand fields
    department: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    status: Mapped[str] = mapped_column(
        String(20), default="open", server_default="open", nullable=False
    )
    target_start_date: Mapped[Optional[date]] = mapped_column(Date)
    redeploy_cost_hint: Mapped[Optional[str]] = mapped_column(String(255))
    hire_cost_hint: Mapped[Optional[str]] = mapped_column(String(255))


class JDShortlist(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "jd_shortlist"
    __table_args__ = (UniqueConstraint("jd_id", "candidate_id", name="uq_jd_shortlist_candidate"),)

    jd_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("job_description.id"), index=True)
    candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"), index=True)
    score: Mapped[Optional[int]] = mapped_column(Integer)
    recommendation: Mapped[Optional[str]] = mapped_column(String(30))
    reasoning: Mapped[Optional[str]] = mapped_column(Text)
    matched_hard: Mapped[Optional[list]] = mapped_column(JSONB)
    matched_soft: Mapped[Optional[list]] = mapped_column(JSONB)
    missing: Mapped[Optional[list]] = mapped_column(JSONB)
    strengths: Mapped[Optional[list]] = mapped_column(JSONB)
    weaknesses: Mapped[Optional[list]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
