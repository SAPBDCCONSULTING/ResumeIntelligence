import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EnrichmentEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "enrichment_event"

    candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"), index=True)
    field: Mapped[str] = mapped_column(String(50), nullable=False)  # notice_period | current_ctc | expected_ctc
    value: Mapped[Optional[str]] = mapped_column(String(255))
    source: Mapped[Optional[str]] = mapped_column(String(50))  # self-declared | profile
    channel: Mapped[Optional[str]] = mapped_column(String(20))  # email | whatsapp
    status: Mapped[str] = mapped_column(String(20), default="sent", nullable=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
