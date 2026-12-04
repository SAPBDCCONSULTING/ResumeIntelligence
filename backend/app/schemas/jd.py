import uuid
from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.allocation import UtilizationState

RoleStatus = Literal["open", "on_hold", "filled", "closed"]


class JDCreateRequest(BaseModel):
    text: str = Field(min_length=30, description="Raw job description text pasted by the recruiter.")
    title: Optional[str] = None
    department: Optional[str] = None
    status: RoleStatus = "open"
    target_start_date: Optional[date] = None
    redeploy_cost_hint: Optional[str] = None
    hire_cost_hint: Optional[str] = None


class RoleUpdateRequest(BaseModel):
    title: Optional[str] = None
    department: Optional[str] = None
    status: Optional[RoleStatus] = None
    target_start_date: Optional[date] = None
    redeploy_cost_hint: Optional[str] = None
    hire_cost_hint: Optional[str] = None


class JDRequirement(BaseModel):
    """One structured requirement extracted from a job description."""

    type: str = "skill"
    value: str
    detail: Optional[str] = None


class ParsedJD(BaseModel):
    """Structured form of a JD — the output of the JD parsing prompt."""

    title: str = "Untitled Job"
    summary: str = ""
    hard_requirements: list[JDRequirement] = []
    soft_requirements: list[JDRequirement] = []


class JDOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str
    parsed_requirements: dict[str, Any]
    department: Optional[str] = None
    status: str = "open"
    target_start_date: Optional[date] = None
    redeploy_cost_hint: Optional[str] = None
    hire_cost_hint: Optional[str] = None
    created_at: Optional[datetime] = None


class JDShortlistItem(BaseModel):
    """One ranked candidate/employee with a grounded explanation of the score."""

    candidate_id: uuid.UUID
    name: Optional[str] = None
    person_type: str = "candidate"
    designation: Optional[str] = None
    department: Optional[str] = None
    location: Optional[str] = None
    utilization_pct: Optional[float] = None
    utilization_state: Optional[UtilizationState] = None
    available_from: Optional[date] = None
    current_project: Optional[str] = None
    notice_period_days: Optional[int] = None
    is_silver_medalist: bool = False
    score: int = 0
    recommendation: str = "weak_match"
    reasoning: str = ""
    matched_hard: list[str] = []
    matched_soft: list[str] = []
    missing: list[str] = []
    strengths: list[str] = []
    weaknesses: list[str] = []


class RoleSkillsGapItem(BaseModel):
    skill: str
    required_type: Literal["hard", "soft"] = "hard"
    internal_total: int = 0
    internal_bench: int = 0
    internal_rolling_off: int = 0
    covered_internally: bool = False


class RoleSkillsGapResponse(BaseModel):
    jd_id: uuid.UUID
    coverage_pct: float = 0.0
    hard_coverage_pct: float = 0.0
    items: list[RoleSkillsGapItem] = Field(default_factory=list)


class RoleMatchResponse(BaseModel):
    jd_id: uuid.UUID
    internal_matches: list[JDShortlistItem] = Field(default_factory=list)
    external_matches: list[JDShortlistItem] = Field(default_factory=list)
    skills_gap: Optional[RoleSkillsGapResponse] = None
    redeploy_cost_hint: Optional[str] = None
    hire_cost_hint: Optional[str] = None
