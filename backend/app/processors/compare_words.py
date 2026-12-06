"""Word-level comparison of two PDFs (v2 "advanced comparison").

Words come from pdfplumber with their boxes; difflib aligns the two word
sequences across the whole document, so text that moved to another page is
still matched. Each non-equal run becomes one change:

- added   — words only in the new PDF (green)
- removed — words only in the old PDF (red)
- changed — words replaced by others (amber, shown in both)
"""

from __future__ import annotations

import difflib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import pdfplumber

ChangeType = Literal["added", "removed", "changed"]
MAX_WORDS = 60_000  # per document; above this, pages are aligned one by one


@dataclass(frozen=True)
class Word:
    text: str
    key: str  # normalized for matching
    page: int  # 0-based
    box: tuple[float, float, float, float]  # x0, top, x1, bottom as fractions of the page


@dataclass
class Side:
    text: str = ""
    page: int | None = None  # first page (1-based) the change touches
    boxes: list[tuple[int, float, float, float, float]] = field(default_factory=list)  # page(1-based), x0, top, x1, bottom


@dataclass
class Change:
    id: int
    type: ChangeType
    old: Side
    new: Side


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def extract_words(path: Path) -> tuple[list[Word], list[tuple[float, float]]]:
    words: list[Word] = []
    sizes: list[tuple[float, float]] = []
    with pdfplumber.open(str(path)) as pdf:
        for index, page in enumerate(pdf.pages):
            w, h = float(page.width), float(page.height)
            sizes.append((w, h))
            for item in page.extract_words(keep_blank_chars=False, use_text_flow=True):
                text = str(item["text"])
                key = _norm(text)
                if not key:
                    continue
                box = (
                    max(0.0, float(item["x0"]) / w), max(0.0, float(item["top"]) / h),
                    min(1.0, float(item["x1"]) / w), min(1.0, float(item["bottom"]) / h),
                )
                words.append(Word(text, key, index, box))
    return words, sizes


def _merge_lines(words: list[Word]) -> list[tuple[int, float, float, float, float]]:
    """Join neighbouring word boxes on the same line into one highlight."""
    boxes: list[tuple[int, float, float, float, float]] = []
    for w in words:
        x0, top, x1, bottom = w.box
        if boxes:
            p, bx0, btop, bx1, bbottom = boxes[-1]
            same_line = p == w.page + 1 and abs(btop - top) < 0.006 and x0 >= bx0 and x0 - bx1 < 0.05
            if same_line:
                boxes[-1] = (p, bx0, min(btop, top), max(bx1, x1), max(bbottom, bottom))
                continue
        boxes.append((w.page + 1, x0, top, x1, bottom))
    return boxes


def _side(words: list[Word]) -> Side:
    if not words:
        return Side()
    return Side(" ".join(w.text for w in words), words[0].page + 1, _merge_lines(words))


def _opcodes(old: list[Word], new: list[Word]) -> Sequence[tuple[str, int, int, int, int]]:
    matcher = difflib.SequenceMatcher(None, [w.key for w in old], [w.key for w in new], autojunk=False)
    return matcher.get_opcodes()


def diff_words(old: list[Word], new: list[Word]) -> list[Change]:
    if len(old) > MAX_WORDS or len(new) > MAX_WORDS:
        return _diff_by_page(old, new)
    return _changes(old, new, _opcodes(old, new))


def _changes(old: list[Word], new: list[Word], opcodes: Sequence[tuple[str, int, int, int, int]], start: int = 1) -> list[Change]:
    changes: list[Change] = []
    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            continue
        kind: ChangeType = "added" if tag == "insert" else "removed" if tag == "delete" else "changed"
        changes.append(Change(start + len(changes), kind, _side(old[i1:i2]), _side(new[j1:j2])))
    return changes


def _diff_by_page(old: list[Word], new: list[Word]) -> list[Change]:
    """Very long documents: compare page 1 with page 1, and so on (keeps time bounded)."""
    pages = max((w.page for w in old + new), default=-1) + 1
    changes: list[Change] = []
    for p in range(pages):
        o = [w for w in old if w.page == p]
        n = [w for w in new if w.page == p]
        changes.extend(_changes(o, n, _opcodes(o, n), start=len(changes) + 1))
    return changes


def summarize(changes: list[Change]) -> dict[str, int]:
    counts = {"added": 0, "removed": 0, "changed": 0}
    for c in changes:
        counts[c.type] += 1
    return counts


def write_json(path: Path, changes: list[Change], old_sizes: list[tuple[float, float]],
               new_sizes: list[tuple[float, float]], method: str) -> None:
    def side(s: Side) -> dict[str, object]:
        return {"text": s.text[:2000], "page": s.page,
                "boxes": [[p, round(a, 4), round(b, 4), round(c, 4), round(d, 4)] for p, a, b, c, d in s.boxes[:200]]}

    data = {
        "version": 1,
        "method": method,
        "counts": summarize(changes),
        "pages": {"old": [list(s) for s in old_sizes], "new": [list(s) for s in new_sizes]},
        "changes": [{"id": c.id, "type": c.type, "old": side(c.old), "new": side(c.new)} for c in changes[:5000]],
        "truncated": len(changes) > 5000,
    }
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
