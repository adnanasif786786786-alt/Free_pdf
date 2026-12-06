"""OCR PDF: make scanned pages searchable without changing how they look.

Engine 1 - OCRmyPDF (when installed): the reference implementation, with
deskew and page rotation.
Engine 2 - built in (pdftoppm + Tesseract + pypdf): each page without text is
rendered at 300 dpi, Tesseract writes an invisible text-only PDF page, and
that layer is laid over the original page. The original content is untouched,
so the page looks identical. Sideways pages are detected with Tesseract OSD.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from PIL import Image
from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, NumberObject

from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.processors.pdf_common import display_to_page, open_pdf, save_pdf
from app.registry.options import OcrOptions
from app.security.subprocess_runner import ErrorHint, run_binary
from app.services.output_validation import validate_output

DPI = 300
TEXT_THRESHOLD = 20  # characters; fewer means the page needs OCR
PAGE_TIMEOUT = 180

OCRMYPDF_HINTS = [
    ErrorHint("EncryptedPdfError", "This PDF is password protected. Unlock it first."),
    ErrorHint("PriorOcrFoundError", "This PDF already has text. Choose “OCR them again”."),
    ErrorHint("DigitalSignatureError", "This PDF is digitally signed; OCR would break the signature."),
]


def has_text(page: PageObject) -> bool:
    try:
        return len(page.extract_text().strip()) >= TEXT_THRESHOLD
    except Exception:
        return False


def _render(source: Path, page_number: int, workdir: Path) -> Path:
    prefix = workdir / f"p{page_number}"
    run_binary(
        ["pdftoppm", "-f", str(page_number), "-l", str(page_number), "-r", str(DPI),
         "-png", "-singlefile", str(source), str(prefix)],
        workdir=workdir, timeout_seconds=PAGE_TIMEOUT,
    )
    return prefix.with_suffix(".png")


def detect_rotation(image: Path, workdir: Path) -> int:
    """Clockwise degrees Tesseract OSD says the page needs (0 if unsure)."""
    try:
        result = run_binary(["tesseract", str(image), "-", "--psm", "0"], workdir=workdir, timeout_seconds=60)
    except AppError:
        return 0  # too little text to tell
    rotate = re.search(r"Rotate:\s*(\d+)", result.stdout)
    confidence = re.search(r"Orientation confidence:\s*([\d.]+)", result.stdout)
    if rotate and confidence and float(confidence.group(1)) >= 2.0:
        return int(rotate.group(1)) % 360
    return 0


def _tesseract_pdf(image: Path, language: str, workdir: Path, *, text_only: bool) -> Path:
    out_base = image.with_suffix("")
    args = ["tesseract", str(image), str(out_base), "-l", language, "--dpi", str(DPI)]
    if text_only:
        args += ["-c", "textonly_pdf=1"]
    run_binary([*args, "pdf"], workdir=workdir, timeout_seconds=PAGE_TIMEOUT)
    return out_base.with_suffix(".pdf")


class OcrProcessor(Processor[OcrOptions]):
    slug = "ocr-pdf"
    options_model = OcrOptions

    def process(self, inputs: list[Path], options: OcrOptions, workdir: Path) -> list[Path]:
        source = inputs[0]
        reader = open_pdf(source)
        out = workdir / "searchable.pdf"
        if shutil.which("ocrmypdf"):
            self._ocrmypdf(source, out, options, workdir)
            note = "Text recognized with OCRmyPDF."
        else:
            if shutil.which("pdftoppm") is None or shutil.which("tesseract") is None:
                raise AppError(
                    "OCR isn't available on this server right now. Please try again later.",
                    code="engine_unavailable", status_code=503,
                )
            done, skipped = self._builtin(source, reader, out, options, workdir)
            note = f"Recognized text on {done} page{'s' if done != 1 else ''}."
            if skipped:
                note += f" {skipped} page{'s' if skipped != 1 else ''} already had text and were left as they were."
            if options.deskew:
                note += " Straightening tilted scans needs OCRmyPDF, which isn't installed, so pages were not straightened."
        validate_output(out, "application/pdf", expected_pages=len(reader.pages))
        write_summary(workdir, note)
        return [out]

    @staticmethod
    def _ocrmypdf(source: Path, out: Path, options: OcrOptions, workdir: Path) -> None:
        args = ["ocrmypdf", "-l", options.language, "--output-type", "pdf", "--optimize", "0"]
        args.append("--skip-text" if options.mode == "skip" else "--force-ocr")
        if options.rotate_pages:
            args.append("--rotate-pages")
        if options.deskew:
            args.append("--deskew")
        report_progress(0.1, "Recognizing text")
        run_binary([*args, str(source), str(out)], workdir=workdir, timeout_seconds=1800,
                   error_hints=OCRMYPDF_HINTS)

    @staticmethod
    def _builtin(
        source: Path, reader: PdfReader, out: Path, options: OcrOptions, workdir: Path
    ) -> tuple[int, int]:
        writer = PdfWriter(clone_from=reader)
        total = len(writer.pages)
        done = skipped = 0
        for index, page in enumerate(writer.pages):
            report_progress(index / total, f"Reading page {index + 1} of {total}")
            already_text = has_text(page)
            if options.mode == "skip" and already_text:
                skipped += 1
                continue
            image = _render(source, index + 1, workdir)
            if options.rotate_pages:
                fix = detect_rotation(image, workdir)
                if fix:
                    page[NameObject("/Rotate")] = NumberObject((page.rotation + fix) % 360)
                    with Image.open(image) as img:
                        img.rotate(-fix, expand=True).save(image, dpi=(DPI, DPI))
            # force + existing text: replace the page with image + text (like
            # OCRmyPDF --force-ocr); otherwise add an invisible text layer only.
            replace = options.mode == "force" and already_text
            layer = PdfReader(
                _tesseract_pdf(image, options.language, workdir, text_only=not replace)
            ).pages[0]
            if replace:
                page[NameObject("/Contents")] = writer._add_object(DecodedStreamObject())  # noqa: SLF001
                page[NameObject("/Resources")] = DictionaryObject()
            box = page.mediabox
            portrait = page.rotation % 180 == 0
            display_w = float(box.width) if portrait else float(box.height)
            display_h = float(box.height) if portrait else float(box.width)
            page.merge_transformed_page(
                layer,
                display_to_page(
                    page, display_w, display_h,
                    float(layer.mediabox.width), float(layer.mediabox.height),
                ),
            )
            done += 1
            for leftover in workdir.glob(f"p{index + 1}.*"):
                leftover.unlink(missing_ok=True)
        save_pdf(writer, out)
        return done, skipped
