"""Shared test fixtures.

Two properties matter here:

* Tests never touch demo data — the app is pointed at a dedicated
  ``resume_test`` database *before* any ``app.*`` module is imported.
* DB setup is lazy (only triggered by tests that request ``db``), so pure unit
  tests run without a live Postgres instance.
* The suite is offline and deterministic — the LLM and Qdrant are faked at the
  module boundaries they are reached through (``app.services.jd.get_llm`` and
  ``app.services.jd.search_similar_scores``).
"""
from __future__ import annotations

import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

# Ensure `app` package is importable when pytest runs from repository root or backend/
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# --- Point the app at the test database BEFORE importing anything from app. ---
_FALLBACK_URL = "postgresql+asyncpg://resume:resume@localhost:5432/resume"
_BASE_URL = os.environ.get("DATABASE_URL") or _FALLBACK_URL
_PARTS = urlsplit(_BASE_URL)
TEST_DB_NAME = "resume_test"
TEST_DATABASE_URL = urlunsplit((_PARTS.scheme, _PARTS.netloc, f"/{TEST_DB_NAME}", "", ""))
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.security import create_access_token
from app.db.base import Base
from app.models.candidate import Candidate
from app.models.resume import Resume
from app.models.skill import ResumeSkill, Skill
from app.models.user import User
from app.services.skill_normalize import normalize_skill

import app.models  # noqa: F401  (register every model on Base.metadata)


async def _ensure_test_database() -> None:
    """Create ``resume_test`` on the same server if it doesn't exist yet."""
    server_url = urlunsplit((_PARTS.scheme, _PARTS.netloc, "/postgres", "", ""))
    engine = create_async_engine(server_url, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as conn:
            exists = (
                await conn.execute(
                    text("SELECT 1 FROM pg_database WHERE datname = :name"),
                    {"name": TEST_DB_NAME},
                )
            ).scalar()
            if not exists:
                await conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# Schema / session lifecycle (lazy: only activated when `db` is requested)
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="session")
async def _schema():
    from app.db.session import engine

    await _ensure_test_database()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def _clean_tables(_schema):
    """Wipe every table between tests so tests stay independent."""
    from app.db.session import engine

    yield
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())


@pytest_asyncio.fixture
async def db(_clean_tables) -> AsyncSession:
    from app.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def user(db: AsyncSession) -> User:
    u = User(email="tester@example.com", password_hash="x", name="Tester", role="admin")
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return u


@pytest.fixture
def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


# ---------------------------------------------------------------------------
# Deterministic fakes
# ---------------------------------------------------------------------------

class FakeLLM:
    """JSON-only LLM stand-in that scores from the actual prompt content.

    It parses the same structured requirements the real prompt asks for and
    compares them against the candidate profile text, so scores are grounded in
    (fake) evidence rather than hard-coded.
    """

    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []
        self.parse_result: dict | None = None

    @staticmethod
    def _is_scoring_prompt(system: str) -> bool:
        return "evaluating a person" in system or "evaluating a candidate" in system

    async def complete_json(self, system: str, prompt: str) -> dict:
        self.calls.append({"system": system, "prompt": prompt})
        if self._is_scoring_prompt(system):
            return self._score(prompt)
        return dict(self.parse_result or _DEFAULT_PARSE)

    @property
    def scoring_calls(self) -> list[dict[str, str]]:
        return [c for c in self.calls if self._is_scoring_prompt(c["system"])]

    @property
    def parse_calls(self) -> list[dict[str, str]]:
        return [c for c in self.calls if not self._is_scoring_prompt(c["system"])]

    @staticmethod
    def _score(prompt: str) -> dict:
        head, _, profile = prompt.partition("\n\nCandidate Profile:\n")
        requirements = json.loads(head.replace("Job Requirements:\n", "", 1))

        skills_line = next(
            (line for line in profile.splitlines() if line.startswith("Skills:")), "Skills:"
        )
        owned = {
            normalize_skill(s)
            for s in skills_line.replace("Skills:", "", 1).split(",")
            if s.strip()
        }
        exp_match = re.search(r"Total Experience: ([\d.]+) years", profile)
        experience = float(exp_match.group(1)) if exp_match else None
        location_match = re.search(r"Location: (.+)", profile)
        location = (location_match.group(1) or "").strip().lower() if location_match else ""

        def _requirements(key: str) -> list:
            raw = requirements.get(key) or []
            return [r for r in raw if (r.get("value") if isinstance(r, dict) else str(r))]

        def _label(req: object) -> str:
            return str(req.get("value") if isinstance(req, dict) else req)

        def _is_met(req: object) -> bool:
            label = _label(req)
            rtype = req.get("type", "skill") if isinstance(req, dict) else "skill"
            if rtype == "experience":
                wanted = float(re.sub(r"[^0-9.]", "", label) or 0)
                return experience is not None and experience >= wanted
            if rtype == "location":
                return bool(location) and label.lower() in location
            if rtype == "skill":
                return normalize_skill(label) in owned
            return label.lower() in profile.lower()

        hard = _requirements("hard_requirements")
        soft = _requirements("soft_requirements")
        matched_hard = [_label(r) for r in hard if _is_met(r)]
        missing = [_label(r) for r in hard if not _is_met(r)]
        matched_soft = [_label(r) for r in soft if _is_met(r)]

        hard_cov = len(matched_hard) / len(hard) if hard else 1.0
        soft_cov = len(matched_soft) / len(soft) if soft else 0.0
        score = max(0, min(100, round(100 * (0.75 * hard_cov + 0.25 * soft_cov))))

        if score >= 80:
            recommendation = "strong_match"
        elif score >= 60:
            recommendation = "good_match"
        elif score >= 40:
            recommendation = "potential_match"
        else:
            recommendation = "weak_match"

        return {
            "score": score,
            "recommendation": recommendation,
            "reasoning": (
                f"Meets {len(matched_hard)}/{len(hard)} hard and "
                f"{len(matched_soft)}/{len(soft)} nice-to-have requirements."
            ),
            "matched_hard": matched_hard,
            "matched_soft": matched_soft,
            "missing": missing,
            "strengths": matched_hard[:3],
            "weaknesses": missing[:3],
        }


_DEFAULT_PARSE = {
    "title": "Senior Backend Developer",
    "summary": "Backend engineering role on a Python/FastAPI/PostgreSQL stack.",
    "hard_requirements": [
        {"type": "experience", "value": "5", "detail": "minimum 5 years"},
        {"type": "skill", "value": "Python", "detail": "core language"},
        {"type": "skill", "value": "FastAPI", "detail": "API framework"},
    ],
    "soft_requirements": [
        {"type": "skill", "value": "Docker", "detail": "containers"},
        {"type": "location", "value": "Bangalore", "detail": "or remote"},
    ],
}


class FakeVectorSearch:
    """Stand-in for Qdrant-backed ``search_similar_scores``."""

    def __init__(self) -> None:
        self.results: list[tuple[str, float]] = []
        self.error: Exception | None = None
        self.calls: list[str] = []

    def set_results(self, results: list[tuple[str, float]]) -> None:
        self.results = list(results)
        self.error = None

    def set_error(self, error: Exception) -> None:
        self.error = error
        self.results = []

    async def __call__(self, query: str, top_k: int = 100) -> list[tuple[str, float]]:
        self.calls.append(query)
        if self.error is not None:
            raise self.error
        return self.results[:top_k]


@pytest.fixture
def fake_llm(monkeypatch) -> FakeLLM:
    from app.services import jd as jd_service

    fake = FakeLLM()
    monkeypatch.setattr(jd_service, "get_llm", lambda: fake)
    return fake


@pytest.fixture
def fake_vectors(monkeypatch) -> FakeVectorSearch:
    from app.services import jd as jd_service

    fake = FakeVectorSearch()
    monkeypatch.setattr(jd_service, "search_similar_scores", fake)
    return fake


# ---------------------------------------------------------------------------
# Data factories
# ---------------------------------------------------------------------------

@pytest.fixture
def make_candidate(db: AsyncSession):
    async def _make(
        name: str = "Jane Doe",
        skills: tuple[str, ...] = ("Python", "FastAPI"),
        years: float | None = 5,
        location: str | None = "Bangalore",
        archived: bool = False,
        source: str = "naukri",
        notice: int | None = None,
    ) -> Candidate:
        candidate = Candidate(
            name=name,
            location=location,
            total_experience_years=Decimal(str(years)) if years is not None else None,
            notice_period_days=notice,
            is_archived=archived,
        )
        db.add(candidate)
        await db.flush()

        resume = Resume(candidate_id=candidate.id, source=source, raw_text=f"Resume of {name}")
        db.add(resume)
        await db.flush()

        for skill_name in skills:
            normalized = normalize_skill(skill_name)
            skill = await db.scalar(select(Skill).where(Skill.name == normalized))
            if skill is None:
                skill = Skill(name=normalized)
                db.add(skill)
                await db.flush()
            db.add(ResumeSkill(resume_id=resume.id, skill_id=skill.id))

        await db.commit()
        return candidate

    return _make


@pytest.fixture
def make_jd(db: AsyncSession, user: User):
    from app.models.jd import JobDescription

    async def _make(
        title: str = "Senior Backend Developer",
        parsed: dict | None = None,
        description: str = "We are hiring a Senior Backend Developer.",
    ):
        jd = JobDescription(
            title=title,
            description=description,
            parsed_requirements=parsed if parsed is not None else dict(_DEFAULT_PARSE),
            created_by=user.id,
        )
        db.add(jd)
        await db.commit()
        await db.refresh(jd)
        return jd

    return _make
