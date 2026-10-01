import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ShortlistCandidateOut(BaseModel):
    candidate_id: uuid.UUID
    name: Optional[str] = None
    location: Optional[str] = None
    total_experience_years: Optional[float] = None
    notice_period_days: Optional[int] = None
    skills: list[str] = Field(default_factory=list)
    note: Optional[str] = None
    rating: Optional[int] = None


class ShortlistOut(BaseModel):
    id: uuid.UUID
    name: str
    created_at: Optional[datetime] = None
    count: int = 0


class ShortlistDetail(BaseModel):
    id: uuid.UUID
    name: str
    candidates: list[ShortlistCandidateOut] = Field(default_factory=list)


class ShortlistCreate(BaseModel):
    name: str
    candidate_ids: list[uuid.UUID] = Field(default_factory=list)


class AddCandidateRequest(BaseModel):
    candidate_id: uuid.UUID
    note: Optional[str] = None
    rating: Optional[int] = None
