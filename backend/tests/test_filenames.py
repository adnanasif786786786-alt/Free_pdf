from __future__ import annotations

import pytest

from app.security.filenames import MAX_NAME_LENGTH, safe_extension, sanitize_filename


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("report.pdf", "report.pdf"),
        ("../../etc/passwd", "passwd"),
        ("..\\..\\windows\\win.ini", "win.ini"),
        ("a\x00b.pdf", "a_b.pdf"),
        ('in<va>lid:"name"?.pdf', "in_va_lid__name__.pdf"),
        ("   spaced   out   .pdf  ", "spaced out .pdf"),
        ("..", "file"),
        ("", "file"),
        ("CON.pdf", "_CON.pdf"),
        ("résumé.pdf", "résumé.pdf"),
    ],
)
def test_sanitize_filename(raw: str, expected: str) -> None:
    assert sanitize_filename(raw) == expected


def test_long_names_keep_extension() -> None:
    name = sanitize_filename("x" * 500 + ".pdf")
    assert len(name) == MAX_NAME_LENGTH
    assert name.endswith(".pdf")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("a.PDF", ".pdf"), ("noext", ""), ("a.p-d", ""), ("../x.docx", ".docx")],
)
def test_safe_extension(raw: str, expected: str) -> None:
    assert safe_extension(raw) == expected
