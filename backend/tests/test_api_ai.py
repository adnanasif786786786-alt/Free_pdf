"""HTTP tests for the AI routes (need FastAPI; the AI provider is a local stub)."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("pydantic_settings")

from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas

from app.ai.providers import AIResult, ChatMessage
from app.core.config import Settings
from app.main import create_app


class Stub:
    name = "stub"

    def complete(self, system: str, messages: list[ChatMessage], max_tokens: int) -> AIResult:
        return AIResult("Due in 30 days (p. 2).", 10, 5, False)


def pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = Canvas(buf)
    for text in ("Contract", "Payment due in 30 days"):
        c.drawString(50, 780, text)
        c.showPage()
    c.save()
    return buf.getvalue()


def client(tmp_path: Path, **ai: object) -> TestClient:
    settings = Settings(temp_root=tmp_path, job_store="memory", **ai)  # type: ignore[arg-type]
    return TestClient(create_app(settings, run_cleanup=False))


def test_status_off_by_default_and_never_shows_the_key(tmp_path: Path) -> None:
    with client(tmp_path) as c:
        assert c.get("/api/v1/ai/status").json()["enabled"] is False
        r = c.post("/api/v1/ai/sessions", files={"file": ("a.pdf", pdf_bytes(), "application/pdf")}, data={"consent": "true"})
        assert r.status_code == 503 and r.json()["code"] == "ai_not_configured"
    with client(tmp_path, ai_provider="anthropic", ai_api_key="sk-secret-123") as c:
        body = c.get("/api/v1/ai/status").text
        assert '"enabled":true' in body and "sk-secret" not in body


def test_session_flow(tmp_path: Path) -> None:
    with client(tmp_path, ai_provider="anthropic", ai_api_key="sk-x", ai_daily_requests_per_ip=2) as c:
        c.app.state.ai_provider = Stub()  # type: ignore[attr-defined]
        no = c.post("/api/v1/ai/sessions", files={"file": ("a.pdf", pdf_bytes(), "application/pdf")})
        assert no.status_code == 422 and no.json()["code"] == "consent_required"
        s = c.post("/api/v1/ai/sessions", files={"file": ("a.pdf", pdf_bytes(), "application/pdf")},
                   data={"consent": "true"}).json()
        assert s["pages"] == 2
        url = f"/api/v1/ai/sessions/{s['session_id']}/messages"
        r = c.post(url, json={"action": "ask", "question": "When?"}).json()
        assert r["answer"].startswith("Due") and r["pages"] == [2]
        c.post(url, json={"action": "summary"})
        limited = c.post(url, json={"action": "summary"})
        assert limited.status_code == 429
        assert c.delete(f"/api/v1/ai/sessions/{s['session_id']}").status_code == 204
