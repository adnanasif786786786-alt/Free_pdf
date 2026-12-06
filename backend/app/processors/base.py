"""The single interface every server-side processor implements.

Processors receive local file paths and a validated options model and return
the output paths they wrote inside ``workdir``. They never touch HTTP, Redis
or job status; the job runner does that.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import Callable
from contextvars import ContextVar
from pathlib import Path
from typing import ClassVar, Generic, TypeVar

from app.registry import ToolOptions

OptionsT = TypeVar("OptionsT", bound=ToolOptions)


class Processor(ABC, Generic[OptionsT]):
    #: Registry slug this processor implements.
    slug: ClassVar[str]
    #: Options model the API validates client options against.
    options_model: ClassVar[type[ToolOptions]] = ToolOptions

    @abstractmethod
    def process(self, inputs: list[Path], options: OptionsT, workdir: Path) -> list[Path]:
        """Do the work and return output files written inside ``workdir``."""


SUMMARY_FILE = "summary.json"


def write_summary(workdir: Path, message: str, details: dict[str, str] | None = None) -> None:
    """Optional note for the user (e.g. sizes after compression).

    Written next to the outputs; the job runner shows it in the job status.
    Keeps the process() signature unchanged.
    """
    payload = {"message": message, "details": details or {}}
    (workdir / SUMMARY_FILE).write_text(json.dumps(payload))


def read_summary(workdir: Path) -> dict[str, object] | None:
    path = workdir / SUMMARY_FILE
    if not path.is_file():
        return None
    data = json.loads(path.read_text())
    return data if isinstance(data, dict) else None


ProgressCallback = Callable[[float, str], None]
_progress: ContextVar[ProgressCallback | None] = ContextVar("processor_progress", default=None)


def report_progress(fraction: float, message: str) -> None:
    """Long processors call this; the job runner turns it into job progress."""
    callback = _progress.get()
    if callback is not None:
        callback(max(0.0, min(1.0, fraction)), message)


def set_progress_callback(callback: ProgressCallback | None) -> None:
    _progress.set(callback)
