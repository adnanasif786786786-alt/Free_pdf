"""Watermark, Page numbers, Header/footer, Crop PDF, Insert pages."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfgen.canvas import Canvas

from app.core.errors import AppError
from app.processors.base import Processor
from app.processors.overlay import color, decode_image, sans_font, stamp
from app.processors.pdf_common import open_pdf, save_pdf
from app.registry.options import (
    CropPdfOptions,
    HeaderFooterOptions,
    InsertPagesOptions,
    PageNumberOptions,
    WatermarkOptions,
)
from app.services.output_validation import validate_output
from app.services.page_ranges import parse_page_ranges

PDF = "application/pdf"
MARGIN = 28.0  # points from the page edge


def _finish(writer: PdfWriter, out: Path, pages: int) -> list[Path]:
    save_pdf(writer, out)
    validate_output(out, PDF, expected_pages=pages)
    return [out]


class WatermarkProcessor(Processor[WatermarkOptions]):
    slug = "watermark-pdf"
    options_model = WatermarkOptions

    def process(self, inputs: list[Path], options: WatermarkOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        targets = parse_page_ranges(options.pages, len(reader.pages))
        if options.kind == "text" and not options.text.strip():
            raise AppError("Enter the watermark text.", code="invalid_options", status_code=422)
        image = decode_image(options.image) if options.kind == "image" else None
        if options.kind == "image" and image is None:
            raise AppError("Choose a watermark image.", code="invalid_options", status_code=422)
        alpha = options.opacity / 100
        writer = PdfWriter(clone_from=reader)

        def draw(c: Canvas, w: float, h: float, _: int) -> None:
            y = {"top-center": h - MARGIN - options.size, "bottom-center": MARGIN}.get(options.position, h / 2)
            c.translate(w / 2, y)
            if options.position == "diagonal":
                c.rotate(45 if w <= h else 30)
            if image is not None:
                iw, ih = image.getSize()
                width = w * options.size / 100
                height = width * ih / iw
                c.setFillAlpha(alpha)
                c.drawImage(image, -width / 2, -height / 2 if options.position in {"diagonal", "center"} else 0,
                            width, height, mask="auto")
            else:
                c.setFillColor(color(options.color, alpha))
                c.setFont(sans_font(), options.size)
                c.drawCentredString(0, -options.size / 3 if options.position in {"diagonal", "center"} else 0,
                                    options.text)

        stamp(writer, targets, draw)
        return _finish(writer, workdir / "watermarked.pdf", len(reader.pages))


def _anchor(position: str, w: float, h: float, size: float) -> tuple[str, float, float]:
    vertical, _, horizontal = position.partition("-")
    if position == "center":
        vertical, horizontal = "center", "center"
    y = {"top": h - MARGIN - size, "bottom": MARGIN, "center": h / 2}[vertical]
    x = {"left": MARGIN, "center": w / 2, "right": w - MARGIN}[horizontal or "center"]
    return horizontal or "center", x, y


def _draw_text(c: Canvas, align: str, x: float, y: float, text: str) -> None:
    {"left": c.drawString, "right": c.drawRightString}.get(align, c.drawCentredString)(x, y, text)


class PageNumberProcessor(Processor[PageNumberOptions]):
    slug = "add-page-numbers"
    options_model = PageNumberOptions

    def process(self, inputs: list[Path], options: PageNumberOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        targets = parse_page_ranges(options.pages, len(reader.pages))
        numbers = {index: options.start + i for i, index in enumerate(sorted(targets))}
        total = options.start + len(targets) - 1
        writer = PdfWriter(clone_from=reader)

        def draw(c: Canvas, w: float, h: float, index: int) -> None:
            label = options.format.replace("{n}", str(numbers[index])).replace("{total}", str(total))
            align, x, y = _anchor(options.position, w, h, options.size)
            c.setFont(sans_font(), options.size)
            c.setFillColor(color("#333333"))
            _draw_text(c, align, x, y, label)

        stamp(writer, targets, draw)
        return _finish(writer, workdir / "numbered.pdf", len(reader.pages))


class HeaderFooterProcessor(Processor[HeaderFooterOptions]):
    slug = "header-footer"
    options_model = HeaderFooterOptions

    def process(self, inputs: list[Path], options: HeaderFooterOptions, workdir: Path) -> list[Path]:
        if not options.header.strip() and not options.footer.strip():
            raise AppError("Enter a header or a footer.", code="invalid_options", status_code=422)
        reader = open_pdf(inputs[0])
        count = len(reader.pages)
        targets = parse_page_ranges(options.pages, count)
        today = date.today().isoformat()
        writer = PdfWriter(clone_from=reader)

        def fill(template: str, index: int) -> str:
            return (template.replace("{page}", str(index + 1)).replace("{pages}", str(count))
                    .replace("{date}", today).replace("{file}", "document"))

        def draw(c: Canvas, w: float, h: float, index: int) -> None:
            c.setFont(sans_font(), options.size)
            c.setFillColor(color("#333333"))
            x = {"left": MARGIN, "right": w - MARGIN}.get(options.align, w / 2)
            if options.header.strip():
                _draw_text(c, options.align, x, h - MARGIN - options.size, fill(options.header, index))
            if options.footer.strip():
                _draw_text(c, options.align, x, MARGIN, fill(options.footer, index))

        stamp(writer, targets, draw)
        return _finish(writer, workdir / "with-header-footer.pdf", count)


class CropPdfProcessor(Processor[CropPdfOptions]):
    slug = "crop-pdf"
    options_model = CropPdfOptions

    def process(self, inputs: list[Path], options: CropPdfOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        targets = set(parse_page_ranges(options.pages, len(reader.pages)))
        box = options.box
        if box.x == 0 and box.y == 0 and box.width == 1 and box.height == 1:
            raise AppError("Drag the edges in to choose what to keep.", code="nothing_to_do", status_code=422)
        writer = PdfWriter(clone_from=reader)
        for index, page in enumerate(writer.pages):
            if index not in targets:
                continue
            mb = page.mediabox
            x0, y0, w, h = float(mb.left), float(mb.bottom), float(mb.width), float(mb.height)
            # The box is in displayed (rotated) fractions; map to the page's own axes.
            fx, fy, fw, fh = box.x, box.y, box.width, box.height
            rotation = page.rotation % 360
            if rotation == 90:
                fx, fy, fw, fh = fy, 1 - fx - fw, fh, fw
            elif rotation == 180:
                fx, fy = 1 - fx - fw, 1 - fy - fh
            elif rotation == 270:
                fx, fy, fw, fh = 1 - fy - fh, fx, fh, fw
            left = x0 + fx * w
            top = y0 + (1 - fy) * h
            rect = RectangleObject([left, top - fh * h, left + fw * w, top])
            page.cropbox = rect
            page.mediabox = rect
        return _finish(writer, workdir / "cropped.pdf", len(reader.pages))


class InsertPagesProcessor(Processor[InsertPagesOptions]):
    slug = "insert-pages"
    options_model = InsertPagesOptions

    def process(self, inputs: list[Path], options: InsertPagesOptions, workdir: Path) -> list[Path]:
        if len(inputs) != 2:
            raise AppError("Add two PDFs: the main document first, then the pages to insert.",
                           code="need_more_files", status_code=422)
        main, extra = open_pdf(inputs[0], "The first PDF"), open_pdf(inputs[1], "The second PDF")
        if options.after > len(main.pages):
            raise AppError(f"The first PDF has {len(main.pages)} pages, so you can insert after page "
                           f"{len(main.pages)} at most.", code="invalid_page_range", status_code=422)
        chosen = parse_page_ranges(options.pages, len(extra.pages))
        writer = PdfWriter()
        for index in range(options.after):
            writer.add_page(main.pages[index])
        for index in chosen:
            writer.add_page(extra.pages[index])
        for index in range(options.after, len(main.pages)):
            writer.add_page(main.pages[index])
        return _finish(writer, workdir / "with-inserted-pages.pdf", len(main.pages) + len(chosen))
