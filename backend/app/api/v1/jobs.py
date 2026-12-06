"""Generic job API: upload → job_id, poll status, download results."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import FileResponse

from app.api.deps import (
    DispatcherDep,
    LimiterDep,
    SettingsDep,
    StorageDep,
    StoreDep,
    client_ip,
)
from app.core.errors import AppError
from app.services.downloads import build_zip, content_disposition
from app.services.job_store import JobRecord, JobState, JobStore, job_not_found
from app.services.jobs import build_job_record
from app.services.uploads import UploadTooLargeError, receive_multipart

router = APIRouter(prefix="/jobs", tags=["jobs"])
logger = logging.getLogger(__name__)

_MULTIPART_OVERHEAD = 1024 * 1024


@router.post("", status_code=202)
async def create_job(
    request: Request,
    settings: SettingsDep,
    storage: StorageDep,
    store: StoreDep,
    dispatcher: DispatcherDep,
    limiter: LimiterDep,
) -> dict[str, Any]:
    limiter.check(client_ip(request))
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > settings.max_job_bytes + _MULTIPART_OVERHEAD:
        raise UploadTooLargeError(
            f"These files add up to more than {settings.max_job_size_mb} MB. Upload fewer or smaller files."
        )

    job = storage.create_job()
    try:
        form = await receive_multipart(
            request.stream(),
            request.headers.get("content-type"),
            job,
            max_file_bytes=settings.max_file_bytes,
            max_total_bytes=settings.max_job_bytes,
        )
        # Type detection reads files: keep it off the event loop.
        record, secrets = await asyncio.to_thread(build_job_record, job, form)
    except BaseException:
        storage.delete_job(job.job_id)
        raise

    store.save(record)
    dispatcher.dispatch(record, secrets)  # secrets stay in memory only
    return record.public()


def _record(store: StoreDep, job_id: str) -> JobRecord:
    record = store.get(job_id)
    if record is None:
        raise job_not_found()
    return record


@router.get("/{job_id}")
async def job_status(job_id: str, store: StoreDep, settings: SettingsDep) -> dict[str, Any]:
    return _record(store, job_id).public(settings.file_retention_minutes)


@router.delete("/{job_id}", status_code=204)
async def job_delete(job_id: str, store: StoreDep, storage: StorageDep) -> Response:
    """Delete a job's files and record now, instead of waiting for automatic cleanup."""
    record = _record(store, job_id)
    if record.state in (JobState.QUEUED, JobState.RUNNING):
        raise AppError(
            "This file is still being processed. Wait for it to finish, then delete it.",
            code="job_busy",
            status_code=409,
        )
    with contextlib.suppress(AppError, FileNotFoundError):  # files may already be cleaned up
        storage.delete_job(job_id)
    store.delete(job_id)
    logger.info("job_deleted", extra={"job_id": job_id})
    return Response(status_code=204)


@router.get("/{job_id}/files/{index}")
async def job_file(job_id: str, index: int, store: StoreDep, storage: StorageDep) -> FileResponse:
    """Download one output of a job (used for batch results)."""
    record = _ready(store, job_id)
    if not 0 <= index < len(record.outputs):
        raise job_not_found()
    output = record.outputs[index]
    return _file_response(storage.get_job(job_id).output_dir / output.file, output.name, output.mime)


@router.get("/{job_id}/download")
async def job_download(job_id: str, store: StoreDep, storage: StorageDep) -> FileResponse:
    record = _ready(store, job_id)
    job = storage.get_job(job_id)
    if len(record.outputs) == 1:
        output = record.outputs[0]
        path, name, mime = job.output_dir / output.file, output.name, output.mime
    else:
        path = job.output_dir / "bundle.zip"
        if not path.exists():
            build_zip([(job.output_dir / o.file, o.name) for o in record.outputs], path)
        stem = record.input_names[0].rsplit(".", 1)[0] if record.input_names else "files"
        name, mime = f"{stem}-{record.tool}.zip", "application/zip"
    return _file_response(path, name, mime)


def _ready(store: JobStore, job_id: str) -> JobRecord:
    record = _record(store, job_id)
    if record.state is not JobState.DONE or not record.outputs:
        raise AppError(
            "Your file isn't ready yet. Wait for processing to finish, then download.",
            code="job_not_ready",
            status_code=409,
        )
    return record


def _file_response(path: Path, name: str, mime: str) -> FileResponse:
    if not path.is_file():
        raise job_not_found()
    return FileResponse(
        path,
        media_type=mime,
        headers={
            "Content-Disposition": content_disposition(name),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
