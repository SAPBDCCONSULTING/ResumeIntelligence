from arq.connections import RedisSettings

from app.config import get_settings
from app.workers.jobs import parse_resume

settings = get_settings()


class WorkerSettings:
    functions = [parse_resume]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 4
    job_timeout = 300
    keep_result = 3600
