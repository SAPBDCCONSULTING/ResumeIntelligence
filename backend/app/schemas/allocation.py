import uuid
from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

UtilizationState = Literal["bench", "allocated", "rolling_off", "over_allocated"]


class AllocationCreate(BaseModel):
    project_name: str = Field(min_length=1, max_length=255)
    role_name: Optional[str] = None
    percent: int = Field(ge=1, le=200)
    start_date: date
    end_date: Optional[date] = None
    notes: Optional[str] = None


class AllocationUpdate(BaseModel):
    project_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    role_name: Optional[str] = None
    percent: Optional[int] = Field(default=None, ge=1, le=200)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    notes: Optional[str] = None


class AllocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    person_id: uuid.UUID
    project_name: str
    role_name: Optional[str] = None
    percent: int
    start_date: date
    end_date: Optional[date] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None


class UtilizationSnapshot(BaseModel):
    utilization_pct: float = 0.0
    state: UtilizationState = "bench"
    current_project: Optional[str] = None
    available_from: Optional[date] = None
    rolling_off_date: Optional[date] = None
    active_allocations: list[AllocationOut] = Field(default_factory=list)


class UtilizationPersonCard(BaseModel):
    id: uuid.UUID
    name: Optional[str] = None
    employee_code: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    location: Optional[str] = None
    capacity_fte: float = 1.0
    utilization_pct: float = 0.0
    state: UtilizationState = "bench"
    current_project: Optional[str] = None
    available_from: Optional[date] = None
    rolling_off_date: Optional[date] = None
    skills: list[str] = Field(default_factory=list)
    active_allocations: list[AllocationOut] = Field(default_factory=list)


class UtilizationBoard(BaseModel):
    bench: list[UtilizationPersonCard] = Field(default_factory=list)
    allocated: list[UtilizationPersonCard] = Field(default_factory=list)
    rolling_off: list[UtilizationPersonCard] = Field(default_factory=list)
    over_allocated: list[UtilizationPersonCard] = Field(default_factory=list)
    summary: dict[str, int | float] = Field(default_factory=dict)


class SkillsMapItem(BaseModel):
    skill: str
    total_people: int
    bench_count: int
    rolling_off_count: int
    allocated_count: int
    departments: dict[str, int] = Field(default_factory=dict)


class SkillsMapResponse(BaseModel):
    total_employees: int
    departments: list[str] = Field(default_factory=list)
    skills: list[SkillsMapItem] = Field(default_factory=list)
