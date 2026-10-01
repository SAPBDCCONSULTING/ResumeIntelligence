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


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_users()
    await seed_resumes()
    await engine.dispose()
    print("Done. Demo users:", ", ".join(u["email"] for u in DEMO_USERS))


if __name__ == "__main__":
    asyncio.run(main())


