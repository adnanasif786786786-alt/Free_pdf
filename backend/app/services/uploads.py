"""Stream a multipart/form-data body straight to disk in chunks.

Nothing is buffered in memory beyond one chunk. Size limits are enforced
while bytes arrive, so an oversized upload is stopped early instead of being
written in full. Independent of FastAPI: it takes an async byte iterator.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from python_multipart.multipart import MultipartParser, parse_options_header

from app.core.errors import AppError
from app.services.storage import JobPaths, JobStorage

MAX_FIELD_BYTES = 8 * 1024 * 1024  # options can carry signature/watermark images
MAX_PARTS = 200


class UploadTooLargeError(AppError):
    status_code = 413
    code = "file_too_large"


@dataclass
class ReceivedFile:
    path: Path
    display_name: str
    size: int


@dataclass
class ReceivedForm:
    fields: dict[str, str] = field(default_factory=dict)
    files: list[ReceivedFile] = field(default_factory=list)


def _mb(limit: int) -> str:
    return f"{limit // (1024 * 1024)} MB"


class _Receiver:
    def __init__(self, job: JobPaths, max_file_bytes: int, max_total_bytes: int) -> None:
        self.job = job
        self.max_file_bytes = max_file_bytes
        self.max_total_bytes = max_total_bytes
        self.form = ReceivedForm()
        self.total = 0
        self.parts = 0
        self._header_field = b""
        self._header_value = b""
        self._headers: dict[bytes, bytes] = {}
        self._field_name: str | None = None
        self._field_buffer = bytearray()
        self._file: ReceivedFile | None = None
        self._handle: BinaryIO | None = None

    # -- parser callbacks ---------------------------------------------------
    def on_part_begin(self) -> None:
        self.parts += 1
        if self.parts > MAX_PARTS:
            raise AppError("Too many files or fields in one upload.", code="too_many_parts")
        self._headers = {}

    def on_header_field(self, data: bytes, start: int, end: int) -> None:
        self._header_field += data[start:end]

    def on_header_value(self, data: bytes, start: int, end: int) -> None:
        self._header_value += data[start:end]

    def on_header_end(self) -> None:
        self._headers[self._header_field.lower()] = self._header_value
        self._header_field = b""
        self._header_value = b""

    def on_headers_finished(self) -> None:
        disposition = self._headers.get(b"content-disposition", b"")
        _, params = parse_options_header(disposition)
        name = params.get(b"name", b"").decode("utf-8", "replace")
        filename = params.get(b"filename")
        if filename is not None:
            stored = JobStorage.allocate_input(self.job, filename.decode("utf-8", "replace"))
            self._file = ReceivedFile(stored.path, stored.display_name, 0)
            self._handle = stored.path.open("xb")
            self._field_name = None
        else:
            self._field_name = name
            self._field_buffer = bytearray()

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        chunk = data[start:end]
        self.total += len(chunk)
        if self.total > self.max_total_bytes:
            raise UploadTooLargeError(
                f"These files add up to more than {_mb(self.max_total_bytes)}. "
                "Upload fewer or smaller files."
            )
        if self._file is not None and self._handle is not None:
            self._file.size += len(chunk)
            if self._file.size > self.max_file_bytes:
                raise UploadTooLargeError(
                    f'"{self._file.display_name}" is larger than {_mb(self.max_file_bytes)}. '
                    "Try a smaller file."
                )
            self._handle.write(chunk)
        else:
            self._field_buffer += chunk
            if len(self._field_buffer) > MAX_FIELD_BYTES:
                raise AppError("A form field was too long.", code="field_too_long")

    def on_part_end(self) -> None:
        if self._file is not None and self._handle is not None:
            self._handle.close()
            self._handle = None
            if self._file.size > 0:
                self.form.files.append(self._file)
            else:
                self._file.path.unlink(missing_ok=True)  # empty file input
            self._file = None
        elif self._field_name:
            self.form.fields[self._field_name] = self._field_buffer.decode("utf-8", "replace")

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()


def multipart_boundary(content_type: str | None) -> bytes:
    if not content_type:
        raise AppError("Send the files as a multipart form upload.", code="invalid_upload")
    mime, params = parse_options_header(content_type)
    boundary = params.get(b"boundary")
    if mime != b"multipart/form-data" or not boundary:
        raise AppError("Send the files as a multipart form upload.", code="invalid_upload")
    return boundary


async def receive_multipart(
    chunks: AsyncIterator[bytes],
    content_type: str | None,
    job: JobPaths,
    *,
    max_file_bytes: int,
    max_total_bytes: int,
) -> ReceivedForm:
    """Parse the body into ``job.input_dir``. Caller deletes the job on error."""
    boundary = multipart_boundary(content_type)
    receiver = _Receiver(job, max_file_bytes, max_total_bytes)
    callbacks = {
        "on_part_begin": receiver.on_part_begin,
        "on_part_data": receiver.on_part_data,
        "on_part_end": receiver.on_part_end,
        "on_header_field": receiver.on_header_field,
        "on_header_value": receiver.on_header_value,
        "on_header_end": receiver.on_header_end,
        "on_headers_finished": receiver.on_headers_finished,
    }
    parser = MultipartParser(boundary, callbacks)  # type: ignore[arg-type]
    try:
        async for chunk in chunks:
            if chunk:
                parser.write(chunk)
        parser.finalize()
    finally:
        receiver.close()
    return receiver.form
