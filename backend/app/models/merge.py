import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MergeSuggestion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "merge_suggestion"

    candidate_a_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"), index=True)
    candidate_b_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"), index=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[Optional[dict]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("user.id"))
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class MergeLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "merge_log"

    from_candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"))
    to_candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"))
    confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("user.id"))
    merged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
