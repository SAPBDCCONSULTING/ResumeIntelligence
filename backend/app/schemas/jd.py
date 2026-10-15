import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class JDCreateRequest(BaseModel):
    text: str = Field(min_length=30, description="Raw job description text pasted by the recruiter.")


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
    created_at: Optional[datetime] = None


class JDShortlistItem(BaseModel):
    """One ranked candidate with a grounded explanation of the score."""

    candidate_id: uuid.UUID
    name: Optional[str] = None
    score: int = 0
    recommendation: str = "weak_match"
    reasoning: str = ""
    matched_hard: list[str] = []
    matched_soft: list[str] = []
    missing: list[str] = []
    strengths: list[str] = []
    weaknesses: list[str] = []
