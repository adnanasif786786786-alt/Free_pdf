"""Edit PDF and Sign PDF: apply an edit list from the browser editor."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from app.core.errors import AppError
from app.processors.base import Processor
from app.processors.overlay import color, decode_image, font_for, stamp
from app.processors.pdf_common import open_pdf, save_pdf
from app.registry.options import (
    BoxObject,
    EditObject,
    EditPdfOptions,
    PathObject,
    SignPdfOptions,
    TextObject,
)
from app.services.output_validation import validate_output


def draw_object(c: Canvas, obj: EditObject, w: float, h: float) -> None:
    """Fractions with a top-left origin → ReportLab points with bottom-left origin."""
    if isinstance(obj, PathObject):
        c.setStrokeColor(color(obj.color))
        c.setLineWidth(obj.stroke_width)
        c.setLineCap(1)
        c.setLineJoin(1)
        path = c.beginPath()
        (x0, y0), *rest = obj.points
        path.moveTo(x0 * w, h - y0 * h)
        for x, y in rest:
            path.lineTo(x * w, h - y * h)
        c.drawPath(path, stroke=1, fill=0)
        return
    if isinstance(obj, TextObject):
        c.setFillColor(color(obj.color))
        c.setFont(font_for(obj.font), obj.size)
        for line_no, line in enumerate(obj.text.split("\n")):
            # (x, y) is the top-left of the text box: first baseline one size below.
            c.drawString(obj.x * w, h - obj.y * h - obj.size * (0.85 + 1.2 * line_no), line)
        return
    assert isinstance(obj, BoxObject)
    left, top = obj.x * w, h - obj.y * h
    bw, bh = obj.width * w, obj.height * h
    bottom = top - bh
    if obj.type == "image":
        if not obj.data:
            raise AppError("An image object has no image.", code="invalid_edit", status_code=422)
        c.drawImage(decode_image(obj.data), left, bottom, bw, bh, mask="auto", preserveAspectRatio=True)
        return
    if obj.type == "highlight":
        c.setFillColor(color(obj.fill or obj.color, min(obj.opacity, 0.5)))
        c.rect(left, bottom, bw, bh, stroke=0, fill=1)
        return
    c.setStrokeColor(color(obj.color, obj.opacity))
    c.setLineWidth(obj.stroke_width)
    fill = obj.fill is not None
    if fill:
        c.setFillColor(color(obj.fill or "#000000", obj.opacity))
    if obj.type == "rect":
        c.rect(left, bottom, bw, bh, stroke=1 if obj.stroke_width else 0, fill=1 if fill else 0)
    else:
        c.ellipse(left, bottom, left + bw, top, stroke=1 if obj.stroke_width else 0, fill=1 if fill else 0)


def apply_edits(source: Path, objects: list[EditObject], out: Path) -> Path:
    reader = open_pdf(source)
    count = len(reader.pages)
    by_page: dict[int, list[EditObject]] = defaultdict(list)
    for obj in objects:
        if obj.page > count:
            raise AppError(f"An edit points to page {obj.page}, but there are {count} pages.",
                           code="invalid_edit", status_code=422)
        by_page[obj.page - 1].append(obj)
    writer = PdfWriter(clone_from=reader)

    def draw(c: Canvas, w: float, h: float, index: int) -> None:
        for obj in by_page[index]:
            c.saveState()
            draw_object(c, obj, w, h)
            c.restoreState()

    stamp(writer, sorted(by_page), draw)
    save_pdf(writer, out)
    validate_output(out, "application/pdf", expected_pages=count)
    return out


class EditPdfProcessor(Processor[EditPdfOptions]):
    slug = "edit-pdf"
    options_model = EditPdfOptions

    def process(self, inputs: list[Path], options: EditPdfOptions, workdir: Path) -> list[Path]:
        if not options.objects:
            raise AppError("Add something to the page first.", code="nothing_to_do", status_code=422)
        return [apply_edits(inputs[0], options.objects, workdir / "edited.pdf")]


class SignPdfProcessor(Processor[SignPdfOptions]):
    slug = "sign-pdf"
    options_model = SignPdfOptions

    def process(self, inputs: list[Path], options: SignPdfOptions, workdir: Path) -> list[Path]:
        if not options.objects:
            raise AppError("Place your signature on the page first.", code="nothing_to_do", status_code=422)
        return [apply_edits(inputs[0], options.objects, workdir / "signed.pdf")]
