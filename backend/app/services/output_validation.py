"""Reopen every output with its own library before a job is marked done."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import AppError
from app.security import file_types as ft


class InvalidOutputError(AppError):
    status_code = 500
    code = "invalid_output"


@dataclass(frozen=True)
class OutputInfo:
    mime: str
    pages: int | None = None


def _fail(name: str) -> InvalidOutputError:
    return InvalidOutputError(
        f"Processing finished but the result ({name}) didn't pass our checks, so we "
        "didn't send it. Please try again, or try a different file."
    )


def _pdf_pages(path: Path) -> int | None:
    """Page count, or None for a deliberately locked PDF we can't open.

    A password-protected output (Protect PDF) can't be opened without the
    user's password, which the runner never has. Its structure is checked
    instead: it must have an encryption dictionary and a document root.
    The Protect processor itself verifies the file opens with the password.
    """
    from pypdf import PdfReader

    reader = PdfReader(path)
    if reader.is_encrypted and reader.decrypt("") == 0:
        if "/Encrypt" not in reader.trailer or "/Root" not in reader.trailer:
            raise _fail(path.name)
        return None
    return len(reader.pages)


def validate_output(path: Path, expected_mime: str, *, expected_pages: int | None = None) -> OutputInfo:
    if not path.is_file() or path.stat().st_size == 0:
        raise _fail(path.name)
    detected = ft.detect_type(path, path.name)
    if not ft.is_accepted(detected, (expected_mime,), path.name):
        raise _fail(path.name)
    try:
        if expected_mime == ft.PDF:
            pages = _pdf_pages(path)
            if pages is not None and (pages < 1 or (expected_pages is not None and pages != expected_pages)):
                raise _fail(path.name)
            return OutputInfo(expected_mime, pages)
        if expected_mime in {ft.PNG, ft.JPEG, ft.WEBP}:
            from PIL import Image

            with Image.open(path) as image:
                image.verify()
        elif expected_mime == ft.DOCX:
            import docx

            docx.Document(str(path))
        elif expected_mime == ft.XLSX:
            import openpyxl

            openpyxl.load_workbook(path, read_only=True).close()
        elif expected_mime == ft.PPTX:
            import pptx

            pptx.Presentation(str(path))
        elif expected_mime == ft.ZIP:
            with zipfile.ZipFile(path) as archive:
                if archive.testzip() is not None:
                    raise _fail(path.name)
        elif expected_mime in {ft.TEXT, ft.HTML, ft.CSV}:
            path.read_text(encoding="utf-8")
        elif expected_mime == ft.MP3:
            if path.stat().st_size < 1000:
                raise _fail(path.name)
        elif expected_mime == ft.JSON:
            import json

            json.loads(path.read_text(encoding="utf-8"))
    except InvalidOutputError:
        raise
    except Exception as error:  # any library failure means the output is bad
        raise _fail(path.name) from error
    return OutputInfo(expected_mime)
