"""Compare PDF: side-by-side pages with visual differences highlighted, plus a text diff."""

from __future__ import annotations

import difflib
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter
from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen.canvas import Canvas

from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.processors.compare_words import Change, Word, extract_words, summarize, write_json
from app.processors.overlay import sans_font
from app.processors.pdf_common import open_pdf
from app.registry.options import CompareOptions
from app.security.subprocess_runner import run_binary
from app.services.output_validation import validate_output

DPI = 72
THRESHOLD = 40  # per-channel difference that counts as a change


def _render(source: Path, page: int, workdir: Path, tag: str) -> Image.Image:
    prefix = workdir / f"{tag}-{page}"
    run_binary(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(DPI), "-png", "-singlefile",
                str(source), str(prefix)], workdir=workdir, timeout_seconds=120)
    with Image.open(prefix.with_suffix(".png")) as im:
        return im.convert("RGB")


def highlight(old: Image.Image, new: Image.Image) -> tuple[Image.Image, int]:
    """Red overlay where ``new`` differs from ``old``; returns (image, changed pixels)."""
    if old.size != new.size:
        old = old.resize(new.size)
    diff = ImageChops.difference(old, new).convert("L").point(lambda v: 255 if v > THRESHOLD else 0)
    changed = int(sum(diff.histogram()[255:]))
    mask = diff.filter(ImageFilter.MaxFilter(5))
    red = Image.new("RGB", new.size, (230, 30, 30))
    out = Image.composite(Image.blend(new, red, 0.55), new, mask)
    return out, changed


class CompareProcessor(Processor[CompareOptions]):
    slug = "compare-pdf"
    options_model = CompareOptions

    def process(self, inputs: list[Path], options: CompareOptions, workdir: Path) -> list[Path]:
        if len(inputs) != 2:
            raise AppError("Add two PDFs: the old version first, then the new one.",
                           code="need_more_files", status_code=422)
        old_reader, new_reader = open_pdf(inputs[0], "The first PDF"), open_pdf(inputs[1], "The second PDF")
        if options.method == "words":
            report_progress(0.05, "Reading the words")
            old_words, old_sizes = extract_words(inputs[0])
            new_words, new_sizes = extract_words(inputs[1])
            if old_words and new_words:
                return _word_report(inputs, old_words, new_words, old_sizes, new_sizes, workdir)
            note = "One of the PDFs has no text (it may be a scan), so the pages were compared by how they look. "
        else:
            note = ""
        return _pixel_report(inputs, old_reader, new_reader, workdir, note)


def _pixel_report(inputs: list[Path], old_reader: PdfReader, new_reader: PdfReader, workdir: Path, note: str) -> list[Path]:
    """Visual comparison (v1 behaviour): page images with changed pixels in red, plus a line diff."""
    pages = max(len(old_reader.pages), len(new_reader.pages))
    out = workdir / "comparison.pdf"
    pagesize = landscape(A4)
    c = Canvas(str(out), pagesize=pagesize)
    font = sans_font()
    changed_pages = []
    pw, ph = pagesize
    for i in range(pages):
        report_progress(i / pages, f"Comparing page {i + 1}")
        old = _render(inputs[0], i + 1, workdir, "old") if i < len(old_reader.pages) else None
        new = _render(inputs[1], i + 1, workdir, "new") if i < len(new_reader.pages) else None
        if old is None or new is None:
            changed_pages.append(i + 1)
            marked = new or old
            assert marked is not None
        else:
            marked, changed = highlight(old, new)
            if changed:
                changed_pages.append(i + 1)
        c.setFont(font, 12)
        c.drawString(30, ph - 30, f"Page {i + 1}" + ("  — changed" if (i + 1) in changed_pages else "  — same"))
        slot_w, slot_h = (pw - 90) / 2, ph - 80
        for col, (label, image) in enumerate([("Old", old), ("New (changes in red)", marked if new else None)]):
            x = 30 + col * (slot_w + 30)
            c.setFont(font, 10)
            c.drawString(x, ph - 50, label)
            if image is None:
                c.drawString(x, ph - 80, "(no page)")
                continue
            scale = min(slot_w / image.width, slot_h / image.height)
            c.drawImage(ImageReader(image), x, ph - 60 - image.height * scale,
                        image.width * scale, image.height * scale)
        c.showPage()

    # Text differences
    old_lines = "\n".join(p.extract_text() or "" for p in old_reader.pages).splitlines()
    new_lines = "\n".join(p.extract_text() or "" for p in new_reader.pages).splitlines()
    diff = [line for line in difflib.unified_diff(old_lines, new_lines, "old", "new", lineterm="", n=1)
            if not line.startswith(("---", "+++"))]
    y = ph - 40
    c.setFont(font, 14)
    c.drawString(30, y, "Text changes" if diff else "Text changes: none")
    y -= 24
    c.setFont(font, 9)
    for line in diff[:3000]:
        if y < 30:
            c.showPage()
            c.setFont(font, 9)
            y = ph - 40
        c.setFillColor(HexColor("#b42318") if line.startswith("-") else
                       HexColor("#0a7a4a") if line.startswith("+") else HexColor("#555555"))
        c.drawString(30, y, line[:180])
        y -= 12
    c.showPage()
    c.save()
    validate_output(out, "application/pdf")
    if changed_pages:
        listed = ", ".join(map(str, changed_pages[:10])) + ("…" if len(changed_pages) > 10 else "")
        write_summary(workdir, f"{note}{len(changed_pages)} of {pages} pages have differences (pages {listed}).")
    else:
        write_summary(workdir, f"{note}No differences found. The PDFs look the same.")
    return [out]


COLORS = {"added": "#16a34a", "removed": "#dc2626", "changed": "#d97706"}
LABELS = {"added": "Added", "removed": "Removed", "changed": "Changed"}


def _word_report(inputs: list[Path], old_words: list[Word], new_words: list[Word],
                 old_sizes: list[tuple[float, float]], new_sizes: list[tuple[float, float]],
                 workdir: Path) -> list[Path]:
    from app.processors.compare_words import diff_words

    report_progress(0.2, "Finding the changes")
    changes = diff_words(old_words, new_words)
    counts = summarize(changes)
    data = workdir / "changes.json"
    write_json(data, changes, old_sizes, new_sizes, "words")
    validate_output(data, "application/json")

    out = workdir / "comparison.pdf"
    pagesize = landscape(A4)
    pw, ph = pagesize
    c = Canvas(str(out), pagesize=pagesize)
    font = sans_font()
    pages = max(len(old_sizes), len(new_sizes))
    old_boxes = _boxes_by_page(changes, "old")
    new_boxes = _boxes_by_page(changes, "new")
    changed_pages = sorted({p for p in old_boxes} | {p for p in new_boxes})

    for i in range(pages):
        report_progress(0.3 + 0.6 * i / pages, f"Drawing page {i + 1}")
        page_no = i + 1
        has = page_no in old_boxes or page_no in new_boxes
        c.setFont(font, 12)
        c.setFillColor(HexColor("#111111"))
        c.drawString(30, ph - 30, f"Page {page_no}" + ("  — changed" if has else "  — same"))
        _legend(c, font, pw - 330, ph - 30)
        slot_w, slot_h = (pw - 90) / 2, ph - 80
        for col, (label, source, sizes, boxes) in enumerate([
            ("Old", inputs[0], old_sizes, old_boxes), ("New", inputs[1], new_sizes, new_boxes),
        ]):
            x = 30 + col * (slot_w + 30)
            c.setFont(font, 10)
            c.setFillColor(HexColor("#111111"))
            c.drawString(x, ph - 50, label)
            if i >= len(sizes):
                c.drawString(x, ph - 80, "(no page)")
                continue
            image = _render(source, page_no, workdir, f"{label.lower()}w")
            scale = min(slot_w / image.width, slot_h / image.height)
            iw, ih = image.width * scale, image.height * scale
            top = ph - 60
            c.drawImage(ImageReader(image), x, top - ih, iw, ih)
            for kind, number, x0, y0, x1, y1 in boxes.get(page_no, []):
                color = HexColor(COLORS[kind])
                color.alpha = 0.28
                c.setFillColor(color)
                c.setStrokeColor(HexColor(COLORS[kind]))
                c.setLineWidth(0.8)
                bx, by = x + x0 * iw, top - y1 * ih
                c.rect(bx - 1, by - 1, (x1 - x0) * iw + 2, (y1 - y0) * ih + 2, stroke=1, fill=1)
                c.setFillColor(HexColor(COLORS[kind]))
                c.setFont(font, 6)
                c.drawString(bx - 1, by + (y1 - y0) * ih + 2, str(number))
        c.showPage()

    # List of changes
    y = ph - 40
    c.setFont(font, 14)
    c.setFillColor(HexColor("#111111"))
    total = len(changes)
    c.drawString(30, y, f"{total} change{'s' if total != 1 else ''}: {counts['added']} added, "
                        f"{counts['removed']} removed, {counts['changed']} changed")
    y -= 24
    for change in changes[:2000]:
        lines = _change_lines(change, font, pw - 60)
        if y - 12 * len(lines) < 30:
            c.showPage()
            y = ph - 40
        for text, line_kind in lines:
            c.setFont(font, 9)
            c.setFillColor(HexColor(COLORS[line_kind] if line_kind else "#333333"))
            c.drawString(30, y, text)
            y -= 12
        y -= 4
    if total > 2000:
        c.setFillColor(HexColor("#333333"))
        c.drawString(30, max(y, 30), f"…and {total - 2000} more (see changes.json).")
    c.showPage()
    c.save()
    validate_output(out, "application/pdf")

    if total:
        listed = ", ".join(map(str, changed_pages[:10])) + ("…" if len(changed_pages) > 10 else "")
        write_summary(workdir, f"{total} change{'s' if total != 1 else ''}: {counts['added']} added, "
                               f"{counts['removed']} removed, {counts['changed']} changed (pages {listed}).",
                      {"Added": str(counts["added"]), "Removed": str(counts["removed"]), "Changed": str(counts["changed"])})
    else:
        write_summary(workdir, "No text differences found.")
    return [out, data]


def _boxes_by_page(changes: list[Change], side: str) -> dict[int, list[tuple[str, int, float, float, float, float]]]:
    result: dict[int, list[tuple[str, int, float, float, float, float]]] = {}
    for change in changes:
        for page, x0, y0, x1, y1 in getattr(change, side).boxes:
            result.setdefault(page, []).append((change.type, change.id, x0, y0, x1, y1))
    return result


def _legend(c: Canvas, font: str, x: float, y: float) -> None:
    c.setFont(font, 9)
    for kind in ("added", "removed", "changed"):
        c.setFillColor(HexColor(COLORS[kind]))
        c.rect(x, y - 1, 9, 9, stroke=0, fill=1)
        c.setFillColor(HexColor("#111111"))
        c.drawString(x + 12, y, LABELS[kind])
        x += 80


def _change_lines(change: Change, font: str, width: float) -> list[tuple[str, str | None]]:
    where = []
    if change.old.page:
        where.append(f"old p.{change.old.page}")
    if change.new.page:
        where.append(f"new p.{change.new.page}")
    lines: list[tuple[str, str | None]] = [(f"{change.id}. {LABELS[change.type]} ({', '.join(where)})", change.type)]
    for prefix, text in (("- ", change.old.text), ("+ ", change.new.text)):
        if text:
            for line in simpleSplit(prefix + text[:600], font, 9, width)[:6]:
                lines.append((line, None))
    return lines
