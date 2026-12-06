from __future__ import annotations

from pathlib import Path

import pytest

from app.security import file_types as ft
from tests.fixtures.generate import make_docx_like_zip, make_jpeg, make_pdf, make_png

PDF_ONLY = ("application/pdf",)


def test_detects_real_types(tmp_path: Path) -> None:
    assert ft.detect_type(make_pdf(tmp_path / "a.pdf", 1)) == ft.PDF
    assert ft.detect_type(make_png(tmp_path / "a.png")) == ft.PNG
    assert ft.detect_type(make_jpeg(tmp_path / "a.jpg")) == ft.JPEG
    assert ft.detect_type(make_docx_like_zip(tmp_path / "a.docx")) == ft.DOCX


def test_exe_renamed_to_pdf_is_rejected(tmp_path: Path) -> None:
    fake = tmp_path / "invoice.pdf"
    fake.write_bytes(b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff" + b"\x00" * 200)
    detected = ft.detect_type(fake, "invoice.pdf")
    assert detected is None
    assert not ft.is_accepted(detected, PDF_ONLY, "invoice.pdf")


def test_png_renamed_to_pdf_is_rejected(tmp_path: Path) -> None:
    png = make_png(tmp_path / "x.pdf")
    assert not ft.is_accepted(ft.detect_type(png, "x.pdf"), PDF_ONLY, "x.pdf")


def test_text_types_use_extension_only_for_real_text(tmp_path: Path) -> None:
    csv = tmp_path / "data.csv"
    csv.write_text("a,b\n1,2\n")
    assert ft.detect_type(csv, "data.csv") == ft.CSV
    assert ft.is_accepted(ft.CSV, ("text/csv",), "data.csv")
    assert not ft.is_accepted(ft.TEXT, ("text/csv",), "data.txt")
    binary = tmp_path / "data2.csv"
    binary.write_bytes(b"\x00\x01\x02binary")
    assert ft.detect_type(binary, "data2.csv") is None


def test_html_sniffed_without_extension(tmp_path: Path) -> None:
    page = tmp_path / "page"
    page.write_text("<!DOCTYPE html><html><body>hi</body></html>")
    assert ft.detect_type(page, "page") == ft.HTML


def test_legacy_office_needs_matching_extension() -> None:
    word = ("application/msword",)
    assert ft.is_accepted(ft.OLE, word, "old.doc")
    assert not ft.is_accepted(ft.OLE, word, "old.xls")


@pytest.mark.parametrize("content", [b"", b"   "])
def test_empty_or_blank(tmp_path: Path, content: bytes) -> None:
    f = tmp_path / "f.pdf"
    f.write_bytes(content)
    assert not ft.is_accepted(ft.detect_type(f, "f.pdf"), PDF_ONLY, "f.pdf")
