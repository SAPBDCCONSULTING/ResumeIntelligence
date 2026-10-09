"""HTTP-level tests for the JD -> shortlist endpoints (real ASGI app, faked LLM/Qdrant)."""
import uuid

import httpx
import pytest
from httpx import ASGITransport

from app.main import app


@pytest.fixture
async def client():
    async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _create_jd(client, headers, text: str = "We are hiring a senior backend engineer") -> dict:
    res = await client.post("/api/v1/jd", json={"text": text}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


async def test_endpoints_require_auth(client):
    res = await client.get("/api/v1/jd")
    assert res.status_code == 401

    res = await client.post("/api/v1/jd", json={"text": "x" * 40})
    assert res.status_code == 401


async def test_create_parse_and_list_jd(client, auth_headers, fake_llm):
    jd = await _create_jd(client, auth_headers)

    assert jd["title"] == "Senior Backend Developer"
    assert jd["id"]
    parsed = jd["parsed_requirements"]
    assert [r["value"] for r in parsed["hard_requirements"]] == ["5", "Python", "FastAPI"]
    assert parsed["soft_requirements"][0]["type"] == "skill"
    assert len(fake_llm.parse_calls) == 1

    listing = await client.get("/api/v1/jd", headers=auth_headers)
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [jd["id"]]

    single = await client.get(f"/api/v1/jd/{jd['id']}", headers=auth_headers)
    assert single.status_code == 200
    assert single.json()["description"] == "We are hiring a senior backend engineer"


async def test_unknown_jd_returns_404(client, auth_headers):
    missing = str(uuid.uuid4())

    assert (await client.get(f"/api/v1/jd/{missing}", headers=auth_headers)).status_code == 404
    assert (
        await client.post(f"/api/v1/jd/{missing}/shortlist", headers=auth_headers)
    ).status_code == 404
    assert (await client.get(f"/api/v1/jd/{missing}/shortlist", headers=auth_headers)).status_code == 404


async def test_generate_then_read_back_shortlist(
    client, auth_headers, make_candidate, fake_llm, fake_vectors
):
    strong = await make_candidate(
        name="Strong Dev", skills=("Python", "FastAPI", "Docker"), years=6, location="Bangalore"
    )
    weak = await make_candidate(name="Frontend Dev", skills=("CSS",), years=2, location="Delhi")

    jd = await _create_jd(client, auth_headers)

    res = await client.post(f"/api/v1/jd/{jd['id']}/shortlist", headers=auth_headers)
    assert res.status_code == 200, res.text
    ranked = res.json()

    assert [r["name"] for r in ranked] == ["Strong Dev", "Frontend Dev"]
    assert ranked[0]["score"] >= ranked[1]["score"]
    assert ranked[0]["candidate_id"] == str(strong.id)
    assert ranked[0]["reasoning"], "explanations must be grounded, not empty"
    assert ranked[0]["recommendation"] in {"strong_match", "good_match", "potential_match", "weak_match"}
    assert weak.id

    # ...and the persisted shortlist reads back identically
    read_back = await client.get(f"/api/v1/jd/{jd['id']}/shortlist", headers=auth_headers)
    assert read_back.status_code == 200
    persisted = read_back.json()
    assert persisted == ranked


async def test_tied_scores_round_trip_in_the_same_order(
    client, auth_headers, make_candidate, fake_llm, fake_vectors
):
    """Equal scores must not reshuffle between generate and read-back."""
    for i in range(3):
        await make_candidate(
            name=f"Twin {i}", skills=("Python", "FastAPI"), years=5, location="Bangalore"
        )

    jd = await _create_jd(client, auth_headers)

    url = f"/api/v1/jd/{jd['id']}/shortlist"
    ranked = (await client.post(url, headers=auth_headers)).json()
    read_back = (await client.get(url, headers=auth_headers)).json()

    assert len(ranked) == 3
    assert len({r["score"] for r in ranked}) == 1, "these candidates are deliberate ties"
    assert read_back == ranked


async def test_shortlist_survives_qdrant_outage(
    client, auth_headers, make_candidate, fake_llm, fake_vectors
):
    await make_candidate(name="Solo", skills=("Python", "FastAPI"), years=5)
    fake_vectors.set_error(ConnectionError("qdrant unreachable"))

    jd = await _create_jd(client, auth_headers)
    res = await client.post(f"/api/v1/jd/{jd['id']}/shortlist", headers=auth_headers)

    assert res.status_code == 200, res.text
    assert [r["name"] for r in res.json()] == ["Solo"]
