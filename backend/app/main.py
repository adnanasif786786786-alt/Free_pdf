"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import health
from app.api import v1
from app.api.error_handlers import install_error_handlers
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.core.request_context import RequestContextMiddleware
from app.core.security_headers import SecurityHeadersMiddleware
from app.services.cleanup import run_cleanup_loop
from app.services.dispatch import JobDispatcher
from app.services.job_store import InMemoryJobStore, JobStore, RedisJobStore
from app.services.rate_limit import SlidingWindowLimiter
from app.services.storage import JobStorage

logger = logging.getLogger(__name__)


def build_job_backend(settings: Settings) -> tuple[JobStore, Any | None]:
    """Redis store + RQ queue when configured/reachable, else in-memory (dev)."""
    if settings.job_store == "memory":
        return InMemoryJobStore(), None
    try:
        from redis import Redis
        from rq import Queue

        redis = Redis.from_url(settings.redis_url, socket_connect_timeout=2)
        redis.ping()
    except Exception:
        if settings.job_store == "redis":
            raise
        logger.warning("redis_unavailable_using_memory_store")
        return InMemoryJobStore(), None
    ttl = settings.file_retention_minutes * 60
    return RedisJobStore(redis, ttl_seconds=ttl), Queue(settings.rq_queue_name, connection=redis)


def create_app(settings: Settings | None = None, *, run_cleanup: bool = True) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @contextlib.asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        settings.temp_root.mkdir(parents=True, exist_ok=True)
        stop = asyncio.Event()
        task = None
        if run_cleanup:
            task = asyncio.create_task(
                run_cleanup_loop(
                    settings.temp_root,
                    timedelta(minutes=settings.file_retention_minutes),
                    settings.cleanup_interval_seconds,
                    stop,
                )
            )
        logger.info("startup", extra={"env": settings.app_env, "version": __version__})
        try:
            yield
        finally:
            stop.set()
            await application.state.dispatcher.drain()
            if task is not None:
                await task

    app = FastAPI(
        title="FREE PDF API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
    )
    storage = JobStorage(settings.temp_root)
    store, queue = build_job_backend(settings)
    app.state.settings = settings
    app.state.storage = storage
    app.state.job_store = store
    app.state.dispatcher = JobDispatcher(
        store, storage, queue, settings.heavy_job_timeout_seconds, settings.inline_job_concurrency
    )
    app.state.api_limiter = SlidingWindowLimiter(settings.api_rate_limit_per_minute, 60)
    app.state.upload_limiter = SlidingWindowLimiter(
        settings.upload_rate_limit, settings.upload_rate_window_seconds
    )

    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Content-Disposition"],
    )
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.app_env == "production")
    # Added last so it wraps everything, including CORS and error responses.
    app.add_middleware(RequestContextMiddleware)

    app.include_router(health.router)
    app.include_router(v1.router)
    return app


app = create_app()
