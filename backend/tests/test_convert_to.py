from __future__ import annotations

import http.server
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

from app.core.errors import AppError
from app.processors.convert_to import (
    CsvToPdfProcessor,
    ExcelToPdfProcessor,
    HtmlToPdfProcessor,
    ImageToPdfProcessor,
    PowerpointToPdfProcessor,
    TextToPdfProcessor,
    WordToPdfProcessor,
)
from app.registry.options import (
    CsvToPdfOptions,
    HtmlToPdfOptions,
    ImageToPdfOptions,
    OfficeToPdfOptions,
    TextToPdfOptions,
)
from app.security.ssrf import BlockedUrlError, check_public_url
from tests.fixtures.generate import make_jpeg, make_png
from tests.fixtures.office import make_docx, make_html, make_pptx, make_xlsx
from tests.pdf_assertions import assert_valid_pdf, sizes, texts

needs_soffice = pytest.mark.skipif(shutil.which("soffice") is None, reason="untested - needs LibreOffice")
CHROME = os.environ.get("CHROMIUM_PATH") or shutil.which("google-chrome") or shutil.which("chromium")
needs_chrome = pytest.mark.skipif(CHROME is None, reason="untested - needs Chromium")


@pytest.fixture
def work(tmp_path: Path) -> Path:
    d = tmp_path / "work"
    d.mkdir()
    return d


def all_text(path: Path) -> str:
    return " ".join(texts(path))


# -- Office ---------------------------------------------------------------------------
@needs_soffice
def test_word_to_pdf(tmp_path: Path, work: Path) -> None:
    [out] = WordToPdfProcessor().process([make_docx(tmp_path / "r.docx")], OfficeToPdfOptions(), work)
    text = all_text(out)
    for expected in ("Quarterly Report", "Revenue grew", "North", "1200"):
        assert expected in text
    assert_valid_pdf(out)
    assert not (work / "lo-profile").resolve().is_relative_to(Path.home())  # per-job profile


@needs_soffice
def test_excel_to_pdf(tmp_path: Path, work: Path) -> None:
    [out] = ExcelToPdfProcessor().process([make_xlsx(tmp_path / "b.xlsx")], OfficeToPdfOptions(), work)
    assert "Paper" in all_text(out) and "12.5" in all_text(out)


@needs_soffice
def test_powerpoint_to_pdf_one_page_per_slide(tmp_path: Path, work: Path) -> None:
    [out] = PowerpointToPdfProcessor().process([make_pptx(tmp_path / "s.pptx", 3)], OfficeToPdfOptions(), work)
    assert len(PdfReader(out).pages) == 3
    assert "Slide title 2" in all_text(out)


@needs_soffice
def test_corrupt_office_file_fails_clearly(tmp_path: Path, work: Path) -> None:
    bad = tmp_path / "bad.docx"
    bad.write_bytes(b"PK\x03\x04 not really a docx")
    with pytest.raises(AppError):
        WordToPdfProcessor().process([bad], OfficeToPdfOptions(), work)


# -- Images -----------------------------------------------------------------------------
def test_images_to_pdf_order_and_lossless_jpeg(tmp_path: Path, work: Path) -> None:
    jpg = make_jpeg(tmp_path / "a.jpg", 300, 200)
    png = make_png(tmp_path / "b.png", 100, 400)
    [out] = ImageToPdfProcessor().process([jpg, png], ImageToPdfOptions(), work)
    assert sizes(out) == [(300, 200), (75, 300)]  # JPEG says 72 dpi, PNG has none (96); order kept
    assert jpg.read_bytes() in out.read_bytes()  # JPEG embedded byte-for-byte
    assert_valid_pdf(out)


def test_exif_orientation_applied(tmp_path: Path, work: Path) -> None:
    sideways = make_jpeg(tmp_path / "s.jpg", 300, 200, exif_orientation=6)  # rotate 90° to view
    [out] = ImageToPdfProcessor().process([sideways], ImageToPdfOptions(), work)
    (w, h), = sizes(out)
    assert h > w  # displayed upright (portrait)


def test_transparent_png_and_a4_margins(tmp_path: Path, work: Path) -> None:
    clear = make_png(tmp_path / "t.png", 400, 300, alpha=True)
    [out] = ImageToPdfProcessor().process(
        [clear], ImageToPdfOptions(page_size="a4", orientation="auto", margin_mm=10), work
    )
    assert sizes(out) == [(842, 595)]  # landscape image → landscape A4
    [out2] = ImageToPdfProcessor().process(
        [clear], ImageToPdfOptions(page_size="letter", margin_mm=0), work / ".." / "work"
    )
    assert sizes(out2)[0] in {(612, 792), (792, 612)}


# -- HTML ---------------------------------------------------------------------------------
@pytest.fixture
def chrome_env(monkeypatch: pytest.MonkeyPatch) -> None:
    if CHROME:
        monkeypatch.setenv("CHROMIUM_PATH", CHROME)


def pixel(pdf: Path, workdir: Path, x: int, y: int) -> tuple[int, int, int]:
    subprocess.run(["pdftoppm", "-r", "72", "-f", "1", "-l", "1", "-png", "-singlefile", str(pdf), str(workdir / "shot")], check=True)  # noqa: S607
    with Image.open(workdir / "shot.png") as image:
        return image.convert("RGB").getpixel((x, y))  # type: ignore[return-value]


@needs_chrome
def test_html_to_pdf_keeps_css_and_image(tmp_path: Path, work: Path, chrome_env: None) -> None:
    page = make_html(tmp_path / "p.html")
    [out] = HtmlToPdfProcessor().process([page], HtmlToPdfOptions(margin_mm=0), work)
    assert "Styled banner" in all_text(out) and "Hello from HTML" in all_text(out)
    r, g, b = pixel(out, tmp_path, 100, 40)  # inside the red banner
    assert r > 200 and g < 60 and b < 60, (r, g, b)
    r, g, b = pixel(out, tmp_path, 60, 260)  # inside the blue image
    assert b > 200 and r < 60, (r, g, b)


@needs_chrome
def test_html_footer_page_numbers(tmp_path: Path, work: Path, chrome_env: None) -> None:
    [out] = HtmlToPdfProcessor().process(
        [make_html(tmp_path / "p.html")], HtmlToPdfOptions(footer="Page {page} of {pages}"), work
    )
    assert "Page 1 of 1" in all_text(out)


class _CountingHandler(http.server.BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self) -> None:
        type(self).hits += 1
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args: object) -> None:
        pass


@needs_chrome
def test_uploaded_html_cannot_reach_internal_network(tmp_path: Path, work: Path, chrome_env: None) -> None:
    server = http.server.HTTPServer(("127.0.0.1", 0), _CountingHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    page = make_html(tmp_path / "p.html", extra=f'<img src="http://127.0.0.1:{port}/secret"><script>fetch("http://127.0.0.1:{port}/x")</script>')
    try:
        HtmlToPdfProcessor().process([page], HtmlToPdfOptions(), work)
    finally:
        server.shutdown()
    assert _CountingHandler.hits == 0


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://localhost:8000/api", "http://169.254.169.254/latest/meta-data",
    "http://10.0.0.5/", "http://[::1]/", "file:///etc/passwd", "ftp://example.com/",
    "http://user:pw@example.com/", "http://0.0.0.0/", "http://printer.local/",
])
def test_ssrf_blocklist(url: str) -> None:
    with pytest.raises(BlockedUrlError):
        check_public_url(url)


def test_ssrf_allows_public_ip_literal() -> None:
    assert check_public_url("https://93.184.216.34/page", resolve=False)


def test_url_mode_blocks_private_address(work: Path) -> None:
    with pytest.raises(BlockedUrlError):
        HtmlToPdfProcessor().process([], HtmlToPdfOptions(url="http://127.0.0.1:9/"), work)


def test_html_needs_file_or_url(work: Path) -> None:
    with pytest.raises(AppError) as info:
        HtmlToPdfProcessor().process([], HtmlToPdfOptions(), work)
    assert info.value.code == "no_files"


# -- Text & CSV ----------------------------------------------------------------------------
def test_txt_to_pdf_unicode_and_wrapping(tmp_path: Path, work: Path) -> None:
    src = tmp_path / "notes.txt"
    src.write_text("Héllo wörld — ünïcode\n\n" + ("long line " * 60) + "\n" + "\n".join(f"line {i}" for i in range(200)))
    [out] = TextToPdfProcessor().process([src], TextToPdfOptions(), work)
    text = all_text(out)
    assert "Héllo wörld" in text and "line 199" in text
    assert len(PdfReader(out).pages) >= 3
    assert_valid_pdf(out)


def test_csv_to_pdf_paginated_table(tmp_path: Path, work: Path) -> None:
    src = tmp_path / "data.csv"
    src.write_text("name;amount\n" + "\n".join(f"row {i};{i * 10}" for i in range(300)))
    [out] = CsvToPdfProcessor().process([src], CsvToPdfOptions(), work)
    reader = PdfReader(out)
    assert len(reader.pages) > 1
    assert "row 299" in all_text(out)
    assert "name" in reader.pages[1].extract_text()  # header repeated on page 2


def test_csv_works_after_another_tool_registered_the_font(tmp_path: Path, work: Path) -> None:
    """Regression: overlay.sans_font() registered only the regular face, then CSV's bold header crashed."""
    from app.processors.overlay import sans_font

    sans_font()
    test_csv_to_pdf_paginated_table(tmp_path, work)
