import uuid
from datetime import date, timedelta
from decimal import Decimal

from app.models.candidate import Candidate
from app.schemas.allocation import UtilizationSnapshot
from app.schemas.search import SearchFilters
from app.services.people import _split_skills
from app.services.search import _fallback_intent, _matches_availability, _merge, _rank


def test_fallback_intent_extracts_employee_bench_and_skills():
    filters = _fallback_intent("bench employees who know Python and React in Bangalore with 4+ years")
    assert "employee" in filters.person_types
    assert "bench" in filters.utilization_states
    assert filters.availability == "ready_now"
    assert "python" in filters.skills
    assert "react" in filters.skills
    assert filters.location == "bangalore"
    assert filters.min_experience_years == 4.0


def test_merge_explicit_segment_overrides_intent_person_type():
    intent = SearchFilters(skills=["python"], person_types=["employee"])
    explicit = SearchFilters(person_types=["candidate"])
    merged = _merge(intent, explicit)
    assert merged.person_types == ["candidate"]
    assert merged.skills == ["python"]


def test_availability_filters_employees_and_candidates_uniformly():
    today = date.today()
    bench_emp = Candidate(id=uuid.uuid4(), name="Bench Dev", person_type="employee")
    bench_snap = UtilizationSnapshot(utilization_pct=0.0, state="bench", available_from=today)

    rolling_emp = Candidate(id=uuid.uuid4(), name="Rolling Dev", person_type="employee")
    rolling_snap = UtilizationSnapshot(
        utilization_pct=80.0,
        state="rolling_off",
        available_from=today + timedelta(days=15),
        rolling_off_date=today + timedelta(days=14),
    )

    immediate_cand = Candidate(
        id=uuid.uuid4(), name="Fast Joiner", person_type="candidate", notice_period_days=15
    )
    slow_cand = Candidate(
        id=uuid.uuid4(), name="Slow Joiner", person_type="candidate", notice_period_days=90
    )

    ready_filter = SearchFilters(availability="ready_now")
    assert _matches_availability(bench_emp, bench_snap, ready_filter) is True
    assert _matches_availability(rolling_emp, rolling_snap, ready_filter) is False
    assert _matches_availability(immediate_cand, None, ready_filter) is True
    assert _matches_availability(slow_cand, None, ready_filter) is False

    within_30_filter = SearchFilters(availability="within_30_days")
    assert _matches_availability(rolling_emp, rolling_snap, within_30_filter) is True
    assert _matches_availability(slow_cand, None, within_30_filter) is False


def test_rank_prefers_bench_employee_over_overallocated_employee():
    filters = SearchFilters(skills=["python"], min_experience_years=4)

    bench_emp = Candidate(
        id=uuid.uuid4(),
        name="Bench Python Dev",
        person_type="employee",
        designation="Senior Engineer",
        department="Engineering",
        total_experience_years=Decimal("5.0"),
    )
    busy_emp = Candidate(
        id=uuid.uuid4(),
        name="Busy Python Dev",
        person_type="employee",
        designation="Senior Engineer",
        department="Engineering",
        total_experience_years=Decimal("5.0"),
    )

    bench_snap = UtilizationSnapshot(utilization_pct=0.0, state="bench")
    busy_snap = UtilizationSnapshot(utilization_pct=120.0, state="over_allocated")

    r_bench = _rank(bench_emp, ["python", "docker"], filters, 0.8, bench_snap)
    r_busy = _rank(busy_emp, ["python", "docker"], filters, 0.8, busy_snap)

    assert r_bench.match_score > r_busy.match_score
    assert r_bench.utilization_state == "bench"
    assert any("bench" in w.lower() for w in r_bench.why)


def test_split_skills_handles_delimiters():
    assert _split_skills("Python, FastAPI; PostgreSQL | Docker") == [
        "Python",
        "FastAPI",
        "PostgreSQL",
        "Docker",
    ]
    assert _split_skills("") == []
