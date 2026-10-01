import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.chat import ChatResponse
from app.schemas.search import SearchRequest
from app.services.search import _merge, extract_intent, search
from app.services.shortlist import create_shortlist

_sessions: dict[str, dict[str, Any]] = {}

FOLLOWUP_RE = re.compile(r"^(and|which of|of those|of these|those|these|them|who of)\b", re.IGNORECASE)


async def chat(
    db: AsyncSession, session_id: str, message: str, user_id: uuid.UUID
) -> ChatResponse:
    state = _sessions.setdefault(session_id, {"query": "", "filters": None, "ids": []})
    m = message.strip()
    low = m.lower()

    if "shortlist" in low:
        if not state["ids"]:
            return ChatResponse(reply="No candidates in context yet — run a search first, then shortlist.")
        name = "Shortlist"
        mm = re.search(r"(?:as|to)\s+[\"']?([A-Za-z0-9 _-]+)", m)
        if mm:
            name = mm.group(1).strip()
        sl = await create_shortlist(db, name, user_id, state["ids"])
        return ChatResponse(
            reply=f"Shortlisted {len(state['ids'])} candidate(s) to \"{sl.name}\".",
            action="shortlisted",
            detail=f"{len(state['ids'])} candidates added",
        )

    if "export" in low:
        return ChatResponse(reply="Export the shortlist (CSV) from the Shortlists page.", action="exported")

    followup = bool(FOLLOWUP_RE.match(low))
    new_filters = await extract_intent(m)

    if followup and state["filters"] is not None:
        filters = _merge(state["filters"], new_filters)
        query = state["query"]
    else:
        filters = new_filters
        query = m

    resp = await search(db, SearchRequest(query=query, filters=filters, limit=10))

    state["query"] = query
    state["filters"] = filters
    state["ids"] = [r.candidate_id for r in resp.results]

    return ChatResponse(reply=_compose_reply(resp.results), candidates=resp.results)


def _compose_reply(results) -> str:
    if not results:
        return "No matching candidates found."
    lines = [f"Found {len(results)} candidate(s):"]
    for i, r in enumerate(results, 1):
        name = r.name or "Unknown"
        exp = f"{r.total_experience_years}y" if r.total_experience_years is not None else "?y"
        notice = f"{r.notice_period_days}d" if r.notice_period_days is not None else "unknown notice"
        lines.append(f"{i}. {name} — {r.location or '?'} · {exp} · {notice} · {round(r.match_score)}%")
    return "\n".join(lines)
