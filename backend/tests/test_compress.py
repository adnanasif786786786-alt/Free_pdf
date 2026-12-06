from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.processors.base import read_summary
from app.processors.compress import CompressProcessor
from app.registry.options import CompressOptions
from tests.fixtures.generate import make_pdf, make_photo_pdf
from tests.pdf_assertions import assert_valid_pdf, texts


@pytest.mark.parametrize("level", ["high-quality", "recommended", "strong"])
def test_compress_is_valid_smaller_and_keeps_text(tmp_path: Path, level: str) -> None:
    source = make_photo_pdf(tmp_path / "photos.pdf", pages=2)
    work = tmp_path / "work"
    work.mkdir()
    [out] = CompressProcessor().process([source], CompressOptions(level=level), work)
    assert_valid_pdf(out)
    assert out.stat().st_size < source.stat().st_size
    assert texts(out) == ["Photo page 1", "Photo page 2"]
    summary = read_summary(work)
    assert summary is not None and "smaller" in str(summary["message"])


def test_stronger_levels_are_smaller(tmp_path: Path) -> None:
    source = make_photo_pdf(tmp_path / "photos.pdf", pages=1, size=2400)
    results = {}
    for level in ("high-quality", "strong"):
        work = tmp_path / level
        work.mkdir()
        [out] = CompressProcessor().process([source], CompressOptions(level=level), work)
        results[level] = out.stat().st_size
    assert results["strong"] < results["high-quality"]


def test_already_small_returns_original(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "tiny.pdf", 1)
    work = tmp_path / "work"
    work.mkdir()
    [out] = CompressProcessor().process([source], CompressOptions(), work)
    if out.read_bytes() == source.read_bytes():
        summary = read_summary(work)
        assert summary is not None and "kept the original" in str(summary["message"])
    else:
        assert out.stat().st_size < source.stat().st_size


@pytest.mark.skipif(shutil.which("gs") is None, reason="untested - needs Ghostscript (gs)")
def test_ghostscript_path(tmp_path: Path) -> None:
    source = make_photo_pdf(tmp_path / "photos.pdf", pages=1)
    work = tmp_path / "work"
    work.mkdir()
    [out] = CompressProcessor().process([source], CompressOptions(level="strong"), work)
    assert out.stat().st_size < source.stat().st_size
