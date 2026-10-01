import uuid

from pydantic import BaseModel


class DedupCandidateSummary(BaseModel):
    id: uuid.UUID
    name: str | None = None
    location: str | None = None
    email: str | None = None
    phone: str | None = None
    skills: list[str] = []


class MergeSuggestionOut(BaseModel):
    id: uuid.UUID
    confidence: float
    reasons: list[str] = []
    status: str
    candidate_a: DedupCandidateSummary
    candidate_b: DedupCandidateSummary
