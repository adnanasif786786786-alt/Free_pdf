"""Global safety limits against oversized or malicious documents."""

from __future__ import annotations

from PIL import Image

#: Pages accepted in one PDF; bigger files get a clear message instead of
#: tying up a worker for minutes.
MAX_PDF_PAGES = 3000

#: Pillow refuses images above this many pixels (decompression bombs).
#: Pillow only *warns* between 1x and 2x; images.py treats that as an error too.
MAX_IMAGE_PIXELS = 100_000_000

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
