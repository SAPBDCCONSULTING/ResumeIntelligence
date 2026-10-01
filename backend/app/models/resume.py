import uuid
from datetime import date
from typing import Optional

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Resume(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "resume"

    candidate_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("candidate.id"), index=True)
    source: Mapped[str] = mapped_column(String(50))
    original_filename: Mapped[Optional[str]] = mapped_column(String(512))
    storage_key: Mapped[Optional[str]] = mapped_column(String(512))
    raw_text: Mapped[Optional[str]] = mapped_column(Text)
    parsed_json: Mapped[Optional[dict]] = mapped_column(JSONB)
    parse_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    parse_confidence: Mapped[Optional[float]] = mapped_column(Float)
    is_canonical: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    candidate = relationship("Candidate", back_populates="resumes")
    experiences = relationship(
        "WorkExperience", back_populates="resume", cascade="all, delete-orphan"
    )
    educations = relationship(
        "Education", back_populates="resume", cascade="all, delete-orphan"
    )


class WorkExperience(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "work_experience"

    resume_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resume.id"), index=True)
    title: Mapped[Optional[str]] = mapped_column(String(255))
    company: Mapped[Optional[str]] = mapped_column(String(255))
    company_type: Mapped[Optional[str]] = mapped_column(String(50))
    location: Mapped[Optional[str]] = mapped_column(String(255))
    start_date: Mapped[Optional[date]] = mapped_column(Date)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)

    resume = relationship("Resume", back_populates="experiences")


class Education(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "education"

    resume_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resume.id"), index=True)
    degree: Mapped[Optional[str]] = mapped_column(String(255))
    institute: Mapped[Optional[str]] = mapped_column(String(255))
    year_of_passing: Mapped[Optional[int]] = mapped_column(Integer)

    resume = relationship("Resume", back_populates="educations")
