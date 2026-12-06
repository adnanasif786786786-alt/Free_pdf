"""LibreOffice headless conversions, one isolated user profile per job."""

from __future__ import annotations

import logging
from pathlib import Path

from app.core.errors import AppError
from app.security.subprocess_runner import BinaryFailedError, BinaryTimeoutError, ErrorHint, run_binary

logger = logging.getLogger(__name__)

TIMEOUT = 240
HINTS = [ErrorHint("password", "This document is password protected. Remove the password and try again.")]


def libreoffice_convert(
    source: Path, target_ext: str, workdir: Path, *, import_filter: str | None = None, export: str | None = None
) -> Path:
    """Convert ``source`` to ``target_ext`` (e.g. "pdf", "docx"); one retry on failure."""
    profile = workdir / "lo-profile"
    outdir = workdir / "lo-out"
    outdir.mkdir(exist_ok=True)
    args = [
        "soffice", f"-env:UserInstallation={profile.resolve().as_uri()}",
        "--headless", "--norestore", "--nolockcheck", "--nodefault", "--nologo",
    ]
    if import_filter:
        args.append(f"--infilter={import_filter}")
    args += ["--convert-to", export or target_ext, "--outdir", str(outdir), str(source)]
    expected = outdir / f"{source.stem}.{target_ext}"
    last_error: AppError | None = None
    for attempt in (1, 2):
        try:
            run_binary(args, workdir=workdir, timeout_seconds=TIMEOUT, error_hints=HINTS)
        except (BinaryFailedError, BinaryTimeoutError) as error:
            last_error = error
            logger.warning("libreoffice_retry", extra={"attempt": attempt})
            continue
        if expected.is_file() and expected.stat().st_size > 0:
            return expected
        last_error = AppError(
            "The document couldn't be converted. Check that it opens on your device and try again.",
            code="conversion_failed", status_code=422,
        )
    assert last_error is not None
    raise last_error
