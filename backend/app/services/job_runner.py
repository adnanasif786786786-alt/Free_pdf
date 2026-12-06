"""Run one job: processor → validate outputs → publish results.

Used inline (light tools, in a thread) and by the RQ worker (heavy tools).
Never raises: every outcome is written to the job store.
"""

from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path
from typing import Any

from app.core.errors import AppError
from app.processors import get_processor
from app.processors.base import read_summary, set_progress_callback
from app.registry import get_tool
from app.security import file_types as ft
from app.services.downloads import unique_names
from app.services.job_store import FileResult, JobError, JobOutput, JobState, JobStore
from app.services.output_validation import validate_output
from app.services.storage import JobStorage

logger = logging.getLogger(__name__)

EXTENSION_MIME = {
    ".pdf": ft.PDF,
    ".png": ft.PNG,
    ".jpg": ft.JPEG,
    ".jpeg": ft.JPEG,
    ".webp": ft.WEBP,
    ".docx": ft.DOCX,
    ".xlsx": ft.XLSX,
    ".pptx": ft.PPTX,
    ".txt": ft.TEXT,
    ".html": ft.HTML,
    ".csv": ft.CSV,
    ".zip": ft.ZIP,
    ".json": ft.JSON,
    ".mp3": ft.MP3,
}

GENERIC_FAILURE = JobError(
    code="processing_failed",
    message="Something went wrong while processing your file. Please try again.",
)


def output_display_name(input_name: str, produced: Path) -> str:
    """'My Report.pdf' + 'rotated.pdf' → 'My Report-rotated.pdf'."""
    stem = input_name.rsplit(".", 1)[0] if "." in input_name else input_name
    return f"{stem or 'file'}-{produced.name}"


def _progress(store: JobStore, job_id: str, value: int, message: str) -> None:
    store.update(job_id, progress=value, message=message)


def _run_once(
    processor: Any,
    inputs: list[Path],
    options: Any,
    work: Path,
    display_name: str,
    out_dir: Path,
) -> tuple[list[JobOutput], dict[str, Any] | None]:
    """Run the processor on ``inputs``, validate and move outputs into ``out_dir``."""
    work.mkdir()
    try:
        produced = processor.process(inputs, options, work)
        if not produced:
            raise AppError("Processing produced no file.", code="no_output", status_code=500)
        names = [output_display_name(display_name, p) for p in produced]
        outputs: list[JobOutput] = []
        for path, name in zip(produced, names, strict=True):
            if not path.resolve().is_relative_to(work.resolve()):
                raise AppError("Processor wrote outside its work folder.", status_code=500)
            mime = EXTENSION_MIME.get(path.suffix.lower())
            if mime is None:
                raise AppError(f"Unknown output type {path.suffix}.", status_code=500)
            validate_output(path, mime)
            final = out_dir / f"{uuid.uuid4().hex}{path.suffix.lower()}"
            shutil.move(path, final)
            outputs.append(JobOutput(name=name, file=final.name, size=final.stat().st_size, mime=mime))
        return outputs, read_summary(work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_job(job_id: str, store: JobStore, storage: JobStorage, secrets: dict[str, Any] | None = None) -> None:
    record = store.get(job_id)
    if record is None:
        logger.warning("run_job_missing", extra={"job_id": job_id})
        return
    try:
        job = storage.get_job(job_id)
        tool = get_tool(record.tool)
        processor = get_processor(record.tool)
        if processor is None:
            raise AppError(f"{tool.name} isn't available right now.", code="tool_not_available")
        options = processor.options_model.model_validate({**record.options, **(secrets or {})})
        inputs = [job.input_dir / name for name in record.inputs]
        names_in = record.input_names or ["file"] * len(inputs)
        first_name = names_in[0] if names_in else "file"  # URL-only jobs have no input file

        store.update(job_id, state=JobState.RUNNING, progress=10, message="Processing")
        if tool.batch and len(inputs) > 1:
            _run_batch(job_id, store, processor, inputs, names_in, options, job.work_dir, job.output_dir)
            return

        # Processors report 0..1; it maps to 10..80% of the job.
        set_progress_callback(lambda fraction, message: _progress(store, job_id, 10 + int(fraction * 70), message))
        try:
            outputs, summary = _run_once(
                processor, inputs, options, job.work_dir / uuid.uuid4().hex, first_name, job.output_dir
            )
        finally:
            set_progress_callback(None)
        _progress(store, job_id, 85, "Checking the result")
        for output, name in zip(outputs, unique_names([o.name for o in outputs]), strict=True):
            output.name = name
        store.update(
            job_id,
            state=JobState.DONE,
            progress=100,
            message="Done",
            outputs=outputs,
            error=None,
            summary=summary,
        )
        logger.info("job_done", extra={"job_id": job_id, "tool": record.tool, "outputs": len(outputs)})
    except AppError as error:
        logger.info("job_failed", extra={"job_id": job_id, "code": error.code})
        store.update(
            job_id,
            state=JobState.FAILED,
            message="Failed",
            error=JobError(code=error.code, message=error.message),
        )
    except Exception:
        logger.exception("job_crashed", extra={"job_id": job_id})
        store.update(job_id, state=JobState.FAILED, message="Failed", error=GENERIC_FAILURE)


def _run_batch(
    job_id: str,
    store: JobStore,
    processor: Any,
    inputs: list[Path],
    names_in: list[str],
    options: Any,
    work_root: Path,
    out_dir: Path,
) -> None:
    """Process each file on its own; one failure doesn't stop the others."""
    outputs: list[JobOutput] = []
    results: list[FileResult] = []
    total = len(inputs)
    for index, (path, name) in enumerate(zip(inputs, names_in, strict=True)):
        _progress(store, job_id, 10 + int(80 * index / total), f"File {index + 1} of {total}")
        try:
            produced, summary = _run_once(processor, [path], options, work_root / uuid.uuid4().hex, name, out_dir)
        except AppError as error:
            results.append(FileResult(input=name, ok=False, error=JobError(code=error.code, message=error.message)))
            continue
        except Exception:
            logger.exception("batch_file_crashed", extra={"job_id": job_id, "index": index})
            results.append(FileResult(input=name, ok=False, error=GENERIC_FAILURE))
            continue
        for output in produced:
            output.source = name
        results.append(
            FileResult(
                input=name, ok=True, summary=summary, outputs=list(range(len(outputs), len(outputs) + len(produced)))
            )
        )
        outputs.extend(produced)
    for output, unique in zip(outputs, unique_names([o.name for o in outputs]), strict=True):
        output.name = unique
    ok = sum(r.ok for r in results)
    if ok == 0:
        first = next(r.error for r in results if r.error)
        store.update(job_id, state=JobState.FAILED, message="Failed", error=first, file_results=results)
        return
    message = f"{ok} of {total} files done." + (
        " Some files couldn't be processed; see the list." if ok < total else ""
    )
    store.update(
        job_id,
        state=JobState.DONE,
        progress=100,
        message="Done",
        outputs=outputs,
        error=None,
        file_results=results,
        summary={"message": message, "details": {}},
    )
    logger.info("batch_done", extra={"job_id": job_id, "ok": ok, "total": total})
