"""The ONE way to run external binaries (gs, qpdf, soffice, tesseract, ...).

Rules enforced here:
- argument lists only, never a shell string (``shell=True`` is never used);
- every call has a timeout, and on timeout the child and everything it spawned
  are killed (LibreOffice and Ghostscript spawn children): one ``killpg`` on
  POSIX, ``taskkill /T`` on Windows, which has no process group to signal;
- every call runs in a per-job working directory with a minimal environment;
- memory and CPU time are capped with ``prlimit`` when available (container
  limits in docker-compose are the outer fence);
- stderr is captured and logged, and users get a clear message instead.
"""

from __future__ import annotations

import contextlib
import logging
import os
import shutil
import signal
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import AppError

logger = logging.getLogger(__name__)

_STDERR_LOG_LIMIT = 4000
DEFAULT_MEMORY_MB = 3072  # LibreOffice and Ghostscript need room on big files
_KILL_TIMEOUT_SECONDS = 10.0  # how long taskkill itself may take


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


class BinaryNotFoundError(AppError):
    status_code = 503
    code = "engine_unavailable"


class BinaryTimeoutError(AppError):
    status_code = 504
    code = "processing_timeout"


class BinaryFailedError(AppError):
    status_code = 422
    code = "processing_failed"


@dataclass(frozen=True)
class ErrorHint:
    """Maps a stderr fragment (case-insensitive) to a user-facing message."""

    stderr_contains: str
    message: str


def _minimal_env(workdir: Path, extra: Mapping[str, str] | None) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": str(workdir),
        "TMPDIR": str(workdir),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
    }
    if extra:
        env.update(extra)
    return env


def _kill_tree(process: subprocess.Popen[str]) -> None:
    """Kill the child and every process it spawned (soffice and gs spawn helpers)."""
    if sys.platform == "win32":
        # Windows has no process group that terminates together, so walk the
        # parent-child tree instead: /T includes children, /F skips the polite close.
        taskkill = shutil.which("taskkill")
        if taskkill is not None:
            try:
                subprocess.run(  # noqa: S603 - list args, shell is never used
                    [taskkill, "/F", "/T", "/PID", str(process.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=_KILL_TIMEOUT_SECONDS,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                logger.warning("taskkill_failed", extra={"pid": process.pid})
        with contextlib.suppress(OSError):
            process.kill()  # taskkill missing, or the tree root outlived it
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)


def run_binary(
    args: Sequence[str],
    *,
    workdir: Path,
    timeout_seconds: float,
    env: Mapping[str, str] | None = None,
    error_hints: Sequence[ErrorHint] = (),
    memory_mb: int | None = DEFAULT_MEMORY_MB,
    input_text: str | None = None,
) -> CommandResult:
    """Run ``args`` and return its output, or raise a user-safe ``AppError``.

    ``input_text`` is written to the program's stdin (default: no stdin).
    """
    if isinstance(args, str) or not args or not all(isinstance(a, str) for a in args):
        raise TypeError("run_binary needs a non-empty list of string arguments")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    if not workdir.is_dir():
        raise ValueError(f"workdir does not exist: {workdir}")

    binary = args[0]
    name = Path(binary).name
    if shutil.which(binary) is None:
        logger.error("binary_missing", extra={"binary": binary})
        raise BinaryNotFoundError(
            f"The {name} engine is not installed on this server, so this tool can't run "
            "right now. Please try again later."
        )

    command = list(args)
    prlimit = shutil.which("prlimit")
    if prlimit and memory_mb:
        # Hard caps on the child only (not the API process). CPU seconds = 2x wall timeout.
        cpu = max(1, int(timeout_seconds * 2))
        command = [prlimit, f"--as={memory_mb * 1024 * 1024}", f"--cpu={cpu}", "--core=0", "--", *command]

    process = subprocess.Popen(  # noqa: S603 - list args, shell is never used
        command,
        cwd=workdir,
        env=_minimal_env(workdir, env),
        stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        start_new_session=True,  # own process group, so we can kill children too
    )
    try:
        stdout, stderr = process.communicate(input=input_text, timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        _kill_tree(process)
        process.communicate()
        logger.warning("binary_timeout", extra={"binary": name, "timeout": timeout_seconds})
        raise BinaryTimeoutError(
            "Processing took too long and was stopped. Try a smaller file or fewer pages."
        ) from None
    finally:
        if process.poll() is None:
            _kill_tree(process)
            process.wait()

    result = CommandResult(process.returncode, stdout, stderr)
    if result.returncode < 0 or "MemoryError" in stderr or "Cannot allocate memory" in stderr:
        logger.warning("binary_resource_limit", extra={"binary": name, "returncode": result.returncode})
    if result.returncode != 0:
        logger.warning(
            "binary_failed",
            extra={
                "binary": name,
                "returncode": result.returncode,
                "stderr": stderr[-_STDERR_LOG_LIMIT:],
            },
        )
        lowered = stderr.lower()
        for hint in error_hints:
            if hint.stderr_contains.lower() in lowered:
                raise BinaryFailedError(hint.message)
        raise BinaryFailedError(
            f"The {name} engine couldn't process this file. Check that the file opens "
            "correctly on your device and try again."
        )
    return result
