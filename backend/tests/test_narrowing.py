"""Hybrid retrieval: Qdrant semantics fused with Postgres-side signals.

None of these tests call an LLM — narrowing must be cheap by construction.
"""
from app.services.jd import (
    RETRIEVAL_POOL,
    SCORING_POOL,
    _deterministic_score,
    narrow_candidates,
)


def _candidate_stub(**kwargs):
    class C:
        total_experience_years = kwargs.get("years")
        location = kwargs.get("location")

    return C()


def test_deterministic_score_prefers_matching_skills_and_experience():
    parsed = {
        "hard_requirements": [
            {"type": "skill", "value": "Python", "detail": None},
            {"type": "skill", "value": "FastAPI", "detail": None},
            {"type": "experience", "value": "5", "detail": None},
        ],
        "soft_requirements": [{"type": "skill", "value": "Docker", "detail": None}],
    }
    from app.services.jd import nice_to_have_skills, required_skills

    hard = required_skills(parsed)
    soft = nice_to_have_skills(parsed)

    strong = _deterministic_score(
        _candidate_stub(years=6, location="Bangalore"),
        {"python", "fastapi", "docker"},
        hard, soft, 5, ["bangalore"],
    )
    weak = _deterministic_score(
        _candidate_stub(years=1, location="Delhi"),
        {"java"},
        hard, soft, 5, ["bangalore"],
    )

    assert strong is not None and weak is not None
    assert strong > weak
    assert 0.0 <= weak < strong <= 1.0


def test_deterministic_score_is_none_without_signals():
    assert _deterministic_score(_candidate_stub(), set(), [], [], None, []) is None


async def test_narrowing_is_capped_and_never_calls_an_llm(db, make_candidate, make_jd, fake_llm):
    for i in range(40):
        await make_candidate(name=f"Cand {i}", skills=("Python", "FastAPI"))

    jd = await make_jd()
    pool = await narrow_candidates(db, jd, jd.parsed_requirements)

    assert 0 < len(pool) <= RETRIEVAL_POOL
    assert fake_llm.calls == []  # retrieval must not involve an LLM


async def test_semantic_ranking_wins_the_tie(db, make_candidate, make_jd, fake_vectors):
    a = await make_candidate(name="A", skills=("Python",))
    b = await make_candidate(name="B", skills=("Python",))
    c = await make_candidate(name="C", skills=("Python",))
    fake_vectors.set_results([(str(b.id), 0.95), (str(c.id), 0.9), (str(a.id), 0.2)])

    jd = await make_jd()
    pool = await narrow_candidates(db, jd, jd.parsed_requirements)

    assert [p.id for p in pool] == [b.id, c.id, a.id]


async def test_narrowing_survives_qdrant_being_down(db, make_candidate, make_jd, fake_vectors):
    await make_candidate(name="Only one", skills=("Python", "FastAPI"))
    fake_vectors.set_error(ConnectionError("qdrant unreachable"))

    jd = await make_jd()
    pool = await narrow_candidates(db, jd, jd.parsed_requirements)

    assert len(pool) == 1  # Postgres-only fallback still narrows something


async def test_archived_candidates_are_excluded(db, make_candidate, make_jd, fake_vectors):
    await make_candidate(name="Active", skills=("Python", "FastAPI"))
    await make_candidate(name="Rejected", skills=("Python", "FastAPI"), archived=True)

    jd = await make_jd()
    pool = await narrow_candidates(db, jd, jd.parsed_requirements)

    assert [p.name for p in pool] == ["Active"]


async def test_pool_is_ordered_by_fused_fit(db, make_candidate, make_jd, fake_vectors):
    strong = await make_candidate(
        name="Strong", skills=("Python", "FastAPI", "Docker"), years=7, location="Bangalore"
    )
    weak = await make_candidate(
        name="Weak", skills=("CSS",), years=1, location="Delhi"
    )
    fake_vectors.set_results([])  # no semantic signal: Postgres side decides

    jd = await make_jd()
    pool = await narrow_candidates(db, jd, jd.parsed_requirements)

    assert [p.name for p in pool] == ["Strong", "Weak"]
    assert strong in pool and weak in pool


async def test_scoring_pool_is_capped(db, make_candidate, make_jd, fake_llm, fake_vectors):
    """The LLM only ever sees SCORING_POOL candidates, never the whole table."""
    from app.services.jd import generate_shortlist

    for i in range(SCORING_POOL + 10):
        await make_candidate(name=f"Candidate {i}", skills=("Python", "FastAPI"))

    jd = await make_jd()
    results = await generate_shortlist(db, jd.id)

    assert len(results) <= SCORING_POOL
    assert len(fake_llm.scoring_calls) == len(results)
    assert len(fake_llm.scoring_calls) <= SCORING_POOL
