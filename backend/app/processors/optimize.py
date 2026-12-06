"""Repair, Flatten, Remove metadata and PDF/A processors."""

from __future__ import annotations

import shutil
from pathlib import Path

import pikepdf
from pypdf import PdfReader

from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.processors.pdf_common import open_pdf
from app.registry.options import FlattenOptions, PdfaOptions, RemoveMetadataOptions, RepairOptions
from app.security.subprocess_runner import ErrorHint, run_binary
from app.services.output_validation import InvalidOutputError, validate_output

PDF = "application/pdf"


def _pages_ok(path: Path) -> int:
    """Pages in a fully readable PDF (every page's text extracts), else raise."""
    reader = PdfReader(path)
    for page in reader.pages:
        page.extract_text()
    info = validate_output(path, PDF)
    return info.pages or 0


# -- Repair ----------------------------------------------------------------------
def _repair_qpdf(source: Path, out: Path, workdir: Path) -> None:
    with pikepdf.open(source, attempt_recovery=True) as pdf:
        pdf.save(out)


def _repair_ghostscript(source: Path, out: Path, workdir: Path) -> None:
    run_binary(
        ["gs", "-sDEVICE=pdfwrite", "-dNOPAUSE", "-dBATCH", "-dQUIET", "-dSAFER",
         f"-sOutputFile={out}", str(source)],
        workdir=workdir, timeout_seconds=300,
    )


def _repair_pymupdf(source: Path, out: Path, workdir: Path) -> None:
    import pymupdf  # AGPL; optional

    with pymupdf.open(source) as doc:
        doc.save(out, garbage=3, deflate=True)


REPAIRERS = (
    ("qpdf", "qpdf (via pikepdf)", _repair_qpdf, None),
    ("ghostscript", "Ghostscript", _repair_ghostscript, "gs"),
    ("pymupdf", "PyMuPDF", _repair_pymupdf, None),
)


class RepairProcessor(Processor[RepairOptions]):
    slug = "repair-pdf"
    options_model = RepairOptions

    def process(self, inputs: list[Path], options: RepairOptions, workdir: Path) -> list[Path]:
        source = inputs[0]
        out = workdir / "repaired.pdf"
        tried: list[str] = []
        for step, (key, label, repair, binary) in enumerate(REPAIRERS):
            if binary and shutil.which(binary) is None:
                continue
            report_progress(step / len(REPAIRERS), f"Trying {label}")
            try:
                repair(source, out, workdir)
                pages = _pages_ok(out)
            except (ImportError, ModuleNotFoundError):
                continue
            except Exception:
                tried.append(label)
                out.unlink(missing_ok=True)
                continue
            write_summary(workdir, f"Repaired with {label}.", {"Pages recovered": str(pages)})
            return [out]
        raise AppError(
            "We couldn't repair this PDF"
            + (f" (tried {', '.join(tried)})" if tried else "")
            + ". It may be too damaged, or not a PDF at all.",
            code="repair_failed",
            status_code=422,
        )


# -- Flatten ---------------------------------------------------------------------
class FlattenProcessor(Processor[FlattenOptions]):
    slug = "flatten-pdf"
    options_model = FlattenOptions

    def process(self, inputs: list[Path], options: FlattenOptions, workdir: Path) -> list[Path]:
        pages = len(open_pdf(inputs[0]).pages)
        out = workdir / "flattened.pdf"
        with pikepdf.open(inputs[0]) as pdf:
            pdf.generate_appearance_streams()  # make field values visible first
            pdf.flatten_annotations("all" if options.what == "all" else "screen")
            if "/AcroForm" in pdf.Root:
                del pdf.Root["/AcroForm"]
            if options.what == "forms":
                # Comments stay; remove only leftover widget annotations.
                for page in pdf.pages:
                    annots = page.obj.get("/Annots")
                    if annots is not None:
                        kept = [a for a in annots if a.get("/Subtype") != pikepdf.Name.Widget]
                        page.obj.Annots = pikepdf.Array(kept)
            pdf.save(out)
        validate_output(out, PDF, expected_pages=pages)
        return [out]


# -- Remove metadata ---------------------------------------------------------------
def describe_metadata(path: Path) -> dict[str, str]:
    with pikepdf.open(path) as pdf:
        info = {str(k).lstrip("/"): str(v) for k, v in pdf.docinfo.items()}
        if "/Metadata" in pdf.Root:
            info["XMP"] = "present"
        return info


class RemoveMetadataProcessor(Processor[RemoveMetadataOptions]):
    slug = "remove-metadata"
    options_model = RemoveMetadataOptions

    def process(self, inputs: list[Path], options: RemoveMetadataOptions, workdir: Path) -> list[Path]:
        pages = len(open_pdf(inputs[0]).pages)
        before = describe_metadata(inputs[0])
        out = workdir / "no-metadata.pdf"
        with pikepdf.open(inputs[0]) as pdf:
            for key in list(pdf.docinfo.keys()):
                del pdf.docinfo[key]
            if "/Info" in pdf.trailer:
                del pdf.trailer["/Info"]
            for holder in [pdf.Root, *(p.obj for p in pdf.pages)]:
                for key in ("/Metadata", "/PieceInfo"):
                    if key in holder:
                        del holder[key]
            pdf.save(out, fix_metadata_version=False, deterministic_id=True)
        validate_output(out, PDF, expected_pages=pages)
        after = describe_metadata(out)
        removed = sorted(before)
        write_summary(
            workdir,
            "Removed: " + ", ".join(removed) + "." if removed else "This PDF had no metadata to remove.",
            {"Before": f"{len(before)} fields", "After": f"{len(after)} fields"},
        )
        return [out]


# -- PDF/A ---------------------------------------------------------------------------
PDFA_HINTS = [ErrorHint("password", "This PDF is password protected. Unlock it first.")]


def _verapdf_valid(path: Path, workdir: Path) -> bool | None:
    if shutil.which("verapdf") is None:
        return None
    result = run_binary(["verapdf", "--flavour", "2b", "--format", "text", str(path)],
                        workdir=workdir, timeout_seconds=300)
    return "PASS" in result.stdout


class PdfaProcessor(Processor[PdfaOptions]):
    slug = "pdf-to-pdfa"
    options_model = PdfaOptions

    def process(self, inputs: list[Path], options: PdfaOptions, workdir: Path) -> list[Path]:
        pages = len(open_pdf(inputs[0]).pages)
        out = workdir / "pdfa.pdf"
        if shutil.which("ocrmypdf"):
            run_binary(
                ["ocrmypdf", "--skip-text", "--output-type", "pdfa-2", "--optimize", "0",
                 str(inputs[0]), str(out)],
                workdir=workdir, timeout_seconds=900, error_hints=PDFA_HINTS,
            )
            engine = "OCRmyPDF"
        elif shutil.which("gs"):
            run_binary(
                ["gs", "-dPDFA=2", "-dBATCH", "-dNOPAUSE", "-dQUIET", "-dSAFER",
                 "-sColorConversionStrategy=RGB", "-sDEVICE=pdfwrite",
                 "-dPDFACompatibilityPolicy=1", f"-sOutputFile={out}", str(inputs[0])],
                workdir=workdir, timeout_seconds=900, error_hints=PDFA_HINTS,
            )
            engine = "Ghostscript"
        else:
            raise AppError(
                "PDF/A conversion isn't available on this server right now. Please try again later.",
                code="engine_unavailable", status_code=503,
            )
        validate_output(out, PDF, expected_pages=pages)
        valid = _verapdf_valid(out, workdir)
        if valid is False:
            raise InvalidOutputError("The converted file didn't pass PDF/A validation, so we didn't send it.")
        status = "Validated with veraPDF." if valid else "Not validated (veraPDF isn't installed)."
        write_summary(workdir, f"Converted to PDF/A-2b with {engine}. {status}")
        return [out]
