"""Draw on PDF pages with ReportLab, in the page's *displayed* coordinates.

Callers draw as if the page were upright as the user sees it (rotation
applied, origin bottom-left in points). The layer is mapped back onto the
page's own coordinate space, so rotated pages come out right.
"""

from __future__ import annotations

import base64
import binascii
import io
from collections.abc import Callable, Iterable
from pathlib import Path

from pypdf import PageObject, PdfReader, PdfWriter
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from app.core.errors import AppError
from app.processors.pdf_common import display_to_page

FONT_FILE = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
Draw = Callable[[Canvas, float, float, int], None]


def sans_font() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    if FONT_FILE.is_file():
        if "FPSans" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("FPSans", str(FONT_FILE)))
        return "FPSans"
    return "Helvetica"


def font_for(name: str) -> str:
    return {"serif": "Times-Roman", "mono": "Courier"}.get(name) or sans_font()


def display_size(page: PageObject) -> tuple[float, float]:
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    return (w, h) if page.rotation % 180 == 0 else (h, w)


def color(hex_value: str, alpha: float = 1.0) -> HexColor:
    c = HexColor(hex_value)
    c.alpha = alpha
    return c


def decode_image(data_url: str) -> ImageReader:
    """data:image/png;base64,... → ReportLab image (PNG/JPEG only)."""
    header, _, payload = data_url.partition(",")
    if not header.startswith(("data:image/png;base64", "data:image/jpeg;base64")):
        raise AppError("Images must be PNG or JPG.", code="invalid_image", status_code=422)
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        raise AppError("The image couldn't be read.", code="invalid_image", status_code=422) from None
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
    except Exception:
        raise AppError("The image couldn't be read.", code="invalid_image", status_code=422) from None
    return ImageReader(io.BytesIO(raw))


def stamp(writer: PdfWriter, pages: Iterable[int], draw: Draw) -> None:
    """Call ``draw(canvas, width, height, index)`` per page and merge the result."""
    for index in pages:
        page = writer.pages[index]
        width, height = display_size(page)
        buffer = io.BytesIO()
        canvas = Canvas(buffer, pagesize=(width, height))
        draw(canvas, width, height, index)
        canvas.showPage()
        canvas.save()
        layer = PdfReader(io.BytesIO(buffer.getvalue())).pages[0]
        page.merge_transformed_page(layer, display_to_page(page, width, height, width, height))
