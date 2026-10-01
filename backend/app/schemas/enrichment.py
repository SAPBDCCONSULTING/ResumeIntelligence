import uuid
from decimal import Decimal

from pydantic import BaseModel


class EnrichmentCandidate(BaseModel):
    id: uuid.UUID
    name: str | None = None
    location: str | None = None
    notice_period_days: int | None = None
    current_ctc: Decimal | None = None
    expected_ctc: Decimal | None = None
    missing_fields: list[str] = []
    nudged: bool = False


class NudgeRequest(BaseModel):
    channel: str = "email"  # email | whatsapp


class ReplyRequest(BaseModel):
    field: str  # notice_period | current_ctc | expected_ctc
    value: str
