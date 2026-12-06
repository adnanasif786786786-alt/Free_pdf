"""FastAPI dependencies: shared services live on ``app.state``."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings
from app.services.dispatch import JobDispatcher
from app.services.job_store import JobStore
from app.services.rate_limit import SlidingWindowLimiter
from app.services.storage import JobStorage


def get_settings_dep(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_storage(request: Request) -> JobStorage:
    storage: JobStorage = request.app.state.storage
    return storage


def get_store(request: Request) -> JobStore:
    store: JobStore = request.app.state.job_store
    return store


def get_dispatcher(request: Request) -> JobDispatcher:
    dispatcher: JobDispatcher = request.app.state.dispatcher
    return dispatcher


def get_upload_limiter(request: Request) -> SlidingWindowLimiter:
    limiter: SlidingWindowLimiter = request.app.state.upload_limiter
    return limiter


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
StorageDep = Annotated[JobStorage, Depends(get_storage)]
StoreDep = Annotated[JobStore, Depends(get_store)]
DispatcherDep = Annotated[JobDispatcher, Depends(get_dispatcher)]
LimiterDep = Annotated[SlidingWindowLimiter, Depends(get_upload_limiter)]


def api_rate_limit(request: Request) -> None:
    """General per-IP limit for every /api/v1 endpoint (uploads also have their own)."""
    limiter: SlidingWindowLimiter = request.app.state.api_limiter
    limiter.check(client_ip(request))
