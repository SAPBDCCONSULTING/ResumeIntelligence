"""Reset all demo data (candidates, resumes, skills, vectors) and re-seed."""
import asyncio

from qdrant_client import AsyncQdrantClient
from sqlalchemy import text

from app.config import get_settings
from app.db.session import engine
from app.services.vector_store import COLLECTION
from scripts.seed import main as seed_main

TABLES = (
    "allocation, resume_skill, work_experience, education, resume, candidate, "
    "enrichment_event, merge_suggestion, merge_log, shortlist_candidate, shortlist, "
    "jd_shortlist, job_description, skill"
)


async def reset_db() -> None:
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))


async def reset_qdrant() -> None:
    client = AsyncQdrantClient(url=get_settings().qdrant_url)
    if await client.collection_exists(COLLECTION):
        await client.delete_collection(COLLECTION)
    await client.close()


async def main() -> None:
    await reset_db()
    await reset_qdrant()
    await seed_main()


if __name__ == "__main__":
    asyncio.run(main())
