"""Prepare PDF text for listening: drop running headers/footers, join lines, split into chunks."""

from __future__ import annotations

import re
from collections import Counter

SENTENCE_END = re.compile(r"(?<=[.!?۔؟])\s+")  # noqa: RUF001 (Urdu full stop and question mark)


def strip_running_lines(pages: list[str]) -> list[str]:
    """Remove first/last lines that repeat on most pages (headers, footers, page numbers)."""
    if len(pages) < 3:
        return pages
    edges: Counter[str] = Counter()
    for text in pages:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        for ln in {*(lines[:1]), *(lines[-1:])}:
            edges[re.sub(r"\d+", "#", ln)] += 1
    repeated = {k for k, n in edges.items() if n >= max(3, len(pages) // 2)}
    cleaned = []
    for text in pages:
        lines = [ln for ln in text.splitlines() if ln.strip()]
        while lines and re.sub(r"\d+", "#", lines[0].strip()) in repeated:
            lines.pop(0)
        while lines and re.sub(r"\d+", "#", lines[-1].strip()) in repeated:
            lines.pop()
        cleaned.append("\n".join(lines))
    return cleaned


def readable(text: str) -> str:
    """Join hyphenated and wrapped lines into flowing sentences; keep paragraph breaks."""
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    paragraphs = [re.sub(r"\s*\n\s*", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    return "\n\n".join(p for p in paragraphs if p)


def chunks(text: str, limit: int = 1500) -> list[str]:
    """Pieces under ``limit`` characters, cut at sentence ends where possible."""
    out: list[str] = []
    for paragraph in text.split("\n\n"):
        current = ""
        for sentence in SENTENCE_END.split(paragraph):
            while len(sentence) > limit:
                cut = sentence.rfind(" ", 0, limit)
                cut = cut if cut > limit // 2 else limit
                if current:
                    out.append(current)
                    current = ""
                out.append(sentence[:cut].strip())
                sentence = sentence[cut:].strip()
            if current and len(current) + len(sentence) + 1 > limit:
                out.append(current)
                current = ""
            current = f"{current} {sentence}".strip()
        if current:
            out.append(current)
    return [c for c in out if c]


def mostly_arabic_script(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False
    arabic = sum(1 for ch in letters if "؀" <= ch <= "ۿ" or "ﭐ" <= ch <= "﻿")
    return arabic / len(letters) > 0.5
