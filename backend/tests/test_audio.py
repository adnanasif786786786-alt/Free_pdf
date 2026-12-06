"""PDF to Audio (v2). No real speech engine is installed here: a stub `piper` program writes
real WAV files (length follows the text), and real ffmpeg makes the MP3."""

from __future__ import annotations

import json
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from app.core.errors import AppError
from app.processors.audio import PdfToAudioProcessor, pick_voice
from app.processors.base import read_summary
from app.registry.options import PdfToAudioOptions
from app.security import file_types as ft
from app.speech import engines
from app.speech.text import chunks, mostly_arabic_script, readable, strip_running_lines

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")

STUB = '''#!{python}
import sys, wave, struct, math
args = sys.argv[1:]
out = args[args.index("--output_file") + 1]
scale = float(args[args.index("--length_scale") + 1])
model = args[args.index("--model") + 1]
text = sys.stdin.read()
open(out + ".txt", "w").write(model + "\\n" + text)
rate = 16000
frames = int(rate * max(0.2, len(text) * 0.02 * scale))
with wave.open(out, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
    w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(i / 8))) for i in range(frames)))
'''


@pytest.fixture
def piper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    stub = tmp_path / "piper"
    stub.write_text(STUB.format(python=sys.executable))
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    voices = tmp_path / "voices"
    voices.mkdir()
    for name, code in (("en_US-amy-medium", "en_US"), ("ur_PK-fasih-medium", "ur_PK")):
        (voices / f"{name}.onnx").write_bytes(b"model")
        (voices / f"{name}.onnx.json").write_text(json.dumps({"language": {"code": code}, "audio": {"quality": "medium"}}))
    monkeypatch.setenv("PIPER_BIN", str(stub))
    monkeypatch.setenv("PIPER_VOICES_DIR", str(voices))
    monkeypatch.setattr(engines, "espeak_voices", lambda: [])  # only the stub engine, on any machine
    engines.installed_voices.cache_clear()
    yield voices
    engines.installed_voices.cache_clear()


def doc(path: Path, pages: list[list[str]]) -> Path:
    c = Canvas(str(path))
    for lines in pages:
        y = 780
        for line in lines:
            c.drawString(50, y, line)
            y -= 16
        c.showPage()
    c.save()
    return path


def test_text_cleanup() -> None:
    pages = [f"ACME Report\nBody text of page {i}.\nPage {i} of 4" for i in range(1, 5)]
    assert strip_running_lines(pages) == [f"Body text of page {i}." for i in range(1, 5)]
    assert readable("A long sen-\ntence that\nwraps.\n\nNew para.") == "A long sentence that wraps.\n\nNew para."
    parts = chunks("One. Two! Three?\n\n" + "word " * 500, limit=100)
    assert parts[0] == "One. Two! Three?" and all(len(p) <= 100 for p in parts)
    assert mostly_arabic_script("یہ اردو ہے") and not mostly_arabic_script("English text")


def test_espeak_listing_parser() -> None:
    listing = "Pty Language       Age/Gender VoiceName          File\n 5  en-us          --/M      American_English   gmw/en-US\n 5  ur             --/M      Urdu               inc/ur\n"
    assert engines.parse_espeak_voices(listing) == {"en-us", "ur"}


def test_voices_from_piper_folder(piper: Path) -> None:
    voices = engines.installed_voices()
    assert [v.id for v in voices] == ["piper:en_US-amy-medium", "piper:ur_PK-fasih-medium"]
    assert voices[1].language == "ur" and "natural" in voices[1].label and "Urdu" in voices[1].label
    schema = PdfToAudioOptions.model_json_schema()["properties"]["voice"]
    assert schema["enum"] == ["auto", "piper:en_US-amy-medium", "piper:ur_PK-fasih-medium"]


def test_auto_voice_follows_the_script(piper: Path) -> None:
    assert pick_voice("auto", "Hello there").id == "piper:en_US-amy-medium"
    assert pick_voice("auto", "یہ اردو متن ہے").id == "piper:ur_PK-fasih-medium"
    with pytest.raises(AppError):
        pick_voice("piper:missing", "x")


def test_no_engine_is_a_clear_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPER_BIN", str(tmp_path / "no-such-piper"))
    monkeypatch.setattr(engines, "espeak_voices", lambda: [])
    engines.installed_voices.cache_clear()
    try:
        with pytest.raises(AppError) as info:
            PdfToAudioProcessor().process([doc(tmp_path / "a.pdf", [["Hello"]])], PdfToAudioOptions(), tmp_path)
        assert info.value.code == "engine_unavailable"
    finally:
        engines.installed_voices.cache_clear()


@needs_ffmpeg
def test_pdf_to_mp3(tmp_path: Path, piper: Path) -> None:
    pdf = doc(tmp_path / "a.pdf", [["Chapter one.", "The first page is read aloud."], ["Second page."], ["Third page."]])
    work = tmp_path / "w"
    work.mkdir()
    [out] = PdfToAudioProcessor().process([pdf], PdfToAudioOptions(pages="1-2", speed="1.25"), work)
    assert out.name == "audio.mp3" and ft.detect_type(out, out.name) == ft.MP3
    probe = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-i", str(out)], capture_output=True, text=True, check=False)
    assert "Audio: mp3" in probe.stderr and "mono" in probe.stderr
    spoken = "".join(p.read_text() for p in sorted(work.glob("*.txt")) if p.name != "parts.txt")
    assert "en_US-amy-medium.onnx" in spoken and "The first page is read aloud." in spoken
    assert "Third page" not in spoken  # only pages 1-2
    assert not list(work.glob("part-*.wav"))  # temporary audio removed
    summary = read_summary(work)
    assert summary is not None and "of audio from 2 pages" in str(summary["message"])
    assert "Urdu" not in str(summary["details"]["Voice"])


@pytest.mark.usefixtures("piper")
def test_urdu_text_uses_urdu_voice() -> None:
    # pypdf reads Urdu from real PDFs; here the text step is checked through pick_voice + chunks.
    assert pick_voice("auto", "پاکستان ایک خوبصورت ملک ہے۔ یہ دوسرا جملہ ہے۔").language == "ur"
    assert chunks("پہلا جملہ۔ دوسرا جملہ۔", limit=12) == ["پہلا جملہ۔", "دوسرا جملہ۔"]
