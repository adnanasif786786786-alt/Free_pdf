"""PDF to Audio: read the text aloud with an installed speech engine, as one MP3."""

from __future__ import annotations

import os
import wave
from pathlib import Path

from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.processors.pdf_common import open_pdf
from app.registry.options import PdfToAudioOptions
from app.security.subprocess_runner import run_binary
from app.services.output_validation import validate_output
from app.services.page_ranges import parse_page_ranges
from app.speech.engines import Voice, find_voice, installed_voices, synthesize
from app.speech.text import chunks, mostly_arabic_script, readable, strip_running_lines


def _max_chars() -> int:
    try:
        return int(os.environ.get("TTS_MAX_CHARS", "150000"))
    except ValueError:
        return 150_000


def pick_voice(choice: str, text: str) -> Voice:
    voices = installed_voices()
    if not voices:
        raise AppError("No speech engine is installed on this server, so this tool can't make audio right now.",
                       code="engine_unavailable", status_code=503)
    if choice != "auto":
        return find_voice(choice)
    wanted = ("ur", "ar", "fa") if mostly_arabic_script(text) else ("en",)
    for lang in wanted:
        for voice in voices:  # natural voices come first
            if voice.language == lang:
                return voice
    raise AppError("No installed voice speaks this document's language. Pick a voice yourself.",
                   code="invalid_options", status_code=422)


def _duration(wavs: list[Path]) -> float:
    total = 0.0
    for path in wavs:
        with wave.open(str(path)) as w:
            total += w.getnframes() / float(w.getframerate())
    return total


def _clock(seconds: float) -> str:
    m, s = divmod(round(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class PdfToAudioProcessor(Processor[PdfToAudioOptions]):
    slug = "pdf-to-audio"
    options_model = PdfToAudioOptions

    def process(self, inputs: list[Path], options: PdfToAudioOptions, workdir: Path) -> list[Path]:
        reader = open_pdf(inputs[0])
        selected = parse_page_ranges(options.pages, len(reader.pages))
        pages = [(reader.pages[i].extract_text() or "") for i in selected]
        text = readable("\n\n".join(strip_running_lines(pages)))
        if len(text) < 2:
            raise AppError("These pages have no readable text (they may be scans). Run OCR PDF first.",
                           code="no_text", status_code=422)
        if len(text) > _max_chars():
            raise AppError(f"That's too much text for one audio file ({len(text):,} characters). "
                           "Pick fewer pages.", code="too_large", status_code=413)
        voice = pick_voice(options.voice, text)
        pieces = chunks(text)
        speed = float(options.speed)
        wavs: list[Path] = []
        for n, piece in enumerate(pieces):
            report_progress(0.05 + 0.85 * n / len(pieces), f"Reading part {n + 1} of {len(pieces)}")
            wav = workdir / f"part-{n:05d}.wav"
            synthesize(voice, piece, wav, speed=speed, workdir=workdir)
            wavs.append(wav)
        report_progress(0.92, "Making the MP3")
        listing = workdir / "parts.txt"
        listing.write_text("".join(f"file '{w.name}'\n" for w in wavs), encoding="utf-8")
        out = workdir / "audio.mp3"
        run_binary(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                    "-i", listing.name, "-ac", "1", "-ar", "22050", "-codec:a", "libmp3lame", "-b:a", "64k",
                    out.name], workdir=workdir, timeout_seconds=600)
        validate_output(out, "audio/mpeg")
        seconds = _duration(wavs)
        for w in wavs:
            w.unlink(missing_ok=True)
        listing.unlink(missing_ok=True)
        write_summary(workdir, f"{_clock(seconds)} of audio from {len(selected)} page{'s' if len(selected) != 1 else ''}.",
                      {"Voice": voice.label, "Length": _clock(seconds)})
        return [out]
