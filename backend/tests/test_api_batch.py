"""HTTP tests for batch jobs, per-file download and delete (need FastAPI installed)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
pytest.importorskip("pydantic_settings")

from fastapi.testclient import TestClient
from pypdf import PdfReader

from tests.test_api import _assert_error, _upload, _wait, client  # noqa: F401


def test_rotate_batch_gives_one_output_per_file(client: TestClient, pdf3: Path) -> None:  # noqa: F811
    files = [(f"doc{i}.pdf", pdf3.read_bytes()) for i in range(3)]
    job_id = _upload(client, "rotate-pdf", files, '{"angle": 90}').json()["job_id"]
    status = _wait(client, job_id)
    assert status["status"] == "done"
    assert [o["source"] for o in status["outputs"]] == ["doc0.pdf", "doc1.pdf", "doc2.pdf"]
    assert all(r["ok"] for r in status["file_results"])
    assert [i["name"] for i in status["inputs"]] == ["doc0.pdf", "doc1.pdf", "doc2.pdf"]
    assert status["expires_at"] and status["created_at"]
    # each output individually
    for index, output in enumerate(status["outputs"]):
        response = client.get(output["url"])
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert PdfReader(io.BytesIO(response.content)).pages[0].rotation == 90
        assert output["url"].endswith(f"/files/{index}")
    # everything as ZIP
    bundle = client.get(status["download_url"])
    with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
        assert len(archive.namelist()) == 3


def test_batch_one_bad_file_does_not_fail_others(client: TestClient, pdf3: Path) -> None:  # noqa: F811
    good = pdf3.read_bytes()
    broken = b"%PDF-1.7\n" + b"garbage" * 200  # passes the magic-byte check, can't be parsed
    files = [("good.pdf", good), ("broken.pdf", broken), ("good2.pdf", good)]
    job_id = _upload(client, "compress-pdf", files).json()["job_id"]
    status = _wait(client, job_id)
    assert status["status"] == "done"
    results = {r["input"]: r for r in status["file_results"]}
    assert results["good.pdf"]["ok"] and results["good2.pdf"]["ok"]
    assert not results["broken.pdf"]["ok"]
    assert results["broken.pdf"]["error"]["message"]
    assert len(status["outputs"]) == 2
    assert "2 of 3" in status["summary"]["message"]


def test_batch_all_bad_fails_job(client: TestClient) -> None:  # noqa: F811
    broken = b"%PDF-1.7\n" + b"garbage" * 200
    job_id = _upload(client, "rotate-pdf", [("a.pdf", broken), ("b.pdf", broken)], '{"angle": 90}').json()["job_id"]
    status = _wait(client, job_id)
    assert status["status"] == "failed"
    assert len(status["file_results"]) == 2


def test_single_file_job_unchanged(client: TestClient, pdf3: Path) -> None:  # noqa: F811
    job_id = _upload(client, "rotate-pdf", [("one.pdf", pdf3.read_bytes())], '{"angle": 180}').json()["job_id"]
    status = _wait(client, job_id)
    assert status["status"] == "done"
    assert status["file_results"] == []
    assert len(status["outputs"]) == 1
    assert client.get(status["download_url"]).headers["content-type"] == "application/pdf"


def test_delete_job_removes_files_and_record(client: TestClient, pdf3: Path, tmp_path: Path) -> None:  # noqa: F811
    job_id = _upload(client, "rotate-pdf", [("one.pdf", pdf3.read_bytes())], '{"angle": 90}').json()["job_id"]
    status = _wait(client, job_id)
    assert client.delete(f"/api/v1/jobs/{job_id}").status_code == 204
    _assert_error(client.get(f"/api/v1/jobs/{job_id}"), 404, "job_not_found")
    _assert_error(client.get(status["download_url"]), 404, "job_not_found")
    assert not any(p.name == job_id for p in tmp_path.rglob(job_id))
    _assert_error(client.delete(f"/api/v1/jobs/{job_id}"), 404, "job_not_found")


def test_file_index_out_of_range(client: TestClient, pdf3: Path) -> None:  # noqa: F811
    job_id = _upload(client, "rotate-pdf", [("one.pdf", pdf3.read_bytes())], '{"angle": 90}').json()["job_id"]
    _wait(client, job_id)
    _assert_error(client.get(f"/api/v1/jobs/{job_id}/files/5"), 404, "job_not_found")
    assert client.get(f"/api/v1/jobs/{job_id}/files/-1").status_code == 404
