import uuid
from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

PersonType = Literal["employee", "candidate", "alumni"]
PipelineStage = Literal["sourced", "screened", "interviewed", "offered", "joined", "rejected"]


class PersonCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    person_type: PersonType = "employee"
    employee_code: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    manager_id: Optional[uuid.UUID] = None
    joining_date: Optional[date] = None
    capacity_fte: Decimal = Field(default=Decimal("1.00"), gt=0, le=2)
    base_location: Optional[str] = None
    available_from: Optional[date] = None
    total_experience_years: Optional[Decimal] = None
    skills: list[str] = Field(default_factory=list)
    resume_text: Optional[str] = None


class PersonUpdateRequest(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    person_type: Optional[PersonType] = None
    pipeline_stage: Optional[PipelineStage] = None
    is_silver_medalist: Optional[bool] = None
    available_from: Optional[date] = None
    employee_code: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    manager_id: Optional[uuid.UUID] = None
    joining_date: Optional[date] = None
    capacity_fte: Optional[Decimal] = Field(default=None, gt=0, le=2)
    base_location: Optional[str] = None
    current_project: Optional[str] = None
    total_experience_years: Optional[Decimal] = None


class CSVImportResult(BaseModel):
    created: int = 0
    updated: int = 0
    allocations_created: int = 0
    errors: list[str] = Field(default_factory=list)
