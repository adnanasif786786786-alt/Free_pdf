"""Create PDF form (new in v2) and radio support in Fill PDF form."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError
from pypdf import PdfReader, PdfWriter

from app.core.errors import AppError
from app.processors.forms import CreateFormProcessor
from app.processors.security import FillFormProcessor, form_fields
from app.registry.options import CreateFormOptions, FillFormOptions
from tests.fixtures.generate import make_pdf

FIELDS = [
    {"kind": "text", "page": 1, "x": 0.1, "y": 0.2, "width": 0.4, "height": 0.05, "name": "Full name", "value": "Ada"},
    {"kind": "checkbox", "page": 1, "x": 0.1, "y": 0.3, "width": 0.04, "height": 0.03, "name": "Agree"},
    {"kind": "radio", "page": 1, "x": 0.1, "y": 0.4, "width": 0.3, "height": 0.12, "name": "Size",
     "options": ["Small", "Medium", "Large"], "value": "Medium"},
    {"kind": "dropdown", "page": 2, "x": 0.1, "y": 0.1, "width": 0.3, "height": 0.05, "name": "City",
     "options": ["Karachi", "Lahore"]},
]


def _create(tmp_path: Path, src: Path, fields: list[dict[str, object]], name: str = "o") -> Path:
    work = tmp_path / name
    work.mkdir()
    [out] = CreateFormProcessor().process([src], CreateFormOptions.model_validate({"fields": fields}), work)
    return out


def _need(path: Path) -> bool:
    # pypdf's BooleanObject(False) is truthy; compare instead.
    return PdfReader(path).trailer["/Root"]["/AcroForm"].get("/NeedAppearances", False) == True  # noqa: E712


def test_creates_every_field_type_and_keeps_content(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 2)
    out = _create(tmp_path, src, FIELDS)
    fields = form_fields(out)
    assert {k: v["type"] for k, v in fields.items()} == {
        "Full name": "text", "Agree": "checkbox", "Size": "radio", "City": "choice"}
    assert fields["Full name"]["value"] == "Ada"
    assert fields["Size"]["states"] == ["Small", "Medium", "Large"]
    assert fields["Size"]["value"] == "/Medium"
    assert fields["City"]["value"] == "Karachi"
    reader = PdfReader(out)
    assert len(reader.pages) == 2
    text = reader.pages[0].extract_text()
    assert "Page 1" in text and "Small" in text and "Large" in text  # page content + radio labels
    assert not _need(out)  # our own appearances are complete


def test_field_positions_follow_the_page(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 1)
    out = _create(tmp_path, src, FIELDS[:1])
    page = PdfReader(out).pages[0]
    [widget] = [a.get_object() for a in page["/Annots"]]
    x0, y0, x1, y1 = (float(v) for v in widget["/Rect"])
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    assert x0 == pytest.approx(0.1 * w, abs=0.5) and x1 == pytest.approx(0.5 * w, abs=0.5)
    assert y1 == pytest.approx(h - 0.2 * h, abs=0.5) and y0 == pytest.approx(h - 0.25 * h, abs=0.5)


def test_rotated_page_rect_stays_on_the_page(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 1)
    writer = PdfWriter(clone_from=src)
    writer.pages[0].rotate(90)
    writer.write(tmp_path / "rot.pdf")
    out = _create(tmp_path, tmp_path / "rot.pdf", FIELDS[:1])
    page = PdfReader(out).pages[0]
    [widget] = [a.get_object() for a in page["/Annots"]]
    x0, y0, x1, y1 = (float(v) for v in widget["/Rect"])
    mb = page.mediabox
    assert float(mb.left) <= x0 < x1 <= float(mb.right) and float(mb.bottom) <= y0 < y1 <= float(mb.top)
    assert int(widget["/MK"]["/R"]) == 90


def test_existing_fields_are_kept_and_names_never_clash(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 2)
    first = _create(tmp_path, src, FIELDS, "a")
    second = _create(tmp_path, first, [FIELDS[0], {**FIELDS[1], "name": "Extra"}], "b")
    names = set(form_fields(second))
    assert names == {"Full name", "Agree", "Size", "City", "Full name_2", "Extra"}


def test_fill_created_form_including_radio(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 2)
    form = _create(tmp_path, src, FIELDS)
    work = tmp_path / "fill"
    work.mkdir()
    values = {"Full name": "Grace", "Agree": True, "Size": "Large", "City": "Lahore"}
    [filled] = FillFormProcessor().process([form], FillFormOptions(values=values), work)
    got = {k: str(v.get("/V")) for k, v in PdfReader(filled).get_fields().items()}
    assert got == {"Full name": "Grace", "Agree": "/Yes", "Size": "/Large", "City": "Lahore"}
    kids = [a.get_object() for a in PdfReader(filled).pages[0]["/Annots"] if "/Parent" in a.get_object()]
    assert [str(k["/AS"]) for k in kids] == ["/Off", "/Off", "/Large"]
    assert not _need(filled)  # Latin text: appearances drawn, checkboxes keep theirs


def test_fill_rejects_unknown_radio_choice(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 2)
    form = _create(tmp_path, src, FIELDS)
    work = tmp_path / "fill"
    work.mkdir()
    with pytest.raises(AppError) as info:
        FillFormProcessor().process([form], FillFormOptions(values={"Size": "Huge"}), work)
    assert info.value.code == "invalid_options"


def test_non_latin_values_ask_the_viewer_to_draw(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 1)
    out = _create(tmp_path, src, [{**FIELDS[0], "value": "عائشہ"}])
    assert _need(out)
    work = tmp_path / "fill"
    work.mkdir()
    form = _create(tmp_path, src, FIELDS[:1], "plain")
    [filled] = FillFormProcessor().process([form], FillFormOptions(values={"Full name": "عائشہ"}), work)
    assert _need(filled)


@pytest.mark.parametrize("bad", [
    {**FIELDS[2], "options": ["Only one"]},
    {**FIELDS[3], "options": []},
    {**FIELDS[0], "name": "a.b"},
    {**FIELDS[0], "name": "   "},
    {**FIELDS[0], "x": 0.9, "width": 0.4},
    {**FIELDS[2], "options": ["Same", "Same"]},
    {**FIELDS[0], "kind": "signature"},
])
def test_bad_field_specs_are_rejected(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        CreateFormOptions.model_validate({"fields": [bad]})


def test_page_out_of_range_and_empty(tmp_path: Path) -> None:
    src = make_pdf(tmp_path / "src.pdf", 1)
    with pytest.raises(AppError) as info:
        _create(tmp_path, src, [{**FIELDS[0], "page": 3}])
    assert info.value.code == "invalid_options"
    with pytest.raises(AppError) as info:
        _create(tmp_path, src, [], "empty")
    assert info.value.code == "nothing_to_do"


@pytest.mark.skipif(shutil.which("pdftoppm") is None, reason="needs pdftoppm")
def test_checked_box_is_visible_when_rendered(tmp_path: Path) -> None:
    from PIL import Image

    src = make_pdf(tmp_path / "src.pdf", 1)
    box = {"kind": "checkbox", "page": 1, "x": 0.5, "y": 0.5, "width": 0.08, "height": 0.06, "name": "C"}
    off = _create(tmp_path, src, [box], "off")
    on = _create(tmp_path, src, [{**box, "value": "yes"}], "on")

    def dark_pixels(pdf: Path) -> int:
        subprocess.run([shutil.which("pdftoppm") or "pdftoppm", "-r", "50", "-png", "-singlefile", str(pdf), str(pdf.with_suffix(""))], check=True)
        img = Image.open(pdf.with_suffix(".png")).convert("L")
        w, h = img.size
        crop = img.crop((int(0.5 * w) + 3, int(0.5 * h) + 3, int(0.58 * w) - 3, int(0.56 * h) - 3))
        return sum(1 for p in crop.tobytes() if p < 100)

    assert dark_pixels(on) > dark_pixels(off) + 5
