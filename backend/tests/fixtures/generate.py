"""Generate test fixtures on the fly (nothing large is committed).

Usable from tests (import the functions) or the CLI:
    python -m tests.fixtures.generate tests/fixtures/generated
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4, LETTER, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

PageSize = tuple[float, float]


def make_pdf(
    path: Path,
    pages: int = 3,
    *,
    sizes: list[PageSize] | None = None,
    with_image: bool = False,
    text_prefix: str = "Page",
) -> Path:
    """Text PDF: page N says '<text_prefix> N'. Optional mixed sizes and an image."""
    sizes = sizes or [A4]
    doc = canvas.Canvas(str(path), pagesize=sizes[0])
    doc.setTitle("Fixture document")
    doc.setAuthor("FREE PDF tests")
    for index in range(pages):
        size = sizes[index % len(sizes)]
        doc.setPageSize(size)
        doc.setFont("Helvetica", 24)
        doc.drawString(72, size[1] - 100, f"{text_prefix} {index + 1}")
        if with_image:
            doc.drawImage(ImageReader(make_png_bytes(400, 300)), 72, 200, width=200, height=150)
        doc.showPage()
    doc.save()
    return path


def make_photo_pdf(path: Path, pages: int = 2, size: int = 1600) -> Path:
    """Text plus a large photo-like image per page (compressible)."""
    import random

    rng = random.Random(42)
    doc = canvas.Canvas(str(path), pagesize=A4)
    for index in range(pages):
        image = Image.new("RGB", (size, size))
        pixels = image.load()
        assert pixels is not None
        for y in range(0, size, 4):
            for x in range(0, size, 4):
                c = (x * 255 // size, y * 255 // size, rng.randrange(256))
                for dy in range(4):
                    for dx in range(4):
                        pixels[x + dx, y + dy] = c
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        buffer.seek(0)
        doc.setFont("Helvetica", 18)
        doc.drawString(72, A4[1] - 72, f"Photo page {index + 1}")
        doc.drawImage(ImageReader(buffer), 72, 150, width=450, height=450)
        doc.showPage()
    doc.save()
    return path


FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def make_scanned_pdf(path: Path, lines: list[str], *, pages: int = 1, rotate_image: int = 0) -> Path:
    """'Scanned' PDF: each page is only an image of text (no text layer).

    ``rotate_image`` turns the scan (e.g. 90 = page scanned sideways).
    """
    from PIL import ImageFont

    font: ImageFont.FreeTypeFont | ImageFont.ImageFont
    try:
        font = ImageFont.truetype(FONT_PATH, 48)
    except OSError:
        font = ImageFont.load_default(size=48)
    doc = canvas.Canvas(str(path), pagesize=A4)
    for number in range(pages):
        image = Image.new("L", (2480, 3508), 255)  # A4 at 300 dpi
        draw = ImageDraw.Draw(image)
        for row, line in enumerate(lines):
            draw.text((200, 300 + row * 110), f"{line} {number + 1}" if pages > 1 else line, fill=0, font=font)
        if rotate_image:
            image = image.rotate(rotate_image, expand=True)
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        buffer.seek(0)
        width, height = (A4 if image.width < image.height else (A4[1], A4[0]))
        doc.setPageSize((width, height))
        doc.drawImage(ImageReader(buffer), 0, 0, width=width, height=height)
        doc.showPage()
    doc.save()
    return path


def make_form_pdf(path: Path, value: str = "Ada Lovelace") -> Path:
    doc = canvas.Canvas(str(path), pagesize=A4)
    doc.drawString(72, 760, "Name:")
    doc.acroForm.textfield(name="name", value=value, x=130, y=748, width=300, height=24,
                           borderStyle="inset", forceBorder=True)
    doc.acroForm.checkbox(name="agree", x=72, y=700, size=18, checked=True)
    doc.showPage()
    doc.save()
    return path


def make_fonts_pdf(path: Path) -> Path:
    """Several fonts, including a Unicode TTF (accents, Greek, Cyrillic)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    doc = canvas.Canvas(str(path), pagesize=A4)
    lines = [("Helvetica", "Helvetica sample"), ("Times-Roman", "Times sample"), ("Courier", "Courier sample")]
    for row, (font, text) in enumerate(lines):
        doc.setFont(font, 16)
        doc.drawString(72, 760 - row * 30, text)
    if Path(FONT_PATH).is_file():
        pdfmetrics.registerFont(TTFont("FixtureSans", FONT_PATH))
        doc.setFont("FixtureSans", 16)
        doc.drawString(72, 660, "Unicode: café, Ωμέγα, Привет")
    doc.showPage()
    doc.save()
    return path


def make_multicolumn_pdf(path: Path) -> Path:
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph

    doc = BaseDocTemplate(str(path), pagesize=A4)
    width = (doc.width - 20) / 2
    frames = [Frame(doc.leftMargin, doc.bottomMargin, width, doc.height),
              Frame(doc.leftMargin + width + 20, doc.bottomMargin, width, doc.height)]
    doc.addPageTemplates([PageTemplate(frames=frames)])
    body = getSampleStyleSheet()["BodyText"]
    doc.build([Paragraph(f"Column paragraph {i}: " + "lorem ipsum dolor sit amet " * 8, body) for i in range(40)])
    return path


def make_encrypted_pdf(path: Path, password: str = "fixture-pw") -> Path:
    from pypdf import PdfWriter

    source = make_pdf(path.with_suffix(".plain.pdf"), 2)
    writer = PdfWriter(clone_from=source)
    writer.encrypt(password, algorithm="AES-256")
    writer.write(path)
    source.unlink()
    return path


def make_corrupted_pdf(path: Path) -> Path:
    data = make_pdf(path.with_suffix(".ok.pdf"), 3).read_bytes()
    path.with_suffix(".ok.pdf").unlink()
    path.write_bytes(data[: int(len(data) * 0.6)])  # cut mid-file: no xref, no trailer
    return path


def make_large_pdf(path: Path, pages: int = 220, image_kb: int = 450) -> Path:
    """~100 MB, 200+ pages: each page has text and an incompressible photo-like JPEG."""
    import os

    side = int((image_kb * 1024 / 1.1) ** 0.5 / 1.2) or 64
    doc = canvas.Canvas(str(path), pagesize=A4)
    for index in range(pages):
        noise = Image.frombytes("RGB", (side, side), os.urandom(side * side * 3))
        buffer = io.BytesIO()
        noise.save(buffer, "JPEG", quality=95)
        buffer.seek(0)
        doc.setFont("Helvetica", 18)
        doc.drawString(72, A4[1] - 72, f"Large page {index + 1}")
        doc.drawImage(ImageReader(buffer), 72, 150, width=450, height=450)
        doc.showPage()
    doc.save()
    return path


def make_png_bytes(width: int = 64, height: int = 48, *, alpha: bool = False) -> io.BytesIO:
    mode = "RGBA" if alpha else "RGB"
    image = Image.new(mode, (width, height), (20, 120, 100, 128) if alpha else (20, 120, 100))
    ImageDraw.Draw(image).rectangle([4, 4, width // 2, height // 2], fill=(240, 160, 60))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    buffer.seek(0)
    return buffer


def make_png(path: Path, width: int = 64, height: int = 48, *, alpha: bool = False) -> Path:
    path.write_bytes(make_png_bytes(width, height, alpha=alpha).getvalue())
    return path


def make_jpeg(path: Path, width: int = 64, height: int = 48, *, exif_orientation: int | None = None) -> Path:
    image = Image.new("RGB", (width, height), (200, 60, 60))
    ImageDraw.Draw(image).rectangle([0, 0, width // 3, height // 3], fill=(10, 10, 200))
    exif = Image.Exif()
    if exif_orientation:
        exif[0x0112] = exif_orientation
    image.save(path, "JPEG", quality=90, exif=exif)
    return path


def make_docx_like_zip(path: Path) -> Path:
    """A minimal OOXML container (enough for type detection tests)."""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<w:document/>")
    return path


def main(out_dir: str) -> None:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    make_pdf(target / "three-pages.pdf")
    make_pdf(target / "mixed-sizes.pdf", 4, sizes=[A4, LETTER, landscape(A4)], with_image=True)
    make_png(target / "image.png")
    make_jpeg(target / "photo.jpg", exif_orientation=6)
    print(f"Fixtures written to {target}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures/generated")
