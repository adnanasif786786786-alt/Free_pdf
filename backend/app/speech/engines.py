"""Text-to-speech engines found on this server.

- Piper (neural, natural-sounding): binary ``piper`` (or ``PIPER_BIN``) plus voice models
  (``*.onnx`` with ``*.onnx.json``) in ``PIPER_VOICES_DIR``. Each voice has its own licence.
- eSpeak NG (robotic but small, ~100 languages incl. Urdu): binary ``espeak-ng``.

Voice ids: ``piper:<model file stem>`` or ``espeak:<language>``.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.errors import AppError
from app.security.subprocess_runner import run_binary

# Languages offered with eSpeak NG (it has more; these are the ones people ask for here).
ESPEAK_LANGS = {"en": "English", "ur": "Urdu", "hi": "Hindi", "ar": "Arabic", "bn": "Bengali", "fa": "Persian",
                "es": "Spanish", "fr": "French", "de": "German", "tr": "Turkish"}
LANG_NAMES = {**ESPEAK_LANGS, "zh": "Chinese", "ru": "Russian", "pt": "Portuguese", "it": "Italian"}


@dataclass(frozen=True)
class Voice:
    id: str
    engine: str  # "piper" | "espeak"
    language: str  # e.g. "ur", "en"
    label: str
    model: Path | None = None


def piper_bin() -> str | None:
    configured = os.environ.get("PIPER_BIN")
    if configured:
        return configured if shutil.which(configured) else None
    return shutil.which("piper")


def piper_voices(directory: Path | None = None) -> list[Voice]:
    folder = directory or Path(os.environ.get("PIPER_VOICES_DIR", "/opt/piper-voices"))
    if piper_bin() is None or not folder.is_dir():
        return []
    voices = []
    for model in sorted(folder.glob("*.onnx")):
        config = model.with_suffix(".onnx.json")
        if not config.is_file():
            continue
        try:
            data = json.loads(config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        code = str((data.get("language") or {}).get("code") or model.stem.split("-")[0])
        lang = code.split("_")[0].lower()
        quality = str((data.get("audio") or {}).get("quality") or "")
        name = model.stem.split("-")[1] if "-" in model.stem else model.stem
        label = f"{LANG_NAMES.get(lang, code)} · {name.replace('_', ' ').title()} (natural{', ' + quality if quality else ''})"
        voices.append(Voice(f"piper:{model.stem}", "piper", lang, label, model))
    return voices


def parse_espeak_voices(listing: str) -> set[str]:
    """Language codes from `espeak-ng --voices` output."""
    codes = set()
    for line in listing.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2:
            codes.add(parts[1].lower())
    return codes


def espeak_voices() -> list[Voice]:
    if shutil.which("espeak-ng") is None:
        return []
    try:
        listing = run_binary(["espeak-ng", "--voices"], workdir=Path(tempfile.gettempdir()), timeout_seconds=15).stdout
    except AppError:
        return []
    have = parse_espeak_voices(listing)
    return [Voice(f"espeak:{code}", "espeak", code, f"{name} (basic, robotic)")
            for code, name in ESPEAK_LANGS.items() if code in have]


@lru_cache
def installed_voices() -> tuple[Voice, ...]:
    """Natural voices first, then basic ones; English before other languages."""
    voices = piper_voices() + espeak_voices()
    voices.sort(key=lambda v: (v.engine != "piper", v.language != "en", v.label))
    return tuple(voices)


def find_voice(voice_id: str) -> Voice:
    for voice in installed_voices():
        if voice.id == voice_id:
            return voice
    raise AppError("That voice isn't installed on this server. Pick another voice.", code="invalid_options",
                   status_code=422)


def synthesize(voice: Voice, text: str, wav: Path, *, speed: float, workdir: Path) -> None:
    """Speak ``text`` into a WAV file."""
    if voice.engine == "piper":
        binary = piper_bin()
        if binary is None or voice.model is None:
            raise AppError("The speech engine isn't installed on this server.", code="engine_unavailable", status_code=503)
        run_binary([binary, "--model", str(voice.model), "--output_file", str(wav),
                    "--length_scale", f"{1 / speed:.3f}", "--sentence_silence", "0.25"],
                   workdir=workdir, timeout_seconds=300, input_text=text, memory_mb=4096)
    else:
        run_binary(["espeak-ng", "-v", voice.language, "-s", str(int(165 * speed)), "-w", str(wav), "--stdin"],
                   workdir=workdir, timeout_seconds=300, input_text=text)
    if not wav.is_file() or wav.stat().st_size < 100:
        raise AppError("The speech engine didn't produce any audio.", code="conversion_failed", status_code=500)
