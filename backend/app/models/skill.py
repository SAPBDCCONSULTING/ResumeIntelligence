import uuid
from typing import Optional

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin


class Skill(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "skill"

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)


class ResumeSkill(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "resume_skill"
    __table_args__ = (UniqueConstraint("resume_id", "skill_id", name="uq_resume_skill"),)

    resume_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resume.id"), index=True)
    skill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("skill.id"), index=True)
    context: Mapped[str] = mapped_column(String(20), default="claimed", nullable=False)
    years: Mapped[Optional[int]] = mapped_column(Integer)
