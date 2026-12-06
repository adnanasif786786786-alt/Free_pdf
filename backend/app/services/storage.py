"""Per-job directories under a configurable temp root.

Layout::

    <temp_root>/<job_id>/job.json   created_at timestamp
    <temp_root>/<job_id>/input/     uploads, stored under UUID names
    <temp_root>/<job_id>/output/    processor results
    <temp_root>/<job_id>/work/      scratch space for binaries

Job IDs are UUID4 hex strings and are validated before any path is built,
so a job ID can never point outside the temp root.
"""

from __future__ import annotations

import json
import re
import shutil
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from app.core.errors import NotFoundError
from app.security.filenames import safe_extension, sanitize_filename

JOB_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
META_FILE = "job.json"


def is_valid_job_id(value: str) -> bool:
    return bool(JOB_ID_PATTERN.match(value))


def _job_not_found() -> NotFoundError:
    return NotFoundError(
        "This job doesn't exist or has expired. Files are deleted automatically "
        "after a while, so please upload your files again.",
        code="job_not_found",
    )


@dataclass(frozen=True)
class JobPaths:
    job_id: str
    root: Path

    @property
    def input_dir(self) -> Path:
        return self.root / "input"

    @property
    def output_dir(self) -> Path:
        return self.root / "output"

    @property
    def work_dir(self) -> Path:
        return self.root / "work"


@dataclass(frozen=True)
class StoredFile:
    path: Path
    display_name: str


class JobStorage:
    def __init__(self, temp_root: Path) -> None:
        self.temp_root = temp_root

    def create_job(self, *, now: datetime | None = None) -> JobPaths:
        self.temp_root.mkdir(parents=True, exist_ok=True)
        job_id = uuid.uuid4().hex
        job = JobPaths(job_id=job_id, root=self.temp_root / job_id)
        job.root.mkdir(mode=0o700)
        for directory in (job.input_dir, job.output_dir, job.work_dir):
            directory.mkdir(mode=0o700)
        created = (now or datetime.now(UTC)).isoformat()
        (job.root / META_FILE).write_text(json.dumps({"created_at": created}))
        return job

    def get_job(self, job_id: str) -> JobPaths:
        if not is_valid_job_id(job_id):
            raise _job_not_found()
        root = self.temp_root / job_id
        if not root.is_dir() or root.is_symlink():
            raise _job_not_found()
        return JobPaths(job_id=job_id, root=root)

    def delete_job(self, job_id: str) -> None:
        job = self.get_job(job_id)
        shutil.rmtree(job.root)

    @staticmethod
    def allocate_input(job: JobPaths, original_name: str) -> StoredFile:
        """Reserve a UUID path for an upload; the original name is display-only."""
        path = job.input_dir / f"{uuid.uuid4().hex}{safe_extension(original_name)}"
        return StoredFile(path=path, display_name=sanitize_filename(original_name))
