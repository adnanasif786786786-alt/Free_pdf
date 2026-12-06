"""Batch processing (per-file results) and job deletion / single-file download."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from app.registry import get_tool
from app.registry.tools import BATCH_TOOLS, MAX_BATCH
from app.services.job_runner import run_job
from app.services.job_store import InMemoryJobStore, JobRecord, JobState
from app.services.storage import JobStorage

BROKEN = b"%PDF-1.7\n" + b"garbage" * 200  # passes the magic-byte check, can't be parsed


def _batch(tmp_path: Path, tool: str, files: list[tuple[str, bytes]], options: dict[str, object]):
    storage = JobStorage(tmp_path / "jobs")
    job = storage.create_job()
    stored = []
    for name, data in files:
        item = storage.allocate_input(job, name)
        item.path.write_bytes(data)
        stored.append(item)
    store = InMemoryJobStore()
    store.save(
        JobRecord(
            job_id=job.job_id,
            tool=tool,
            inputs=[s.path.name for s in stored],
            input_names=[s.display_name for s in stored],
            input_sizes=[len(d) for _, d in files],
            options=options,
        )
    )
    run_job(job.job_id, store, storage)
    record = store.get(job.job_id)
    assert record is not None
    return record, storage


def test_runner_batch_per_file_outputs(tmp_path: Path, pdf3: Path) -> None:
    files = [(f"doc{i}.pdf", pdf3.read_bytes()) for i in range(3)]
    record, storage = _batch(tmp_path, "rotate-pdf", files, {"angle": 90})
    assert record.state is JobState.DONE
    assert [o.source for o in record.outputs] == ["doc0.pdf", "doc1.pdf", "doc2.pdf"]
    assert [o.name for o in record.outputs] == ["doc0-rotated.pdf", "doc1-rotated.pdf", "doc2-rotated.pdf"]
    assert [r.outputs for r in record.file_results] == [[0], [1], [2]]
    for output in record.outputs:
        path = storage.get_job(record.job_id).output_dir / output.file
        assert PdfReader(path).pages[0].rotation == 90
    public = record.public(60)
    assert public["outputs"][2]["url"] == f"/api/v1/jobs/{record.job_id}/files/2"
    assert public["inputs"][0] == {"name": "doc0.pdf", "size": len(pdf3.read_bytes())}
    assert public["expires_at"] > public["created_at"]
    assert list(storage.get_job(record.job_id).work_dir.iterdir()) == []


def test_runner_batch_partial_failure(tmp_path: Path, pdf3: Path) -> None:
    files = [("good.pdf", pdf3.read_bytes()), ("broken.pdf", BROKEN), ("good2.pdf", pdf3.read_bytes())]
    record, _ = _batch(tmp_path, "compress-pdf", files, {})
    assert record.state is JobState.DONE
    ok = {r.input: r.ok for r in record.file_results}
    assert ok == {"good.pdf": True, "broken.pdf": False, "good2.pdf": True}
    bad = next(r for r in record.file_results if not r.ok)
    assert bad.error is not None and bad.error.message
    assert len(record.outputs) == 2
    assert record.summary is not None and "2 of 3" in record.summary["message"]


def test_runner_batch_all_fail(tmp_path: Path) -> None:
    record, _ = _batch(tmp_path, "rotate-pdf", [("a.pdf", BROKEN), ("b.pdf", BROKEN)], {"angle": 90})
    assert record.state is JobState.FAILED
    assert len(record.file_results) == 2 and record.error is not None


def test_runner_batch_same_names_stay_unique(tmp_path: Path, pdf3: Path) -> None:
    files = [("same.pdf", pdf3.read_bytes()), ("same.pdf", pdf3.read_bytes())]
    record, _ = _batch(tmp_path, "rotate-pdf", files, {"angle": 90})
    names = [o.name for o in record.outputs]
    assert len(set(names)) == 2


def test_store_delete() -> None:
    store = InMemoryJobStore()
    store.save(JobRecord(job_id="a" * 32, tool="rotate-pdf", inputs=[], options={}))
    store.delete("a" * 32)
    assert store.get("a" * 32) is None
    store.delete("a" * 32)  # idempotent


def test_batch_tools_accept_many_files() -> None:
    for slug in BATCH_TOOLS:
        tool = get_tool(slug)
        assert tool.batch and tool.max_files == MAX_BATCH, slug
    assert not get_tool("merge-pdf").batch  # merge combines files; not per file
    assert not get_tool("split-pdf").batch


def test_runner_job_without_input_files(tmp_path: Path) -> None:
    """Regression (found by re-running the v1 browser tests): URL-only jobs have no input name."""
    storage = JobStorage(tmp_path / "jobs")
    job = storage.create_job()
    store = InMemoryJobStore()
    store.save(JobRecord(job_id=job.job_id, tool="html-to-pdf", inputs=[], input_names=[],
                         options={"url": "http://127.0.0.1:9/private"}))
    run_job(job.job_id, store, storage)
    record = store.get(job.job_id)
    assert record is not None and record.state is JobState.FAILED
    assert record.error is not None and record.error.code == "url_not_allowed"  # the clear message, not a crash

