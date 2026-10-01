import uuid
from typing import Optional

from pydantic import BaseModel, Field


class SearchFilters(BaseModel):
    skills: list[str] = Field(default_factory=list)
    min_experience_years: Optional[float] = None
    location: Optional[str] = None
    notice_max_days: Optional[int] = None
    company_type: Optional[str] = None
    education: Optional[str] = None
    source: Optional[str] = None


class SearchRequest(BaseModel):
    query: str = ""
    filters: SearchFilters = Field(default_factory=SearchFilters)
    limit: int = 20


class SearchResultItem(BaseModel):
    candidate_id: uuid.UUID
    name: Optional[str] = None
    location: Optional[str] = None
    total_experience_years: Optional[float] = None
    notice_period_days: Optional[int] = None
    notice_period_source: Optional[str] = None
    current_ctc: Optional[float] = None
    expected_ctc: Optional[float] = None
    skills: list[str] = Field(default_factory=list)
    match_score: float = 0.0
    sub_scores: dict[str, float] = Field(default_factory=dict)
    why: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    results: list[SearchResultItem] = Field(default_factory=list)
    filters: SearchFilters = Field(default_factory=SearchFilters)
