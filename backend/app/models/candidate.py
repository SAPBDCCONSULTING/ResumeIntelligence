from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Integer, Numeric, String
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

    resumes = relationship("Resume", back_populates="candidate")
