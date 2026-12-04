"""Seed the database with demo users, synthetic resumes, employees/allocations, and JDs."""
import asyncio
import random
import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.core.security import get_password_hash
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
from app.models.allocation import Allocation
from app.models.candidate import Candidate
from app.models.jd import JobDescription
from app.models.user import User
from app.schemas.people import PersonCreateRequest
from app.services.ingestion import create_text_ingestion
from app.services.people import create_person
from app.services.utilization import _sync_person_project_summary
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
        "department": "Engineering",
        "status": "open",
        "redeploy_cost_hint": "Internal bench match available (₹0 sourcing cost, immediate start)",
        "hire_cost_hint": "External hire: ~₹3.5L sourcing cost + 30–60d notice",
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
        "department": "Engineering",
        "status": "open",
        "redeploy_cost_hint": "Internal engineers currently allocated; redeploy only if backfill exists",
        "hire_cost_hint": "External hire: ~₹2.5L sourcing cost + 30d notice",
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
        "department": "Data & AI",
        "status": "open",
        "redeploy_cost_hint": "Internal Staff ML Engineer rolling off in 14 days (₹0 sourcing fee)",
        "hire_cost_hint": "External hire: ~₹4.5L sourcing cost + 45–60d notice",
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
    {
        "title": "Platform DevOps Engineer",
        "department": "Cloud & Infra",
        "status": "open",
        "redeploy_cost_hint": "Internal DevOps staff is over-allocated (125%); prefer external hire",
        "hire_cost_hint": "External hire recommended: ~₹3L sourcing cost + 30–45d notice",
        "description": """Platform DevOps Engineer with 3+ years of cloud automation experience.
Must have AWS, Docker, Kubernetes, and CI/CD.
Nice to have: Terraform, Python.
Location: Remote.""",
        "summary": "Infrastructure role managing AWS, Kubernetes clusters, and CI/CD pipelines across production services.",
        "hard_requirements": [
            {"type": "experience", "value": "3", "detail": "minimum 3 years of experience"},
            {"type": "skill", "value": "AWS", "detail": "cloud infrastructure"},
            {"type": "skill", "value": "Docker", "detail": "container runtime"},
            {"type": "skill", "value": "Kubernetes", "detail": "orchestration"},
            {"type": "skill", "value": "CI/CD", "detail": "automation pipelines"},
        ],
        "soft_requirements": [
            {"type": "skill", "value": "Terraform", "detail": "infrastructure as code"},
            {"type": "skill", "value": "Python", "detail": "tooling scripts"},
            {"type": "location", "value": "Remote", "detail": "remote friendly"},
        ],
    },
    {
        "title": "Full Stack Engineer",
        "department": "Engineering",
        "status": "open",
        "redeploy_cost_hint": "Part-time internal full-stack developer rolling off in 20 days",
        "hire_cost_hint": "External hire: ~₹3L sourcing cost + 30–45d notice",
        "description": """Full Stack Engineer with 4+ years building SaaS products.
Must know React, TypeScript, Node.js, and PostgreSQL.
Nice to have: AWS, GraphQL.""",
        "summary": "End-to-end product engineering across React/TypeScript frontend and Node.js/PostgreSQL backend.",
        "hard_requirements": [
            {"type": "experience", "value": "4", "detail": "minimum 4 years of experience"},
            {"type": "skill", "value": "React", "detail": "frontend UI"},
            {"type": "skill", "value": "TypeScript", "detail": "type-safe code"},
            {"type": "skill", "value": "Node.js", "detail": "backend APIs"},
            {"type": "skill", "value": "PostgreSQL", "detail": "database design"},
        ],
        "soft_requirements": [
            {"type": "skill", "value": "AWS", "detail": "cloud deployment"},
            {"type": "skill", "value": "GraphQL", "detail": "API schema"},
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
                    department=jd.get("department"),
                    status=jd.get("status", "open"),
                    redeploy_cost_hint=jd.get("redeploy_cost_hint"),
                    hire_cost_hint=jd.get("hire_cost_hint"),
                    created_by=user.id,
                )
            )
        await session.commit()
        print("Seeded JDs.")

SEED_EMPLOYEES = [
    {
        "name": "Ananya Iyer",
        "email": "ananya.iyer@company.internal",
        "employee_code": "EMP-101",
        "designation": "Senior Backend Engineer",
        "department": "Engineering",
        "location": "Bangalore",
        "capacity_fte": Decimal("1.00"),
        "total_experience_years": Decimal("6.0"),
        "skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
        "allocations": [],  # Bench (0%)
    },
    {
        "name": "Vikram Malhotra",
        "email": "vikram.malhotra@company.internal",
        "employee_code": "EMP-102",
        "designation": "Staff ML Engineer",
        "department": "Data & AI",
        "location": "Gurgaon, Delhi NCR",
        "capacity_fte": Decimal("1.00"),
        "total_experience_years": Decimal("7.5"),
        "skills": ["Python", "PyTorch", "NLP", "Docker", "Qdrant"],
        "allocations": [
            {"project_name": "Search Relevance v1", "role_name": "ML Lead", "percent": 80, "start_offset": -90, "end_offset": 14}  # Rolling off within 30d
        ],
    },
    {
        "name": "Neha Kapoor",
        "email": "neha.kapoor@company.internal",
        "employee_code": "EMP-103",
        "designation": "Frontend Engineer",
        "department": "Engineering",
        "location": "Noida, Delhi NCR",
        "capacity_fte": Decimal("1.00"),
        "total_experience_years": Decimal("4.5"),
        "skills": ["React", "TypeScript", "Next.js", "Tailwind CSS", "Redux"],
        "allocations": [
            {"project_name": "Customer Portal", "role_name": "Frontend Lead", "percent": 100, "start_offset": -60, "end_offset": 120}  # Allocated
        ],
    },
    {
        "name": "Rohan Nair",
        "email": "rohan.nair@company.internal",
        "employee_code": "EMP-104",
        "designation": "Platform DevOps Engineer",
        "department": "Cloud & Infra",
        "location": "Remote",
        "capacity_fte": Decimal("1.00"),
        "total_experience_years": Decimal("5.0"),
        "skills": ["AWS", "Docker", "Kubernetes", "Terraform", "CI/CD", "Python"],
        "allocations": [
            {"project_name": "Multi-Region Migration", "role_name": "Infra Lead", "percent": 75, "start_offset": -45, "end_offset": 90},
            {"project_name": "SOC2 Automation", "role_name": "Security Ops", "percent": 50, "start_offset": -15, "end_offset": 45},
        ],  # Over-allocated (125%)
    },
    {
        "name": "Meera Joshi",
        "email": "meera.joshi@company.internal",
        "employee_code": "EMP-105",
        "designation": "Full Stack Engineer",
        "department": "Engineering",
        "location": "Pune",
        "capacity_fte": Decimal("0.50"),
        "total_experience_years": Decimal("4.0"),
        "skills": ["React", "Node.js", "TypeScript", "PostgreSQL", "AWS"],
        "allocations": [
            {"project_name": "Billing Revamp", "role_name": "Full Stack Dev", "percent": 40, "start_offset": -30, "end_offset": 20}  # 40/0.5 = 80%, Rolling off
        ],
    },
    {
        "name": "Arjun Verma",
        "email": "arjun.verma@company.internal",
        "employee_code": "EMP-106",
        "designation": "QA Automation Engineer",
        "department": "Quality",
        "location": "Hyderabad",
        "capacity_fte": Decimal("1.00"),
        "total_experience_years": Decimal("3.5"),
        "skills": ["Selenium", "Java", "Python", "API Testing", "CI/CD"],
        "allocations": [],  # Bench (0%)
    },
]

SEED_ALUMNI = [
    {
        "name": "Siddharth Bansal",
        "email": "siddharth.bansal@alumni.example.com",
        "designation": "Senior Python Engineer",
        "department": "Engineering",
        "location": "Bangalore",
        "total_experience_years": Decimal("5.5"),
        "skills": ["Python", "FastAPI", "PostgreSQL", "AWS"],
    },
    {
        "name": "Kavya Menon",
        "email": "kavya.menon@alumni.example.com",
        "designation": "React Engineer",
        "department": "Engineering",
        "location": "Gurgaon, Delhi NCR",
        "total_experience_years": Decimal("4.0"),
        "skills": ["React", "TypeScript", "Next.js", "Node.js"],
    },
]


async def seed_people() -> None:
    async with AsyncSessionLocal() as session:
        existing_emp = await session.scalar(
            select(func.count()).select_from(Candidate).where(Candidate.person_type == "employee")
        )
        if (existing_emp or 0) > 0:
            print("Employees already exist — skipping employee/alumni seeding.")
            return

        today = date.today()
        for emp_data in SEED_EMPLOYEES:
            allocs = emp_data["allocations"]
            person = await create_person(
                session,
                PersonCreateRequest(
                    name=emp_data["name"],
                    email=emp_data["email"],
                    location=emp_data["location"],
                    base_location=emp_data["location"],
                    person_type="employee",
                    employee_code=emp_data["employee_code"],
                    designation=emp_data["designation"],
                    department=emp_data["department"],
                    capacity_fte=emp_data["capacity_fte"],
                    total_experience_years=emp_data["total_experience_years"],
                    skills=emp_data["skills"],
                ),
            )
            for a in allocs:
                session.add(
                    Allocation(
                        person_id=person.id,
                        project_name=a["project_name"],
                        role_name=a["role_name"],
                        percent=a["percent"],
                        start_date=today + timedelta(days=a["start_offset"]),
                        end_date=today + timedelta(days=a["end_offset"]) if a["end_offset"] is not None else None,
                    )
                )
            await session.flush()
            await _sync_person_project_summary(session, person)

        for alum in SEED_ALUMNI:
            p = await create_person(
                session,
                PersonCreateRequest(
                    name=alum["name"],
                    email=alum["email"],
                    location=alum["location"],
                    person_type="alumni",
                    designation=alum["designation"],
                    department=alum["department"],
                    total_experience_years=alum["total_experience_years"],
                    skills=alum["skills"],
                ),
            )
            p.is_silver_medalist = True

        await session.commit()
        print(f"Seeded {len(SEED_EMPLOYEES)} employees and {len(SEED_ALUMNI)} alumni.")


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_users()
    await seed_resumes()
    await seed_people()
    await seed_jds()
    await engine.dispose()
    print("Done. Demo users:", ", ".join(u["email"] for u in DEMO_USERS))


if __name__ == "__main__":
    asyncio.run(main())


