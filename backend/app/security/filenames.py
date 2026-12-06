"""Make user-supplied file names safe for display and Content-Disposition.

Original names are never used as paths on disk (storage uses UUIDs); this
only cleans them for showing back to the user and for download names.
"""

from __future__ import annotations

import re
import unicodedata

MAX_NAME_LENGTH = 120
_FALLBACK = "file"
_UNSAFE_CHARS = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]')
_WHITESPACE = re.compile(r"\s+")
_WINDOWS_RESERVED = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\..*)?$", re.IGNORECASE)


def sanitize_filename(name: str, *, fallback: str = _FALLBACK) -> str:
    # Keep only the last path component, whichever separator the client used.
    base = re.split(r"[\\/]", name)[-1]
    base = unicodedata.normalize("NFC", base)
    base = _UNSAFE_CHARS.sub("_", base)
    base = _WHITESPACE.sub(" ", base).strip(" .")
    if not base or set(base) <= {"_", "."}:
        return fallback
    if _WINDOWS_RESERVED.match(base):
        base = f"_{base}"
    if len(base) > MAX_NAME_LENGTH:
        stem, dot, ext = base.rpartition(".")
        if dot and 0 < len(ext) <= 10:
            base = f"{stem[: MAX_NAME_LENGTH - len(ext) - 1]}.{ext}"
        else:
            base = base[:MAX_NAME_LENGTH]
    return base


def safe_extension(name: str) -> str:
    """Lower-case extension (with dot) if short and alphanumeric, else ''."""
    _, dot, ext = sanitize_filename(name).rpartition(".")
    if dot and ext.isalnum() and len(ext) <= 10:
        return f".{ext.lower()}"
    return ""
