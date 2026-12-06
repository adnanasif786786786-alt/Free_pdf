"""Detect a file's real type from its bytes, never from its name.

``detect_type`` returns a MIME type (or None). ``is_accepted`` decides whether
a detected type satisfies a tool's accepted MIME list. Text formats (TXT,
CSV, HTML) have no magic bytes, so for them the content must be valid UTF-8
text and the extension decides which text type it is.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

from app.security.filenames import safe_extension

PDF = "application/pdf"
PNG = "image/png"
JPEG = "image/jpeg"
WEBP = "image/webp"
HEIC = "image/heic"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
OLE = "application/x-ole-storage"  # legacy .doc / .xls / .ppt container
TEXT = "text/plain"
CSV = "text/csv"
HTML = "text/html"
ZIP = "application/zip"
JSON = "application/json"
MP3 = "audio/mpeg"

LEGACY_OFFICE = {
    "application/msword": ".doc",
    "application/vnd.ms-excel": ".xls",
    "application/vnd.ms-powerpoint": ".ppt",
}
_TEXT_TYPES = {TEXT, CSV, HTML, JSON}
_TEXT_EXTENSIONS = {".txt": TEXT, ".text": TEXT, ".csv": CSV, ".html": HTML, ".htm": HTML, ".json": JSON}
_HEAD_BYTES = 8192


def _detect_zip(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except (zipfile.BadZipFile, OSError):
        return ZIP
    if "[Content_Types].xml" in names:
        if any(n.startswith("word/") for n in names):
            return DOCX
        if any(n.startswith("xl/") for n in names):
            return XLSX
        if any(n.startswith("ppt/") for n in names):
            return PPTX
    return ZIP


def _looks_like_text(head: bytes) -> bool:
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as error:
        # A multi-byte character may be cut at the end of the sample.
        if error.start < len(head) - 4:
            return False
    return True


def detect_type(path: Path, filename: str = "") -> str | None:
    with path.open("rb") as handle:
        head = handle.read(_HEAD_BYTES)
    if not head:
        return None
    # PDF readers accept the header anywhere in the first 1 KB.
    if b"%PDF-" in head[:1024]:
        return PDF
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if head.startswith(b"\xff\xd8\xff"):
        return JPEG
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return WEBP
    if head[4:8] == b"ftyp" and head[8:12] in {b"heic", b"heix", b"mif1", b"msf1", b"heis"}:
        return HEIC
    if head.startswith(b"PK\x03\x04"):
        return _detect_zip(path)
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return OLE
    if head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[1] & 0x06):
        return MP3
    if _looks_like_text(head):
        ext = safe_extension(filename)
        if ext in _TEXT_EXTENSIONS:
            return _TEXT_EXTENSIONS[ext]
        lowered = head[:512].lstrip().lower()
        if lowered.startswith((b"<!doctype html", b"<html")):
            return HTML
        return TEXT
    return None


def is_accepted(detected: str | None, accepted: tuple[str, ...], filename: str) -> bool:
    if detected is None:
        return False
    if detected in accepted:
        return True
    if detected == OLE:
        # Legacy Office: the container is the same; trust the extension to pick.
        ext = safe_extension(filename)
        return any(LEGACY_OFFICE.get(mime) == ext for mime in accepted)
    if detected in _TEXT_TYPES:
        # Any accepted text type is fine if the content really is text and the
        # extension matches that type (e.g. a .csv sent to CSV to PDF).
        ext_type = _TEXT_EXTENSIONS.get(safe_extension(filename))
        return ext_type in accepted
    return False
