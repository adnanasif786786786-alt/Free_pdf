"""HTTP-level tests. Need fastapi + httpx (TestClient) + pydantic-settings."""

from __future__ import annotations

import io
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("pydantic_settings")

from fastapi.testclient import TestClient  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.registry import Category, all_tools
from tests.conftest import coming_soon_slug


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(
        app_env="test", temp_root=tmp_path / "jobs", job_store="memory",
        max_file_size_mb=1, max_job_size_mb=2, upload_rate_limit=50,
    )
    with TestClient(create_app(settings, run_cleanup=False)) as test_client:
        yield test_client


def _assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"code", "message"}
    assert body["code"] == code
    assert body["message"]


def _upload(client: TestClient, tool: str, files: list[tuple[str, bytes]], options: str = "{}") -> Any:
    return client.post(
        "/api/v1/jobs",
        data={"tool": tool, "options": options},
        files=[("files", (name, io.BytesIO(data), "application/pdf")) for name, data in files],
    )


def _wait(client: TestClient, job_id: str) -> dict[str, Any]:
    for _ in range(100):
        body = client.get(f"/api/v1/jobs/{job_id}").json()
        if body["status"] in {"done", "failed"}:
            return body
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert len(response.headers["x-request-id"]) == 32


def test_tools_returns_registry_and_limits(client: TestClient) -> None:
    body = client.get("/api/v1/tools").json()
    assert len(body["tools"]) == len(all_tools())
    assert len(body["categories"]) == len(Category)
    assert body["limits"]["max_file_size_mb"] == 1


def test_rotate_end_to_end(client: TestClient, pdf3: Path) -> None:
    response = _upload(client, "rotate-pdf", [("../../My File.pdf", pdf3.read_bytes())], '{"angle": 90}')
    assert response.status_code == 202, response.text
    job_id = response.json()["job_id"]
    status = _wait(client, job_id)
    assert status["status"] == "done", status
    assert status["outputs"][0]["name"] == "My File-rotated.pdf"
    download = client.get(status["download_url"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert 'filename="My File-rotated.pdf"' in download.headers["content-disposition"]
    pages = PdfReader(io.BytesIO(download.content)).pages
    assert [p.rotation for p in pages] == [90, 90, 90]


def test_exe_renamed_to_pdf_rejected(client: TestClient) -> None:
    fake = b"MZ\x90\x00" + b"\x00" * 100
    _assert_error(_upload(client, "rotate-pdf", [("evil.pdf", fake)]), 415, "unsupported_file_type")


def test_oversized_file_rejected(client: TestClient) -> None:
    big = b"%PDF-1.7\n" + b"0" * (1024 * 1024 + 10)
    _assert_error(_upload(client, "rotate-pdf", [("big.pdf", big)]), 413, "file_too_large")


def test_coming_soon_tool_501(client: TestClient, pdf3: Path) -> None:
    slug = coming_soon_slug()
    _assert_error(_upload(client, slug, [("a.pdf", pdf3.read_bytes())]), 501, "tool_not_available")


def test_unknown_tool_404(client: TestClient, pdf3: Path) -> None:
    _assert_error(_upload(client, "nope", [("a.pdf", pdf3.read_bytes())]), 404, "tool_not_found")


def test_failed_upload_leaves_no_job_dir(client: TestClient, tmp_path: Path) -> None:
    _upload(client, "rotate-pdf", [("evil.pdf", b"MZ" + b"\x00" * 50)])
    assert list((tmp_path / "jobs").iterdir()) == []


def test_unknown_job_404(client: TestClient) -> None:
    _assert_error(client.get(f"/api/v1/jobs/{'a' * 32}"), 404, "job_not_found")
    _assert_error(client.get(f"/api/v1/jobs/{'a' * 32}/download"), 404, "job_not_found")


def test_unknown_route_uses_error_shape(client: TestClient) -> None:
    _assert_error(client.get("/api/v1/does-not-exist"), 404, "not_found")


def test_security_headers(client: TestClient) -> None:
    response = client.get("/api/v1/tools")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in response.headers["content-security-policy"]


def test_cors_only_for_frontend_origin(client: TestClient) -> None:
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"
    evil = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in evil.headers


def test_api_rate_limit(tmp_path: Path) -> None:
    settings = Settings(app_env="test", temp_root=tmp_path / "j", job_store="memory", api_rate_limit_per_minute=10)
    with TestClient(create_app(settings, run_cleanup=False)) as c:
        codes = [c.get("/api/v1/tools").status_code for _ in range(12)]
    assert codes[:10] == [200] * 10 and codes[-1] == 429
