"""Tesseract languages installed on this machine (cached)."""

from __future__ import annotations

import shutil
import subprocess
from functools import lru_cache

LABELS = {
    "eng": "English", "ara": "Arabic", "chi_sim": "Chinese (Simplified)",
    "chi_tra": "Chinese (Traditional)", "deu": "German", "fra": "French", "heb": "Hebrew",
    "hin": "Hindi", "ind": "Indonesian", "ita": "Italian", "jpn": "Japanese",
    "kor": "Korean", "nld": "Dutch", "pol": "Polish", "por": "Portuguese",
    "rus": "Russian", "spa": "Spanish", "tha": "Thai", "tur": "Turkish",
    "urd": "Urdu", "vie": "Vietnamese", "ben": "Bengali", "fas": "Persian",
}


@lru_cache
def installed_languages() -> list[str]:
    """Language codes from `tesseract --list-langs`, English first. Empty if missing."""
    if shutil.which("tesseract") is None:
        return ["eng"]
    result = subprocess.run(  # noqa: S603, S607 - fixed argument list
        ["tesseract", "--list-langs"], capture_output=True, text=True, timeout=20, check=False
    )
    codes = [
        line.strip() for line in result.stdout.splitlines()[1:]
        if line.strip() and line.strip() != "osd" and not line.strip().endswith("_vert")
    ]
    codes.sort(key=lambda c: (c != "eng", LABELS.get(c, c)))
    return codes or ["eng"]


def language_labels(codes: list[str]) -> dict[str, str]:
    return {code: LABELS.get(code, code) for code in codes}
