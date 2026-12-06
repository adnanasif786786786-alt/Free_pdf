from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from app.services.downloads import build_zip, content_disposition, unique_names
from app.services.job_store import InMemoryJobStore, JobRecord, JobState
from app.services.output_validation import InvalidOutputError, validate_output
from app.services.rate_limit import RateLimitedError, SlidingWindowLimiter
from tests.fixtures.generate import make_pdf, make_png


def test_content_disposition_ascii_and_utf8() -> None:
    header = content_disposition('résumé "final".pdf')
    assert header.startswith('attachment; filename="r_sum_ _final_.pdf"')
    assert "filename*=UTF-8''r%C3%A9sum%C3%A9%20_final_.pdf" in header
    assert "\n" not in content_disposition("a\nb.pdf")


def test_unique_names() -> None:
    assert unique_names(["a.pdf", "A.pdf", "a.pdf", "b"]) == ["a.pdf", "A (2).pdf", "a (3).pdf", "b"]


def test_build_zip(tmp_path: Path) -> None:
    one = make_pdf(tmp_path / "1.pdf", 1)
    two = make_pdf(tmp_path / "2.pdf", 1)
    out = build_zip([(one, "x.pdf"), (two, "x.pdf")], tmp_path / "out.zip")
    with zipfile.ZipFile(out) as archive:
        assert archive.namelist() == ["x.pdf", "x (2).pdf"]


def test_validate_output(tmp_path: Path) -> None:
    pdf = make_pdf(tmp_path / "a.pdf", 2)
    assert validate_output(pdf, "application/pdf").pages == 2
    with pytest.raises(InvalidOutputError):
        validate_output(pdf, "application/pdf", expected_pages=3)
    with pytest.raises(InvalidOutputError):
        validate_output(make_png(tmp_path / "b.pdf"), "application/pdf")
    broken = tmp_path / "c.pdf"
    broken.write_bytes(b"%PDF-1.7 truncated")
    with pytest.raises(InvalidOutputError):
        validate_output(broken, "application/pdf")
    assert validate_output(make_png(tmp_path / "d.png"), "image/png").mime == "image/png"


def test_rate_limiter_window() -> None:
    now = [0.0]
    limiter = SlidingWindowLimiter(2, 60, clock=lambda: now[0])
    limiter.check("1.2.3.4")
    limiter.check("1.2.3.4")
    with pytest.raises(RateLimitedError) as info:
        limiter.check("1.2.3.4")
    assert info.value.status_code == 429
    limiter.check("5.6.7.8")  # other clients unaffected
    now[0] = 61
    limiter.check("1.2.3.4")


def test_memory_job_store_copies_and_validates() -> None:
    store = InMemoryJobStore()
    store.save(JobRecord(job_id="a" * 32, tool="rotate-pdf"))
    record = store.get("a" * 32)
    assert record is not None
    record.progress = 50  # mutating a copy doesn't change the store
    assert store.get("a" * 32).progress == 0  # type: ignore[union-attr]
    updated = store.update("a" * 32, state=JobState.RUNNING, progress=40)
    assert updated.state is JobState.RUNNING
    assert store.get("missing") is None
