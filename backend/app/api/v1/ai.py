"""AI PDF Assistant API. The provider key never leaves the server.

GET    /api/v1/ai/status                    → is AI switched on (and limits)
POST   /api/v1/ai/sessions                  → multipart: file (PDF), consent=true → session
POST   /api/v1/ai/sessions/{id}/messages    → {action, question?, passage?, language, history?}
DELETE /api/v1/ai/sessions/{id}             → delete the document text now
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Request, Response

from app.ai.providers import AIConfig, AIProvider, make_provider
from app.ai.service import AILimits, ask, create_session, end_session, status
from app.api.deps import LimiterDep, SettingsDep, StorageDep, client_ip
from app.core.config import Settings
from app.core.errors import AppError
from app.services.rate_limit import SlidingWindowLimiter
from app.services.uploads import UploadTooLargeError, receive_multipart

router = APIRouter(prefix="/ai", tags=["ai"])


def ai_config(settings: Settings) -> AIConfig:
    key = settings.ai_api_key.get_secret_value() if settings.ai_api_key else None
    return AIConfig(settings.ai_provider, settings.ai_model, key, settings.ai_base_url,
                    settings.ai_anthropic_version, settings.ai_timeout_seconds)


def ai_limits(settings: Settings) -> AILimits:
    return AILimits(settings.ai_max_pages, settings.ai_max_output_tokens, settings.ai_full_context_tokens,
                    settings.file_retention_minutes)


def _provider(request: Request, settings: Settings) -> AIProvider | None:
    cached: AIProvider | None = getattr(request.app.state, "ai_provider", None)
    if cached is None and settings.ai_enabled:
        cached = make_provider(ai_config(settings))
        request.app.state.ai_provider = cached
    return cached


def _daily(request: Request, settings: Settings) -> SlidingWindowLimiter:
    limiter: SlidingWindowLimiter | None = getattr(request.app.state, "ai_daily_limiter", None)
    if limiter is None:
        limiter = SlidingWindowLimiter(
            settings.ai_daily_requests_per_ip, 24 * 3600,
            message="You've reached today's limit for the AI assistant. Please try again tomorrow.",
        )
        request.app.state.ai_daily_limiter = limiter
    return limiter


@router.get("/status")
async def ai_status(settings: SettingsDep) -> dict[str, Any]:
    return status(ai_config(settings), settings.ai_enabled, ai_limits(settings))


@router.post("/sessions", status_code=201)
async def ai_create_session(request: Request, settings: SettingsDep, storage: StorageDep,
                            limiter: LimiterDep) -> dict[str, Any]:
    if not settings.ai_enabled:
        raise AppError("The AI assistant isn't switched on for this site.", code="ai_not_configured", status_code=503)
    limiter.check(client_ip(request))
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > settings.max_file_bytes + 1024 * 1024:
        raise UploadTooLargeError(f"This file is larger than {settings.max_file_size_mb} MB.")
    job = storage.create_job()
    try:
        form = await receive_multipart(request.stream(), request.headers.get("content-type"), job,
                                       max_file_bytes=settings.max_file_bytes, max_total_bytes=settings.max_file_bytes)
    except BaseException:
        storage.delete_job(job.job_id)
        raise
    if len(form.files) != 1:
        storage.delete_job(job.job_id)
        raise AppError("Add one PDF.", code="no_files")
    received = form.files[0]
    consent = form.fields.get("consent", "").strip().lower() in {"true", "1", "yes", "on"}
    return await asyncio.to_thread(create_session, storage, job, received.path, consent=consent,
                                   display_name=received.display_name, limits=ai_limits(settings))


@router.post("/sessions/{session_id}/messages")
async def ai_message(session_id: str, request: Request, settings: SettingsDep, storage: StorageDep) -> dict[str, Any]:
    provider = _provider(request, settings)
    if provider is None:
        raise AppError("The AI assistant isn't switched on for this site.", code="ai_not_configured", status_code=503)
    raw = await request.body()
    if len(raw) > 64 * 1024:
        raise AppError("That message is too long.", code="field_too_long", status_code=413)
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        raise AppError("The request wasn't valid JSON.", code="invalid_options", status_code=422) from None
    if not isinstance(body, dict):
        raise AppError("The request wasn't valid.", code="invalid_options", status_code=422)
    _daily(request, settings).check(client_ip(request))
    # The AI call blocks on the network: run it in a worker thread.
    return await asyncio.to_thread(ask, storage, provider, session_id, body, ai_limits(settings))


@router.delete("/sessions/{session_id}", status_code=204)
async def ai_end_session(session_id: str, storage: StorageDep) -> Response:
    end_session(storage, session_id)
    return Response(status_code=204)
