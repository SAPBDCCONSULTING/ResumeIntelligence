"""JD parsing + requirement helpers (no DB, no network)."""
import pytest

from app.services.jd import (
    build_search_query,
    min_experience_years,
    normalize_requirement,
    normalize_requirements,
    parse_jd,
    required_skills,
    target_locations,
)


async def test_parse_jd_returns_structured_requirements(fake_llm):
    parsed = await parse_jd("We need a Python backend engineer with 5+ years.")

    assert parsed["title"] == "Senior Backend Developer"
    assert parsed["summary"]
    assert all(isinstance(r, dict) and {"type", "value"} <= set(r) for r in parsed["hard_requirements"])
    assert len(fake_llm.parse_calls) == 1


async def test_parse_jd_repairs_malformed_llm_output(fake_llm):
    fake_llm.parse_result = {"title": "Ops Engineer", "hard_requirements": "not-a-list"}

    parsed = await parse_jd("Some job description text goes here.")

    assert parsed["hard_requirements"] == []
    assert parsed["soft_requirements"] == []
    assert parsed["summary"] == ""


def test_requirement_helpers_accept_both_schemas():
    # LLM schema (dicts) and the legacy seeded schema (plain strings)
    mixed = normalize_requirements(
        [
            {"type": "skill", "value": "Python", "detail": "core"},
            "FastAPI",
            {"type": "experience", "value": "5", "detail": "min 5 years"},
            {"value": "  "},
            None,
        ]
    )

    assert [r["value"] for r in mixed] == ["Python", "FastAPI", "5"]
    assert mixed[1] == {"type": "skill", "value": "FastAPI", "detail": None}
    assert normalize_requirement("")["value"] == ""
    assert normalize_requirements("not-a-list") == []


def test_experience_and_location_extraction():
    parsed = {
        "hard_requirements": [
            {"type": "experience", "value": "5", "detail": "minimum five years"},
            {"type": "skill", "value": "Python", "detail": None},
        ],
        "soft_requirements": [
            {"type": "location", "value": "Bangalore", "detail": "or remote"},
            {"type": "skill", "value": "Docker", "detail": None},
        ],
    }

    assert min_experience_years(parsed) == 5
    assert required_skills(parsed) == ["python"]
    assert target_locations(parsed) == ["bangalore"]


def test_experience_extracted_from_plain_string_requirements():
    parsed = {"hard_requirements": ["4+ years experience", "React"]}

    # Legacy string entries are treated as skills, but the "N+ years" phrasing
    # is still recognised.
    assert min_experience_years(parsed) == 4


def test_build_search_query_flattens_requirements():
    class _JD:
        title = "Backend Engineer"

    parsed = {
        "summary": "Build APIs.",
        "hard_requirements": [{"type": "skill", "value": "Python", "detail": "core"}],
        "soft_requirements": [{"type": "skill", "value": "Docker", "detail": "containers"}],
    }

    query = build_search_query(_JD(), parsed)

    assert query == "Backend Engineer Build APIs. Python core Docker containers"


def test_required_skills_normalises_aliases():
    parsed = {"hard_requirements": [{"type": "skill", "value": "PostgreSQL", "detail": None}]}

    assert required_skills(parsed) == ["sql"]


@pytest.mark.parametrize("value,expected", [("Python", "python"), ("React.js", "react")])
def test_normalize_requirement_normalises_skill_values(value, expected):
    from app.services.skill_normalize import normalize_skill

    assert normalize_skill(value) == expected
