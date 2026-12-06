"""Job rules that don't depend on HTTP, so they can be tested directly."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from app.core.errors import AppError, NotImplementedYetError
from app.processors import Processor, get_processor
from app.registry import ToolDefinition, ToolStatus, get_tool
from app.security.file_types import detect_type, is_accepted
from app.services.downloads import unique_names
from app.services.job_store import JobRecord
from app.services.storage import JobPaths
from app.services.uploads import ReceivedForm


class UnsupportedFileError(AppError):
    status_code = 415
    code = "unsupported_file_type"


def resolve_runnable_tool(slug: str) -> tuple[ToolDefinition, Processor[Any]]:
    """Return the tool and its processor, or raise 404 / 501 with a clear message."""
    tool = get_tool(slug)
    if tool.interactive:
        raise AppError(f"{tool.name} works on its own page, not through file jobs.", code="tool_not_available")
    processor = get_processor(slug)
    if tool.status is not ToolStatus.LIVE or processor is None:
        raise NotImplementedYetError(
            f"{tool.name} is coming soon and can't process files yet. "
            "Please pick another tool for now.",
            code="tool_not_available",
        )
    return tool, processor


def secret_fields(tool: ToolDefinition) -> set[str]:
    """Option names marked ``x-secret`` (passwords): never stored or logged."""
    properties = tool.options_model.model_json_schema().get("properties", {})
    return {name for name, prop in properties.items() if prop.get("x-secret")}


def parse_options(tool: ToolDefinition, raw: str | None) -> dict[str, Any]:
    try:
        data = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        raise AppError("The tool settings couldn't be read. Refresh the page and try again.",
                       code="invalid_options", status_code=422)
    try:
        return tool.options_model.model_validate(data).model_dump(mode="json")
    except ValidationError as error:
        first = error.errors()[0]
        field = ".".join(str(p) for p in first.get("loc", ())) or "settings"
        raise AppError(
            f'The "{field}" setting isn\'t valid: {first.get("msg", "check the value")}.',
            code="invalid_options",
            status_code=422,
        ) from error


def build_job_record(job: JobPaths, form: ReceivedForm) -> tuple[JobRecord, dict[str, Any]]:
    """Validate an upload and turn it into a queued job.

    Returns the record (safe to store) and the secret options (passwords),
    which the caller passes to the runner in memory only.
    """
    tool, _ = resolve_runnable_tool(form.fields.get("tool", "").strip())
    if len(form.files) < tool.min_files:
        raise AppError("Add at least one file and try again.", code="no_files")
    if len(form.files) > tool.max_files:
        limit = "one file" if tool.max_files == 1 else f"up to {tool.max_files} files"
        raise AppError(f"{tool.name} takes {limit} at a time.", code="too_many_files")
    for received in form.files:
        detected = detect_type(received.path, received.display_name)
        if not is_accepted(detected, tool.accepted_mime_types, received.display_name):
            raise UnsupportedFileError(
                f'"{received.display_name}" isn\'t a file {tool.name} can use. '
                "Check the file type and try again."
            )
    options = parse_options(tool, form.fields.get("options"))
    secret_names = secret_fields(tool)
    secrets = {k: v for k, v in options.items() if k in secret_names}
    record = JobRecord(
        job_id=job.job_id,
        tool=tool.slug,
        inputs=[f.path.name for f in form.files],
        input_names=unique_names([f.display_name for f in form.files]),
        input_sizes=[f.size for f in form.files],
        options={k: v for k, v in options.items() if k not in secret_names},
    )
    return record, secrets
