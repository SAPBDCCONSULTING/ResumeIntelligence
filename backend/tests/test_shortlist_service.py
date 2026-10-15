"""End-to-end shortlist generation at the service layer (DB + faked LLM/Qdrant)."""
from sqlalchemy import func, select

from app.models.jd import JDShortlist
from app.services.jd import generate_shortlist


async def test_shortlist_is_persisted_with_grounded_explanations(
    db, make_candidate, make_jd, fake_llm, fake_vectors
):
    strong = await make_candidate(
        name="Strong Dev",
        skills=("Python", "FastAPI", "Docker"),
        years=6,
        location="Bangalore",
    )
    await make_candidate(name="Frontend Dev", skills=("CSS", "HTML"), years=2, location="Delhi")

    jd = await make_jd()
    results = await generate_shortlist(db, jd.id)

    assert [r["name"] for r in results] == ["Strong Dev", "Frontend Dev"]
    assert results[0]["score"] >= results[1]["score"]

    rows = (await db.scalars(select(JDShortlist))).all()
    assert len(rows) == 2
    assert all(r.status == "done" for r in rows)
    assert all(r.reasoning for r in rows), "every score must carry a grounded explanation"
    assert all(isinstance(r.matched_hard, list) for r in rows)

    strong_row = next(r for r in rows if r.candidate_id == strong.id)
    assert "Python" in strong_row.matched_hard
    assert "FastAPI" in strong_row.matched_hard
    assert strong_row.recommendation == "strong_match"


async def test_regeneration_updates_instead_of_duplicating(
    db, make_candidate, make_jd, fake_llm, fake_vectors
):
    await make_candidate(name="Solo Candidate", skills=("Python", "FastAPI"), years=6)
    jd = await make_jd()

    first = await generate_shortlist(db, jd.id)
    second = await generate_shortlist(db, jd.id)

    assert len(first) == len(second) == 1
    rows = (await db.scalars(select(JDShortlist))).all()
    assert len(rows) == 1
    assert rows[0].score == second[0]["score"]


async def test_scoring_failure_for_one_candidate_does_not_abort_the_run(
    db, make_candidate, make_jd, fake_llm, fake_vectors, monkeypatch
):
    class ExplodingLLM:
        def __init__(self, inner):
            self._inner = inner

        async def complete_json(self, system, prompt):
            if "Exploding Candidate" in prompt:
                raise RuntimeError("LLM hiccup")
            return await self._inner.complete_json(system, prompt)

    from app.services import jd as jd_service

    await make_candidate(name="Good Candidate", skills=("Python",), years=5)
    await make_candidate(name="Exploding Candidate", skills=("Rust",), years=5)
    monkeypatch.setattr(jd_service, "get_llm", lambda: ExplodingLLM(fake_llm))

    jd = await make_jd()
    results = await generate_shortlist(db, jd.id)

    names = [r["name"] for r in results]
    assert names == ["Good Candidate"], "one bad candidate must not abort the whole run"


async def test_archived_candidates_never_reach_the_llm(
    db, make_candidate, make_jd, fake_llm, fake_vectors
):
    await make_candidate(name="Rejected", skills=("Python", "FastAPI"), archived=True)
    jd = await make_jd()

    results = await generate_shortlist(db, jd.id)

    assert results == []
    assert fake_llm.scoring_calls == []
    assert (await db.scalar(select(func.count()).select_from(JDShortlist))) == 0


async def test_missing_jd_raises(db, fake_llm, fake_vectors):
    import uuid

    try:
        await generate_shortlist(db, uuid.uuid4())
    except ValueError as exc:
        assert "not found" in str(exc)
    else:
        raise AssertionError("expected ValueError for unknown JD")
