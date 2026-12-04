import uuid
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Identity(BaseModel):
    name: Optional[str] = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    location: Optional[str] = None


class SkillItem(BaseModel):
    name: str
    context: str = "claimed"
    years: Optional[float] = None


class ExperienceItem(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    company_type: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None


class EducationItem(BaseModel):
    degree: Optional[str] = None
    institute: Optional[str] = None
    year: Optional[int] = None


class ParsedResume(BaseModel):
    identity: Identity = Field(default_factory=Identity)
    summary: Optional[str] = None
    skills: list[SkillItem] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    links: list[str] = Field(default_factory=list)


class IngestTextRequest(BaseModel):
    text: str
    source: str = "email"
    person_type: Literal["candidate", "employee", "alumni"] = "candidate"
    designation: Optional[str] = None
    department: Optional[str] = None
    employee_code: Optional[str] = None


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    source: str
    original_filename: Optional[str] = None
    parse_status: str
    parse_confidence: Optional[float] = None
