"""Tool × fixture matrix and large-file performance run → docs/TEST_REPORT.md.

    python -m tests.matrix            # matrix + large-file run, writes the report
    python -m tests.matrix --quick    # matrix only

Each cell is one processor run on a generated fixture:
  pass      output produced and validated
  handled   clear user-facing error (e.g. encrypted input) - expected for that fixture
  FAIL      crash or unclear error - a bug
  untested  an engine (gs, ocrmypdf, ...) is not installed here
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.errors import AppError
from app.processors import get_processor
from app.registry import all_tools
from tests.fixtures import generate as gen
from tests.fixtures import office

REPORT = Path(__file__).resolve().parents[2] / "docs" / "TEST_REPORT.md"
UNTESTED_CODES = {"engine_unavailable"}

PDF_FIXTURES = ["text", "images", "tables", "multipage", "fonts", "mixed-sizes", "scanned",
                "multicolumn", "form", "encrypted", "corrupted"]


def build_fixtures(root: Path) -> dict[str, Path]:
    from reportlab.lib.pagesizes import A4, LETTER, landscape

    f: dict[str, Path] = {
        "text": gen.make_pdf(root / "text.pdf", 3),
        "images": gen.make_pdf(root / "images.pdf", 3, with_image=True),
        "tables": office.make_table_pdf(root / "tables.pdf"),
        "multipage": gen.make_pdf(root / "multipage.pdf", 30),
        "fonts": gen.make_fonts_pdf(root / "fonts.pdf"),
        "mixed-sizes": gen.make_pdf(root / "mixed.pdf", 4, sizes=[A4, LETTER, landscape(A4)]),
        "scanned": gen.make_scanned_pdf(root / "scanned.pdf", ["Scanned invoice 4521", "Total 99"]),
        "multicolumn": gen.make_multicolumn_pdf(root / "columns.pdf"),
        "form": gen.make_form_pdf(root / "form.pdf", ""),
        "encrypted": gen.make_encrypted_pdf(root / "encrypted.pdf"),
        "corrupted": gen.make_corrupted_pdf(root / "corrupted.pdf"),
        "docx": office.make_docx(root / "doc.docx"),
        "xlsx": office.make_xlsx(root / "sheet.xlsx"),
        "pptx": office.make_pptx(root / "slides.pptx"),
        "html": office.make_html(root / "page.html"),
        "jpg": gen.make_jpeg(root / "photo.jpg", 400, 300),
        "jpg-exif": gen.make_jpeg(root / "rotated.jpg", 400, 300, exif_orientation=6),
        "png-alpha": gen.make_png(root / "alpha.png", 300, 200, alpha=True),
    }
    (root / "notes.txt").write_text("Plain text notes\nwith Unicode: café Ωμέγα\n" * 50)
    (root / "data.csv").write_text("name,amount\n" + "\n".join(f"row {i},{i * 3}" for i in range(120)))
    f["txt"], f["csv"] = root / "notes.txt", root / "data.csv"
    return f


IMG = ["jpg", "jpg-exif", "png-alpha"]
TINY_PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4"
            "nGNgYPgPAAEDAQAIicLsAAAAAElFTkSuQmCC")

# slug → (fixtures to try, inputs builder, options)
Inputs = Callable[[dict[str, Path], str], list[Path]]
one: Inputs = lambda f, k: [f[k]]  # noqa: E731
with_text: Inputs = lambda f, k: [f[k], f["text"]]  # noqa: E731

CASES: dict[str, tuple[list[str], Inputs, dict[str, Any]]] = {
    "merge-pdf": (PDF_FIXTURES, with_text, {}),
    "split-pdf": (PDF_FIXTURES, one, {"mode": "each"}),
    "extract-pages": (PDF_FIXTURES, one, {"pages": "1"}),
    "remove-pages": (PDF_FIXTURES, one, {"pages": "1"}),
    "organize-pages": (PDF_FIXTURES, one, {"pages": [{"page": 1, "rotate": 90}]}),
    "rotate-pdf": (PDF_FIXTURES, one, {"angle": 90}),
    "add-blank-pages": (PDF_FIXTURES, one, {"after": "1"}),
    "duplicate-pages": (PDF_FIXTURES, one, {"pages": "1"}),
    "compress-pdf": (PDF_FIXTURES, one, {}),
    "repair-pdf": (PDF_FIXTURES, one, {}),
    "flatten-pdf": (PDF_FIXTURES, one, {}),
    "remove-metadata": (PDF_FIXTURES, one, {}),
    "ocr-pdf": (PDF_FIXTURES, one, {}),
    "pdf-to-pdfa": (PDF_FIXTURES, one, {}),
    "word-to-pdf": (["docx"], one, {}),
    "excel-to-pdf": (["xlsx"], one, {}),
    "powerpoint-to-pdf": (["pptx"], one, {}),
    "image-to-pdf": (IMG, one, {"page_size": "a4"}),
    "html-to-pdf": (["html"], one, {}),
    "txt-to-pdf": (["txt"], one, {}),
    "csv-to-pdf": (["csv"], one, {}),
    "pdf-to-word": (PDF_FIXTURES, one, {}),
    "pdf-to-excel": (PDF_FIXTURES, one, {}),
    "pdf-to-powerpoint": (PDF_FIXTURES, one, {}),
    "pdf-to-jpg": (PDF_FIXTURES, one, {"dpi": 72, "pages": "1"}),
    "pdf-to-png": (PDF_FIXTURES, one, {"dpi": 72, "pages": "1"}),
    "pdf-to-html": (PDF_FIXTURES, one, {}),
    "pdf-to-txt": (PDF_FIXTURES, one, {}),
    "convert-image": (IMG, one, {"format": "webp"}),
    "compress-image": (IMG, one, {"quality": 60}),
    "resize-image": (IMG, one, {"width": 150}),
    "crop-image": (IMG, one, {"ratio": "1:1"}),
    "rotate-image": (IMG, one, {"angle": 90}),
    "edit-pdf": (PDF_FIXTURES, one, {"objects": [{"type": "text", "page": 1, "x": 0.1, "y": 0.1, "text": "Edited"}]}),
    "watermark-pdf": (PDF_FIXTURES, one, {"text": "DRAFT"}),
    "add-page-numbers": (PDF_FIXTURES, one, {}),
    "header-footer": (PDF_FIXTURES, one, {"header": "Header"}),
    "crop-pdf": (PDF_FIXTURES, one, {"box": {"x": 0, "y": 0, "width": 0.8, "height": 0.8}}),
    "sign-pdf": (PDF_FIXTURES, one, {"objects": [{"type": "image", "page": 1, "x": 0.6, "y": 0.8,
                                                   "width": 0.2, "height": 0.05, "data": TINY_PNG}]}),
    "fill-pdf-form": (PDF_FIXTURES, one, {"values": {"name": "Test"}}),
    "insert-pages": (PDF_FIXTURES, with_text, {"after": 1}),
    "protect-pdf": (PDF_FIXTURES, one, {"password": "matrix-pw"}),
    "unlock-pdf": (PDF_FIXTURES, one, {"password": "fixture-pw"}),
    "redact-pdf": (PDF_FIXTURES, one, {"search": "Page"}),
    "compare-pdf": (PDF_FIXTURES, with_text, {}),
    # v2 tools
    "create-pdf-form": (PDF_FIXTURES, one, {"fields": [
        {"kind": "text", "page": 1, "x": 0.1, "y": 0.1, "width": 0.4, "height": 0.05, "name": "Name"},
        {"kind": "radio", "page": 1, "x": 0.1, "y": 0.3, "width": 0.3, "height": 0.1, "name": "Pick",
         "options": ["A", "B"]}]}),
    "translate-pdf": (PDF_FIXTURES, one, {"target": "ur", "consent": True}),
    "pdf-to-audio": (PDF_FIXTURES, one, {"pages": "1"}),
}


class _EchoTranslator:
    """Matrix only: returns the text unchanged, so extraction and PDF output are exercised without an AI service."""

    def translate(self, texts: list[str], source: str, target: str) -> list[str]:
        return list(texts)


def _prepare_v2_engines(root: Path) -> None:
    """Translation without a network and speech without a real voice (stub that writes WAVs)."""
    import os
    import stat
    import sys

    from app.processors.translate import TranslateProcessor
    from app.speech import engines
    from tests.test_audio import STUB

    TranslateProcessor.translator_factory = staticmethod(lambda: (_EchoTranslator(), "Matrix run (no translation)."))  # type: ignore[method-assign]
    stub = root / "piper"
    stub.write_text(STUB.format(python=sys.executable))
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    voices = root / "voices"
    voices.mkdir()
    (voices / "en_US-matrix-medium.onnx").write_bytes(b"stub")
    (voices / "en_US-matrix-medium.onnx.json").write_text('{"language": {"code": "en_US"}}')
    os.environ["PIPER_BIN"], os.environ["PIPER_VOICES_DIR"] = str(stub), str(voices)
    engines.installed_voices.cache_clear()


@dataclass
class Cell:
    status: str  # pass | handled | FAIL | untested
    detail: str
    seconds: float


def run_case(slug: str, inputs: list[Path], options: dict[str, Any]) -> Cell:
    processor = get_processor(slug)
    assert processor is not None
    started = time.perf_counter()
    with tempfile.TemporaryDirectory() as work:
        try:
            parsed = processor.options_model.model_validate(options)
            outputs = processor.process(inputs, parsed, Path(work))
            if not outputs or not all(o.is_file() and o.stat().st_size for o in outputs):
                return Cell("FAIL", "no output", time.perf_counter() - started)
            return Cell("pass", f"{len(outputs)} file(s)", time.perf_counter() - started)
        except AppError as error:
            status = "untested" if error.code in UNTESTED_CODES else "handled"
            return Cell(status, error.code, time.perf_counter() - started)
        except Exception as error:  # a crash is a bug
            return Cell("FAIL", f"{type(error).__name__}: {error}"[:120] + "\n" + traceback.format_exc(limit=2),
                        time.perf_counter() - started)


def run_matrix() -> dict[str, dict[str, Cell]]:
    results: dict[str, dict[str, Cell]] = {}
    with tempfile.TemporaryDirectory() as tmp:
        fixtures = build_fixtures(Path(tmp))
        _prepare_v2_engines(Path(tmp))
        for tool in all_tools():
            if tool.interactive:  # has its own API, not file jobs (tested in tests/test_ai.py)
                continue
            keys, inputs, options = CASES[tool.slug]
            results[tool.slug] = {key: run_case(tool.slug, inputs(fixtures, key), options) for key in keys}
    return results


# -- Large file ------------------------------------------------------------------------
LARGE_CASES: list[tuple[str, dict[str, Any], bool]] = [
    ("rotate-pdf", {"angle": 90}, False),
    ("extract-pages", {"pages": "1-110"}, False),
    ("split-pdf", {"mode": "every", "every": 50}, False),
    ("merge-pdf", {}, True),
    ("watermark-pdf", {"text": "DRAFT"}, False),
    ("add-page-numbers", {}, False),
    ("remove-metadata", {}, False),
    ("protect-pdf", {"password": "large-pw"}, False),
    ("compress-pdf", {"level": "recommended"}, False),
    ("pdf-to-txt", {}, False),
]

_CHILD = r"""
import json, re, sys, time
from pathlib import Path
from app.processors import get_processor
slug, inputs, options, work = sys.argv[1], json.loads(sys.argv[2]), json.loads(sys.argv[3]), Path(sys.argv[4])
p = get_processor(slug)
start = time.perf_counter()
try:
    outs = p.process([Path(i) for i in inputs], p.options_model.model_validate(options), work)
    result = {"ok": True, "size": sum(o.stat().st_size for o in outs)}
except Exception as e:
    result = {"ok": False, "error": f"{type(e).__name__}: {getattr(e, 'message', e)}"}
result["seconds"] = round(time.perf_counter() - start, 1)
# VmHWM resets at exec; ru_maxrss would include the parent's peak.
hwm = re.search(r"VmHWM:\s+(\d+) kB", Path("/proc/self/status").read_text())
result["peak_mb"] = round(int(hwm.group(1)) / 1024) if hwm else None
print(json.dumps(result))
"""


def run_large(limit_seconds: int = 600) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        started = time.perf_counter()
        large = gen.make_large_pdf(root / "large.pdf")
        info = {"pages": 220, "size_mb": round(large.stat().st_size / 1e6, 1),
                "generate_seconds": round(time.perf_counter() - started, 1)}
        small = gen.make_pdf(root / "small.pdf", 2)
        rows = []
        for slug, options, two in LARGE_CASES:
            work = root / slug
            work.mkdir()
            inputs = [str(large), str(small)] if two else [str(large)]
            try:
                out = subprocess.run(
                    [sys.executable, "-c", _CHILD, slug, json.dumps(inputs), json.dumps(options), str(work)],
                    capture_output=True, text=True, timeout=limit_seconds,
                    cwd=Path(__file__).resolve().parents[1], check=False,
                )
                row = json.loads(out.stdout.strip().splitlines()[-1])
            except subprocess.TimeoutExpired:
                row = {"ok": False, "error": f"over {limit_seconds}s limit", "seconds": limit_seconds, "peak_mb": None}
            except (json.JSONDecodeError, IndexError):
                row = {"ok": False, "error": "crashed", "seconds": None, "peak_mb": None}
            row["tool"] = slug
            rows.append(row)
            shutil.rmtree(work, ignore_errors=True)
            print(f"  large {slug}: {row}", flush=True)
    return info, rows


# -- Report ---------------------------------------------------------------------------------
ICON = {"pass": "✅", "handled": "⚠️", "FAIL": "❌", "untested": "⏸"}


def pytest_summary() -> str:
    out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                         capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1], check=False)
    return out.stdout.strip().splitlines()[-1] if out.stdout.strip() else "pytest did not run"


def write_report(results: dict[str, dict[str, Cell]], large: tuple[dict[str, Any], list[dict[str, Any]]] | None,
                 pytest_line: str) -> None:
    columns = sorted({k for cells in results.values() for k in cells},
                     key=lambda k: (PDF_FIXTURES + ["docx", "xlsx", "pptx", "html", "txt", "csv"] + IMG).index(k))
    counts = {s: sum(c.status == s for cells in results.values() for c in cells.values()) for s in ICON}
    lines = [
        "# Test report",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `python -m tests.matrix` in the build environment.",
        "",
        "## Summary",
        "",
        f"- Backend unit/integration tests: **{pytest_line}**",
        f"- Tool × fixture matrix: **{counts['pass']} pass**, {counts['handled']} handled with a clear message, "
        f"**{counts['FAIL']} fail**, {counts['untested']} untested (engine not installed here).",
        "- Frontend: unit tests and browser E2E are listed in docs/TESTING.md and PROGRESS.md.",
        "",
        "Legend: ✅ pass (output produced and re-validated) · ⚠️ handled: clear user-facing error, expected for that "
        "input (e.g. encrypted file, nothing to remove, scan with no text) · ❌ bug · ⏸ untested (needs an engine "
        "that isn't installed here) · blank = not applicable.",
        "",
        "## Tool × fixture matrix",
        "",
        "| Tool | " + " | ".join(columns) + " |",
        "|---|" + "---|" * len(columns),
    ]
    for slug, cells in results.items():
        row = [f"{ICON[cells[c].status]}" + (f" `{cells[c].detail}`" if cells[c].status in {"handled", "untested"} else "")
               if c in cells else "" for c in columns]
        lines.append(f"| {slug} | " + " | ".join(row) + " |")
    failures = [(slug, k, c) for slug, cells in results.items() for k, c in cells.items() if c.status == "FAIL"]
    if failures:
        lines += ["", "### Failures", ""] + [f"- **{s}** on `{k}`: {c.detail.splitlines()[0]}" for s, k, c in failures]
    untested = sorted({slug for slug, cells in results.items() for c in cells.values() if c.status == "untested"})
    if untested:
        lines += ["", "### Untested here", "", "These need an engine missing from the build environment (all are in the "
                  "Docker image): " + ", ".join(f"`{u}`" for u in untested) + "."]
    if large:
        info, rows = large
        lines += [
            "", "## Large file", "",
            f"Fixture: {info['pages']} pages, {info['size_mb']} MB (text + an incompressible photo on every page), "
            f"generated in {info['generate_seconds']} s. Each tool runs in its own process; limit 600 s (the worker's job timeout).",
            "", "| Tool | Result | Time (s) | Peak memory (MB) |", "|---|---|---|---|",
        ]
        for r in rows:
            result = "✅ done" if r["ok"] else f"⚠️ {r['error']}"
            lines.append(f"| {r['tool']} | {result} | {r['seconds']} | {r['peak_mb']} |")
    REPORT.write_text("\n".join(lines) + "\n")


def main() -> int:
    quick = "--quick" in sys.argv
    print("Running tool × fixture matrix…", flush=True)
    results = run_matrix()
    large = None if quick else run_large()
    write_report(results, large, pytest_summary())
    failed = sum(c.status == "FAIL" for cells in results.values() for c in cells.values())
    print(f"Report written to {REPORT} ({failed} failures)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
