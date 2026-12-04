import uuid
from datetime import date, timedelta

from app.models.allocation import Allocation
from app.services.utilization import compute_utilization


def _alloc(
    project: str,
    percent: int,
    start: date,
    end: date | None = None,
) -> Allocation:
    return Allocation(
        id=uuid.uuid4(),
        person_id=uuid.uuid4(),
        project_name=project,
        role_name="Engineer",
        percent=percent,
        start_date=start,
        end_date=end,
    )


def test_bench_when_no_allocations():
    today = date(2026, 6, 1)
    snap = compute_utilization([], capacity_fte=1.0, as_of=today)

    assert snap.utilization_pct == 0.0
    assert snap.state == "bench"
    assert snap.current_project is None
    assert snap.available_from == today


def test_bench_below_25_percent():
    today = date(2026, 6, 1)
    allocs = [_alloc("Internal Tooling", 20, today - timedelta(days=10), today + timedelta(days=60))]
    snap = compute_utilization(allocs, capacity_fte=1.0, as_of=today)

    assert snap.utilization_pct == 20.0
    assert snap.state == "bench"
    assert snap.current_project == "Internal Tooling"
    assert snap.available_from == today


def test_allocated_and_part_time_fte_scaling():
    today = date(2026, 6, 1)
    allocs = [_alloc("Billing Revamp", 50, today - timedelta(days=5), today + timedelta(days=90))]
    snap = compute_utilization(allocs, capacity_fte=0.5, as_of=today)

    assert snap.utilization_pct == 100.0
    assert snap.state == "allocated"
    assert snap.available_from == today + timedelta(days=91)


def test_rolling_off_within_30_days():
    today = date(2026, 6, 1)
    end_d = today + timedelta(days=15)
    allocs = [_alloc("Search v1", 80, today - timedelta(days=30), end_d)]
    snap = compute_utilization(allocs, capacity_fte=1.0, as_of=today)

    assert snap.utilization_pct == 80.0
    assert snap.state == "rolling_off"
    assert snap.rolling_off_date == end_d
    assert snap.available_from == end_d + timedelta(days=1)


def test_over_allocated_sums_multiple_active_projects():
    today = date(2026, 6, 1)
    allocs = [
        _alloc("Project A", 75, today - timedelta(days=20), today + timedelta(days=40)),
        _alloc("Project B", 50, today - timedelta(days=5), today + timedelta(days=10)),
    ]
    snap = compute_utilization(allocs, capacity_fte=1.0, as_of=today)

    assert snap.utilization_pct == 125.0
    assert snap.state == "over_allocated"
    assert snap.current_project == "Project A, Project B"
    # Drops from 125% to 75% after Project B ends, then to 0% after Project A ends (+41d)
    assert snap.available_from == today + timedelta(days=41)


def test_open_ended_allocation_leaves_available_from_unknown():
    today = date(2026, 6, 1)
    allocs = [_alloc("Core Platform", 100, today - timedelta(days=60), None)]
    snap = compute_utilization(allocs, capacity_fte=1.0, as_of=today)

    assert snap.utilization_pct == 100.0
    assert snap.state == "allocated"
    assert snap.available_from is None
    assert snap.rolling_off_date is None


def test_ignores_past_and_future_allocations():
    today = date(2026, 6, 1)
    allocs = [
        _alloc("Past Project", 100, today - timedelta(days=90), today - timedelta(days=1)),
        _alloc("Future Project", 100, today + timedelta(days=10), today + timedelta(days=60)),
    ]
    snap = compute_utilization(allocs, capacity_fte=1.0, as_of=today)

    assert snap.utilization_pct == 0.0
    assert snap.state == "bench"
    assert snap.current_project is None
