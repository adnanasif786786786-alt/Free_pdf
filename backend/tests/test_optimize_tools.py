from __future__ import annotations

import shutil
from pathlib import Path

import pikepdf
import pytest
from pypdf import PdfReader

from app.core.errors import AppError
from app.processors.base import read_summary
from app.processors.ocr import OcrProcessor
from app.processors.optimize import (
    FlattenProcessor,
    PdfaProcessor,
    RemoveMetadataProcessor,
    RepairProcessor,
    describe_metadata,
)
from app.registry.options import (
    FlattenOptions,
    OcrOptions,
    PdfaOptions,
    RemoveMetadataOptions,
    RepairOptions,
)
from tests.fixtures.generate import make_form_pdf, make_pdf, make_scanned_pdf
from tests.pdf_assertions import assert_valid_pdf, texts

needs_ocr_tools = pytest.mark.skipif(
    shutil.which("tesseract") is None or shutil.which("pdftoppm") is None,
    reason="untested - needs tesseract + pdftoppm",
)
LINES = ["FREE PDF invoice", "Total amount 1234", "Thank you"]


@pytest.fixture
def work(tmp_path: Path) -> Path:
    d = tmp_path / "work"
    d.mkdir()
    return d


# -- OCR ---------------------------------------------------------------------------
@needs_ocr_tools
def test_ocr_makes_scan_searchable_and_keeps_look(tmp_path: Path, work: Path) -> None:
    scan = make_scanned_pdf(tmp_path / "scan.pdf", LINES)
    assert texts(scan) == [""]
    [out] = OcrProcessor().process([scan], OcrOptions(), work)
    text = texts(out)[0]
    for word in ("invoice", "Total", "1234", "Thank"):
        assert word in text
    assert_valid_pdf(out)
    # The original image is still there, unchanged, and the page size is the same.
    with pikepdf.open(scan) as before, pikepdf.open(out) as after:
        assert len(after.pages[0].get_images()) == len(before.pages[0].get_images())
        assert after.pages[0].mediabox == before.pages[0].mediabox


@needs_ocr_tools
def test_ocr_skips_pages_with_text(tmp_path: Path, work: Path) -> None:
    digital = make_pdf(tmp_path / "digital.pdf", 2, text_prefix="Already searchable text on page")
    [out] = OcrProcessor().process([digital], OcrOptions(mode="skip"), work)
    assert texts(out) == texts(digital)
    summary = read_summary(work)
    assert summary is not None and "already had text" in str(summary["message"])


@needs_ocr_tools
def test_ocr_fixes_sideways_scan(tmp_path: Path, work: Path) -> None:
    scan = make_scanned_pdf(tmp_path / "side.pdf", LINES * 3, rotate_image=90)
    [out] = OcrProcessor().process([scan], OcrOptions(rotate_pages=True), work)
    assert "invoice" in texts(out)[0]
    assert PdfReader(out).pages[0].rotation in (90, 270)


def test_ocr_rejects_unknown_language() -> None:
    with pytest.raises(ValueError):
        OcrOptions(language="xxx")


# -- Repair ------------------------------------------------------------------------
def test_repair_truncated_pdf(tmp_path: Path, work: Path) -> None:
    good = make_pdf(tmp_path / "good.pdf", 3)
    data = good.read_bytes()
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(data[: data.rfind(b"xref")])  # cut off xref table + trailer
    with pytest.raises(Exception):
        PdfReader(broken, strict=True).pages[0]
    [out] = RepairProcessor().process([broken], RepairOptions(), work)
    assert texts(out) == ["Page 1", "Page 2", "Page 3"]
    assert_valid_pdf(out)
    summary = read_summary(work)
    assert summary is not None and "Repaired with" in str(summary["message"])


def test_repair_gives_up_clearly(tmp_path: Path, work: Path) -> None:
    junk = tmp_path / "junk.pdf"
    junk.write_bytes(b"%PDF-1.7\n" + b"\x00garbage" * 50)
    with pytest.raises(AppError) as info:
        RepairProcessor().process([junk], RepairOptions(), work)
    assert info.value.code == "repair_failed"


# -- Flatten -----------------------------------------------------------------------
def test_flatten_removes_fields_keeps_values(tmp_path: Path, work: Path) -> None:
    form = make_form_pdf(tmp_path / "form.pdf", "Ada Lovelace")
    assert PdfReader(form).get_fields()
    [out] = FlattenProcessor().process([form], FlattenOptions(), work)
    reader = PdfReader(out)
    assert not reader.get_fields()
    annots = reader.pages[0].get("/Annots")
    assert annots is None or len(annots.get_object()) == 0
    assert "Ada Lovelace" in reader.pages[0].extract_text()
    assert_valid_pdf(out)


# -- Remove metadata ----------------------------------------------------------------
def test_remove_metadata_clears_info_and_xmp(tmp_path: Path, work: Path) -> None:
    source = make_pdf(tmp_path / "meta.pdf", 2)
    with pikepdf.open(source, allow_overwriting_input=True) as pdf:
        with pdf.open_metadata() as xmp:
            xmp["dc:creator"] = ["Secret Author"]
            xmp["dc:title"] = "Secret Title"
        pdf.docinfo["/Author"] = "Secret Author"
        pdf.docinfo["/Title"] = "Secret Title"
        pdf.save(source)
    before = describe_metadata(source)
    assert before["Author"] == "Secret Author" and before["XMP"] == "present"

    [out] = RemoveMetadataProcessor().process([source], RemoveMetadataOptions(), work)
    assert describe_metadata(out) == {}
    raw = out.read_bytes()
    assert b"Secret Author" not in raw and b"Secret Title" not in raw
    assert texts(out) == ["Page 1", "Page 2"]
    summary = read_summary(work)
    assert summary is not None and "Author" in str(summary["message"])


# -- PDF/A ---------------------------------------------------------------------------
@pytest.mark.skipif(
    shutil.which("ocrmypdf") is None and shutil.which("gs") is None,
    reason="untested - needs OCRmyPDF or Ghostscript",
)
def test_pdfa(tmp_path: Path, work: Path) -> None:
    [out] = PdfaProcessor().process([make_pdf(tmp_path / "a.pdf", 2)], PdfaOptions(), work)
    with pikepdf.open(out) as pdf, pdf.open_metadata() as meta:
        assert meta.pdfa_status.startswith("2")


def test_pdfa_without_engines_is_honest(tmp_path: Path, work: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.processors.optimize.shutil.which", lambda name: None)
    with pytest.raises(AppError) as info:
        PdfaProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], PdfaOptions(), work)
    assert info.value.code == "engine_unavailable"
