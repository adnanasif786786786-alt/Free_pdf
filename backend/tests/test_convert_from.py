from __future__ import annotations

import shutil
from pathlib import Path

import openpyxl
import pptx
import pytest
from PIL import Image

from app.core.errors import AppError
from app.processors.base import read_summary
from app.processors.convert_from import (
    PdfToExcelProcessor,
    PdfToHtmlProcessor,
    PdfToJpgProcessor,
    PdfToPngProcessor,
    PdfToPowerpointProcessor,
    PdfToTextProcessor,
    PdfToWordProcessor,
    to_number,
)
from app.registry.options import (
    PdfToExcelOptions,
    PdfToHtmlOptions,
    PdfToImageOptions,
    PdfToPowerpointOptions,
    PdfToTextOptions,
    PdfToWordOptions,
)
from tests.fixtures.generate import make_pdf, make_scanned_pdf
from tests.fixtures.office import make_table_pdf

needs_soffice = pytest.mark.skipif(shutil.which("soffice") is None, reason="untested - needs LibreOffice")
needs_render = pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="untested - needs pdftoppm")


@pytest.fixture
def work(tmp_path: Path) -> Path:
    d = tmp_path / "work"
    d.mkdir()
    return d


def docx_text(path: Path) -> str:
    import docx

    doc = docx.Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        parts += [cell.text for row in table.rows for cell in row.cells]
    # LibreOffice's PDF import places text in frames: read every text node.
    body = doc.element.body
    parts += [node.text or "" for node in body.iter() if node.tag.endswith("}t")]
    return " ".join(" ".join(parts).split())  # LibreOffice splits words into runs


@needs_soffice
def test_pdf_to_word_keeps_heading_paragraph_and_table_text(tmp_path: Path, work: Path) -> None:
    [out] = PdfToWordProcessor().process([make_table_pdf(tmp_path / "t.pdf")], PdfToWordOptions(), work)
    text = docx_text(out)
    for expected in ("Sales Summary", "explains the figures", "Product", "Apples", "1,200", "3.75"):
        assert expected in text, expected
    summary = read_summary(work)
    assert summary is not None


@needs_soffice
@needs_render
def test_pdf_to_word_ocrs_scans_first(tmp_path: Path, work: Path) -> None:
    scan = make_scanned_pdf(tmp_path / "scan.pdf", ["Scanned letter text", "Second line here"])
    [out] = PdfToWordProcessor().process([scan], PdfToWordOptions(), work)
    assert "Scanned letter" in docx_text(out)
    summary = read_summary(work)
    assert summary is not None and "scan" in str(summary["message"])


def test_pdf_to_word_refuses_scan_without_ocr(tmp_path: Path, work: Path) -> None:
    scan = make_scanned_pdf(tmp_path / "scan.pdf", ["x"])
    with pytest.raises(AppError) as info:
        PdfToWordProcessor().process([scan], PdfToWordOptions(ocr_first=False), work)
    assert info.value.code == "scanned_pdf"


def test_pdf_to_excel_numbers_are_numbers(tmp_path: Path, work: Path) -> None:
    [out] = PdfToExcelProcessor().process([make_table_pdf(tmp_path / "t.pdf")], PdfToExcelOptions(), work)
    wb = openpyxl.load_workbook(out)
    ws = wb[wb.sheetnames[0]]
    rows = [[c.value for c in row] for row in ws.iter_rows()]
    assert rows[0] == ["Product", "Units", "Price"]
    assert rows[1] == ["Apples", 1200, 2.5]
    assert isinstance(rows[2][1], int) and isinstance(rows[2][2], float)


def test_pdf_to_excel_without_tables(tmp_path: Path, work: Path) -> None:
    with pytest.raises(AppError) as info:
        PdfToExcelProcessor().process([make_pdf(tmp_path / "p.pdf", 1)], PdfToExcelOptions(), work)
    assert info.value.code == "no_tables"


@pytest.mark.parametrize(("raw", "expected"), [
    ("1,234.50", 1234.5), ("(12)", -12), ("15%", 0.15), ("-3", -3), ("abc", "abc"), ("1.2.3", "1.2.3"),
    ("$40", 40), ("", ""),
])
def test_to_number(raw: str, expected: object) -> None:
    assert to_number(raw) == expected


@needs_render
def test_pdf_to_powerpoint_one_slide_per_page(tmp_path: Path, work: Path) -> None:
    [out] = PdfToPowerpointProcessor().process([make_pdf(tmp_path / "p.pdf", 3)], PdfToPowerpointOptions(), work)
    deck = pptx.Presentation(str(out))
    assert len(deck.slides) == 3
    slide = deck.slides[1]
    assert any(shape.shape_type == 13 for shape in slide.shapes)  # picture
    assert slide.notes_slide.notes_text_frame.text == "Page 2"


@needs_render
@pytest.mark.parametrize(("processor", "fmt", "dpi", "width"), [
    (PdfToJpgProcessor, "JPEG", 72, 595), (PdfToPngProcessor, "PNG", 150, 1240),
])
def test_pdf_to_images(tmp_path: Path, work: Path, processor: type, fmt: str, dpi: int, width: int) -> None:
    outs = processor().process([make_pdf(tmp_path / "p.pdf", 3)], PdfToImageOptions(dpi=dpi, pages="1,3"), work)
    assert len(outs) == 2
    for out in outs:
        with Image.open(out) as image:
            assert image.format == fmt
            assert abs(image.width - width) <= 2


def test_pdf_to_html(tmp_path: Path, work: Path) -> None:
    [out] = PdfToHtmlProcessor().process([make_pdf(tmp_path / "p.pdf", 2)], PdfToHtmlOptions(), work)
    html = out.read_text()
    assert "Page 1" in html and "Page 2" in html and "<html" in html.lower()


def test_pdf_to_text_with_page_breaks(tmp_path: Path, work: Path) -> None:
    [out] = PdfToTextProcessor().process([make_pdf(tmp_path / "p.pdf", 2)], PdfToTextOptions(), work)
    assert out.read_text() == "Page 1\n\f\nPage 2\n"


def test_pdf_to_text_scan_has_clear_error(tmp_path: Path, work: Path) -> None:
    with pytest.raises(AppError) as info:
        PdfToTextProcessor().process([make_scanned_pdf(tmp_path / "s.pdf", ["x"])], PdfToTextOptions(), work)
    assert info.value.code == "no_text"
