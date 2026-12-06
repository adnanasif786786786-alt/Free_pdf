from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.core.errors import NotFoundError
from app.services.cleanup import cleanup_expired_jobs, run_cleanup_loop
from app.services.storage import META_FILE, JobStorage, is_valid_job_id

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
RETENTION = timedelta(minutes=60)


def test_create_job_layout(tmp_path: Path) -> None:
    storage = JobStorage(tmp_path / "jobs")
    job = storage.create_job(now=NOW)
    assert is_valid_job_id(job.job_id)
    assert job.root == tmp_path / "jobs" / job.job_id
    for d in (job.input_dir, job.output_dir, job.work_dir):
        assert d.is_dir()
    meta = json.loads((job.root / META_FILE).read_text())
    assert datetime.fromisoformat(meta["created_at"]) == NOW


def test_get_job_validates_id(tmp_path: Path) -> None:
    storage = JobStorage(tmp_path)
    job = storage.create_job()
    assert storage.get_job(job.job_id).root == job.root
    for bad in ["../etc", "..", "a" * 32, job.job_id.upper(), "", "0" * 31]:
        with pytest.raises(NotFoundError):
            storage.get_job(bad)


def test_get_job_rejects_symlinked_job(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "jobs"
    root.mkdir()
    fake_id = "f" * 32
    (root / fake_id).symlink_to(outside)
    with pytest.raises(NotFoundError):
        JobStorage(root).get_job(fake_id)


def test_allocate_input_uses_uuid_path_and_clean_display_name(tmp_path: Path) -> None:
    storage = JobStorage(tmp_path)
    job = storage.create_job()
    stored = storage.allocate_input(job, "../../My Report.PDF")
    assert stored.path.parent == job.input_dir
    assert stored.path.suffix == ".pdf"
    assert is_valid_job_id(stored.path.stem)
    assert stored.display_name == "My Report.PDF"


def test_delete_job(tmp_path: Path) -> None:
    storage = JobStorage(tmp_path)
    job = storage.create_job()
    storage.delete_job(job.job_id)
    assert not job.root.exists()


def test_cleanup_deletes_expired_job_directory(tmp_path: Path) -> None:
    storage = JobStorage(tmp_path)
    expired = storage.create_job(now=NOW - timedelta(minutes=61))
    (expired.input_dir / "upload.pdf").write_bytes(b"%PDF-1.7")
    fresh = storage.create_job(now=NOW - timedelta(minutes=5))

    deleted = cleanup_expired_jobs(tmp_path, RETENTION, now=NOW)

    assert deleted == [expired.job_id]
    assert not expired.root.exists()
    assert fresh.root.exists()


def test_cleanup_falls_back_to_mtime_when_meta_missing(tmp_path: Path) -> None:
    storage = JobStorage(tmp_path)
    job = storage.create_job()
    (job.root / META_FILE).unlink()
    old = (NOW - timedelta(hours=2)).timestamp()
    os.utime(job.root, (old, old))
    assert cleanup_expired_jobs(tmp_path, RETENTION, now=NOW) == [job.job_id]


def test_cleanup_ignores_non_job_entries_and_symlinks(tmp_path: Path) -> None:
    root = tmp_path / "jobs"
    root.mkdir()
    keep_dir = root / "not-a-job"
    keep_dir.mkdir()
    (root / "notes.txt").write_text("keep")
    target = tmp_path / "precious"
    target.mkdir()
    (target / "data").write_text("keep")
    (root / ("e" * 32)).symlink_to(target)
    old = (NOW - timedelta(days=3)).timestamp()
    for p in (keep_dir, target):
        os.utime(p, (old, old))

    assert cleanup_expired_jobs(root, RETENTION, now=NOW) == []
    assert keep_dir.exists()
    assert (target / "data").exists()


def test_cleanup_missing_root_is_noop(tmp_path: Path) -> None:
    assert cleanup_expired_jobs(tmp_path / "missing", RETENTION) == []


def test_cleanup_loop_runs_then_stops(tmp_path: Path) -> None:
    storage = JobStorage(tmp_path)
    expired = storage.create_job(now=datetime.now(UTC) - timedelta(hours=2))

    async def scenario() -> None:
        stop = asyncio.Event()
        task = asyncio.create_task(run_cleanup_loop(tmp_path, RETENTION, 3600, stop))
        for _ in range(50):
            if not expired.root.exists():
                break
            await asyncio.sleep(0.05)
        stop.set()
        await asyncio.wait_for(task, timeout=2)

    asyncio.run(scenario())
    assert not expired.root.exists()
