from fastapi import APIRouter

from app.api.v1 import (
    auth,
    candidates,
    chat,
    dedup,
    enrichment,
    health,
    ingest,
    jd,
    people,
    search,
    shortlists,
    stats,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(ingest.router)
api_router.include_router(candidates.router)
api_router.include_router(people.router)
api_router.include_router(dedup.router)
api_router.include_router(enrichment.router)
api_router.include_router(search.router)
api_router.include_router(chat.router)
api_router.include_router(shortlists.router)
api_router.include_router(stats.router)
api_router.include_router(jd.router)
api_router.include_router(jd.roles_router)
