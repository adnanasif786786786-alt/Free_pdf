"""Page-organizing processors built on pypdf (no AGPL code).

Merge, Split, Extract, Remove, Organize, Add blank pages, Duplicate.
"""

from __future__ import annotations

from pathlib import Path

from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.generic import NameObject, NumberObject

from app.core.errors import AppError
from app.processors.base import Processor
from app.processors.pdf_common import open_pdf, save_pdf
from app.registry.options import (
    AddBlankOptions,
    DuplicateOptions,
    ExtractOptions,
    MergeOptions,
    OrganizeOptions,
    RemoveOptions,
    SplitOptions,
)
from app.services.output_validation import validate_output
from app.services.page_ranges import PageRangeError, parse_page_ranges

PDF = "application/pdf"
A4 = (595.276, 841.89)
LETTER = (612.0, 792.0)


def _write(writer: PdfWriter, path: Path, pages: int) -> Path:
    save_pdf(writer, path)
    validate_output(path, PDF, expected_pages=pages)
    return path


def _set_rotation(page: PageObject, extra: int) -> None:
    page[NameObject("/Rotate")] = NumberObject((page.rotation + extra) % 360)


def _copy_pages(reader: PdfReader, indexes: list[int]) -> PdfWriter:
    """New document with the given pages (0-based, any order, repeats allowed)."""
    writer = PdfWriter()
    for index in indexes:
        writer.add_page(reader.pages[index])
    return writer


class MergeProcessor(Processor[MergeOptions]):
    slug = "merge-pdf"
    options_model = MergeOptions

    def process(self, inputs: list[Path], options: MergeOptions, workdir: Path) -> list[Path]:
        if len(inputs) < 2:
            raise AppError("Add at least two PDFs to merge.", code="need_more_files")
        writer = PdfWriter()
        total = 0
        for number, path in enumerate(inputs, start=1):
            reader = open_pdf(path, f"File {number}")
            writer.append(reader)
            total += len(reader.pages)
        return [_write(writer, workdir / "merged.pdf", total)]


class SplitProcessor(Processor[SplitOptions]):
    slug = "split-pdf"
    options_model = SplitOptions

    def process(self, inputs: list[Path], options: SplitOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        count = len(reader.pages)
        if options.mode == "each":
            groups = [[i] for i in range(count)]
        elif options.mode == "every":
            groups = [list(range(i, min(i + options.every, count))) for i in range(0, count, options.every)]
        else:
            parts = [p for p in options.ranges.replace(" ", "").split(",") if p]
            if not parts:
                raise PageRangeError('Enter at least one range, like "1-3, 4-6".')
            groups = [parse_page_ranges(part, count) for part in parts]
        if len(groups) > 500:
            raise AppError("That would make more than 500 files. Use bigger parts.", code="too_many_parts")
        outputs = []
        width = len(str(count))
        for group in groups:
            first, last = group[0] + 1, group[-1] + 1
            label = f"page-{first:0{width}d}" if first == last else f"pages-{first:0{width}d}-{last:0{width}d}"
            outputs.append(_write(_copy_pages(reader, group), workdir / f"{label}.pdf", len(group)))
        return outputs


class ExtractProcessor(Processor[ExtractOptions]):
    slug = "extract-pages"
    options_model = ExtractOptions

    def process(self, inputs: list[Path], options: ExtractOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        pages = parse_page_ranges(options.pages, len(reader.pages))
        return [_write(_copy_pages(reader, pages), workdir / "extracted.pdf", len(pages))]


class RemoveProcessor(Processor[RemoveOptions]):
    slug = "remove-pages"
    options_model = RemoveOptions

    def process(self, inputs: list[Path], options: RemoveOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        count = len(reader.pages)
        remove = set(parse_page_ranges(options.pages, count))
        keep = [i for i in range(count) if i not in remove]
        if not keep:
            raise AppError("You can't remove every page. Keep at least one.", code="no_pages_left")
        return [_write(_copy_pages(reader, keep), workdir / "pages-removed.pdf", len(keep))]


class OrganizeProcessor(Processor[OrganizeOptions]):
    slug = "organize-pages"
    options_model = OrganizeOptions

    def process(self, inputs: list[Path], options: OrganizeOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        count = len(reader.pages)
        if not options.pages:
            raise AppError("Keep at least one page.", code="no_pages_left")
        writer = PdfWriter()
        for item in options.pages:
            if item.page > count:
                raise PageRangeError(f"This document has {count} pages, so page {item.page} doesn't exist.")
            page = writer.add_page(reader.pages[item.page - 1])
            if item.rotate:
                _set_rotation(page, item.rotate)
        return [_write(writer, workdir / "organized.pdf", len(options.pages))]


class AddBlankProcessor(Processor[AddBlankOptions]):
    slug = "add-blank-pages"
    options_model = AddBlankOptions

    def process(self, inputs: list[Path], options: AddBlankOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        count = len(reader.pages)
        spec = options.after.replace(" ", "")
        at_start = spec in {"0"} or spec.startswith("0,")
        rest = spec[2:] if spec.startswith("0,") else ("" if spec == "0" else spec)
        after = set(parse_page_ranges(rest, count)) if rest else set()
        if not at_start and not after:
            raise PageRangeError("Choose where to add blank pages.")

        writer = PdfWriter()

        def add_blank(reference: PageObject) -> None:
            if options.size == "a4":
                w, h = A4
            elif options.size == "letter":
                w, h = LETTER
            else:
                w, h = float(reference.mediabox.width), float(reference.mediabox.height)
            for _ in range(options.count):
                blank = writer.add_blank_page(width=w, height=h)
                if options.size == "match" and reference.rotation:
                    _set_rotation(blank, reference.rotation)

        if at_start:
            add_blank(reader.pages[0])
        for index, page in enumerate(reader.pages):
            writer.add_page(page)
            if index in after:
                add_blank(page)
        added = options.count * (len(after) + (1 if at_start else 0))
        return [_write(writer, workdir / "with-blank-pages.pdf", count + added)]


class DuplicateProcessor(Processor[DuplicateOptions]):
    slug = "duplicate-pages"
    options_model = DuplicateOptions

    def process(self, inputs: list[Path], options: DuplicateOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        count = len(reader.pages)
        chosen = parse_page_ranges(options.pages, count)
        if options.placement == "after":
            selected = set(chosen)
            order: list[int] = []
            for i in range(count):
                order.append(i)
                if i in selected:
                    order.extend([i] * options.copies)
        else:
            order = list(range(count)) + [i for _ in range(options.copies) for i in chosen]
        return [_write(_copy_pages(reader, order), workdir / "duplicated.pdf", len(order))]
