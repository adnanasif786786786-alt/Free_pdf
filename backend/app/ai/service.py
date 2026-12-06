"""AI assistant sessions, stored like jobs (same folder, same automatic deletion).

A session is one uploaded PDF's page text. The PDF itself is deleted as soon
as its text is read; only the text stays, until cleanup removes the folder.
Nothing is sent to an AI service until the user asks something (after consent).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.ai.assistant import Action, Assistant, Language
from app.ai.document import estimate_tokens, full_text, page_texts
from app.ai.providers import AIConfig, AIProvider, ChatMessage
from app.core.errors import AppError
from app.security import file_types as ft
from app.services.storage import JobPaths, JobStorage

logger = logging.getLogger(__name__)
SESSION_FILE = "ai-session.json"
MAX_QUESTION = 2000
MAX_PASSAGE = 6000


@dataclass(frozen=True)
class AILimits:
    max_pages: int = 300
    max_output_tokens: int = 1500
    full_context_tokens: int = 60_000
    retention_minutes: int = 60


def status(config: AIConfig, enabled: bool, limits: AILimits) -> dict[str, Any]:
    """What the browser may know: whether AI works, which provider kind, and limits. Never the key."""
    return {
        "enabled": enabled,
        "provider": config.provider if enabled else None,
        "model": config.model if enabled else None,
        "max_pages": limits.max_pages,
    }


def create_session(storage: JobStorage, job: JobPaths, pdf: Path, *, consent: bool, display_name: str,
                   limits: AILimits) -> dict[str, Any]:
    """Read the uploaded PDF (already stored in ``job``) into a session. Deletes the job on any error."""
    if not consent:
        storage.delete_job(job.job_id)
        raise AppError("Please tick the box to agree that this document's text may be sent to the AI service.",
                       code="consent_required", status_code=422)
    try:
        if not ft.is_accepted(ft.detect_type(pdf, display_name), (ft.PDF,), display_name):
            raise AppError(f'"{display_name}" isn\'t a PDF.', code="unsupported_file_type", status_code=415)
        pages = page_texts(pdf, limits.max_pages)
    except Exception:
        storage.delete_job(job.job_id)
        raise
    finally:
        pdf.unlink(missing_ok=True)  # the PDF isn't needed once its text is read
    created = datetime.now(UTC)
    data = {"version": 1, "name": display_name, "created_at": created.isoformat(), "pages": pages}
    (job.root / SESSION_FILE).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tokens = estimate_tokens(full_text(pages))
    logger.info("ai_session_created", extra={"session": job.job_id, "pages": len(pages), "tokens": tokens})
    return {
        "session_id": job.job_id,
        "name": display_name,
        "pages": len(pages),
        "words": sum(len(p.split()) for p in pages),
        "mode": "full" if tokens <= limits.full_context_tokens else "retrieval",
        "expires_at": (created + timedelta(minutes=limits.retention_minutes)).isoformat(),
    }


def load_pages(storage: JobStorage, session_id: str) -> list[str]:
    job = storage.get_job(session_id)  # validates the id; 404 if missing or expired
    path = job.root / SESSION_FILE
    if not path.is_file():
        raise AppError("This document session has ended. Upload the PDF again.", code="job_not_found", status_code=404)
    data = json.loads(path.read_text(encoding="utf-8"))
    pages = data.get("pages")
    if not isinstance(pages, list):
        raise AppError("This document session is damaged. Upload the PDF again.", code="job_not_found", status_code=404)
    return [str(p) for p in pages]


def parse_history(raw: object) -> list[ChatMessage]:
    if not isinstance(raw, list):
        return []
    history: list[ChatMessage] = []
    for item in raw[-6:]:
        if isinstance(item, dict) and item.get("role") in ("user", "assistant") and isinstance(item.get("content"), str):
            history.append(ChatMessage(item["role"], item["content"][:MAX_QUESTION]))
    # A conversation must start with the user and alternate.
    while history and history[0].role != "user":
        history.pop(0)
    return history


def ask(storage: JobStorage, provider: AIProvider | None, session_id: str, body: dict[str, Any],
        limits: AILimits) -> dict[str, Any]:
    if provider is None:
        raise AppError("The AI assistant isn't switched on for this site.", code="ai_not_configured", status_code=503)
    action = body.get("action")
    if action not in ("ask", "summary", "key_points", "explain", "quiz"):
        raise AppError("Unknown assistant action.", code="invalid_options", status_code=422)
    language: Language = "ur" if body.get("language") == "ur" else "en"
    question = str(body.get("question") or "")
    passage = str(body.get("passage") or "")
    if len(question) > MAX_QUESTION or len(passage) > MAX_PASSAGE:
        raise AppError("That's too long. Shorten the question or the paragraph.", code="field_too_long", status_code=422)
    pages = load_pages(storage, session_id)
    assistant = Assistant(provider, pages, max_output_tokens=limits.max_output_tokens,
                          full_context_tokens=limits.full_context_tokens)
    act: Action = action
    reply = assistant.run(act, language=language, question=question, passage=passage,
                          history=parse_history(body.get("history")),
                          quiz_count=int(body.get("count") or 5) if str(body.get("count") or "5").isdigit() else 5)
    logger.info("ai_answer", extra={"session": session_id, "action": action, "mode": reply.mode, "calls": reply.calls,
                                    "in": reply.input_tokens, "out": reply.output_tokens})
    return {
        "answer": reply.answer,
        "pages": reply.pages,
        "sources": reply.sources,
        "mode": reply.mode,
        "truncated": reply.truncated,
        "usage": {"input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens, "calls": reply.calls},
    }


def end_session(storage: JobStorage, session_id: str) -> None:
    storage.get_job(session_id)
    storage.delete_job(session_id)
