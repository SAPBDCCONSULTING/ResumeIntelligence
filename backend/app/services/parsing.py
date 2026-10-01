from app.schemas.resume import ParsedResume
from app.services.llm import get_llm

SYSTEM_PROMPT = (
    "You are a precise resume parser. Extract structured data from the given resume text. "
    "Return ONLY a valid JSON object matching this schema exactly:\n"
    '{\n'
    '  "identity": {"name": str|null, "emails": [str], "phones": [str], "location": str|null},\n'
    '  "summary": str|null,\n'
    '  "skills": [{"name": str, "context": "claimed"|"used", "years": number|null}],\n'
    '  "experience": [{"title": str|null, "company": str|null, "company_type": "startup"|"enterprise"|"unknown", '
    '"location": str|null, "start_date": "YYYY-MM-DD"|"YYYY-MM"|null, "end_date": "YYYY-MM-DD"|"YYYY-MM"|null, '
    '"is_current": bool, "description": str|null}],\n'
    '  "education": [{"degree": str|null, "institute": str|null, "year": int|null}],\n'
    '  "certifications": [str],\n'
    '  "links": [str]\n'
    '}\n'
    "Rules:\n"
    '- Set each skill "context" to "claimed" if it appears in a skills summary section, '
    'or "used" if it appears inside a job description/experience. Set "years" only when explicitly stated.\n'
    '- Infer company_type: "startup" for early-stage or VC-backed companies, "enterprise" for large/corporate, else "unknown".\n'
    "- Dates: use YYYY-MM-DD or YYYY-MM when known, otherwise null. Set is_current=true when the end date is present/current.\n"
    "- Never fabricate values; use null when a field is absent."
)


async def parse_resume_text(text: str) -> ParsedResume:
    llm = get_llm()
    raw = await llm.complete_json(SYSTEM_PROMPT, text)
    return ParsedResume.model_validate(raw)
