from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from app.processors.pdf_common import EncryptedPdfError
from app.processors.rotate import RotateProcessor
from app.registry.options import RotateOptions
from app.services.job_runner import output_display_name, run_job
from app.services.job_store import InMemoryJobStore, JobRecord, JobState
from app.services.page_ranges import PageRangeError
from app.services.storage import JobStorage
from tests.fixtures.generate import make_pdf


def rotations(path: Path) -> list[int]:
    return [page.rotation for page in PdfReader(path).pages]


def test_rotate_all_pages(tmp_path: Path, pdf3: Path) -> None:
    [out] = RotateProcessor().process([pdf3], RotateOptions(angle=90), tmp_path)
    assert rotations(out) == [90, 90, 90]
    assert PdfReader(out).pages[0].extract_text().strip() == "Page 1"


def test_rotate_selected_pages_keeps_order(tmp_path: Path, pdf3: Path) -> None:
    [out] = RotateProcessor().process([pdf3], RotateOptions(angle=180, pages="1,3"), tmp_path)
    assert rotations(out) == [180, 0, 180]
    texts = [p.extract_text().strip() for p in PdfReader(out).pages]
    assert texts == ["Page 1", "Page 2", "Page 3"]


def test_rotate_adds_to_existing_rotation(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "r.pdf", 1)
    w = PdfWriter(clone_from=src)
    w.pages[0].rotate(90)
    w.write(tmp_path / "pre.pdf")
    work = tmp_path / "w"
    work.mkdir()
    [out] = RotateProcessor().process([tmp_path / "pre.pdf"], RotateOptions(angle=270), work)
    assert rotations(out) == [0]


def test_rotate_bad_range(tmp_path: Path, pdf3: Path) -> None:
    with pytest.raises(PageRangeError):
        RotateProcessor().process([pdf3], RotateOptions(pages="9"), tmp_path)


def test_rotate_encrypted_input_explains(tmp_path: Path, pdf3: Path) -> None:
    w = PdfWriter(clone_from=pdf3)
    w.encrypt("secret", algorithm="AES-256")
    w.write(tmp_path / "locked.pdf")
    work = tmp_path / "w"
    work.mkdir()
    with pytest.raises(EncryptedPdfError) as info:
        RotateProcessor().process([tmp_path / "locked.pdf"], RotateOptions(), work)
    assert "password" in info.value.message


def test_options_reject_bad_angle() -> None:
    with pytest.raises(ValueError):
        RotateOptions.model_validate({"angle": 45})


def _job(tmp_path: Path, pdf: Path, options: dict[str, object]) -> tuple[InMemoryJobStore, JobStorage, str]:
    storage = JobStorage(tmp_path / "jobs")
    job = storage.create_job()
    stored = storage.allocate_input(job, "My Report.pdf")
    stored.path.write_bytes(pdf.read_bytes())
    store = InMemoryJobStore()
    store.save(
        JobRecord(
            job_id=job.job_id, tool="rotate-pdf", inputs=[stored.path.name],
            input_names=[stored.display_name], options=options,
        )
    )
    return store, storage, job.job_id


def test_runner_end_to_end(tmp_path: Path, pdf3: Path) -> None:
    store, storage, job_id = _job(tmp_path, pdf3, {"angle": 90, "pages": "2"})
    run_job(job_id, store, storage)
    record = store.get(job_id)
    assert record is not None and record.state is JobState.DONE, record
    assert record.progress == 100
    [output] = record.outputs
    assert output.name == "My Report-rotated.pdf"
    path = storage.get_job(job_id).output_dir / output.file
    assert rotations(path) == [0, 90, 0]
    assert record.public()["download_url"] == f"/api/v1/jobs/{job_id}/download"
    assert list(storage.get_job(job_id).work_dir.iterdir()) == []


def test_runner_reports_user_error(tmp_path: Path, pdf3: Path) -> None:
    store, storage, job_id = _job(tmp_path, pdf3, {"pages": "7"})
    run_job(job_id, store, storage)
    record = store.get(job_id)
    assert record is not None and record.state is JobState.FAILED
    assert record.error is not None and record.error.code == "invalid_page_range"


def test_runner_hides_crash_details(tmp_path: Path) -> None:
    junk = tmp_path / "junk.pdf"
    junk.write_bytes(b"%PDF-1.7\n garbage")
    store, storage, job_id = _job(tmp_path, junk, {})
    run_job(job_id, store, storage)
    record = store.get(job_id)
    assert record is not None and record.state is JobState.FAILED
    assert record.error is not None
    assert "Traceback" not in record.error.message


def test_output_display_name() -> None:
    assert output_display_name("a.b.pdf", Path("rotated.pdf")) == "a.b-rotated.pdf"
    assert output_display_name("noext", Path("x.pdf")) == "noext-x.pdf"


def test_page_count_cap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.errors import AppError
    from app.processors import pdf_common

    monkeypatch.setattr(pdf_common, "MAX_PDF_PAGES", 2)
    with pytest.raises(AppError) as info:
        pdf_common.open_pdf(make_pdf(tmp_path / "x.pdf", 3))
    assert info.value.code == "too_many_pages" and info.value.status_code == 413
