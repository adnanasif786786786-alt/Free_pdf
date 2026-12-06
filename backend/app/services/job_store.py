"""Job status records, kept in Redis (or in memory for local dev and tests)."""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.core.errors import NotFoundError


class JobState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class JobOutput(BaseModel):
    name: str  # download name shown to the user
    file: str  # file name inside the job's output dir (UUID-based)
    size: int
    mime: str
    source: str | None = None  # input it came from (batch jobs)


class JobError(BaseModel):
    code: str
    message: str


class FileResult(BaseModel):
    """Outcome for one input of a batch job."""

    input: str
    ok: bool
    error: JobError | None = None
    outputs: list[int] = Field(default_factory=list)  # indexes into JobRecord.outputs
    summary: dict[str, Any] | None = None


class JobRecord(BaseModel):
    job_id: str
    tool: str
    state: JobState = JobState.QUEUED
    progress: int = Field(default=0, ge=0, le=100)
    message: str = ""
    inputs: list[str] = Field(default_factory=list)  # input file names in input dir
    input_names: list[str] = Field(default_factory=list)  # display names, same order
    input_sizes: list[int] = Field(default_factory=list)  # bytes, same order
    options: dict[str, Any] = Field(default_factory=dict)
    outputs: list[JobOutput] = Field(default_factory=list)
    error: JobError | None = None
    summary: dict[str, Any] | None = None
    file_results: list[FileResult] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def public(self, retention_minutes: int | None = None) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "tool": self.tool,
            "status": self.state.value,
            "progress": self.progress,
            "message": self.message,
            "error": self.error.model_dump() if self.error else None,
            "inputs": [{"name": n, "size": s} for n, s in zip(self.input_names, self.input_sizes, strict=False)],
            "outputs": [
                {
                    "name": o.name,
                    "size": o.size,
                    "mime": o.mime,
                    "source": o.source,
                    "url": f"/api/v1/jobs/{self.job_id}/files/{i}" if self.state is JobState.DONE else None,
                }
                for i, o in enumerate(self.outputs)
            ],
            "file_results": [r.model_dump() for r in self.file_results],
            "summary": self.summary,
            "created_at": self.created_at.isoformat(),
            "expires_at": (self.created_at + timedelta(minutes=retention_minutes)).isoformat()
            if retention_minutes
            else None,
            "download_url": f"/api/v1/jobs/{self.job_id}/download" if self.state is JobState.DONE else None,
        }


def job_not_found() -> NotFoundError:
    return NotFoundError(
        "This job doesn't exist or has expired. Files are deleted automatically "
        "after a while, so please upload your files again.",
        code="job_not_found",
    )


class JobStore(Protocol):
    def save(self, record: JobRecord) -> None: ...
    def get(self, job_id: str) -> JobRecord | None: ...
    def update(self, job_id: str, **changes: Any) -> JobRecord: ...
    def delete(self, job_id: str) -> None: ...


class InMemoryJobStore:
    """Process-local store: fine for one API process in development and tests."""

    def __init__(self) -> None:
        self._records: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def save(self, record: JobRecord) -> None:
        with self._lock:
            self._records[record.job_id] = record.model_copy(deep=True)

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            record = self._records.get(job_id)
            return record.model_copy(deep=True) if record else None

    def update(self, job_id: str, **changes: Any) -> JobRecord:
        with self._lock:
            record = self._records.get(job_id)
            if record is None:
                raise job_not_found()
            updated = record.model_copy(update=changes)
            JobRecord.model_validate(updated.model_dump())  # re-validate
            self._records[job_id] = updated
            return updated.model_copy(deep=True)

    def delete(self, job_id: str) -> None:
        with self._lock:
            self._records.pop(job_id, None)


class RedisJobStore:
    """Shared store for the API and RQ workers. Keys expire with the files."""

    def __init__(self, redis: Any, ttl_seconds: int, prefix: str = "freepdf:job:") -> None:
        self.redis = redis
        self.ttl = ttl_seconds
        self.prefix = prefix

    def _key(self, job_id: str) -> str:
        return f"{self.prefix}{job_id}"

    def save(self, record: JobRecord) -> None:
        self.redis.set(self._key(record.job_id), record.model_dump_json(), ex=self.ttl)

    def get(self, job_id: str) -> JobRecord | None:
        raw = self.redis.get(self._key(job_id))
        return JobRecord.model_validate_json(raw) if raw else None

    def update(self, job_id: str, **changes: Any) -> JobRecord:
        record = self.get(job_id)
        if record is None:
            raise job_not_found()
        updated = JobRecord.model_validate({**record.model_dump(), **changes})
        self.redis.set(self._key(job_id), updated.model_dump_json(), keepttl=True)
        return updated

    def delete(self, job_id: str) -> None:
        self.redis.delete(self._key(job_id))
