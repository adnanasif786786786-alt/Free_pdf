"""Compress PDF.

Pipeline, per level:
1. Ghostscript with a preset (/printer, /ebook, /screen) when gs is installed.
   Ghostscript is AGPL; it runs as a separate program via the safe runner and
   can be removed without touching anything else.
2. Otherwise, image recompression with pikepdf + Pillow (downscale large
   images, re-encode as JPEG at a level-specific quality).
3. Always: pikepdf structural optimization (object streams, recompressed
   streams, unused objects dropped).

Text stays text in every path. If the result isn't smaller, the original is
returned and the user is told so.
"""

from __future__ import annotations

import io
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path

import pikepdf
from PIL import Image
from pikepdf import Name, PdfImage

from app.processors.base import Processor, write_summary
from app.processors.pdf_common import open_pdf
from app.registry.options import CompressOptions
from app.security.subprocess_runner import ErrorHint, run_binary
from app.services.output_validation import validate_output

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Level:
    gs_preset: str
    max_side: int | None  # longest image side in pixels after downscaling
    jpeg_quality: int


LEVELS = {
    "high-quality": Level("/printer", None, 90),
    "recommended": Level("/ebook", 2000, 75),
    "strong": Level("/screen", 1200, 55),
}

GS_HINTS = [ErrorHint("password", "This PDF is password protected. Unlock it first.")]
MIN_IMAGE_BYTES = 20_000  # small images aren't worth re-encoding


def _human(size: int) -> str:
    return f"{size / 1024 / 1024:.1f} MB" if size >= 1024 * 1024 else f"{max(1, round(size / 1024))} KB"


def ghostscript(source: Path, target: Path, level: Level, workdir: Path) -> None:
    run_binary(
        [
            "gs", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.7", f"-dPDFSETTINGS={level.gs_preset}",
            "-dNOPAUSE", "-dBATCH", "-dQUIET", "-dSAFER", "-dDetectDuplicateImages=true",
            f"-sOutputFile={target}", str(source),
        ],
        workdir=workdir,
        timeout_seconds=300,
        error_hints=GS_HINTS,
    )


def recompress_images(pdf: pikepdf.Pdf, level: Level) -> int:
    """Re-encode large RGB/grayscale images as JPEG. Returns images changed."""
    changed = 0
    seen: set[tuple[int, int]] = set()
    for page in pdf.pages:
        for _, raw in page.get_images().items():
            key = raw.objgen
            if key in seen:
                continue
            seen.add(key)
            try:
                if raw.get("/SMask") is not None or raw.get("/Mask") is not None:
                    continue  # keep transparency exact
                if len(raw.read_raw_bytes()) < MIN_IMAGE_BYTES:
                    continue
                image = PdfImage(raw).as_pil_image()
                if image.mode not in {"RGB", "L"}:
                    continue
                if level.max_side and max(image.size) > level.max_side:
                    image.thumbnail((level.max_side, level.max_side), Image.Resampling.LANCZOS)
                buffer = io.BytesIO()
                image.save(buffer, "JPEG", quality=level.jpeg_quality, optimize=True)
                data = buffer.getvalue()
                if len(data) >= len(raw.read_raw_bytes()):
                    continue
                raw.write(data, filter=Name.DCTDecode)
                raw.Width, raw.Height = image.size
                raw.ColorSpace = Name.DeviceRGB if image.mode == "RGB" else Name.DeviceGray
                raw.BitsPerComponent = 8
                for key_name in ("/DecodeParms", "/Decode"):
                    if key_name in raw:
                        del raw[key_name]
                changed += 1
            except Exception:  # unusual image encodings are left as they are
                logger.debug("image_skipped", exc_info=True)
    return changed


def optimize(source: Path, target: Path, level: Level | None) -> None:
    with pikepdf.open(source) as pdf:
        if level is not None:
            recompress_images(pdf, level)
        pdf.remove_unreferenced_resources()
        pdf.save(
            target,
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
        )


class CompressProcessor(Processor[CompressOptions]):
    slug = "compress-pdf"
    options_model = CompressOptions

    def process(self, inputs: list[Path], options: CompressOptions, workdir: Path) -> list[Path]:
        source = inputs[0]
        pages = len(open_pdf(source).pages)  # clear errors for encrypted/broken input
        level = LEVELS[options.level]
        original_size = source.stat().st_size
        out = workdir / "compressed.pdf"

        if shutil.which("gs"):
            stage = workdir / "gs.pdf"
            ghostscript(source, stage, level, workdir)
            optimize(stage, out, None)
            method = "ghostscript"
        else:
            optimize(source, out, level)
            method = "pikepdf"

        validate_output(out, "application/pdf", expected_pages=pages)
        new_size = out.stat().st_size
        if new_size >= original_size:
            shutil.copyfile(source, out)
            write_summary(
                workdir,
                "This PDF is already well compressed, so we kept the original file.",
                {"Size": _human(original_size)},
            )
        else:
            saved = round((1 - new_size / original_size) * 100)
            write_summary(
                workdir,
                f"Your PDF is {saved}% smaller.",
                {"Before": _human(original_size), "After": _human(new_size), "Saved": f"{saved}%"},
            )
        logger.info("compressed", extra={"method": method, "before": original_size, "after": new_size})
        return [out]
