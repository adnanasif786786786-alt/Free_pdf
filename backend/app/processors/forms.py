"""Create PDF form: add real AcroForm fields (text, checkbox, radio group, dropdown).

Existing page content and existing form fields are kept. Positions arrive as
fractions of the displayed page (top-left origin), like the editor.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import cast

from pypdf import PageObject, PdfWriter
from pypdf.generic import (
    ArrayObject,
    BooleanObject,
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    IndirectObject,
    NameObject,
    NumberObject,
    PdfObject,
    TextStringObject,
)
from reportlab.pdfgen.canvas import Canvas

from app.core.errors import AppError
from app.processors.base import Processor, write_summary
from app.processors.overlay import display_size, sans_font, stamp
from app.processors.pdf_common import display_to_page, open_pdf, save_pdf
from app.registry.options import CreateFormOptions, FormFieldSpec
from app.services.output_validation import validate_output

# Field flags (PDF 32000-1, 12.7.4)
FF_MULTILINE = 1 << 12
FF_NO_TOGGLE_TO_OFF = 1 << 14
FF_RADIO = 1 << 15
FF_COMBO = 1 << 17
KAPPA = 0.5523


def _stream(writer: PdfWriter, width: float, height: float, ops: str, fonts: dict[str, str] | None = None) -> IndirectObject:
    stream = DecodedStreamObject()
    stream.set_data(ops.encode("latin-1"))
    stream.update({
        NameObject("/Type"): NameObject("/XObject"),
        NameObject("/Subtype"): NameObject("/Form"),
        NameObject("/BBox"): ArrayObject([FloatObject(0), FloatObject(0), FloatObject(width), FloatObject(height)]),
    })
    if fonts:
        stream[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject(f"/{k}"): _base_font(writer, v) for k, v in fonts.items()})
        })
    return writer._add_object(stream)


def _base_font(writer: PdfWriter, base: str) -> IndirectObject:
    """One font object per writer (cached on the writer itself)."""
    cache: dict[str, IndirectObject] = writer.__dict__.setdefault("_fp_fonts", {})
    if base not in cache:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject(f"/{base}"),
        })
        if base == "Helvetica":
            font[NameObject("/Encoding")] = NameObject("/WinAnsiEncoding")
        cache[base] = writer._add_object(font)
    return cache[base]


def _circle(cx: float, cy: float, r: float) -> str:
    k = KAPPA * r
    return (
        f"{cx + r:.2f} {cy:.2f} m "
        f"{cx + r:.2f} {cy + k:.2f} {cx + k:.2f} {cy + r:.2f} {cx:.2f} {cy + r:.2f} c "
        f"{cx - k:.2f} {cy + r:.2f} {cx - r:.2f} {cy + k:.2f} {cx - r:.2f} {cy:.2f} c "
        f"{cx - r:.2f} {cy - k:.2f} {cx - k:.2f} {cy - r:.2f} {cx:.2f} {cy - r:.2f} c "
        f"{cx + k:.2f} {cy - r:.2f} {cx + r:.2f} {cy - k:.2f} {cx + r:.2f} {cy:.2f} c "
    )


def _border(w: float, h: float) -> str:
    return f"q 1 g 0 0 {w:.2f} {h:.2f} re f 0.55 G 1 w 0.5 0.5 {w - 1:.2f} {h - 1:.2f} re S Q"


def _pdf_text(value: str) -> str | None:
    """Escape for a literal string in Helvetica/WinAnsi; None if it can't be shown with that font."""
    try:
        value.encode("cp1252")
    except UnicodeEncodeError:
        return None
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _text_ap(w: float, h: float, value: str, size: float, multiline: bool) -> str:
    """Border plus the current value (Helvetica). Caller checked the value is showable."""
    ops = [_border(w, h), "/Tx BMC q BT", f"/Helv {size:.1f} Tf 0 g"]
    lines = value.split("\n") if multiline else [value.replace("\n", " ")]
    y = h - size - 2 if multiline else (h - size * 0.7) / 2
    ops.append(f"2 {y:.2f} Td")
    for i, line in enumerate(lines):
        if i:
            ops.append(f"0 {-size * 1.2:.2f} Td")
        ops.append(f"({_pdf_text(line)}) Tj")
    ops.append("ET Q EMC")
    return " ".join(ops)


def _tick(w: float, h: float) -> str:
    """A check mark drawn as a path (no font needed, renders the same everywhere)."""
    s = min(w, h)
    ox, oy = (w - s) / 2, (h - s) / 2
    pts = [(0.22, 0.52), (0.42, 0.28), (0.78, 0.74)]
    path = " ".join(f"{ox + px * s:.2f} {oy + py * s:.2f} {'m' if i == 0 else 'l'}" for i, (px, py) in enumerate(pts))
    return f"{_border(w, h)} q 0 G {max(1.0, s * 0.1):.2f} w 1 J 1 j {path} S Q"


def _state_name(text: str, used: set[str]) -> str:
    base = re.sub(r"[^A-Za-z0-9_.-]+", "_", text).strip("_")[:40] or "Choice"
    name, n = base, 2
    while name in used or name == "Off":
        name, n = f"{base}_{n}", n + 1
    used.add(name)
    return name


def _rect(page: PageObject, spec_box: tuple[float, float, float, float]) -> tuple[ArrayObject, float, float]:
    """Fractions (displayed page, top-left origin) → /Rect in page space, plus the box size in points."""
    x, y, bw, bh = spec_box
    dw, dh = display_size(page)
    t = display_to_page(page, dw, dh, dw, dh)
    left, top = x * dw, dh - y * dh
    right, bottom = left + bw * dw, top - bh * dh
    (ax, ay), (bx, by) = t.apply_on((left, bottom)), t.apply_on((right, top))
    rect = ArrayObject([FloatObject(round(v, 2)) for v in (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))])
    return rect, abs(right - left), abs(top - bottom)


def _widget(page: PageObject, rect: ArrayObject, extra: dict[str, object], caption: str | None = None) -> DictionaryObject:
    widget = DictionaryObject({
        NameObject("/Type"): NameObject("/Annot"),
        NameObject("/Subtype"): NameObject("/Widget"),
        NameObject("/Rect"): rect,
        NameObject("/F"): NumberObject(4),  # print
        NameObject("/P"): page.indirect_reference,
    })
    rotation = page.rotation % 360
    mk = DictionaryObject({
        NameObject("/BC"): ArrayObject([FloatObject(0.55)] * 3),
        NameObject("/BG"): ArrayObject([FloatObject(1)] * 3),
    })
    if rotation:
        mk[NameObject("/R")] = NumberObject(rotation)
    if caption:
        mk[NameObject("/CA")] = TextStringObject(caption)
    widget[NameObject("/MK")] = mk
    for key, value in extra.items():
        widget[NameObject(key)] = cast(PdfObject, value)
    return widget


class CreateFormProcessor(Processor[CreateFormOptions]):
    slug = "create-pdf-form"
    options_model = CreateFormOptions

    def process(self, inputs: list[Path], options: CreateFormOptions, workdir: Path) -> list[Path]:
        if not options.fields:
            raise AppError("Add at least one field to the page.", code="nothing_to_do", status_code=422)
        reader = open_pdf(inputs[0])
        count = len(reader.pages)
        writer = PdfWriter(clone_from=reader)
        existing = set((reader.get_fields() or {}).keys())

        root = writer.root_object
        if "/AcroForm" not in root:
            root[NameObject("/AcroForm")] = writer._add_object(DictionaryObject({NameObject("/Fields"): ArrayObject()}))
        acro = cast(DictionaryObject, root["/AcroForm"].get_object())
        if "/Fields" not in acro:
            acro[NameObject("/Fields")] = ArrayObject()
        all_fields = cast(ArrayObject, acro["/Fields"].get_object())
        had_need = acro.get("/NeedAppearances", False) == True  # noqa: E712 (pypdf BooleanObject)
        needs_viewer = False
        dr_ref = acro.get("/DR")
        dr = cast(DictionaryObject, dr_ref.get_object()) if dr_ref is not None else DictionaryObject()
        fonts_ref = dr.get("/Font")
        fonts = cast(DictionaryObject, fonts_ref.get_object()) if fonts_ref is not None else DictionaryObject()
        fonts.setdefault(NameObject("/Helv"), _base_font(writer, "Helvetica"))
        fonts.setdefault(NameObject("/ZaDb"), _base_font(writer, "ZapfDingbats"))
        dr[NameObject("/Font")] = fonts
        acro[NameObject("/DR")] = dr
        if "/DA" not in acro:
            acro[NameObject("/DA")] = TextStringObject("/Helv 0 Tf 0 g")

        renamed: list[str] = []
        labels: dict[int, list[tuple[FormFieldSpec, float]]] = defaultdict(list)
        used = set(existing)
        for spec in options.fields:
            if spec.page > count:
                raise AppError(f"A field points to page {spec.page}, but there are {count} pages.",
                               code="invalid_options", status_code=422)
            name, n = spec.name, 2
            while name in used:
                name, n = f"{spec.name}_{n}", n + 1
            if name != spec.name:
                renamed.append(f"{spec.name} → {name}")
            used.add(name)
            page = writer.pages[spec.page - 1]
            if "/Annots" not in page:
                page[NameObject("/Annots")] = ArrayObject()
            annots = cast(ArrayObject, page["/Annots"].get_object())
            field_ref, widgets, needs = self._add_field(writer, page, spec, name, labels)
            needs_viewer = needs_viewer or needs
            for ref in widgets:
                annots.append(ref)
            all_fields.append(field_ref)

        # Our appearances are complete unless some text needs a font we can't embed here;
        # then viewers are asked to draw the fields themselves.
        acro[NameObject("/NeedAppearances")] = BooleanObject(had_need or needs_viewer)

        # Radio option labels are drawn onto the page itself.
        def draw(c: Canvas, w: float, h: float, index: int) -> None:
            font = sans_font()
            for spec, row_h in labels[index]:
                size = max(6.0, min(11.0, row_h * 0.6))
                c.setFont(font, size)
                c.setFillGray(0.1)
                for i, option in enumerate(spec.options):
                    circle = min(row_h * 0.8, 14.0)
                    x = spec.x * w + circle + 4
                    y_top = h - spec.y * h - i * row_h
                    c.drawString(x, y_top - row_h / 2 - size * 0.35, option)

        if labels:
            stamp(writer, sorted(labels), draw)

        out = workdir / "form.pdf"
        save_pdf(writer, out)
        validate_output(out, "application/pdf", expected_pages=count)
        message = f"Added {len(options.fields)} form field{'s' if len(options.fields) != 1 else ''}."
        if renamed:
            message += " Some names were already used and got a number: " + ", ".join(renamed[:5]) + "."
        write_summary(workdir, message)
        return [out]

    def _add_field(self, writer: PdfWriter, page: PageObject, spec: FormFieldSpec, name: str,
                   labels: dict[int, list[tuple[FormFieldSpec, float]]]) -> tuple[IndirectObject, list[IndirectObject], bool]:
        """(field for /AcroForm /Fields, widgets for the page, whether viewers must draw its text)."""
        rect, w, h = _rect(page, (spec.x, spec.y, spec.width, spec.height))
        title = TextStringObject(name)
        if spec.kind == "text":
            size = max(6.0, min(12.0, h * 0.6)) if not spec.multiline else 10.0
            showable = _pdf_text(spec.value) is not None
            ap = _text_ap(w, h, spec.value, size, spec.multiline) if spec.value and showable else _border(w, h)
            extra: dict[str, object] = {
                "/FT": NameObject("/Tx"), "/T": title, "/V": TextStringObject(spec.value),
                "/DA": TextStringObject(f"/Helv {size:.1f} Tf 0 g"),
                "/AP": DictionaryObject({NameObject("/N"): _stream(writer, w, h, ap, {"Helv": "Helvetica"})}),
            }
            if spec.multiline:
                extra["/Ff"] = NumberObject(FF_MULTILINE)
            ref = writer._add_object(_widget(page, rect, extra))
            return ref, [ref], not showable
        if spec.kind == "checkbox":
            on = spec.value.lower() in {"1", "true", "yes", "on", "checked"}
            check = _tick(w, h)
            extra = {
                "/FT": NameObject("/Btn"), "/T": title,
                "/V": NameObject("/Yes" if on else "/Off"), "/AS": NameObject("/Yes" if on else "/Off"),
                "/DA": TextStringObject("/ZaDb 0 Tf 0 g"),
                "/AP": DictionaryObject({NameObject("/N"): DictionaryObject({
                    NameObject("/Yes"): _stream(writer, w, h, check),
                    NameObject("/Off"): _stream(writer, w, h, _border(w, h)),
                })}),
            }
            ref = writer._add_object(_widget(page, rect, extra, caption="4"))
            return ref, [ref], False
        if spec.kind == "dropdown":
            value = spec.value if spec.value in spec.options else spec.options[0]
            size = max(6.0, min(12.0, h * 0.6))
            showable = _pdf_text(value) is not None
            ap = _text_ap(w, h, value, size, False) if showable else _border(w, h)
            extra = {
                "/FT": NameObject("/Ch"), "/T": title, "/Ff": NumberObject(FF_COMBO),
                "/Opt": ArrayObject([TextStringObject(o) for o in spec.options]),
                "/V": TextStringObject(value), "/DA": TextStringObject(f"/Helv {size:.1f} Tf 0 g"),
                "/AP": DictionaryObject({NameObject("/N"): _stream(writer, w, h, ap, {"Helv": "Helvetica"})}),
            }
            ref = writer._add_object(_widget(page, rect, extra))
            return ref, [ref], not showable
        # radio group: one row per option inside the drawn box
        parent = DictionaryObject({
            NameObject("/FT"): NameObject("/Btn"), NameObject("/T"): title,
            NameObject("/Ff"): NumberObject(FF_RADIO | FF_NO_TOGGLE_TO_OFF), NameObject("/Kids"): ArrayObject(),
        })
        parent_ref = writer._add_object(parent)
        row_h = h / len(spec.options)
        circle = min(row_h * 0.8, 14.0)
        used: set[str] = set()
        selected = "/Off"
        kids: list[IndirectObject] = []
        for i, option in enumerate(spec.options):
            state = _state_name(option, used)
            if option == spec.value:
                selected = f"/{state}"
            fx = spec.x
            fy = spec.y + (i * row_h + (row_h - circle) / 2) / display_size(page)[1]
            dw, dh = display_size(page)
            kid_rect, cw, ch = _rect(page, (fx, fy, circle / dw, circle / dh))
            r = min(cw, ch) / 2
            ring = f"q 1 g {_circle(cw / 2, ch / 2, r - 0.5)}f 0.45 G 1 w {_circle(cw / 2, ch / 2, r - 0.5)}S Q"
            dot = f"{ring} q 0 g {_circle(cw / 2, ch / 2, r * 0.45)}f Q"
            kid = _widget(page, kid_rect, {
                "/Parent": parent_ref, "/AS": NameObject(f"/{state}" if option == spec.value else "/Off"),
                "/AP": DictionaryObject({NameObject("/N"): DictionaryObject({
                    NameObject(f"/{state}"): _stream(writer, cw, ch, dot),
                    NameObject("/Off"): _stream(writer, cw, ch, ring),
                })}),
            }, caption="l")
            kids.append(writer._add_object(kid))
        parent[NameObject("/Kids")] = ArrayObject(kids)
        parent[NameObject("/V")] = NameObject(selected)
        labels[spec.page - 1].append((spec, row_h))
        return parent_ref, kids, False
