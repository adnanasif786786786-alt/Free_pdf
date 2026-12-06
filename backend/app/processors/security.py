"""Fill forms, Protect, Unlock, Redact. Passwords are never logged or stored."""

from __future__ import annotations

import re
import secrets
import shutil
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.constants import UserAccessPermissions as Perm
from pypdf.generic import NameObject

from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.processors.pdf_common import EncryptedPdfError, UnreadablePdfError, open_pdf, save_pdf
from app.registry.options import FillFormOptions, ProtectOptions, RedactOptions, UnlockOptions
from app.security.subprocess_runner import run_binary
from app.services.output_validation import validate_output

PDF = "application/pdf"


# -- Fill forms ------------------------------------------------------------------------
def form_fields(path: Path) -> dict[str, dict[str, object]]:
    """Name → {type, value, options} for every fillable field."""
    reader = open_pdf(path)
    result: dict[str, dict[str, object]] = {}
    for name, field in (reader.get_fields() or {}).items():
        kind = field.get("/FT")
        states = [s for s in field.get("/_States_", []) if s != "/Off"]
        radio = str(kind) == "/Btn" and bool(int(field.get("/Ff", 0)) & (1 << 15))
        result[name] = {
            "type": "radio" if radio else {"/Tx": "text", "/Btn": "checkbox" if states else "button", "/Ch": "choice"}.get(str(kind), "other"),
            "value": str(field.get("/V", "")),
            "on": states[0] if states else None,
            "states": [str(s).lstrip("/") for s in states],
        }
    return result


def _winansi(text: str) -> bool:
    try:
        text.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return True


class FillFormProcessor(Processor[FillFormOptions]):
    slug = "fill-pdf-form"
    options_model = FillFormOptions

    def process(self, inputs: list[Path], options: FillFormOptions, workdir: Path) -> list[Path]:
        fields = form_fields(inputs[0])
        if not fields:
            raise AppError("This PDF has no form fields to fill.", code="no_form", status_code=422)
        unknown = sorted(set(options.values) - set(fields))
        if unknown:
            raise AppError(f"These fields aren't in the form: {', '.join(unknown[:5])}.",
                           code="invalid_options", status_code=422)
        values: dict[str, str] = {}
        for name, value in options.values.items():
            if fields[name]["type"] == "radio":
                states = fields[name]["states"]
                choice = str(value).lstrip("/")
                if choice not in states:  # type: ignore[operator]
                    raise AppError(f'"{value}" isn\'t one of the choices for {name}.', code="invalid_options", status_code=422)
                values[name] = f"/{choice}"
            elif isinstance(value, bool):
                on = fields[name].get("on") or "/Yes"
                values[name] = str(on) if value else "/Off"
            else:
                values[name] = value
        reader = open_pdf(inputs[0])
        writer = PdfWriter(clone_from=reader)
        acro = writer.root_object.get("/AcroForm")
        had_need = acro is not None and acro.get_object().get("/NeedAppearances", False) == True  # noqa: E712 (pypdf BooleanObject)
        for page in writer.pages:
            writer.update_page_form_field_values(page, values, auto_regenerate=False)
        # pypdf draws text values with a WinAnsi font; anything outside it (Urdu, Chinese...)
        # needs the viewer to redraw. Otherwise keep the form's own setting, so checkboxes keep
        # their appearances instead of being redrawn with a font the viewer may not have.
        needs_viewer = any(isinstance(v, str) and not _winansi(v) for v in values.values())
        writer.set_need_appearances_writer(had_need or needs_viewer)
        filled = workdir / "filled.pdf"
        save_pdf(writer, filled)
        if options.flatten:
            from app.processors.optimize import FlattenProcessor
            from app.registry.options import FlattenOptions

            flat_dir = workdir / "flat"
            flat_dir.mkdir()
            [flat] = FlattenProcessor().process([filled], FlattenOptions(what="forms"), flat_dir)
            filled = flat.rename(workdir / "filled-flat.pdf")
        validate_output(filled, PDF, expected_pages=len(reader.pages))
        return [filled]


# -- Protect / Unlock ------------------------------------------------------------------
class ProtectProcessor(Processor[ProtectOptions]):
    slug = "protect-pdf"
    options_model = ProtectOptions

    def process(self, inputs: list[Path], options: ProtectOptions, workdir: Path) -> list[Path]:
        if len(options.password) < 4:
            raise AppError("Use a password of at least 4 characters.", code="weak_password", status_code=422)
        reader = open_pdf(inputs[0])
        writer = PdfWriter(clone_from=reader)
        permissions = Perm(0)
        if options.allow_printing:
            permissions |= Perm.PRINT | Perm.PRINT_TO_REPRESENTATION
        if options.allow_copying:
            permissions |= Perm.EXTRACT | Perm.EXTRACT_TEXT_AND_GRAPHICS
        if options.allow_editing:
            permissions |= Perm.MODIFY | Perm.ADD_OR_MODIFY | Perm.FILL_FORM_FIELDS | Perm.ASSEMBLE_DOC
        writer.encrypt(
            user_password=options.password,
            owner_password=options.owner_password or secrets.token_urlsafe(24),
            permissions_flag=permissions,
            algorithm="AES-256",
        )
        out = workdir / "protected.pdf"
        with out.open("wb") as handle:
            writer.write(handle)
        check = PdfReader(out)
        if not check.is_encrypted or check.decrypt(options.password) == 0 or len(check.pages) != len(reader.pages):
            raise AppError("Protecting the PDF failed. Please try again.", code="protect_failed", status_code=500)
        return [out]


class UnlockProcessor(Processor[UnlockOptions]):
    slug = "unlock-pdf"
    options_model = UnlockOptions

    def process(self, inputs: list[Path], options: UnlockOptions, workdir: Path) -> list[Path]:
        try:
            probe = PdfReader(inputs[0])
            encrypted = probe.is_encrypted
        except Exception as error:  # damaged file: explain instead of crashing
            raise UnreadablePdfError(
                "This PDF couldn't be read. It may be damaged; try Repair PDF first."
            ) from error
        if not encrypted:
            raise AppError("This PDF isn't password protected, so there's nothing to unlock.",
                           code="not_encrypted", status_code=422)
        try:
            reader = open_pdf(inputs[0], password=options.password)
        except EncryptedPdfError:
            raise AppError("That password is not correct. Check it and try again.",
                           code="wrong_password", status_code=422) from None
        writer = PdfWriter(clone_from=reader)
        out = workdir / "unlocked.pdf"
        save_pdf(writer, out)
        validate_output(out, PDF, expected_pages=len(reader.pages))
        if PdfReader(out).is_encrypted:
            raise AppError("Unlocking failed. Please try again.", code="unlock_failed", status_code=500)
        return [out]


# -- Redact ----------------------------------------------------------------------------
PRESETS = {
    "emails": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "phones": r"\+?\d[\d\s().-]{7,}\d",
    "numbers": r"\b\d(?:[\s-]?\d){8,}\b",
}
Rect = tuple[float, float, float, float]  # fractions of the displayed page: x0, y0, x1, y1 (top-left origin)


def _patterns(options: RedactOptions) -> list[re.Pattern[str]]:
    patterns: list[re.Pattern[str]] = []
    if options.search.strip():
        try:
            if options.regex:
                patterns.append(re.compile(options.search, re.IGNORECASE))
            else:
                for term in (t.strip() for t in options.search.split(",")):
                    if term:
                        patterns.append(re.compile(re.escape(term), re.IGNORECASE))
        except re.error:
            raise AppError("That pattern isn't a valid regular expression.", code="invalid_options",
                           status_code=422) from None
    if options.preset != "none":
        patterns.append(re.compile(PRESETS[options.preset]))
    return patterns


def find_text_rects(source: Path, patterns: list[re.Pattern[str]]) -> dict[int, list[Rect]]:
    """Locate matches with pdfplumber; returns display-fraction rectangles per page."""
    import pdfplumber

    found: dict[int, list[Rect]] = {}
    with pdfplumber.open(source) as pdf:
        for index, page in enumerate(pdf.pages):
            w, h = float(page.width), float(page.height)
            for pattern in patterns:
                for match in page.search(pattern, regex=True, case=True, return_chars=False):
                    pad = 1.0
                    found.setdefault(index, []).append(
                        ((match["x0"] - pad) / w, (match["top"] - pad) / h,
                         (match["x1"] + pad) / w, (match["bottom"] + pad) / h)
                    )
    return found


def _redact_pymupdf(source: Path, out: Path, rects: dict[int, list[Rect]]) -> None:
    import pymupdf  # AGPL; optional, keeps the rest of the page as real text

    with pymupdf.open(source) as doc:
        for index, page_rects in rects.items():
            page = doc[index]
            r = page.rect
            for x0, y0, x1, y1 in page_rects:
                page.add_redact_annot(pymupdf.Rect(x0 * r.width, y0 * r.height, x1 * r.width, y1 * r.height), fill=(0, 0, 0))
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS)
        doc.save(out, garbage=4, deflate=True)


def _redact_rasterize(source: Path, out: Path, rects: dict[int, list[Rect]], workdir: Path) -> None:
    """Fallback: affected pages become images with black boxes burned in.

    Nothing under (or anywhere on) a redacted page survives as text or vector
    data, so removal is complete. Other pages are untouched.
    """
    from PIL import Image, ImageDraw
    from pypdf import PageObject

    reader = open_pdf(source)
    writer = PdfWriter(clone_from=reader)
    for step, (index, page_rects) in enumerate(sorted(rects.items())):
        report_progress(step / max(1, len(rects)), f"Redacting page {index + 1}")
        prefix = workdir / f"redact-{index + 1}"
        run_binary(["pdftoppm", "-f", str(index + 1), "-l", str(index + 1), "-r", "200", "-png",
                    "-singlefile", str(source), str(prefix)], workdir=workdir, timeout_seconds=180)
        png = prefix.with_suffix(".png")
        with Image.open(png) as im:
            image = im.convert("RGB")
        draw = ImageDraw.Draw(image)
        for x0, y0, x1, y1 in page_rects:
            draw.rectangle([x0 * image.width, y0 * image.height, x1 * image.width, y1 * image.height], fill="black")
        page_pdf = workdir / f"redact-{index + 1}.pdf"
        old = writer.pages[index]
        width, height = (float(old.mediabox.width), float(old.mediabox.height))
        if old.rotation % 180:
            width, height = height, width
        image.save(page_pdf, "PDF", resolution=image.width / (width / 72))
        new_page: PageObject = PdfReader(page_pdf).pages[0]
        writer.insert_page(new_page, index)
        writer.pages[index].scale_to(width, height)  # scale once it belongs to the writer
        writer.remove_page(index + 1)
        png.unlink(missing_ok=True)
    # Drop annotations and metadata that could still hold the redacted words.
    for page in writer.pages:
        if "/Annots" in page:
            del page[NameObject("/Annots")]
    writer.metadata = None
    save_pdf(writer, out)


class RedactProcessor(Processor[RedactOptions]):
    slug = "redact-pdf"
    options_model = RedactOptions

    def process(self, inputs: list[Path], options: RedactOptions, workdir: Path) -> list[Path]:
        source = inputs[0]
        reader = open_pdf(source)
        count = len(reader.pages)
        patterns = _patterns(options)
        rects = find_text_rects(source, patterns) if patterns else {}
        for area in options.areas:
            if area.page > count:
                raise AppError(f"A box points to page {area.page}, but there are {count} pages.",
                               code="invalid_options", status_code=422)
            rects.setdefault(area.page - 1, []).append((area.x, area.y, area.x + area.width, area.y + area.height))
        if not rects:
            if patterns:
                write_summary(workdir, "No matching text was found, so nothing was removed.")
                out = workdir / "redacted.pdf"
                shutil.copyfile(source, out)
                return [out]
            raise AppError("Enter text to remove or draw boxes over what to hide.",
                           code="nothing_to_do", status_code=422)

        out = workdir / "redacted.pdf"
        try:
            _redact_pymupdf(source, out, rects)
            engine, note = "pymupdf", ""
        except ImportError:
            _redact_rasterize(source, out, rects, workdir)
            engine = "image"
            note = (" Redacted pages were turned into images so nothing can be recovered; "
                    "run OCR PDF if you need their remaining text searchable.")
        validate_output(out, PDF, expected_pages=count)

        # Verify: no match may survive in the output's text.
        remaining = " ".join((p.extract_text() or "") for p in PdfReader(out).pages)
        if any(p.search(remaining) for p in patterns):
            raise AppError("Some text couldn't be removed safely, so we didn't send the file.",
                           code="redaction_incomplete", status_code=500)
        boxes = sum(len(r) for r in rects.values())
        write_summary(workdir, f"Removed {boxes} area{'s' if boxes != 1 else ''} on {len(rects)} "
                               f"page{'s' if len(rects) != 1 else ''}.{note}", {"Engine": engine})
        return [out]
