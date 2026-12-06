"""Download helpers: Content-Disposition headers and ZIP bundles."""

from __future__ import annotations

import zipfile
from pathlib import Path
from urllib.parse import quote

from app.security.filenames import sanitize_filename


def content_disposition(filename: str) -> str:
    """``attachment`` header with an ASCII fallback and a UTF-8 ``filename*``."""
    safe = sanitize_filename(filename, fallback="download")
    ascii_name = safe.encode("ascii", "replace").decode("ascii").replace("?", "_")
    ascii_name = ascii_name.replace('"', "_").replace("\\", "_")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe, safe='')}"


def unique_names(names: list[str]) -> list[str]:
    """Make display names unique inside a ZIP: a.pdf, a (2).pdf, ..."""
    seen: dict[str, int] = {}
    result: list[str] = []
    for name in names:
        base = sanitize_filename(name, fallback="file")
        key = base.lower()
        if key in seen:
            seen[key] += 1
            stem, dot, ext = base.rpartition(".")
            base = f"{stem} ({seen[key]}).{ext}" if dot and stem else f"{base} ({seen[key]})"
        else:
            seen[key] = 1
        result.append(base)
    return result


def build_zip(files: list[tuple[Path, str]], destination: Path) -> Path:
    """Write ``(path, display_name)`` pairs into one ZIP at ``destination``."""
    names = unique_names([name for _, name in files])
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for (path, _), name in zip(files, names, strict=True):
            archive.write(path, arcname=name)
    return destination
