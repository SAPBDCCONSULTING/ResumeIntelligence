"""HR & Talent Copilot over employees, utilization, skills, open roles, and candidates."""

import re
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.jd import JobDescription
from app.schemas.chat import ChatResponse
from app.schemas.search import SearchRequest, SearchResultItem
from app.services.jd import compute_role_skills_gap
from app.services.search import _merge, extract_intent, search
from app.services.shortlist import create_shortlist

_sessions: dict[str, dict[str, Any]] = {}

FOLLOWUP_RE = re.compile(r"^(and|which of|of those|of these|those|these|them|who of)\b", re.IGNORECASE)
ROLE_GAP_RE = re.compile(r"\b(open roles?|skills?\s*gap|demand|missing skills?)\b", re.IGNORECASE)


async def chat(
    db: AsyncSession, session_id: str, message: str, user_id: uuid.UUID
) -> ChatResponse:
    state = _sessions.setdefault(session_id, {"query": "", "filters": None, "ids": []})
    m = message.strip()
    low = m.lower()

    if "shortlist" in low:
        if not state["ids"]:
            return ChatResponse(reply="No people in context yet — ask a search question first, then shortlist.")
        name = "Shortlist"
        mm = re.search(r"(?:as|to)\s+[\"']?([A-Za-z0-9 _-]+)", m)
        if mm:
            name = mm.group(1).strip()
        sl = await create_shortlist(db, name, user_id, state["ids"])
        return ChatResponse(
            reply=f"Shortlisted {len(state['ids'])} person(s) to \"{sl.name}\".",
            action="shortlisted",
            detail=f"{len(state['ids'])} people added",
        )

    if "export" in low:
        return ChatResponse(reply="Export the shortlist (CSV) from Hiring -> Shortlists.", action="exported")

    if ROLE_GAP_RE.search(low) and not any(
        w in low for w in ("who", "employee", "candidate", "bench", "developer", "engineer")
    ):
        reply = await _roles_gap_summary(db)
        return ChatResponse(reply=reply)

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

    return ChatResponse(reply=_compose_reply(resp.results, resp.counts), candidates=resp.results)


async def _roles_gap_summary(db: AsyncSession) -> str:
    roles = (
        await db.scalars(
            select(JobDescription)
            .where(JobDescription.status == "open")
            .order_by(JobDescription.created_at.desc())
            .limit(8)
        )
    ).all()
    if not roles:
        return "There are no open roles right now."

    lines = [f"Open roles ({len(roles)}) and internal skills coverage:"]
    for i, role in enumerate(roles, 1):
        gap = await compute_role_skills_gap(db, role)
        missing = [it.skill for it in gap.items if it.required_type == "hard" and not it.covered_internally]
        gap_note = f"missing internally: {', '.join(missing)}" if missing else "all hard skills covered internally"
        dept = f" ({role.department})" if role.department else ""
        lines.append(f"{i}. {role.title}{dept} — {gap.hard_coverage_pct}% hard-skill coverage · {gap_note}")
    return "\n".join(lines)


def _compose_reply(results: list[SearchResultItem], counts: dict[str, int] | None = None) -> str:
    if not results:
        return "No matching employees, candidates, or alumni found."

    seg = ""
    if counts:
        seg = (
            f" (Employees: {counts.get('employee', 0)}, "
            f"Candidates: {counts.get('candidate', 0)}, "
            f"Alumni: {counts.get('alumni', 0)})"
        )
    lines = [f"Found {len(results)} match(es){seg}:"]
    for i, r in enumerate(results, 1):
        name = r.name or "Unknown"
        exp = f"{r.total_experience_years}y" if r.total_experience_years is not None else "?y"
        if r.person_type == "employee":
            util = (
                f"{round(r.utilization_pct)}% {r.utilization_state.replace('_', ' ')}"
                if r.utilization_pct is not None and r.utilization_state
                else "utilization not set"
            )
            avail = f"free {r.available_from}" if r.available_from else "availability not set"
            proj = r.current_project or "no active project"
            lines.append(f"{i}. {name} [Employee] — {util} · {proj} · {avail} · {exp} · {round(r.match_score)}%")
        else:
            tag = "Alumni" if r.person_type == "alumni" else "Candidate"
            notice = f"{r.notice_period_days}d notice" if r.notice_period_days is not None else "unknown notice"
            lines.append(f"{i}. {name} [{tag}] — {r.location or '?'} · {exp} · {notice} · {round(r.match_score)}%")
    return "\n".join(lines)
