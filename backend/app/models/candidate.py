import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Candidate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "candidate"

    canonical_email: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    canonical_phone: Mapped[Optional[str]] = mapped_column(String(30), index=True)
    name: Mapped[Optional[str]] = mapped_column(String(255))
    location: Mapped[Optional[str]] = mapped_column(String(255))
    total_experience_years: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 1))
    current_ctc: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2))
    expected_ctc: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2))
    notice_period_days: Mapped[Optional[int]] = mapped_column(Integer)
    notice_period_source: Mapped[Optional[str]] = mapped_column(String(50))
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Talent platform unification fields (employee / candidate / alumni)
    person_type: Mapped[str] = mapped_column(
        String(20), default="candidate", server_default="candidate", nullable=False, index=True
    )
    pipeline_stage: Mapped[Optional[str]] = mapped_column(
        String(30), default="sourced", server_default="sourced"
    )
    is_silver_medalist: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    available_from: Mapped[Optional[date]] = mapped_column(Date)

    # Employee-specific fields (nullable for external candidates)
    employee_code: Mapped[Optional[str]] = mapped_column(String(50), unique=True, index=True)
    designation: Mapped[Optional[str]] = mapped_column(String(255))
    department: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    manager_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("candidate.id"))
    joining_date: Mapped[Optional[date]] = mapped_column(Date)
    capacity_fte: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), default=Decimal("1.00"), server_default="1.00", nullable=False
    )
    base_location: Mapped[Optional[str]] = mapped_column(String(255))
    current_project: Mapped[Optional[str]] = mapped_column(String(255))

    resumes = relationship("Resume", back_populates="candidate")
    allocations = relationship(
        "Allocation", back_populates="person", cascade="all, delete-orphan"
    )
