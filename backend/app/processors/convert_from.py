"""Convert from PDF: Word, Excel, PowerPoint, JPG, PNG, HTML, TXT."""

from __future__ import annotations

import html
import logging
import re
import shutil
from pathlib import Path
from typing import Literal

from pypdf import PdfReader

from app.converters.office import libreoffice_convert
from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.processors.pdf_common import open_pdf
from app.registry.options import (
    OcrOptions,
    PdfToExcelOptions,
    PdfToHtmlOptions,
    PdfToImageOptions,
    PdfToPowerpointOptions,
    PdfToTextOptions,
    PdfToWordOptions,
)
from app.security.subprocess_runner import run_binary
from app.services.output_validation import validate_output
from app.services.page_ranges import parse_page_ranges

logger = logging.getLogger(__name__)

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def is_scanned(reader: PdfReader) -> bool:
    """True when no page has meaningful text (an image-only scan)."""
    sample = reader.pages[: min(len(reader.pages), 5)]
    return all(len((p.extract_text() or "").strip()) < 20 for p in sample)


def render_pages(source: Path, workdir: Path, dpi: int, fmt: str, pages: list[int]) -> list[Path]:
    """Render 0-based ``pages`` with pdftoppm. Returns image paths in order."""
    outputs = []
    width = len(str(max(pages) + 1)) if pages else 1
    for step, index in enumerate(pages):
        report_progress(step / max(1, len(pages)), f"Rendering page {index + 1}")
        prefix = workdir / f"page-{index + 1:0{width}d}"
        args = ["pdftoppm", "-f", str(index + 1), "-l", str(index + 1), "-r", str(dpi), "-singlefile"]
        args += ["-jpeg", "-jpegopt", "quality=90"] if fmt == "jpg" else ["-png"]
        run_binary([*args, str(source), str(prefix)], workdir=workdir, timeout_seconds=180)
        outputs.append(prefix.with_suffix(".jpg" if fmt == "jpg" else ".png"))
    return outputs


# -- Word ----------------------------------------------------------------------------
class PdfToWordProcessor(Processor[PdfToWordOptions]):
    slug = "pdf-to-word"
    options_model = PdfToWordOptions

    def process(self, inputs: list[Path], options: PdfToWordOptions, workdir: Path) -> list[Path]:
        source = inputs[0]
        reader = open_pdf(source)
        note = ""
        if is_scanned(reader):
            if not options.ocr_first:
                raise AppError(
                    "This PDF is a scan with no text to convert. Turn on “Read scanned pages first” and try again.",
                    code="scanned_pdf",
                )
            from app.processors.ocr import OcrProcessor

            report_progress(0.05, "Reading scanned pages")
            ocr_dir = workdir / "ocr"
            ocr_dir.mkdir()
            [source] = OcrProcessor().process([source], OcrOptions(), ocr_dir)
            note = "The PDF was a scan, so its text was recognized first. "
        out = workdir / "document.docx"
        engine = self._convert(source, out, workdir)
        validate_output(out, DOCX)
        write_summary(workdir, f"{note}Converted with {engine}.")
        return [out]

    @staticmethod
    def _convert(source: Path, out: Path, workdir: Path) -> str:
        try:
            from pdf2docx import Converter  # AGPL; optional, best layout fidelity

            report_progress(0.2, "Rebuilding the layout")
            converter = Converter(str(source))
            try:
                converter.convert(str(out))
            finally:
                converter.close()
            return "pdf2docx"
        except ImportError:
            pass
        except Exception:
            logger.warning("pdf2docx_failed_falling_back", exc_info=True)
        report_progress(0.3, "Converting with LibreOffice")
        produced = libreoffice_convert(
            source, "docx", workdir, import_filter="writer_pdf_import", export="docx:MS Word 2007 XML"
        )
        shutil.move(produced, out)
        return "LibreOffice"


# -- Excel ---------------------------------------------------------------------------
_NUMBER = re.compile(r"^[-+(]?[$€£₨¥]?\s?\d{1,3}(?:[,\s]?\d{3})*(?:\.\d+)?\)?%?$|^[-+]?\d+(?:\.\d+)?$")


def to_number(text: str) -> float | int | str:
    """'1,234.50' → 1234.5, '(12)' → -12, '15%' → 0.15; anything else stays text."""
    value = text.strip()
    if not value or not _NUMBER.match(value):
        return text
    negative = value.startswith("(") and value.endswith(")") or value.startswith("-")
    percent = value.endswith("%")
    digits = re.sub(r"[^\d.]", "", value)
    if not digits or digits.count(".") > 1:
        return text
    number: float = float(digits)
    if percent:
        number /= 100
    if negative:
        number = -number
    return int(number) if number.is_integer() and "." not in digits and not percent else number


class PdfToExcelProcessor(Processor[PdfToExcelOptions]):
    slug = "pdf-to-excel"
    options_model = PdfToExcelOptions

    def process(self, inputs: list[Path], options: PdfToExcelOptions, workdir: Path) -> list[Path]:
        import openpyxl
        import pdfplumber

        open_pdf(inputs[0])
        workbook = openpyxl.Workbook()
        workbook.remove(workbook.active)
        tables = 0
        with pdfplumber.open(inputs[0]) as pdf:
            total = len(pdf.pages)
            for page_number, page in enumerate(pdf.pages, start=1):
                report_progress(page_number / total, f"Finding tables on page {page_number}")
                found = page.extract_tables() or page.extract_tables(
                    {"vertical_strategy": "text", "horizontal_strategy": "text"}
                )
                for table in found:
                    rows = [[(cell or "").strip() for cell in row] for row in table if any(row)]
                    if len(rows) < 2 or max(len(r) for r in rows) < 2:
                        continue
                    tables += 1
                    sheet = workbook.create_sheet(f"Page {page_number} table {tables}"[:31])
                    for row in rows:
                        sheet.append([to_number(cell) for cell in row])
                    for column in sheet.columns:
                        width = max(len(str(c.value or "")) for c in column)
                        sheet.column_dimensions[column[0].column_letter].width = min(60, max(8, width + 2))
        if tables == 0:
            raise AppError(
                "We couldn't find any tables in this PDF. If it's a scan, run OCR PDF first.",
                code="no_tables",
                status_code=422,
            )
        out = workdir / "tables.xlsx"
        workbook.save(out)
        validate_output(out, XLSX)
        write_summary(workdir, f"Found {tables} table{'s' if tables != 1 else ''}, one per sheet.")
        return [out]


# -- PowerPoint -------------------------------------------------------------------------
class PdfToPowerpointProcessor(Processor[PdfToPowerpointOptions]):
    slug = "pdf-to-powerpoint"
    options_model = PdfToPowerpointOptions

    def process(self, inputs: list[Path], options: PdfToPowerpointOptions, workdir: Path) -> list[Path]:
        from pptx import Presentation
        from pptx.util import Emu

        reader = open_pdf(inputs[0])
        first = reader.pages[0]
        w_pt, h_pt = float(first.mediabox.width), float(first.mediabox.height)
        if first.rotation % 180:
            w_pt, h_pt = h_pt, w_pt
        deck = Presentation()
        deck.slide_width = Emu(int(w_pt * 12700))
        deck.slide_height = Emu(int(h_pt * 12700))
        blank = deck.slide_layouts[6]
        images = render_pages(inputs[0], workdir, 150, "png", list(range(len(reader.pages))))
        for index, image in enumerate(images):
            slide = deck.slides.add_slide(blank)
            slide.shapes.add_picture(str(image), 0, 0, width=deck.slide_width, height=deck.slide_height)
            if options.include_text:
                text = (reader.pages[index].extract_text() or "").strip()
                if text:
                    slide.notes_slide.notes_text_frame.text = text
        out = workdir / "slides.pptx"
        deck.save(str(out))
        validate_output(out, PPTX)
        write_summary(
            workdir,
            "Each slide is an image of a page, so it looks exactly like the PDF but isn't an editable layout."
            + (" Page text is in the slide notes." if options.include_text else ""),
        )
        return [out]


# -- Images -----------------------------------------------------------------------------
class _PdfToImage(Processor[PdfToImageOptions]):
    options_model = PdfToImageOptions
    fmt = "png"

    def process(self, inputs: list[Path], options: PdfToImageOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        pages = parse_page_ranges(options.pages, len(reader.pages))
        if len(pages) > 500:
            raise AppError("That's more than 500 pages. Pick fewer pages.", code="too_many_pages")
        images = render_pages(inputs[0], workdir, options.dpi, self.fmt, pages)
        mime = "image/jpeg" if self.fmt == "jpg" else "image/png"
        for image in images:
            validate_output(image, mime)
        return images


class PdfToJpgProcessor(_PdfToImage):
    slug = "pdf-to-jpg"
    fmt = "jpg"


class PdfToPngProcessor(_PdfToImage):
    slug = "pdf-to-png"
    fmt = "png"


# -- HTML & text ---------------------------------------------------------------------------
class PdfToHtmlProcessor(Processor[PdfToHtmlOptions]):
    slug = "pdf-to-html"
    options_model = PdfToHtmlOptions

    def process(self, inputs: list[Path], options: PdfToHtmlOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        out = workdir / "document.html"
        if shutil.which("pdftohtml"):
            # Single self-contained file: text positioned like the PDF, images embedded.
            run_binary(
                ["pdftohtml", "-s", "-noframes", "-dataurls", "-q", "-enc", "UTF-8",
                 str(inputs[0]), str(workdir / "document")],
                workdir=workdir, timeout_seconds=300,
            )
        else:
            parts = [
                f"<section><h2>Page {i}</h2><p>{html.escape(p.extract_text() or '').replace(chr(10), '<br>')}</p></section>"
                for i, p in enumerate(reader.pages, start=1)
            ]
            out.write_text(
                '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Document</title></head><body>'
                + "".join(parts) + "</body></html>",
                encoding="utf-8",
            )
        validate_output(out, "text/html")
        return [out]


class PdfToTextProcessor(Processor[PdfToTextOptions]):
    slug = "pdf-to-txt"
    options_model = PdfToTextOptions

    def process(self, inputs: list[Path], options: PdfToTextOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        mode: Literal["layout", "plain"] = "layout" if options.layout else "plain"
        pages = [(p.extract_text(extraction_mode=mode) or "").rstrip() for p in reader.pages]
        if not any(page.strip() for page in pages):
            raise AppError("This PDF has no text to extract. If it's a scan, run OCR PDF first.",
                           code="no_text", status_code=422)
        out = workdir / "text.txt"
        out.write_text("\n\f\n".join(pages) + "\n", encoding="utf-8")  # form feed between pages
        validate_output(out, "text/plain")
        return [out]
