import uuid
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class CandidateListItem(BaseModel):
    id: uuid.UUID
    name: Optional[str] = None
    location: Optional[str] = None
    total_experience_years: Optional[Decimal] = None
    notice_period_days: Optional[int] = None
    notice_period_source: Optional[str] = None
    skills: list[str] = []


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
    skills: list[SkillDetail] = []
    experiences: list[ExperienceDetail] = []
    educations: list[EducationDetail] = []
    resume_text: Optional[str] = None
    resume_source: Optional[str] = None
    resume_filename: Optional[str] = None
    resume_id: Optional[uuid.UUID] = None
    resume_has_file: bool = False
