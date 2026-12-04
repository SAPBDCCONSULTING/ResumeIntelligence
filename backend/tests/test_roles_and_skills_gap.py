import uuid
from decimal import Decimal

import pytest

from app.models.candidate import Candidate
from app.schemas.allocation import SkillsMapItem, SkillsMapResponse, UtilizationSnapshot
from app.services.jd import (
    _deterministic_parse_jd,
    _deterministic_score,
    _deterministic_score_candidate,
    build_role_skills_gap,
    parse_jd,
    score_candidate_vs_jd,
)


def test_deterministic_parse_jd_splits_hard_and_soft_requirements():
    raw = """Senior Backend Developer
We need 5+ years of experience with Python, FastAPI, and PostgreSQL.
Nice to have: Docker and AWS.
"""
    parsed = _deterministic_parse_jd(raw)
    assert parsed["title"] == "Senior Backend Developer"
    hard_vals = [r["value"].lower() for r in parsed["hard_requirements"]]
    soft_vals = [r["value"].lower() for r in parsed["soft_requirements"]]
    assert "5" in hard_vals
    assert "python" in hard_vals
    assert "fastapi" in hard_vals
    assert "docker" in soft_vals
    assert "aws" in soft_vals


def test_strong_candidate_ranks_above_weak_candidate_grounded():
    jd_req = {
        "title": "Senior Backend Developer",
        "hard_requirements": [
            {"type": "experience", "value": "5", "detail": "minimum 5 years"},
            {"type": "skill", "value": "Python", "detail": "backend"},
            {"type": "skill", "value": "FastAPI", "detail": "REST APIs"},
        ],
        "soft_requirements": [
            {"type": "skill", "value": "Docker", "detail": "containers"},
        ],
    }

    strong_emp = Candidate(
        id=uuid.uuid4(),
        name="Ananya Iyer",
        person_type="employee",
        location="Bangalore",
        total_experience_years=Decimal("6.0"),
    )
    strong_snap = UtilizationSnapshot(utilization_pct=0.0, state="bench")
    strong_summary = (
        "Name: Ananya Iyer\nLocation: Bangalore\nTotal Experience: 6.0 years\n"
        "Skills: python, fastapi, docker"
    )

    weak_cand = Candidate(
        id=uuid.uuid4(),
        name="Junior Dev",
        person_type="candidate",
        location="Pune",
        total_experience_years=Decimal("1.5"),
    )
    weak_summary = (
        "Name: Junior Dev\nLocation: Pune\nTotal Experience: 1.5 years\n"
        "Skills: java, html"
    )

    strong_scored = _deterministic_score_candidate(
        jd_req, strong_summary, candidate=strong_emp, skills={"python", "fastapi", "docker"}, snap=strong_snap
    )
    weak_scored = _deterministic_score_candidate(
        jd_req, weak_summary, candidate=weak_cand, skills={"java", "html"}
    )

    assert strong_scored["score"] > weak_scored["score"]
    assert strong_scored["recommendation"] == "strong_match"
    assert weak_scored["recommendation"] == "weak_match"
    assert any("bench" in s.lower() for s in strong_scored["strengths"])
    assert "FastAPI" in weak_scored["missing"]


def test_hard_vs_soft_requirement_scoring_difference():
    jd_req = {
        "hard_requirements": [{"type": "skill", "value": "Python", "detail": "required"}],
        "soft_requirements": [{"type": "skill", "value": "Docker", "detail": "nice to have"}],
    }
    has_hard_only = _deterministic_score_candidate(jd_req, "Skills: python", skills={"python"})
    has_soft_only = _deterministic_score_candidate(jd_req, "Skills: docker", skills={"docker"})

    assert has_hard_only["score"] > has_soft_only["score"]
    assert has_hard_only["score"] == 80
    assert has_soft_only["score"] == 20


def test_internal_narrowing_score_boosts_bench_employees():
    bench_emp = Candidate(
        id=uuid.uuid4(),
        name="Bench Dev",
        person_type="employee",
        total_experience_years=Decimal("5.0"),
    )
    over_emp = Candidate(
        id=uuid.uuid4(),
        name="Overloaded Dev",
        person_type="employee",
        total_experience_years=Decimal("5.0"),
    )
    s_bench = _deterministic_score(
        bench_emp,
        {"python"},
        ["python"],
        [],
        4.0,
        [],
        snap=UtilizationSnapshot(utilization_pct=0.0, state="bench"),
    )
    s_over = _deterministic_score(
        over_emp,
        {"python"},
        ["python"],
        [],
        4.0,
        [],
        snap=UtilizationSnapshot(utilization_pct=130.0, state="over_allocated"),
    )
    assert s_bench is not None and s_over is not None
    assert s_bench > s_over


def test_build_role_skills_gap_computes_coverage_and_bench_counts():
    jd_id = uuid.uuid4()
    parsed = {
        "hard_requirements": [
            {"type": "skill", "value": "Python"},
            {"type": "skill", "value": "Kubernetes"},
        ],
        "soft_requirements": [
            {"type": "skill", "value": "Docker"},
        ],
    }
    skills_map = SkillsMapResponse(
        total_employees=4,
        departments=["Engineering"],
        skills=[
            SkillsMapItem(
                skill="python",
                total_people=2,
                bench_count=1,
                rolling_off_count=1,
                allocated_count=0,
            ),
            SkillsMapItem(
                skill="docker",
                total_people=1,
                bench_count=0,
                rolling_off_count=0,
                allocated_count=1,
            ),
        ],
    )

    gap = build_role_skills_gap(jd_id, parsed, skills_map)
    assert gap.hard_coverage_pct == 50.0  # Python covered, Kubernetes missing
    assert gap.coverage_pct == 66.7  # 2 of 3 skills covered internally
    by_skill = {i.skill: i for i in gap.items}
    assert by_skill["python"].internal_bench == 1
    assert by_skill["kubernetes"].covered_internally is False


@pytest.mark.asyncio
async def test_parse_jd_and_score_use_llm_when_mocked(monkeypatch):
    class FakeLLM:
        async def complete_json(self, system: str, prompt: str) -> dict:
            if "extract structured requirements" in system.lower():
                return {
                    "title": "ML Engineer",
                    "summary": "Build ML systems.",
                    "hard_requirements": [{"type": "skill", "value": "PyTorch", "detail": "core"}],
                    "soft_requirements": [],
                }
            return {
                "score": 88,
                "recommendation": "strong_match",
                "reasoning": "Has PyTorch experience.",
                "matched_hard": ["PyTorch"],
                "matched_soft": [],
                "missing": [],
                "strengths": ["Strong PyTorch background"],
                "weaknesses": [],
            }

    monkeypatch.setattr("app.services.jd.get_llm", lambda: FakeLLM())
    parsed = await parse_jd("Looking for an ML Engineer with PyTorch.")
    assert parsed["title"] == "ML Engineer"
    assert parsed["hard_requirements"][0]["value"] == "PyTorch"

    scored = await score_candidate_vs_jd(parsed, "Skills: PyTorch")
    assert scored["score"] == 88
    assert scored["recommendation"] == "strong_match"
