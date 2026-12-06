from __future__ import annotations

import random
from pathlib import Path

import pytest
from PIL import Image, ImageCms

from app.core.errors import AppError
from app.processors.base import read_summary
from app.processors.images import (
    CompressImageProcessor,
    ConvertImageProcessor,
    CropImageProcessor,
    ResizeImageProcessor,
    RotateImageProcessor,
    target_size,
)
from app.registry.options import (
    CompressImageOptions,
    ConvertImageOptions,
    CropBox,
    CropImageOptions,
    ResizeImageOptions,
    RotateImageOptions,
)
from tests.fixtures.generate import make_jpeg, make_png


@pytest.fixture
def work(tmp_path: Path) -> Path:
    d = tmp_path / "work"
    d.mkdir()
    return d


def photo(path: Path, w: int = 800, h: int = 600, fmt: str = "JPEG", icc: bool = False) -> Path:
    rng = random.Random(7)
    image = Image.new("RGB", (w, h))
    image.putdata([(x * 255 // w, y * 255 // h, rng.randrange(256)) for y in range(h) for x in range(w)])
    params: dict[str, object] = {"quality": 95} if fmt == "JPEG" else {}
    if icc:
        params["icc_profile"] = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    exif = Image.Exif()
    exif[0x010F] = "TestCam"  # Make
    image.save(path, fmt, exif=exif, **params)
    return path


def rgb(image: Image.Image, xy: tuple[int, int]) -> tuple[int, int, int]:
    value = image.convert("RGB").getpixel(xy)
    assert isinstance(value, tuple)
    return value[0], value[1], value[2]


def info(path: Path) -> tuple[str, tuple[int, int], str]:
    with Image.open(path) as im:
        return im.format or "", im.size, im.mode


# -- Convert ----------------------------------------------------------------------------
@pytest.mark.parametrize(("fmt", "pil"), [("jpg", "JPEG"), ("png", "PNG"), ("webp", "WEBP")])
def test_convert_formats(tmp_path: Path, work: Path, fmt: str, pil: str) -> None:
    [out] = ConvertImageProcessor().process([photo(tmp_path / "a.jpg", 120, 80)], ConvertImageOptions(format=fmt), work)
    assert info(out)[:2] == (pil, (120, 80))
    assert out.suffix == f".{fmt}"


def test_png_transparency_kept_for_webp_and_flattened_for_jpg(tmp_path: Path, work: Path) -> None:
    clear = make_png(tmp_path / "t.png", 50, 40, alpha=True)
    [webp] = ConvertImageProcessor().process([clear], ConvertImageOptions(format="webp"), work)
    assert info(webp)[2] == "RGBA"
    w2 = work / "j"
    w2.mkdir()
    [jpg] = ConvertImageProcessor().process([clear], ConvertImageOptions(format="jpg", background="#ff0000"), w2)
    with Image.open(jpg) as im:
        assert im.mode == "RGB"
        r, g, b = rgb(im, (45, 35))  # transparent corner → red background blend
        assert r > 120 and b < 120


def test_exif_rotation_applied_and_metadata_choice(tmp_path: Path, work: Path) -> None:
    sideways = make_jpeg(tmp_path / "s.jpg", 300, 200, exif_orientation=6)
    [kept] = ConvertImageProcessor().process([sideways], ConvertImageOptions(format="png"), work)
    with Image.open(kept) as im:
        assert im.size == (200, 300)  # upright
        assert im.getexif().get(0x0112, 1) == 1
    w2 = work / "s"
    w2.mkdir()
    cam = photo(tmp_path / "cam.jpg", 64, 64, icc=True)
    [stripped] = ConvertImageProcessor().process([cam], ConvertImageOptions(format="jpg", strip_metadata=True), w2)
    with Image.open(stripped) as im:
        assert 0x010F not in im.getexif()
        assert im.info.get("icc_profile")  # color profile always kept


# -- Compress ---------------------------------------------------------------------------
def test_quality_changes_file_size(tmp_path: Path, work: Path) -> None:
    src = photo(tmp_path / "p.jpg")
    sizes = []
    for q in (90, 40):
        d = work / str(q)
        d.mkdir()
        [out] = CompressImageProcessor().process([src], CompressImageOptions(quality=q), d)
        sizes.append(out.stat().st_size)
        assert info(out)[:2] == ("JPEG", (800, 600))
    assert sizes[1] < sizes[0] < src.stat().st_size


def test_target_size(tmp_path: Path, work: Path) -> None:
    src = photo(tmp_path / "p.jpg")
    [out] = CompressImageProcessor().process([src], CompressImageOptions(target_kb=60), work)
    assert out.stat().st_size <= 60 * 1024
    summary = read_summary(work)
    assert summary is not None and "smaller" in str(summary["message"])


def test_compress_never_grows(tmp_path: Path, work: Path) -> None:
    tiny = make_png(tmp_path / "t.png", 8, 8)
    [out] = CompressImageProcessor().process([tiny], CompressImageOptions(), work)
    assert out.stat().st_size <= tiny.stat().st_size


# -- Resize -------------------------------------------------------------------------------
@pytest.mark.parametrize(("opts", "expected"), [
    (dict(width=400), (400, 300)),
    (dict(height=150), (200, 150)),
    (dict(width=400, height=400), (400, 300)),           # fits inside, keeps aspect
    (dict(width=400, height=400, keep_aspect=False), (400, 400)),
    (dict(width=1600), (800, 600)),                      # no upscaling by default
    (dict(width=1600, allow_upscale=True), (1600, 1200)),
    (dict(mode="percent", percent=25), (200, 150)),
])
def test_resize_sizes(opts: dict[str, object], expected: tuple[int, int]) -> None:
    assert target_size(800, 600, ResizeImageOptions(**{"width": 0, **opts})) == expected


def test_resize_batch_keeps_format_and_aspect(tmp_path: Path, work: Path) -> None:
    a, b = photo(tmp_path / "a.jpg"), make_png(tmp_path / "b.png", 400, 100, alpha=True)
    outs = ResizeImageProcessor().process([a, b], ResizeImageOptions(width=200), work)
    assert [info(o) for o in outs] == [("JPEG", (200, 150), "RGB"), ("PNG", (200, 50), "RGBA")]


def test_resize_needs_a_size() -> None:
    with pytest.raises(AppError):
        target_size(10, 10, ResizeImageOptions(width=0, height=0))


# -- Crop -------------------------------------------------------------------------------------
def test_crop_free_box(tmp_path: Path, work: Path) -> None:
    [out] = CropImageProcessor().process(
        [photo(tmp_path / "a.jpg")], CropImageOptions(box=CropBox(x=0.25, y=0.5, width=0.5, height=0.5)), work
    )
    assert info(out)[1] == (400, 300)


@pytest.mark.parametrize(("ratio", "size"), [("1:1", (600, 600)), ("16:9", (800, 450)), ("4:3", (800, 600))])
def test_crop_presets(tmp_path: Path, work: Path, ratio: str, size: tuple[int, int]) -> None:
    [out] = CropImageProcessor().process([photo(tmp_path / "a.jpg")], CropImageOptions(ratio=ratio), work)
    assert info(out)[1] == size


# -- Rotate / flip ------------------------------------------------------------------------------
def test_rotate_and_flip(tmp_path: Path, work: Path) -> None:
    src = make_png(tmp_path / "r.png", 60, 40)  # orange block in the top-left
    [out] = RotateImageProcessor().process([src], RotateImageOptions(angle=90), work)
    with Image.open(out) as im:
        assert im.size == (40, 60)
        assert rgb(im, (35, 5))[0] > 200  # top-left moved to top-right
    w2 = work / "f"
    w2.mkdir()
    [flipped] = RotateImageProcessor().process([src], RotateImageOptions(angle=0, flip="horizontal"), w2)
    with Image.open(flipped) as im:
        assert rgb(im, (55, 5))[0] > 200


def test_rotate_nothing_is_refused(tmp_path: Path, work: Path) -> None:
    with pytest.raises(AppError):
        RotateImageProcessor().process([make_png(tmp_path / "r.png")], RotateImageOptions(angle=0), work)


def test_decompression_bomb_refused(tmp_path: Path, work: Path) -> None:
    bomb = tmp_path / "bomb.png"
    Image.new("1", (12000, 12000)).save(bomb)  # 144 MP, tiny file
    with pytest.raises(AppError) as info_:
        ConvertImageProcessor().process([bomb], ConvertImageOptions(format="png"), work)
    assert info_.value.code == "image_too_large"
