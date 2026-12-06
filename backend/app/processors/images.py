"""Image tools (Pillow): convert, compress, resize, crop, rotate/flip.

Shared rules:
- EXIF orientation is applied first, so every tool works on the upright image.
- Color (ICC) profiles are kept. Other EXIF data is kept unless the user asks
  to remove it; the orientation tag is reset because pixels are now upright.
- Transparency is kept for PNG/WebP. JPG has none, so transparent areas are
  filled with a background color (white by default).
- Every input gives one output; several outputs download as one ZIP.
"""

from __future__ import annotations

import io
import math
import warnings
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.registry.options import (
    CompressImageOptions,
    ConvertImageOptions,
    CropImageOptions,
    ResizeImageOptions,
    RotateImageOptions,
)
from app.services.output_validation import validate_output

from app.security import limits as _limits  # noqa: F401  (sets Image.MAX_IMAGE_PIXELS)

FORMATS = {"jpg": ("JPEG", ".jpg", "image/jpeg"), "png": ("PNG", ".png", "image/png"),
           "webp": ("WEBP", ".webp", "image/webp")}
PIL_TO_KEY = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "MPO": "jpg"}
ORIENTATION = 0x0112


@dataclass
class Loaded:
    image: Image.Image
    key: str  # jpg / png / webp (source format)
    icc: bytes | None
    exif: Image.Exif


def _register_heif() -> None:
    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except ImportError:
        pass


_register_heif()


def load(path: Path, name: str = "This image") -> Loaded:
    try:
        with warnings.catch_warnings():
            # Pillow only warns between 1x and 2x the limit; treat it as an error.
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            opened = Image.open(path)
        with opened:
            fmt = opened.format or ""
            icc = opened.info.get("icc_profile")
            exif = opened.getexif()
            image = ImageOps.exif_transpose(opened)
            image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise AppError(f"{name} is too large (over 100 megapixels).", code="image_too_large") from None
    except (OSError, ValueError, SyntaxError) as error:
        raise AppError(f"{name} couldn't be read. It may be damaged.", code="image_unreadable") from error
    if ORIENTATION in exif:
        exif[ORIENTATION] = 1
    return Loaded(image, PIL_TO_KEY.get(fmt, "png" if fmt == "HEIF" else "jpg"), icc, exif)


def flatten(image: Image.Image, background: str = "#ffffff") -> Image.Image:
    if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, background)
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        return canvas
    return image if image.mode in {"RGB", "L"} else image.convert("RGB")


def encode(
    loaded: Loaded,
    image: Image.Image,
    key: str,
    *,
    quality: int = 95,
    strip: bool = False,
    background: str = "#ffffff",
) -> bytes:
    fmt, _, _ = FORMATS[key]
    params: dict[str, object] = {}
    if loaded.icc:
        params["icc_profile"] = loaded.icc
    if not strip and len(loaded.exif):
        params["exif"] = loaded.exif.tobytes()
    if key == "jpg":
        image = flatten(image, background)
        params.update(quality=quality, optimize=True, progressive=True)
    elif key == "webp":
        if image.mode not in {"RGB", "RGBA", "L", "LA"}:
            image = image.convert("RGBA" if "transparency" in image.info else "RGB")
        params.update(quality=quality, method=6)
        if quality >= 100:
            params["lossless"] = True
    else:
        params.update(optimize=True)
    buffer = io.BytesIO()
    image.save(buffer, fmt, **params)
    return buffer.getvalue()


def write(workdir: Path, index: int, total: int, name: str, key: str, data: bytes) -> Path:
    _, ext, mime = FORMATS[key]
    out = workdir / (f"{name}{ext}" if total == 1 else f"{name}-{index + 1}{ext}")
    out.write_bytes(data)
    validate_output(out, mime)
    return out


class ConvertImageProcessor(Processor[ConvertImageOptions]):
    slug = "convert-image"
    options_model = ConvertImageOptions

    def process(self, inputs: list[Path], options: ConvertImageOptions, workdir: Path) -> list[Path]:
        outputs = []
        quality = options.quality if options.format == "jpg" else 90 if options.format == "webp" else 95
        for i, path in enumerate(inputs):
            report_progress(i / len(inputs), f"Converting image {i + 1}")
            loaded = load(path)
            data = encode(loaded, loaded.image, options.format, quality=quality,
                          strip=options.strip_metadata, background=options.background)
            outputs.append(write(workdir, i, len(inputs), "converted", options.format, data))
        return outputs


def _compress_to_target(loaded: Loaded, key: str, target: int, strip: bool) -> tuple[bytes, int]:
    """Highest quality whose size fits ``target`` bytes (binary search)."""
    low, high, best = 5, 95, None
    while low <= high:
        mid = (low + high) // 2
        data = encode(loaded, loaded.image, key, quality=mid, strip=strip)
        if len(data) <= target:
            best, low = (data, mid), mid + 1
        else:
            high = mid - 1
    if best is None:
        data = encode(loaded, loaded.image, key, quality=5, strip=strip)
        return data, 5
    return best


class CompressImageProcessor(Processor[CompressImageOptions]):
    slug = "compress-image"
    options_model = CompressImageOptions

    def process(self, inputs: list[Path], options: CompressImageOptions, workdir: Path) -> list[Path]:
        outputs, before, after, missed = [], 0, 0, 0
        for i, path in enumerate(inputs):
            report_progress(i / len(inputs), f"Compressing image {i + 1}")
            loaded = load(path)
            original = path.read_bytes()
            key = loaded.key
            if key == "png":
                # PNG is lossless: reduce to a 256-color palette when quality < 100.
                image = loaded.image
                if options.quality < 100:
                    image = image.convert("RGBA").quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
                data = encode(loaded, image, "png", strip=options.strip_metadata)
            elif options.target_kb:
                data, _ = _compress_to_target(loaded, key, options.target_kb * 1024, options.strip_metadata)
                if len(data) > options.target_kb * 1024:
                    missed += 1
            else:
                data = encode(loaded, loaded.image, key, quality=options.quality, strip=options.strip_metadata)
            if len(data) >= len(original):
                data = original  # never return a bigger file
            before += len(original)
            after += len(data)
            outputs.append(write(workdir, i, len(inputs), "compressed", key, data))
        saved = max(0, round((1 - after / before) * 100)) if before else 0
        message = f"Images are {saved}% smaller." if saved else "These images were already well compressed; we kept the originals."
        if missed:
            message += f" {missed} image{'s' if missed != 1 else ''} couldn't reach the target size even at the lowest quality."
        write_summary(workdir, message, {"Before": _kb(before), "After": _kb(after)})
        return outputs


def _kb(size: int) -> str:
    return f"{size / 1024 / 1024:.1f} MB" if size >= 1024 * 1024 else f"{max(1, round(size / 1024))} KB"


def target_size(w: int, h: int, options: ResizeImageOptions) -> tuple[int, int]:
    if options.mode == "percent":
        new_w, new_h = round(w * options.percent / 100), round(h * options.percent / 100)
    else:
        tw, th = options.width, options.height
        if not tw and not th:
            raise AppError("Enter a width or a height.", code="invalid_size", status_code=422)
        if options.keep_aspect:
            scale = min(tw / w if tw else math.inf, th / h if th else math.inf)
            new_w, new_h = round(w * scale), round(h * scale)
        else:
            new_w, new_h = tw or w, th or h
    if not options.allow_upscale and (new_w > w or new_h > h):
        factor = min(w / new_w, h / new_h, 1)
        new_w, new_h = round(new_w * factor), round(new_h * factor)
    return max(1, new_w), max(1, new_h)


class ResizeImageProcessor(Processor[ResizeImageOptions]):
    slug = "resize-image"
    options_model = ResizeImageOptions

    def process(self, inputs: list[Path], options: ResizeImageOptions, workdir: Path) -> list[Path]:
        outputs, kept = [], 0
        for i, path in enumerate(inputs):
            loaded = load(path)
            size = target_size(*loaded.image.size, options)
            if size == loaded.image.size:
                kept += 1
            image = loaded.image.resize(size, Image.Resampling.LANCZOS) if size != loaded.image.size else loaded.image
            data = encode(loaded, image, loaded.key, quality=92, strip=options.strip_metadata)
            outputs.append(write(workdir, i, len(inputs), "resized", loaded.key, data))
        if kept:
            write_summary(workdir, f"{kept} image{'s were' if kept != 1 else ' was'} already that size or smaller, "
                                   "so they were not enlarged.")
        return outputs


RATIOS = {"1:1": 1.0, "4:3": 4 / 3, "16:9": 16 / 9}


def crop_rect(w: int, h: int, options: CropImageOptions) -> tuple[int, int, int, int]:
    box = options.box
    left, top = box.x * w, box.y * h
    cw, ch = min(box.width * w, w - left), min(box.height * h, h - top)
    if options.ratio != "free":
        ratio = RATIOS[options.ratio]
        cx, cy = left + cw / 2, top + ch / 2
        if cw / ch > ratio:
            cw = ch * ratio
        else:
            ch = cw / ratio
        left, top = cx - cw / 2, cy - ch / 2
    rect = (round(left), round(top), round(left + cw), round(top + ch))
    if rect[2] - rect[0] < 1 or rect[3] - rect[1] < 1:
        raise AppError("The crop area is too small.", code="invalid_crop", status_code=422)
    return rect


class CropImageProcessor(Processor[CropImageOptions]):
    slug = "crop-image"
    options_model = CropImageOptions

    def process(self, inputs: list[Path], options: CropImageOptions, workdir: Path) -> list[Path]:
        outputs = []
        for i, path in enumerate(inputs):
            loaded = load(path)
            image = loaded.image.crop(crop_rect(*loaded.image.size, options))
            data = encode(loaded, image, loaded.key, quality=95, strip=options.strip_metadata)
            outputs.append(write(workdir, i, len(inputs), "cropped", loaded.key, data))
        return outputs


class RotateImageProcessor(Processor[RotateImageOptions]):
    slug = "rotate-image"
    options_model = RotateImageOptions

    def process(self, inputs: list[Path], options: RotateImageOptions, workdir: Path) -> list[Path]:
        if options.angle == 0 and options.flip == "none":
            raise AppError("Choose a rotation or a flip.", code="nothing_to_do", status_code=422)
        outputs = []
        for i, path in enumerate(inputs):
            loaded = load(path)
            image = loaded.image
            if options.angle:
                image = image.rotate(-options.angle, expand=True)  # Pillow rotates counter-clockwise
            if options.flip == "horizontal":
                image = ImageOps.mirror(image)
            elif options.flip == "vertical":
                image = ImageOps.flip(image)
            data = encode(loaded, image, loaded.key, quality=95, strip=options.strip_metadata)
            outputs.append(write(workdir, i, len(inputs), "rotated", loaded.key, data))
        return outputs
