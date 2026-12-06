"""Functions the RQ worker executes (referenced by dotted path when enqueued)."""

from __future__ import annotations

from functools import lru_cache

from redis import Redis

from app.core.config import get_settings
from app.services.job_runner import run_job
from app.services.job_store import RedisJobStore
from app.services.storage import JobStorage


@lru_cache
def _context() -> tuple[RedisJobStore, JobStorage]:
    settings = get_settings()
    redis = Redis.from_url(settings.redis_url)
    return (
        RedisJobStore(redis, ttl_seconds=settings.file_retention_minutes * 60),
        JobStorage(settings.temp_root),
    )


def run_job_task(job_id: str) -> None:
    store, storage = _context()
    run_job(job_id, store, storage)
