import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.allocation import AllocationOut, UtilizationState


class CandidateListItem(BaseModel):
    id: uuid.UUID
    name: Optional[str] = None
    location: Optional[str] = None
    total_experience_years: Optional[Decimal] = None
    notice_period_days: Optional[int] = None
    notice_period_source: Optional[str] = None
    skills: list[str] = Field(default_factory=list)

    # Unified talent fields
    person_type: str = "candidate"
    pipeline_stage: Optional[str] = "sourced"
    is_silver_medalist: bool = False
    available_from: Optional[date] = None
    employee_code: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    capacity_fte: Optional[float] = 1.0
    current_project: Optional[str] = None
    utilization_pct: Optional[float] = None
    utilization_state: Optional[UtilizationState] = None


class SkillDetail(BaseModel):
    name: str
    context: str
    years: Optional[int] = None


class ExperienceDetail(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    company_type: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None


class EducationDetail(BaseModel):
    degree: Optional[str] = None
    institute: Optional[str] = None
    year: Optional[int] = None


class CandidateDetail(BaseModel):
    id: uuid.UUID
    name: Optional[str] = None
    location: Optional[str] = None
    canonical_email: Optional[str] = None
    canonical_phone: Optional[str] = None
    current_ctc: Optional[Decimal] = None
    expected_ctc: Optional[Decimal] = None
    notice_period_days: Optional[int] = None
    notice_period_source: Optional[str] = None
    total_experience_years: Optional[Decimal] = None
    skills: list[SkillDetail] = Field(default_factory=list)
    experiences: list[ExperienceDetail] = Field(default_factory=list)
    educations: list[EducationDetail] = Field(default_factory=list)
    resume_text: Optional[str] = None
    resume_source: Optional[str] = None
    resume_filename: Optional[str] = None
    resume_id: Optional[uuid.UUID] = None
    resume_has_file: bool = False

    # Unified talent & employee fields
    person_type: str = "candidate"
    pipeline_stage: Optional[str] = "sourced"
    is_silver_medalist: bool = False
    available_from: Optional[date] = None
    employee_code: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    manager_id: Optional[uuid.UUID] = None
    joining_date: Optional[date] = None
    capacity_fte: float = 1.0
    base_location: Optional[str] = None
    current_project: Optional[str] = None
    utilization_pct: Optional[float] = None
    utilization_state: Optional[UtilizationState] = None
    rolling_off_date: Optional[date] = None
    allocations: list[AllocationOut] = Field(default_factory=list)


class PipelineStageUpdate(BaseModel):
    pipeline_stage: str


class HireCandidateRequest(BaseModel):
    employee_code: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    base_location: Optional[str] = None
    joining_date: Optional[date] = None
    capacity_fte: Decimal = Field(default=Decimal("1.00"), gt=0, le=2)
