from __future__ import annotations

import base64
import io
import shutil
from pathlib import Path

import pdfplumber
import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter

from app.core.errors import AppError
from app.processors.base import read_summary
from app.processors.compare import CompareProcessor
from app.processors.edit import EditPdfProcessor, SignPdfProcessor
from app.processors.marks import (
    CropPdfProcessor,
    HeaderFooterProcessor,
    InsertPagesProcessor,
    PageNumberProcessor,
    WatermarkProcessor,
)
from app.processors.security import (
    FillFormProcessor,
    ProtectProcessor,
    RedactProcessor,
    UnlockProcessor,
    form_fields,
)
from app.registry.options import (
    BoxObject,
    CompareOptions,
    CropBox,
    CropPdfOptions,
    EditPdfOptions,
    FillFormOptions,
    HeaderFooterOptions,
    InsertPagesOptions,
    PageNumberOptions,
    PathObject,
    ProtectOptions,
    RedactOptions,
    SignPdfOptions,
    TextBoxArea,
    TextObject,
    UnlockOptions,
    WatermarkOptions,
)
from tests.fixtures.generate import make_form_pdf, make_pdf
from tests.pdf_assertions import assert_valid_pdf, sizes, texts

needs_render = pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="untested - needs pdftoppm")


@pytest.fixture
def work(tmp_path: Path) -> Path:
    d = tmp_path / "work"
    d.mkdir()
    return d


def word_box(path: Path, word: str, page: int = 0) -> tuple[float, float, float, float]:
    with pdfplumber.open(path) as pdf:
        p = pdf.pages[page]
        for w in p.extract_words():
            if w["text"] == word:
                return w["x0"] / p.width, w["top"] / p.height, w["x1"] / p.width, w["bottom"] / p.height
    raise AssertionError(f"{word!r} not found")


def png_data_url(color: tuple[int, int, int] = (0, 0, 255)) -> str:
    buffer = io.BytesIO()
    Image.new("RGB", (20, 10), color).save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


# -- Editor ------------------------------------------------------------------------------
def test_edit_text_lands_at_coordinates(tmp_path: Path, work: Path) -> None:
    src = make_pdf(tmp_path / "a.pdf", 2)
    opts = EditPdfOptions(objects=[TextObject(type="text", page=2, x=0.5, y=0.25, text="Hello-edit", size=20)])
    [out] = EditPdfProcessor().process([src], opts, work)
    x0, top, _, _ = word_box(out, "Hello-edit", page=1)
    assert abs(x0 - 0.5) < 0.01 and abs(top - 0.25) < 0.02
    assert "Hello-edit" not in texts(out)[0]
    assert_valid_pdf(out)


def test_edit_on_rotated_page_uses_displayed_coordinates(tmp_path: Path, work: Path) -> None:
    src = make_pdf(tmp_path / "a.pdf", 1)
    w = PdfWriter(clone_from=src)
    w.pages[0].rotate(90)
    w.write(tmp_path / "rot.pdf")
    opts = EditPdfOptions(objects=[TextObject(type="text", page=1, x=0.1, y=0.1, text="Corner")])
    [out] = EditPdfProcessor().process([tmp_path / "rot.pdf"], opts, work)
    # Render both as displayed; the changed pixels must sit at the displayed top-left.
    import subprocess

    from PIL import ImageChops

    for name, pdf in (("before", tmp_path / "rot.pdf"), ("after", out)):
        subprocess.run(["pdftoppm", "-r", "50", "-png", "-singlefile", str(pdf), str(tmp_path / name)], check=True)  # noqa: S603, S607
    with Image.open(tmp_path / "before.png") as a, Image.open(tmp_path / "after.png") as b:
        assert b.width > b.height  # displayed landscape
        bbox = ImageChops.difference(a.convert("L"), b.convert("L")).getbbox()
        assert bbox is not None
        assert bbox[0] / b.width < 0.2 and bbox[1] / b.height < 0.2


def test_shapes_image_path_and_highlight(tmp_path: Path, work: Path) -> None:
    src = make_pdf(tmp_path / "a.pdf", 1)
    objects = [
        BoxObject(type="rect", page=1, x=0.1, y=0.5, width=0.2, height=0.1, color="#ff0000"),
        BoxObject(type="ellipse", page=1, x=0.4, y=0.5, width=0.2, height=0.1, fill="#00ff00"),
        BoxObject(type="highlight", page=1, x=0.1, y=0.07, width=0.3, height=0.04, color="#ffff00"),
        BoxObject(type="image", page=1, x=0.6, y=0.7, width=0.2, height=0.1, data=png_data_url()),
        PathObject(type="path", page=1, points=[(0.1, 0.9), (0.3, 0.95), (0.5, 0.9)]),
    ]
    [out] = EditPdfProcessor().process([src], EditPdfOptions(objects=objects), work)
    with pdfplumber.open(out) as pdf:
        page = pdf.pages[0]
        assert len(page.images) == 1
        img = page.images[0]
        assert abs(img["x0"] / page.width - 0.6) < 0.01
        assert len(page.rects) >= 2 and page.curves
    assert texts(out) == ["Page 1"]  # original text untouched


def test_edit_rejects_bad_page_and_bad_image(tmp_path: Path, work: Path) -> None:
    src = make_pdf(tmp_path / "a.pdf", 1)
    with pytest.raises(AppError):
        EditPdfProcessor().process([src], EditPdfOptions(objects=[TextObject(type="text", page=3, x=0, y=0, text="x")]), work)
    bad = BoxObject(type="image", page=1, x=0, y=0, width=0.1, height=0.1, data="data:image/gif;base64,R0lG")
    with pytest.raises(AppError):
        EditPdfProcessor().process([src], EditPdfOptions(objects=[bad]), work)


def test_sign_places_signature_image(tmp_path: Path, work: Path) -> None:
    sig = BoxObject(type="image", page=1, x=0.6, y=0.8, width=0.25, height=0.08, data=png_data_url((0, 0, 0)))
    [out] = SignPdfProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], SignPdfOptions(objects=[sig]), work)
    with pdfplumber.open(out) as pdf:
        assert len(pdf.pages[0].images) == 1


# -- Marks --------------------------------------------------------------------------------
def test_watermark_text_on_chosen_pages(tmp_path: Path, work: Path) -> None:
    [out] = WatermarkProcessor().process([make_pdf(tmp_path / "a.pdf", 3)], WatermarkOptions(text="DRAFT", pages="1,3"), work)
    t = texts(out)
    assert "DRAFT" in t[0] and "DRAFT" not in t[1] and "DRAFT" in t[2]


def test_watermark_image(tmp_path: Path, work: Path) -> None:
    [out] = WatermarkProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], WatermarkOptions(kind="image", image=png_data_url()), work)
    with pdfplumber.open(out) as pdf:
        assert len(pdf.pages[0].images) == 1


def test_page_numbers_format_start_and_position(tmp_path: Path, work: Path) -> None:
    src = make_pdf(tmp_path / "a.pdf", 3)
    [out] = PageNumberProcessor().process([src], PageNumberOptions(format="Page {n} of {total}", start=5, position="bottom-right"), work)
    assert [t.split("\n")[-1] for t in texts(out)] == ["Page 5 of 7", "Page 6 of 7", "Page 7 of 7"]
    x0, top, _, _ = word_box(out, "5")
    assert x0 > 0.8 and top > 0.9


def test_header_footer_tokens(tmp_path: Path, work: Path) -> None:
    src = make_pdf(tmp_path / "a.pdf", 2)
    [out] = HeaderFooterProcessor().process([src], HeaderFooterOptions(header="Acme Corp", footer="{page}/{pages}"), work)
    t = texts(out)
    assert "Acme Corp" in t[0] and "1/2" in t[0] and "2/2" in t[1]


def test_crop_pdf(tmp_path: Path, work: Path) -> None:
    src = make_pdf(tmp_path / "a.pdf", 2)
    [out] = CropPdfProcessor().process([src], CropPdfOptions(box=CropBox(x=0.1, y=0, width=0.5, height=0.5), pages="1"), work)
    (w1, h1), (w2, h2) = sizes(out)
    assert (w1, h1) == (round(595.276 * 0.5), round(841.89 * 0.5))
    assert (w2, h2) == (595, 842)
    assert "Page 1" in texts(out)[0]  # top-left kept


def test_insert_pages(tmp_path: Path, work: Path) -> None:
    main, extra = make_pdf(tmp_path / "m.pdf", 3), make_pdf(tmp_path / "e.pdf", 2, text_prefix="Extra")
    [out] = InsertPagesProcessor().process([main, extra], InsertPagesOptions(after=1), work)
    assert texts(out) == ["Page 1", "Extra 1", "Extra 2", "Page 2", "Page 3"]
    with pytest.raises(AppError):
        InsertPagesProcessor().process([main, extra], InsertPagesOptions(after=9), work)


# -- Forms -------------------------------------------------------------------------------------
def test_fill_form_values_saved(tmp_path: Path, work: Path) -> None:
    form = make_form_pdf(tmp_path / "f.pdf", "")
    assert set(form_fields(form)) == {"name", "agree"}
    [out] = FillFormProcessor().process([form], FillFormOptions(values={"name": "Grace Hopper", "agree": False}), work)
    fields = PdfReader(out).get_fields() or {}
    assert fields["name"]["/V"] == "Grace Hopper"
    assert fields["agree"]["/V"] == "/Off"


def test_fill_form_flatten(tmp_path: Path, work: Path) -> None:
    form = make_form_pdf(tmp_path / "f.pdf", "")
    [out] = FillFormProcessor().process([form], FillFormOptions(values={"name": "Ada"}, flatten=True), work)
    reader = PdfReader(out)
    assert not reader.get_fields()
    assert "Ada" in reader.pages[0].extract_text()


def test_fill_form_errors(tmp_path: Path, work: Path) -> None:
    with pytest.raises(AppError):
        FillFormProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], FillFormOptions(values={"x": "1"}), work)
    with pytest.raises(AppError):
        FillFormProcessor().process([make_form_pdf(tmp_path / "f.pdf")], FillFormOptions(values={"nope": "1"}), work)


# -- Protect / Unlock ------------------------------------------------------------------------
def test_protect_needs_password_and_opens_with_it(tmp_path: Path, work: Path) -> None:
    [out] = ProtectProcessor().process([make_pdf(tmp_path / "a.pdf", 2)], ProtectOptions(password="open-sesame"), work)
    reader = PdfReader(out)
    assert reader.is_encrypted
    with pytest.raises(Exception):
        reader.pages[0].extract_text()
    assert PdfReader(out).decrypt("wrong") == 0
    good = PdfReader(out)
    assert good.decrypt("open-sesame") != 0
    assert good.pages[1].extract_text().strip() == "Page 2"
    assert b"/AESV3" in out.read_bytes()  # AES-256


def test_protect_rejects_short_password(tmp_path: Path, work: Path) -> None:
    with pytest.raises(AppError):
        ProtectProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], ProtectOptions(password="abc"), work)


def test_unlock_roundtrip_and_wrong_password(tmp_path: Path, work: Path) -> None:
    p = work / "p"
    p.mkdir()
    [locked] = ProtectProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], ProtectOptions(password="pw1234"), p)
    with pytest.raises(AppError) as info:
        UnlockProcessor().process([locked], UnlockOptions(password="nope"), work)
    assert info.value.code == "wrong_password"
    [out] = UnlockProcessor().process([locked], UnlockOptions(password="pw1234"), work)
    assert not PdfReader(out).is_encrypted and texts(out) == ["Page 1"]


# -- Redact -------------------------------------------------------------------------------------
@needs_render
def test_redacted_text_cannot_be_extracted(tmp_path: Path, work: Path) -> None:
    src = tmp_path / "secret.pdf"
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(src))
    c.drawString(72, 760, "Customer: Jane Roe")
    c.drawString(72, 740, "Email: jane.roe@example.com")
    c.drawString(72, 720, "Card: 4111 1111 1111 1111")
    c.showPage()
    c.drawString(72, 760, "Page two is public")
    c.showPage()
    c.save()
    opts = RedactOptions(search="Jane Roe", preset="emails",
                         areas=[TextBoxArea(page=1, x=0.0, y=0.0, width=1.0, height=0.02)])
    [out] = RedactProcessor().process([src], opts, work)
    raw = out.read_bytes()
    text = " ".join(texts(out))
    for secret in ("Jane Roe", "jane.roe@example.com"):
        assert secret not in text
        assert secret.encode() not in raw
    assert "Page two is public" in text  # other pages keep their text
    assert len(PdfReader(out).pages) == 2
    assert_valid_pdf(out)
    summary = read_summary(work)
    assert summary is not None and "Removed" in str(summary["message"])


def test_redact_needs_something(tmp_path: Path, work: Path) -> None:
    with pytest.raises(AppError):
        RedactProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], RedactOptions(), work)


def test_redact_bad_regex(tmp_path: Path, work: Path) -> None:
    with pytest.raises(AppError):
        RedactProcessor().process([make_pdf(tmp_path / "a.pdf", 1)], RedactOptions(search="([", regex=True), work)


# -- Compare -------------------------------------------------------------------------------------
@needs_render
def test_compare_finds_changed_page(tmp_path: Path, work: Path) -> None:
    old = make_pdf(tmp_path / "old.pdf", 3)
    new_writer = PdfWriter(clone_from=old)
    from reportlab.pdfgen import canvas

    stamp = tmp_path / "stamp.pdf"
    c = canvas.Canvas(str(stamp))
    c.drawString(300, 400, "NEW PARAGRAPH")
    c.save()
    new_writer.pages[1].merge_page(PdfReader(stamp).pages[0])
    new_writer.write(tmp_path / "new.pdf")
    [out] = CompareProcessor().process([old, tmp_path / "new.pdf"], CompareOptions(method="pixels"), work)
    summary = read_summary(work)
    assert summary is not None and "1 of 3 pages" in str(summary["message"]) and "pages 2" in str(summary["message"])
    report = " ".join(texts(out))
    assert "+NEW PARAGRAPH" in report.replace(" ", "") or "NEW PARAGRAPH" in report


def test_unlock_damaged_file_is_explained(tmp_path: Path, work: Path) -> None:
    """Regression found by the tool × fixture matrix."""
    from tests.fixtures.generate import make_corrupted_pdf

    with pytest.raises(AppError) as info:
        UnlockProcessor().process([make_corrupted_pdf(tmp_path / "bad.pdf")], UnlockOptions(password="x"), work)
    assert info.value.code == "pdf_unreadable"
