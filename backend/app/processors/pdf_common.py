"""Shared helpers for pypdf-based processors."""

from __future__ import annotations

from pathlib import Path

from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.errors import PdfReadError

from app.core.errors import AppError
from app.security.limits import MAX_PDF_PAGES


class EncryptedPdfError(AppError):
    code = "pdf_encrypted"


class UnreadablePdfError(AppError):
    code = "pdf_unreadable"


def open_pdf(path: Path, display_name: str = "This PDF", password: str | None = None) -> PdfReader:
    """Open a PDF or raise a clear, user-safe error."""
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            if not password:
                raise EncryptedPdfError(
                    f"{display_name} is password protected. Unlock it first with "
                    "Unlock PDF, then try again."
                )
            if reader.decrypt(password) == 0:
                raise EncryptedPdfError("That password is not correct. Check it and try again.")
        if len(reader.pages) > MAX_PDF_PAGES:  # also forces the page tree to load
            raise AppError(
                f"{display_name} has more than {MAX_PDF_PAGES:,} pages. Split it into smaller files first.",
                code="too_many_pages", status_code=413,
            )
        return reader
    except AppError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError, OSError) as error:
        raise UnreadablePdfError(
            f"{display_name} couldn't be read. It may be damaged; try Repair PDF first."
        ) from error


#: Above this many pages, skip pypdf's duplicate-object pass: on a 220-page,
#: 96 MB file it took ~10 s of an 11 s rotate (profiled in Phase 11), for
#: little gain. Small merged files still get deduplicated.
DEDUPE_MAX_PAGES = 150


def save_pdf(writer: PdfWriter, path: Path) -> Path:
    if len(writer.pages) <= DEDUPE_MAX_PAGES:
        writer.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
    with path.open("wb") as handle:
        writer.write(handle)
    return path


def display_to_page(page: PageObject, display_w: float, display_h: float, src_w: float, src_h: float) -> Transformation:
    """Map a layer drawn in *display* orientation onto the page's own space."""
    box = page.mediabox
    w, h = float(box.width), float(box.height)
    x0, y0 = float(box.left), float(box.bottom)
    t = Transformation().scale(display_w / src_w, display_h / src_h)
    rotation = page.rotation % 360
    if rotation == 90:
        t = t.transform(Transformation((0, 1, -1, 0, w, 0)))
    elif rotation == 180:
        t = t.transform(Transformation((-1, 0, 0, -1, w, h)))
    elif rotation == 270:
        t = t.transform(Transformation((0, -1, 1, 0, 0, h)))
    return t.translate(x0, y0)
