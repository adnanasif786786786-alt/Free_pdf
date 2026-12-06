"""Delete job directories older than the retention period.

Only directories whose names are valid job IDs are touched, so anything else
that happens to live in the temp root is left alone. Symlinks are never
followed.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.services.storage import META_FILE, is_valid_job_id

logger = logging.getLogger(__name__)


def _created_at(job_dir: Path) -> datetime:
    """Creation time from job.json, falling back to the directory mtime."""
    try:
        raw = json.loads((job_dir / META_FILE).read_text())["created_at"]
        created = datetime.fromisoformat(raw)
        return created if created.tzinfo else created.replace(tzinfo=UTC)
    except (OSError, ValueError, KeyError, TypeError):
        return datetime.fromtimestamp(job_dir.stat().st_mtime, tz=UTC)


def cleanup_expired_jobs(
    temp_root: Path, retention: timedelta, *, now: datetime | None = None
) -> list[str]:
    """Remove expired job directories and return the deleted job IDs."""
    if not temp_root.is_dir():
        return []
    cutoff = (now or datetime.now(UTC)) - retention
    deleted: list[str] = []
    for entry in temp_root.iterdir():
        if entry.is_symlink() or not entry.is_dir() or not is_valid_job_id(entry.name):
            continue
        try:
            if _created_at(entry) <= cutoff:
                shutil.rmtree(entry)
                deleted.append(entry.name)
        except OSError:
            logger.exception("cleanup_failed", extra={"job_id": entry.name})
    if deleted:
        logger.info("cleanup_deleted", extra={"count": len(deleted)})
    return deleted


async def run_cleanup_loop(
    temp_root: Path,
    retention: timedelta,
    interval_seconds: float,
    stop: asyncio.Event,
) -> None:
    """Run cleanup now and then every ``interval_seconds`` until ``stop`` is set."""
    while not stop.is_set():
        await asyncio.to_thread(cleanup_expired_jobs, temp_root, retention)
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
        except TimeoutError:
            continue
