import uuid
from datetime import date

from app.schemas.search import SearchResultItem
from app.services.chat import _compose_reply


def test_compose_reply_is_grounded_and_shows_honest_unknowns():
    emp = SearchResultItem(
        candidate_id=uuid.uuid4(),
        name="Ananya Iyer",
        person_type="employee",
        designation="Senior Backend Engineer",
        utilization_pct=0.0,
        utilization_state="bench",
        current_project=None,
        available_from=date(2026, 6, 1),
        total_experience_years=6.0,
        match_score=92.0,
    )
    emp_no_date = SearchResultItem(
        candidate_id=uuid.uuid4(),
        name="Neha Kapoor",
        person_type="employee",
        utilization_pct=100.0,
        utilization_state="allocated",
        current_project="Customer Portal",
        available_from=None,
        total_experience_years=4.5,
        match_score=74.0,
    )
    cand = SearchResultItem(
        candidate_id=uuid.uuid4(),
        name="Rohan Sharma",
        person_type="candidate",
        location="Bangalore",
        notice_period_days=None,
        total_experience_years=5.0,
        match_score=81.0,
    )

    reply = _compose_reply(
        [emp, emp_no_date, cand],
        counts={"employee": 2, "candidate": 1, "alumni": 0},
    )

    assert "Employees: 2, Candidates: 1, Alumni: 0" in reply
    assert "Ananya Iyer [Employee]" in reply
    assert "0% bench" in reply
    assert "no active project" in reply
    assert "Neha Kapoor [Employee]" in reply
    assert "Customer Portal" in reply
    assert "availability not set" in reply
    assert "Rohan Sharma [Candidate]" in reply
    assert "unknown notice" in reply


def test_compose_reply_empty_results():
    assert _compose_reply([]) == "No matching employees, candidates, or alumni found."
