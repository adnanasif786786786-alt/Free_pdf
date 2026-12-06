"""Advanced comparison (v2): word-level added / removed / changed with positions."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from app.processors.base import read_summary
from app.processors.compare import CompareProcessor
from app.processors.compare_words import Word, diff_words, extract_words
from app.registry.options import CompareOptions

needs_render = pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="needs pdftoppm")


def doc(path: Path, pages: list[list[str]]) -> Path:
    c = Canvas(str(path), pagesize=(600, 800))
    for lines in pages:
        c.setFont("Helvetica", 14)
        for i, line in enumerate(lines):
            c.drawString(60, 740 - i * 30, line)
        c.showPage()
    c.save()
    return path


def w(text: str, page: int = 0) -> Word:
    return Word(text, text.lower(), page, (0.1, 0.1, 0.2, 0.12))


def test_diff_classifies_added_removed_changed() -> None:
    old = [w(t) for t in ["the", "quick", "brown", "fox", "jumps", "over", "the", "lazy", "dog"]]
    new = [w(t) for t in ["the", "quick", "red", "fox", "jumps", "over", "the", "very", "lazy", "dog", "today"]]
    changes = diff_words(old, new)
    kinds = [(c.type, c.old.text, c.new.text) for c in changes]
    assert kinds == [("changed", "brown", "red"), ("added", "", "very"), ("added", "", "today")]
    assert [c.id for c in changes] == [1, 2, 3]


def test_diff_ignores_case_and_spacing_and_finds_removed() -> None:
    old = [w(t) for t in ["Hello", "World", "again"]]
    new = [w(t) for t in ["hello", "world"]]
    [change] = diff_words(old, new)
    assert change.type == "removed" and change.old.text == "again" and change.new.boxes == []


def test_moved_text_across_pages_still_matches() -> None:
    old = [w("alpha", 0), w("beta", 0), w("gamma", 1)]
    new = [w("alpha", 0), w("beta", 1), w("gamma", 1)]  # same words, beta moved to page 2
    assert diff_words(old, new) == []


def test_extract_words_gives_page_fractions(tmp_path: Path) -> None:
    words, sizes = extract_words(doc(tmp_path / "a.pdf", [["Hello world"], ["Second page"]]))
    assert sizes == [(600.0, 800.0), (600.0, 800.0)]
    assert [x.text for x in words] == ["Hello", "world", "Second", "page"]
    hello = words[0]
    assert hello.page == 0 and 0.09 < hello.box[0] < 0.11 and 0 < hello.box[1] < hello.box[3] < 0.1
    assert words[2].page == 1


@needs_render
def test_compare_words_report_and_json(tmp_path: Path) -> None:
    old = doc(tmp_path / "old.pdf", [["Payment due in 30 days", "Signed by Ali"], ["Annex A"]])
    new = doc(tmp_path / "new.pdf", [["Payment due in 45 days", "Signed by Ali", "Late fee applies"], ["Annex A"]])
    work = tmp_path / "work"
    work.mkdir()
    report, data_path = CompareProcessor().process([old, new], CompareOptions(), work)
    data = json.loads(data_path.read_text())
    assert data["counts"] == {"added": 1, "removed": 0, "changed": 1}
    changed = next(c for c in data["changes"] if c["type"] == "changed")
    assert changed["old"]["text"] == "30" and changed["new"]["text"] == "45"
    assert changed["old"]["page"] == 1 and changed["new"]["page"] == 1
    [[page, x0, top, x1, bottom]] = changed["new"]["boxes"]
    assert page == 1 and 0 < x0 < x1 < 1 and 0 < top < bottom < 0.2
    added = next(c for c in data["changes"] if c["type"] == "added")
    assert added["new"]["text"] == "Late fee applies" and len(added["new"]["boxes"]) == 1  # one line, one box
    assert data["pages"]["old"] == [[600.0, 800.0], [600.0, 800.0]]
    text = " ".join(p.extract_text() or "" for p in PdfReader(report).pages)
    assert "2 changes: 1 added, 0 removed, 1 changed" in text
    assert "Late fee applies" in text
    summary = read_summary(work)
    assert summary is not None and "1 added" in str(summary["message"]) and "pages 1" in str(summary["message"])


@needs_render
def test_identical_documents(tmp_path: Path) -> None:
    a = doc(tmp_path / "a.pdf", [["Same text here"]])
    b = doc(tmp_path / "b.pdf", [["Same text here"]])
    work = tmp_path / "work"
    work.mkdir()
    _, data_path = CompareProcessor().process([a, b], CompareOptions(), work)
    assert json.loads(data_path.read_text())["changes"] == []
    summary = read_summary(work)
    assert summary is not None and summary["message"] == "No text differences found."


@needs_render
def test_no_text_falls_back_to_pixels(tmp_path: Path) -> None:
    def blank(path: Path, square: bool) -> Path:
        c = Canvas(str(path), pagesize=(300, 300))
        if square:
            c.rect(50, 50, 100, 100, fill=1)
        c.showPage()
        c.save()
        return path

    work = tmp_path / "work"
    work.mkdir()
    outputs = CompareProcessor().process([blank(tmp_path / "a.pdf", False), blank(tmp_path / "b.pdf", True)],
                                         CompareOptions(), work)
    assert len(outputs) == 1  # visual report only
    summary = read_summary(work)
    assert summary is not None and "no text" in str(summary["message"]) and "1 of 1 pages" in str(summary["message"])
