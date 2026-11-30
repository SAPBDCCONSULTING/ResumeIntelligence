import uuid
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class EnrichmentCandidate(BaseModel):
    id: uuid.UUID
    name: Optional[str] = None
    location: Optional[str] = None
    person_type: str = "candidate"
    notice_period_days: Optional[int] = None
    current_ctc: Optional[Decimal] = None
    expected_ctc: Optional[Decimal] = None
    available_from: Optional[str] = None
    current_project: Optional[str] = None
    missing_fields: list[str] = []
    nudged: bool = False


class NudgeRequest(BaseModel):
    channel: str = "email"  # email | whatsapp


class ReplyRequest(BaseModel):
    field: str  # notice_period | current_ctc | expected_ctc | availability | current_project
    value: str
