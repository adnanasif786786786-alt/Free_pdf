"""Rotate PDF (pypdf): turn chosen pages clockwise by 90/180/270 degrees."""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import NameObject, NumberObject

from app.processors.base import Processor
from app.processors.pdf_common import open_pdf, save_pdf
from app.registry.options import RotateOptions
from app.services.output_validation import validate_output
from app.services.page_ranges import parse_page_ranges


class RotateProcessor(Processor[RotateOptions]):
    slug = "rotate-pdf"
    options_model = RotateOptions

    def process(self, inputs: list[Path], options: RotateOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        targets = set(parse_page_ranges(options.pages, len(reader.pages)))
        writer = PdfWriter(clone_from=reader)
        for index, page in enumerate(writer.pages):
            if index in targets:
                # Keep /Rotate normalized to 0-270 (90 + 270 = 0, not 360).
                page[NameObject("/Rotate")] = NumberObject((page.rotation + options.angle) % 360)
        out = save_pdf(writer, workdir / "rotated.pdf")
        validate_output(out, "application/pdf", expected_pages=len(reader.pages))
        return [out]
