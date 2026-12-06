from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from app.core.errors import AppError
from app.services.storage import JobPaths, JobStorage, is_valid_job_id
from app.services.uploads import ReceivedForm, UploadTooLargeError, receive_multipart

BOUNDARY = "----freepdfboundary"
CT = f"multipart/form-data; boundary={BOUNDARY}"


def body(fields: dict[str, str], files: list[tuple[str, bytes]]) -> bytes:
    out = b""
    for name, value in fields.items():
        out += (
            f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        ).encode()
    for filename, data in files:
        out += (
            f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="files"; '
            f'filename="{filename}"\r\nContent-Type: application/pdf\r\n\r\n'
        ).encode() + data + b"\r\n"
    return out + f"--{BOUNDARY}--\r\n".encode()


async def chunked(data: bytes, size: int = 7) -> AsyncIterator[bytes]:
    for i in range(0, len(data), size):
        yield data[i : i + size]


def receive(
    tmp_path: Path, data: bytes, *, max_file: int = 10_000, max_total: int = 20_000, ct: str = CT
) -> tuple[JobPaths, ReceivedForm]:
    job = JobStorage(tmp_path).create_job()
    form = asyncio.run(
        receive_multipart(chunked(data), ct, job, max_file_bytes=max_file, max_total_bytes=max_total)
    )
    return job, form


def test_streams_fields_and_files_to_uuid_paths(tmp_path: Path) -> None:
    job, form = receive(
        tmp_path,
        body({"tool": "rotate-pdf", "options": '{"angle":90}'}, [("a.pdf", b"%PDF-1"), ("b.pdf", b"%PDF-22")]),
    )
    assert form.fields == {"tool": "rotate-pdf", "options": '{"angle":90}'}
    assert [f.display_name for f in form.files] == ["a.pdf", "b.pdf"]
    assert [f.size for f in form.files] == [6, 7]
    assert form.files[1].path.read_bytes() == b"%PDF-22"
    for f in form.files:
        assert f.path.parent == job.input_dir
        assert is_valid_job_id(f.path.stem)


def test_dot_dot_filename_is_neutralized(tmp_path: Path) -> None:
    job, form = receive(tmp_path, body({}, [("../../etc/passwd.pdf", b"%PDF-1")]))
    assert form.files[0].display_name == "passwd.pdf"
    assert form.files[0].path.parent == job.input_dir
    assert not (tmp_path.parent / "etc").exists()


def test_oversized_file_is_rejected_early(tmp_path: Path) -> None:
    with pytest.raises(UploadTooLargeError) as info:
        receive(tmp_path, body({}, [("big.pdf", b"x" * 5000)]), max_file=1000)
    assert info.value.status_code == 413
    assert "big.pdf" in info.value.message


def test_total_size_limit(tmp_path: Path) -> None:
    with pytest.raises(UploadTooLargeError):
        receive(tmp_path, body({}, [("a.pdf", b"x" * 800)] * 3), max_file=1000, max_total=2000)


def test_empty_file_inputs_are_ignored(tmp_path: Path) -> None:
    _, form = receive(tmp_path, body({}, [("empty.pdf", b"")]))
    assert form.files == []


def test_non_multipart_rejected(tmp_path: Path) -> None:
    with pytest.raises(AppError) as info:
        receive(tmp_path, b"{}", ct="application/json")
    assert info.value.code == "invalid_upload"
