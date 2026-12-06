"""Pull translatable blocks from a PDF in reading order: headings, paragraphs, tables."""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pdfplumber

from app.core.errors import AppError


@dataclass
class Block:
    page: int  # 1-based
    kind: Literal["heading", "paragraph", "table"]
    text: str = ""
    rows: list[list[str]] = field(default_factory=list)


def _size(line: dict[str, object]) -> float:
    chars = line.get("chars")
    sizes = [float(c.get("size", 0)) for c in chars if isinstance(c, dict)] if isinstance(chars, list) else []
    return statistics.median(sizes) if sizes else 0.0


def _inside(line: dict[str, object], boxes: list[tuple[float, float, float, float]]) -> bool:
    top, bottom = float(line["top"]), float(line["bottom"])  # type: ignore[arg-type]
    x0, x1 = float(line["x0"]), float(line["x1"])  # type: ignore[arg-type]
    return any(bx0 - 1 <= x0 and x1 <= bx1 + 1 and btop - 1 <= top and bottom <= bbottom + 1
               for bx0, btop, bx1, bbottom in boxes)


def extract_blocks(path: Path, max_pages: int) -> list[Block]:
    try:
        return _extract(path, max_pages)
    except AppError:
        raise
    except Exception as error:  # pdfminer errors on damaged files
        raise AppError("This PDF couldn't be read. It may be damaged; try Repair PDF first.",
                       code="pdf_unreadable", status_code=422) from error


def _extract(path: Path, max_pages: int) -> list[Block]:
    blocks: list[Block] = []
    with pdfplumber.open(str(path)) as pdf:
        if len(pdf.pages) > max_pages:
            raise AppError(f"This PDF has {len(pdf.pages)} pages. Translation handles up to {max_pages} at a time; "
                           "split it first.", code="too_many_pages", status_code=413)
        for number, page in enumerate(pdf.pages, start=1):
            tables = page.find_tables()
            boxes = [t.bbox for t in tables]
            items: list[tuple[float, Block]] = []
            for table in tables:
                rows = [[(cell or "").strip() for cell in row] for row in table.extract()]
                rows = [r for r in rows if any(r)]
                if rows:
                    items.append((float(table.bbox[1]), Block(number, "table", rows=rows)))
            lines = [ln for ln in page.extract_text_lines() if str(ln["text"]).strip() and not _inside(ln, boxes)]
            sizes = [x for x in (_size(ln) for ln in lines) if x]
            body = statistics.median(sizes) if sizes else 10.0
            # Group lines into paragraphs: a new block starts at a big gap or a heading change.
            groups: list[tuple[float, bool, list[str]]] = []
            last_bottom: float | None = None
            for ln in lines:
                size = _size(ln) or body
                heading = size >= body * 1.2 and len(str(ln["text"])) < 120
                top, bottom = float(ln["top"]), float(ln["bottom"])
                gap = top - last_bottom if last_bottom is not None else 0.0
                if not groups or heading != groups[-1][1] or gap > size * 0.9:
                    groups.append((top, heading, []))
                groups[-1][2].append(str(ln["text"]).strip())
                last_bottom = bottom
            for top, heading, texts in groups:
                items.append((top, Block(number, "heading" if heading else "paragraph", " ".join(texts))))
            blocks.extend(b for _, b in sorted(items, key=lambda x: x[0]))
    if not any(b.text or b.rows for b in blocks):
        raise AppError("This PDF has no readable text (it may be a scan). Run OCR PDF on it first, then translate.",
                       code="no_text", status_code=422)
    return blocks
