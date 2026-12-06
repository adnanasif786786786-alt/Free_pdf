"""Convert to PDF: Office (LibreOffice), images (img2pdf), HTML (Chromium), TXT/CSV (ReportLab)."""

from __future__ import annotations

import csv
import io
from pathlib import Path

import img2pdf
from PIL import Image, ImageOps

from app.converters.office import libreoffice_convert
from app.core.errors import AppError
from app.processors.base import Processor, report_progress
from app.registry.options import (
    CsvToPdfOptions,
    HtmlToPdfOptions,
    ImageToPdfOptions,
    OfficeToPdfOptions,
    TextToPdfOptions,
)
from app.services.output_validation import validate_output

PDF = "application/pdf"
MM = 72 / 25.4
FONT_FILE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FONT_BOLD_FILE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")


# -- Office --------------------------------------------------------------------------
class _OfficeToPdf(Processor[OfficeToPdfOptions]):
    options_model = OfficeToPdfOptions

    def process(self, inputs: list[Path], options: OfficeToPdfOptions, workdir: Path) -> list[Path]:
        report_progress(0.1, "Converting with LibreOffice")
        produced = libreoffice_convert(inputs[0], "pdf", workdir)
        out = produced.rename(workdir / "converted.pdf")
        validate_output(out, PDF)
        return [out]


class WordToPdfProcessor(_OfficeToPdf):
    slug = "word-to-pdf"


class ExcelToPdfProcessor(_OfficeToPdf):
    slug = "excel-to-pdf"


class PowerpointToPdfProcessor(_OfficeToPdf):
    slug = "powerpoint-to-pdf"


# -- Images ---------------------------------------------------------------------------
def _normalized_image(path: Path, workdir: Path, index: int) -> Path:
    """Apply EXIF orientation; keep the original bytes whenever possible (lossless).

    img2pdf embeds JPEGs as they are. Only images that need rotating, have
    transparency, or use unusual modes are rewritten, as PNG (lossless).
    """
    with Image.open(path) as image:
        orientation = image.getexif().get(0x0112, 1)
        fine_mode = image.mode in {"RGB", "L", "CMYK"} or (image.format == "PNG" and image.mode in {"P", "1"})
        if orientation in (None, 1) and fine_mode and "transparency" not in image.info:
            return path
        fixed = ImageOps.exif_transpose(image)
        if fixed.mode in {"RGBA", "LA", "P"}:
            background = Image.new("RGB", fixed.size, "white")
            rgba = fixed.convert("RGBA")
            background.paste(rgba, mask=rgba.getchannel("A"))
            fixed = background
        elif fixed.mode not in {"RGB", "L"}:
            fixed = fixed.convert("RGB")
        target = workdir / f"img-{index}.png"
        dpi = image.info.get("dpi", (96, 96))
        fixed.save(target, "PNG", dpi=dpi)
        return target


class ImageToPdfProcessor(Processor[ImageToPdfOptions]):
    slug = "image-to-pdf"
    options_model = ImageToPdfOptions

    def process(self, inputs: list[Path], options: ImageToPdfOptions, workdir: Path) -> list[Path]:
        images = [_normalized_image(p, workdir, i) for i, p in enumerate(inputs)]
        border = (img2pdf.mm_to_pt(options.margin_mm),) * 2 if options.margin_mm else None
        if options.page_size == "fit":
            pagesize = None
        else:
            width, height = (
                (img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297))
                if options.page_size == "a4"
                else (img2pdf.in_to_pt(8.5), img2pdf.in_to_pt(11))
            )
            if options.orientation == "landscape":
                width, height = height, width
            # "auto" with a fixed size: img2pdf's "^T" suffix rotates the page to match the image.
            pagesize = (width, height)
        if pagesize is None:
            layout = img2pdf.get_layout_fun(border=border) if border else img2pdf.default_layout_fun
        else:
            fit = img2pdf.FitMode.into
            if options.orientation == "auto":
                layout = img2pdf.get_layout_fun(pagesize, border=border, fit=fit, auto_orient=True)
            else:
                layout = img2pdf.get_layout_fun(pagesize, border=border, fit=fit)
        out = workdir / "images.pdf"
        out.write_bytes(img2pdf.convert([str(p) for p in images], layout_fun=layout, rotation=img2pdf.Rotation.ifvalid))
        validate_output(out, PDF, expected_pages=len(inputs))
        return [out]


# -- HTML -----------------------------------------------------------------------------
class HtmlToPdfProcessor(Processor[HtmlToPdfOptions]):
    slug = "html-to-pdf"
    options_model = HtmlToPdfOptions

    def process(self, inputs: list[Path], options: HtmlToPdfOptions, workdir: Path) -> list[Path]:
        from app.converters.html import render_pdf

        if not inputs and not options.url.strip():
            raise AppError("Upload an HTML file or paste a web address.", code="no_files")
        out = workdir / "page.pdf"
        common = dict(
            page_format=options.page_format, landscape=options.landscape, margin_mm=options.margin_mm,
            print_background=options.print_background, header=options.header, footer=options.footer,
        )
        report_progress(0.2, "Loading the page")
        if inputs:
            html = inputs[0].read_text(encoding="utf-8", errors="replace")
            render_pdf(out, html=html, **common)  # type: ignore[arg-type]
        else:
            render_pdf(out, url=options.url.strip(), **common)  # type: ignore[arg-type]
        validate_output(out, PDF)
        return [out]


# -- Text & CSV (ReportLab) -------------------------------------------------------------
def _fonts() -> tuple[str, str]:
    """Unicode font if installed (covers far more scripts than Helvetica)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if FONT_FILE.is_file() and FONT_BOLD_FILE.is_file():
        # Check each face on its own: overlay.sans_font() may have registered the regular one first.
        registered = pdfmetrics.getRegisteredFontNames()
        if "FPSans" not in registered:
            pdfmetrics.registerFont(TTFont("FPSans", str(FONT_FILE)))
        if "FPSans-Bold" not in registered:
            pdfmetrics.registerFont(TTFont("FPSans-Bold", str(FONT_BOLD_FILE)))
        return "FPSans", "FPSans-Bold"
    return "Helvetica", "Helvetica-Bold"


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


class TextToPdfProcessor(Processor[TextToPdfOptions]):
    slug = "txt-to-pdf"
    options_model = TextToPdfOptions

    def process(self, inputs: list[Path], options: TextToPdfOptions, workdir: Path) -> list[Path]:
        from reportlab.lib.pagesizes import A4, LETTER
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import Preformatted, SimpleDocTemplate

        regular, _ = _fonts()
        text = _read_text(inputs[0]).replace("\r\n", "\n").replace("\t", "    ")
        style = ParagraphStyle("body", fontName=regular, fontSize=options.font_size,
                               leading=options.font_size * 1.4)
        out = workdir / "text.pdf"
        doc = SimpleDocTemplate(str(out), pagesize=A4 if options.page_size == "a4" else LETTER,
                                leftMargin=20 * MM, rightMargin=20 * MM, topMargin=20 * MM, bottomMargin=20 * MM)
        width = doc.width
        chars = max(20, int(width / (options.font_size * 0.6)))
        story = [Preformatted(paragraph or " ", style, maxLineLength=chars, newLineChars="")
                 for paragraph in text.split("\n")]
        doc.build(story)
        validate_output(out, PDF)
        return [out]


class CsvToPdfProcessor(Processor[CsvToPdfOptions]):
    slug = "csv-to-pdf"
    options_model = CsvToPdfOptions

    def process(self, inputs: list[Path], options: CsvToPdfOptions, workdir: Path) -> list[Path]:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, TableStyle

        regular, bold = _fonts()
        text = _read_text(inputs[0])
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        rows = [row for row in csv.reader(io.StringIO(text), dialect) if any(cell.strip() for cell in row)]
        if not rows:
            raise AppError("This CSV file is empty.", code="empty_file")
        if len(rows) > 50_000:
            raise AppError("This CSV is too long (over 50,000 rows). Split it and try again.", code="too_large")
        columns = max(len(r) for r in rows)
        body = ParagraphStyle("cell", fontName=regular, fontSize=options.font_size, leading=options.font_size * 1.25)
        head = ParagraphStyle("head", parent=body, fontName=bold)
        from xml.sax.saxutils import escape

        data = [
            [Paragraph(escape(cell), head if (i == 0 and options.header_row) else body)
             for cell in row + [""] * (columns - len(row))]
            for i, row in enumerate(rows)
        ]
        out = workdir / "table.pdf"
        pagesize = landscape(A4) if options.landscape else A4
        doc = SimpleDocTemplate(str(out), pagesize=pagesize, leftMargin=12 * MM, rightMargin=12 * MM,
                                topMargin=12 * MM, bottomMargin=12 * MM)
        table = LongTable(data, colWidths=[doc.width / columns] * columns,
                          repeatRows=1 if options.header_row else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d1cc")),
                 ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f4")])]
        if options.header_row:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dcefe9")))
        table.setStyle(TableStyle(style))
        doc.build([table])
        validate_output(out, PDF)
        return [out]
