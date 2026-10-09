"""Seed the database with demo users and synthetic resumes."""
import asyncio
import random
import uuid
from decimal import Decimal

from sqlalchemy import func, select

from app.core.security import get_password_hash
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
from app.models.candidate import Candidate
from app.models.jd import JobDescription
from app.models.user import User
from app.services.ingestion import create_text_ingestion
from scripts.generate_samples import generate_resumes

DEMO_USERS = [
    {"email": "admin@example.com", "password": "admin123", "name": "Admin", "role": "admin"},
    {"email": "recruiter@example.com", "password": "recruiter123", "name": "Priya Recruiter", "role": "recruiter"},
    {"email": "rahul@example.com", "password": "recruiter123", "name": "Rahul Recruiter", "role": "recruiter"},
]


async def seed_users() -> None:
    async with AsyncSessionLocal() as session:
        for u in DEMO_USERS:
            existing = await session.scalar(select(User).where(User.email == u["email"]))
            if existing is None:
                session.add(
                    User(
                        email=u["email"],
                        password_hash=get_password_hash(u["password"]),
                        name=u["name"],
                        role=u["role"],
                    )
                )
        await session.commit()


async def seed_resumes() -> None:
    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(func.count()).select_from(Candidate))
        if (existing or 0) > 0:
            print("Candidates already exist — skipping resume seeding.")
            return

    resumes = generate_resumes(unique=14, duplicate_personas=2)
    random.seed(7)
    async with AsyncSessionLocal() as session:
        created: list[uuid.UUID] = []
        for r in resumes:
            resume = await create_text_ingestion(session, r["text"], "naukri")
            created.append(resume.candidate_id)

        # Pre-fill notice/CTC for ~2/3 of candidates (simulating prior enrichment responses),
        # leaving the rest missing so the Enrichment page still has work to demo.
        for i, cid in enumerate(created):
            if i % 3 == 0:
                continue
            c = await session.get(Candidate, cid)
            if c is not None:
                c.notice_period_days = random.choice([15, 30, 45, 60, 90])
                c.notice_period_source = "self-declared"
                c.current_ctc = Decimal(random.choice(["8", "10", "12", "15", "18", "22", "28"]))
                c.expected_ctc = Decimal(random.choice(["12", "15", "18", "22", "25", "30", "35"]))
        await session.commit()

    print(f"Seeded {len(resumes)} synthetic resumes (parsing enqueued).")


SEED_JDS: list[dict] = [
    {
        "title": "Senior Backend Developer",
        "description": """We are looking for a Senior Backend Developer with 5+ years of experience.
Must have strong experience in Python, FastAPI, and PostgreSQL.
Nice to have: Docker, Redis, and AWS.
Location: Bangalore or remote.""",
        "summary": "Senior backend role owning API development on a Python/FastAPI/PostgreSQL stack, with cloud and container tooling as a plus.",
        "hard_requirements": [
            {"type": "experience", "value": "5", "detail": "minimum 5 years of experience"},
            {"type": "skill", "value": "Python", "detail": "strong production experience"},
            {"type": "skill", "value": "FastAPI", "detail": "building REST APIs"},
            {"type": "skill", "value": "PostgreSQL", "detail": "relational data modelling"},
        ],
        "soft_requirements": [
            {"type": "skill", "value": "Docker", "detail": "containerised deployments"},
            {"type": "skill", "value": "Redis", "detail": "caching and queues"},
            {"type": "skill", "value": "AWS", "detail": "cloud infrastructure"},
            {"type": "location", "value": "Bangalore", "detail": "or remote"},
        ],
    },
    {
        "title": "Frontend Engineer",
        "description": """Frontend Engineer needed! 3+ years experience.
Must know React, Next.js, and TypeScript.
Nice to have: Tailwind CSS, Redux.
Location: Delhi NCR.""",
        "summary": "Frontend engineering role building React/Next.js products in TypeScript, with styling and state-management experience as a plus.",
        "hard_requirements": [
            {"type": "experience", "value": "3", "detail": "minimum 3 years of experience"},
            {"type": "skill", "value": "React", "detail": "component architecture"},
            {"type": "skill", "value": "Next.js", "detail": "SSR / app router"},
            {"type": "skill", "value": "TypeScript", "detail": "strict typing"},
        ],
        "soft_requirements": [
            {"type": "skill", "value": "Tailwind CSS", "detail": "utility-first styling"},
            {"type": "skill", "value": "Redux", "detail": "state management"},
            {"type": "location", "value": "Delhi NCR", "detail": "on-site/hybrid"},
        ],
    },
    {
        "title": "ML Engineer",
        "description": """ML Engineer to join our AI team.
Requires 4+ years of experience, Python, PyTorch, and NLP.
Nice to have: LLM finetuning, Qdrant, Docker.""",
        "summary": "Machine learning role building NLP models in PyTorch, with LLM fine-tuning and vector-search experience as a plus.",
        "hard_requirements": [
            {"type": "experience", "value": "4", "detail": "minimum 4 years of experience"},
            {"type": "skill", "value": "Python", "detail": "ml engineering"},
            {"type": "skill", "value": "PyTorch", "detail": "model training"},
            {"type": "skill", "value": "NLP", "detail": "text understanding"},
        ],
        "soft_requirements": [
            {"type": "skill", "value": "LLM finetuning", "detail": "open-weight model adaptation"},
            {"type": "skill", "value": "Qdrant", "detail": "vector search"},
            {"type": "skill", "value": "Docker", "detail": "model serving"},
        ],
    },
]


async def seed_jds() -> None:
    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(func.count()).select_from(JobDescription))
        if (existing or 0) > 0:
            print("JDs already exist — skipping JD seeding.")
            return

        user = await session.scalar(select(User).where(User.email == "admin@example.com"))
        if not user:
            return

        print("Seeding JDs...")
        for jd in SEED_JDS:
            parsed = {
                "title": jd["title"],
                "summary": jd["summary"],
                "hard_requirements": jd["hard_requirements"],
                "soft_requirements": jd["soft_requirements"],
            }
            session.add(
                JobDescription(
                    title=jd["title"],
                    description=jd["description"],
                    parsed_requirements=parsed,
                    created_by=user.id,
                )
            )
        await session.commit()
        print("Seeded JDs.")

async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_users()
    await seed_resumes()
    await seed_jds()
    await engine.dispose()
    print("Done. Demo users:", ", ".join(u["email"] for u in DEMO_USERS))


if __name__ == "__main__":
    asyncio.run(main())


