import uuid
from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Allocation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "allocation"

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("candidate.id"), index=True, nullable=False
    )
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role_name: Mapped[Optional[str]] = mapped_column(String(255))
    percent: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    person = relationship("Candidate", back_populates="allocations")
