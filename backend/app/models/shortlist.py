import uuid
from typing import Optional

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Shortlist(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "shortlist"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id"))


class ShortlistCandidate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "shortlist_candidate"
    __table_args__ = (UniqueConstraint("shortlist_id", "candidate_id", name="uq_shortlist_candidate"),)

    shortlist_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("shortlist.id"), index=True)
    candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"), index=True)
    note: Mapped[Optional[str]] = mapped_column(String(1000))
    rating: Mapped[Optional[int]] = mapped_column(Integer)
