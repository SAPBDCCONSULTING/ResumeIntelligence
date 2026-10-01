from typing import Any

import arq
from arq.connections import RedisSettings

from app.config import get_settings

settings = get_settings()
_pool: Any = None


async def get_pool() -> Any:
    global _pool
    if _pool is None:
        _pool = await arq.create_pool(RedisSettings.from_dsn(settings.redis_url))
    return _pool


async def enqueue_parse(resume_id: str) -> None:
    pool = await get_pool()
    await pool.enqueue_job("parse_resume", resume_id)


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
