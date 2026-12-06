"""Shared checks for PDF outputs."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from pypdf import PdfReader


def texts(path: Path) -> list[str]:
    return [page.extract_text().strip() for page in PdfReader(path).pages]


def rotations(path: Path) -> list[int]:
    return [page.rotation for page in PdfReader(path).pages]


def sizes(path: Path) -> list[tuple[int, int]]:
    return [(round(float(p.mediabox.width)), round(float(p.mediabox.height))) for p in PdfReader(path).pages]


def assert_valid_pdf(path: Path) -> None:
    """Structural check with qpdf when available, else a full pypdf read."""
    reader = PdfReader(path)
    for page in reader.pages:
        page.extract_text()
    if shutil.which("qpdf"):
        result = subprocess.run(["qpdf", "--check", str(path)], capture_output=True, text=True)  # noqa: S603, S607
        assert result.returncode in (0, 3), result.stdout + result.stderr  # 3 = warnings only
