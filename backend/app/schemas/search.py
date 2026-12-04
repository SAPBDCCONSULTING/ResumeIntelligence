import uuid
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.allocation import UtilizationState


class SearchFilters(BaseModel):
    skills: list[str] = Field(default_factory=list)
    min_experience_years: Optional[float] = None
    location: Optional[str] = None
    notice_max_days: Optional[int] = None
    company_type: Optional[str] = None
    education: Optional[str] = None
    source: Optional[str] = None

    # Unified talent search facets
    person_types: list[str] = Field(default_factory=list)
    utilization_states: list[str] = Field(default_factory=list)
    availability: Optional[str] = None  # ready_now | within_30_days
    department: Optional[str] = None
    pipeline_stage: Optional[str] = None
    silver_medalist_only: bool = False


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

    # Unified person & utilization metadata
    person_type: str = "candidate"
    designation: Optional[str] = None
    department: Optional[str] = None
    pipeline_stage: Optional[str] = None
    is_silver_medalist: bool = False
    utilization_pct: Optional[float] = None
    utilization_state: Optional[UtilizationState] = None
    current_project: Optional[str] = None
    available_from: Optional[date] = None


class SearchResponse(BaseModel):
    results: list[SearchResultItem] = Field(default_factory=list)
    filters: SearchFilters = Field(default_factory=SearchFilters)
    counts: dict[str, int] = Field(
        default_factory=lambda: {"employee": 0, "candidate": 0, "alumni": 0}
    )
