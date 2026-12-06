"""Turn a PDF into page texts, chunks with page numbers, and a size estimate."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import AppError
from app.processors.pdf_common import open_pdf


@dataclass(frozen=True)
class Chunk:
    index: int
    first_page: int  # 1-based
    last_page: int
    text: str


def estimate_tokens(text: str) -> int:
    """Rough count (≈4 characters per token for English; Urdu runs denser, so this errs high)."""
    return max(1, len(text) // 4)


def page_texts(path: Path, max_pages: int) -> list[str]:
    reader = open_pdf(path)
    count = len(reader.pages)
    if count > max_pages:
        raise AppError(f"This PDF has {count} pages. The assistant reads up to {max_pages}.",
                       code="too_many_pages", status_code=413)
    texts = []
    for page in reader.pages:
        try:
            raw = page.extract_text() or ""
        except Exception:  # one unreadable page shouldn't stop the rest
            raw = ""
        texts.append(re.sub(r"[ \t]+", " ", raw).strip())
    if sum(len(t) for t in texts) < 20:
        raise AppError("This PDF has no readable text (it may be a scan). Run OCR PDF on it first, then try again.",
                       code="no_text", status_code=422)
    return texts


def make_chunks(pages: list[str], target_tokens: int = 1200, overlap_chars: int = 300) -> list[Chunk]:
    """Split text into ~target_tokens pieces. Every chunk carries [Page N] markers for citations."""
    target = target_tokens * 4
    # 1. Page-tagged pieces no longer than the target (long paragraphs are cut at a space).
    pieces: list[tuple[int, str]] = []
    for number, text in enumerate(pages, start=1):
        for paragraph in (p.strip() for p in re.split(r"\n+", text)):
            while len(paragraph) > target:
                cut = paragraph.rfind(" ", 0, target)
                cut = cut if cut > target // 2 else target
                pieces.append((number, paragraph[:cut].strip()))
                paragraph = paragraph[cut:].strip()
            if paragraph:
                pieces.append((number, paragraph))
    # 2. Pack pieces into chunks; the last short piece of a chunk also starts the next (overlap).
    chunks: list[Chunk] = []
    current: list[tuple[int, str]] = []
    size = 0

    def flush() -> None:
        parts, page = [], 0
        for number, piece in current:
            parts.append(f"[Page {number}] {piece}" if number != page else piece)
            page = number
        chunks.append(Chunk(len(chunks), current[0][0], current[-1][0], "\n".join(parts)))

    for piece in pieces:
        if current and size + len(piece[1]) > target:
            flush()
            tail = current[-1]
            current, size = ([tail], len(tail[1])) if len(tail[1]) <= overlap_chars else ([], 0)
        current.append(piece)
        size += len(piece[1])
    if current:
        flush()
    return chunks


def full_text(pages: list[str]) -> str:
    return "\n\n".join(f"[Page {n}]\n{t}" for n, t in enumerate(pages, start=1) if t)
