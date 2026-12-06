"""Options models for live tools.

Kept in the registry package (pure Pydantic, no PDF libraries) so the
registry can expose their JSON Schema without importing processors.
Field titles and descriptions are shown in the frontend options form.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic.config import JsonDict, JsonValue

from app.registry.models import ToolOptions

PAGES_FIELD_DESCRIPTION = 'Pages to change, like "1-3, 5". Leave as "all" for every page.'


class RotateOptions(ToolOptions):
    angle: Literal[90, 180, 270] = Field(
        default=90,
        title="Rotation",
        json_schema_extra={"x-choice-labels": {"90": "Right 90°", "180": "180°", "270": "Left 90°"}},
    )
    pages: str = Field(
        default="all",
        title="Pages",
        description=PAGES_FIELD_DESCRIPTION,
        max_length=500,
        json_schema_extra={"x-widget": "page-select"},
    )


PAGE_SELECT: JsonDict = {"x-widget": "page-select"}


class MergeOptions(ToolOptions):
    """Files are merged in upload order; no other settings."""


class SplitOptions(ToolOptions):
    mode: Literal["ranges", "every", "each"] = Field(
        default="ranges",
        title="Split by",
        json_schema_extra={
            "x-choice-labels": {"ranges": "Page ranges", "every": "Every N pages", "each": "Every page"}
        },
    )
    ranges: str = Field(
        default="1",
        title="Ranges",
        description='Each part becomes its own PDF. "1-3, 4-6" makes two files.',
        max_length=500,
        json_schema_extra={"x-show-if": {"mode": "ranges"}},
    )
    every: int = Field(
        default=2,
        ge=1,
        le=1000,
        title="Pages per file",
        json_schema_extra={"x-show-if": {"mode": "every"}},
    )


class ExtractOptions(ToolOptions):
    pages: str = Field(
        default="1",
        title="Pages to keep",
        description='In the order you want them, like "1-3, 5".',
        max_length=500,
        json_schema_extra=PAGE_SELECT,
    )


class RemoveOptions(ToolOptions):
    pages: str = Field(
        default="1",
        title="Pages to remove",
        description='Like "2, 5-7".',
        max_length=500,
        json_schema_extra=PAGE_SELECT,
    )


class PageInstruction(ToolOptions):
    page: int = Field(ge=1, description="Original page number (1-based).")
    rotate: Literal[0, 90, 180, 270] = 0


class OrganizeOptions(ToolOptions):
    pages: list[PageInstruction] = Field(
        default_factory=list,
        title="Page order",
        description="Drag pages into the order you want. Removed pages are left out.",
        max_length=5000,
        json_schema_extra={"x-widget": "page-order"},
    )


class AddBlankOptions(ToolOptions):
    after: str = Field(
        default="1",
        title="Add after pages",
        description='A blank page goes after each page you list. Use "0" for the very start.',
        max_length=500,
        json_schema_extra=PAGE_SELECT,
    )
    count: int = Field(default=1, ge=1, le=20, title="Blank pages each time")
    size: Literal["match", "a4", "letter"] = Field(
        default="match",
        title="Blank page size",
        json_schema_extra={
            "x-choice-labels": {"match": "Same as page", "a4": "A4", "letter": "Letter"}
        },
    )


class DuplicateOptions(ToolOptions):
    pages: str = Field(
        default="1",
        title="Pages to copy",
        max_length=500,
        json_schema_extra=PAGE_SELECT,
    )
    copies: int = Field(default=1, ge=1, le=20, title="Copies of each")
    placement: Literal["after", "end"] = Field(
        default="after",
        title="Put copies",
        json_schema_extra={"x-choice-labels": {"after": "Right after each page", "end": "At the end"}},
    )


class CompressOptions(ToolOptions):
    level: Literal["high-quality", "recommended", "strong"] = Field(
        default="recommended",
        title="Compression",
        json_schema_extra={
            "x-choice-labels": {
                "high-quality": "Light (best quality)",
                "recommended": "Recommended",
                "strong": "Strong (smallest)",
            }
        },
    )


# -- Phase 5: optimize ---------------------------------------------------------

def _ocr_language_schema(schema: JsonDict) -> None:
    from app.services.ocr_languages import installed_languages, language_labels

    languages = installed_languages()
    schema["enum"] = list[JsonValue](languages)
    schema["x-choice-labels"] = dict[str, JsonValue](language_labels(languages))


class OcrOptions(ToolOptions):
    language: str = Field(
        default="eng",
        title="Document language",
        pattern=r"^[a-z_]{3,10}$",
        json_schema_extra=_ocr_language_schema,
    )
    mode: Literal["skip", "force"] = Field(
        default="skip",
        title="Pages that already have text",
        json_schema_extra={
            "x-choice-labels": {"skip": "Leave them as they are", "force": "OCR them again"}
        },
    )
    rotate_pages: bool = Field(default=True, title="Fix sideways pages")
    deskew: bool = Field(default=False, title="Straighten tilted scans")

    @field_validator("language")
    @classmethod
    def _installed(cls, value: str) -> str:
        from app.services.ocr_languages import installed_languages

        if value not in installed_languages():
            raise ValueError("this language isn't installed on the server")
        return value


class RepairOptions(ToolOptions):
    """No settings: every repair method is tried in turn."""


class FlattenOptions(ToolOptions):
    what: Literal["all", "forms"] = Field(
        default="all",
        title="Flatten",
        json_schema_extra={
            "x-choice-labels": {"all": "Forms and comments", "forms": "Form fields only"}
        },
    )


class RemoveMetadataOptions(ToolOptions):
    """No settings: all document information and XMP metadata is removed."""


class PdfaOptions(ToolOptions):
    """Produces PDF/A-2b."""


# -- Phase 6: conversion -----------------------------------------------------------

class OfficeToPdfOptions(ToolOptions):
    """LibreOffice converts the document as it is laid out."""


PageSize = Literal["fit", "a4", "letter"]


class ImageToPdfOptions(ToolOptions):
    page_size: PageSize = Field(
        default="fit",
        title="Page size",
        json_schema_extra={"x-choice-labels": {"fit": "Same as image", "a4": "A4", "letter": "Letter"}},
    )
    orientation: Literal["auto", "portrait", "landscape"] = Field(
        default="auto",
        title="Orientation",
        json_schema_extra={
            "x-choice-labels": {"auto": "Match each image", "portrait": "Portrait", "landscape": "Landscape"},
            "x-show-if": {"page_size": "a4"},
        },
    )
    margin_mm: int = Field(default=0, ge=0, le=50, title="Margin (mm)")


class HtmlToPdfOptions(ToolOptions):
    url: str = Field(
        default="",
        title="Web address",
        description="Paste a link instead of uploading an HTML file.",
        max_length=2000,
    )
    page_format: Literal["A4", "Letter", "Legal"] = Field(default="A4", title="Page size")
    landscape: bool = Field(default=False, title="Landscape")
    margin_mm: int = Field(default=15, ge=0, le=50, title="Margin (mm)")
    print_background: bool = Field(default=True, title="Print backgrounds")
    header: str = Field(default="", max_length=200, title="Header text")
    footer: str = Field(
        default="", max_length=200, title="Footer text",
        description="Use {page} and {pages} for page numbers.",
    )


class TextToPdfOptions(ToolOptions):
    font_size: int = Field(default=11, ge=6, le=24, title="Font size")
    page_size: Literal["a4", "letter"] = Field(
        default="a4", title="Page size", json_schema_extra={"x-choice-labels": {"a4": "A4", "letter": "Letter"}}
    )


class CsvToPdfOptions(ToolOptions):
    landscape: bool = Field(default=True, title="Landscape")
    font_size: int = Field(default=9, ge=6, le=16, title="Font size")
    header_row: bool = Field(default=True, title="First row is a header")


class PdfToWordOptions(ToolOptions):
    ocr_first: bool = Field(
        default=True,
        title="Read scanned pages first",
        description="If the PDF is a scan, recognize its text before converting.",
    )


class PdfToExcelOptions(ToolOptions):
    """One sheet per detected table."""


class PdfToPowerpointOptions(ToolOptions):
    include_text: bool = Field(
        default=True,
        title="Copy page text into slide notes",
        description="Slides are page images; the text goes into the notes so you can reuse it.",
    )


class PdfToImageOptions(ToolOptions):
    dpi: Literal[72, 150, 300] = Field(
        default=150,
        title="Image quality",
        json_schema_extra={"x-choice-labels": {"72": "Screen (72 dpi)", "150": "Standard (150 dpi)", "300": "Print (300 dpi)"}},
    )
    pages: str = Field(default="all", title="Pages", max_length=500, json_schema_extra=PAGE_SELECT)


class PdfToHtmlOptions(ToolOptions):
    """Text and images as an HTML page."""


class PdfToTextOptions(ToolOptions):
    layout: bool = Field(
        default=False,
        title="Keep layout",
        description="Keep columns and spacing (good for tables), instead of flowing text.",
    )


# -- Phase 7: images -----------------------------------------------------------------

HEX_COLOR = r"^#[0-9a-fA-F]{6}$"
QUALITY_SLIDER: JsonDict = {"x-widget": "slider"}


def _strip_metadata_field() -> bool:
    """Declared last in each image model so it shows after the main settings."""
    return Field(
        default=False,
        title="Remove photo details (EXIF, GPS)",
        description="Color profiles are always kept.",
    )


class _ImageCommon(ToolOptions):
    """Every image tool also ends with ``strip_metadata`` (declared per class for field order)."""


class ConvertImageOptions(_ImageCommon):
    format: Literal["jpg", "png", "webp"] = Field(
        default="jpg",
        title="Convert to",
        json_schema_extra={"x-choice-labels": {"jpg": "JPG", "png": "PNG", "webp": "WebP"}},
    )
    quality: int = Field(
        default=90, ge=1, le=100, title="Quality",
        json_schema_extra={**QUALITY_SLIDER, "x-show-if": {"format": "jpg"}},
    )
    background: str = Field(
        default="#ffffff", pattern=HEX_COLOR, title="Background for transparent areas",
        description="JPG has no transparency, so see-through parts get this color.",
        json_schema_extra={"x-widget": "color", "x-show-if": {"format": "jpg"}},
    )
    strip_metadata: bool = _strip_metadata_field()



class CompressImageOptions(_ImageCommon):
    quality: int = Field(default=75, ge=1, le=100, title="Quality", json_schema_extra=QUALITY_SLIDER)
    target_kb: int = Field(
        default=0, ge=0, le=50_000, title="Target size (KB)",
        description="Optional. 0 = just use the quality above.",
    )
    strip_metadata: bool = _strip_metadata_field()



class ResizeImageOptions(_ImageCommon):
    mode: Literal["pixels", "percent"] = Field(
        default="pixels", title="Resize by",
        json_schema_extra={"x-choice-labels": {"pixels": "Pixels", "percent": "Percent"}},
    )
    width: int = Field(default=1200, ge=0, le=20_000, title="Width (px)",
                       description="0 = work it out from the height.",
                       json_schema_extra={"x-show-if": {"mode": "pixels"}})
    height: int = Field(default=0, ge=0, le=20_000, title="Height (px)",
                        description="0 = work it out from the width.",
                        json_schema_extra={"x-show-if": {"mode": "pixels"}})
    percent: int = Field(default=50, ge=1, le=400, title="Percent",
                         json_schema_extra={"x-show-if": {"mode": "percent"}})
    keep_aspect: bool = Field(default=True, title="Keep proportions")
    allow_upscale: bool = Field(default=False, title="Allow making images bigger")
    strip_metadata: bool = _strip_metadata_field()



class CropBox(ToolOptions):
    """Fractions of the (upright) image, 0..1."""

    x: float = Field(default=0.0, ge=0, le=1)
    y: float = Field(default=0.0, ge=0, le=1)
    width: float = Field(default=1.0, gt=0, le=1)
    height: float = Field(default=1.0, gt=0, le=1)


class CropImageOptions(_ImageCommon):
    ratio: Literal["free", "1:1", "4:3", "16:9"] = Field(
        default="free", title="Shape",
        json_schema_extra={"x-choice-labels": {"free": "Free", "1:1": "Square", "4:3": "4:3", "16:9": "16:9"}},
    )
    box: CropBox = Field(default_factory=CropBox, title="Crop area", json_schema_extra={"x-widget": "cropper"})
    strip_metadata: bool = _strip_metadata_field()



class RotateImageOptions(_ImageCommon):
    angle: Literal[0, 90, 180, 270] = Field(
        default=90, title="Rotate",
        json_schema_extra={"x-choice-labels": {"0": "None", "90": "Right 90°", "180": "180°", "270": "Left 90°"}},
    )
    flip: Literal["none", "horizontal", "vertical"] = Field(
        default="none", title="Flip",
        json_schema_extra={"x-choice-labels": {"none": "None", "horizontal": "Mirror", "vertical": "Upside down"}},
    )
    strip_metadata: bool = _strip_metadata_field()


# -- Phase 8: edit & security --------------------------------------------------------

def _secret_field(title: str, description: str = "", *, optional: bool = False) -> Any:
    """Password field: never stored in the job record or logs (see services/jobs.py)."""
    return Field(
        default="" if optional else ...,
        title=title,
        description=description,
        max_length=128,
        json_schema_extra={"x-widget": "password", "x-secret": True},
    )


class _Placed(ToolOptions):
    """Position in fractions of the displayed page (0..1, origin top-left)."""

    page: int = Field(ge=1)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)


class TextBoxArea(_Placed):
    """A drawn redaction rectangle."""

    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)


class TextObject(_Placed):
    type: Literal["text"]
    text: str = Field(max_length=2000)
    size: float = Field(default=14, ge=4, le=200)  # points
    color: str = Field(default="#000000", pattern=HEX_COLOR)
    font: Literal["sans", "serif", "mono"] = "sans"


class BoxObject(_Placed):
    type: Literal["rect", "ellipse", "highlight", "image"]
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    color: str = Field(default="#000000", pattern=HEX_COLOR)
    fill: str | None = Field(default=None, pattern=HEX_COLOR)
    stroke_width: float = Field(default=2, ge=0, le=20)
    opacity: float = Field(default=1, ge=0.05, le=1)
    data: str | None = Field(default=None, max_length=6_000_000, description="data:image/png;base64,...")


class PathObject(ToolOptions):
    type: Literal["path"]
    page: int = Field(ge=1)
    points: list[tuple[float, float]] = Field(min_length=2, max_length=5000)
    color: str = Field(default="#000000", pattern=HEX_COLOR)
    stroke_width: float = Field(default=2, ge=0.5, le=20)


EditObject = TextObject | BoxObject | PathObject


class EditPdfOptions(ToolOptions):
    objects: list[EditObject] = Field(
        default_factory=list, max_length=2000, json_schema_extra={"x-widget": "pdf-editor"}
    )


class SignPdfOptions(ToolOptions):
    objects: list[EditObject] = Field(
        default_factory=list, max_length=200, json_schema_extra={"x-widget": "pdf-signer"}
    )


Position9 = Literal[
    "top-left", "top-center", "top-right", "center", "bottom-left", "bottom-center", "bottom-right"
]
POSITION_LABELS: JsonDict = {
    "x-choice-labels": {
        "top-left": "Top left", "top-center": "Top", "top-right": "Top right", "center": "Center",
        "bottom-left": "Bottom left", "bottom-center": "Bottom", "bottom-right": "Bottom right",
    }
}


class WatermarkOptions(ToolOptions):
    kind: Literal["text", "image"] = Field(
        default="text", title="Watermark", json_schema_extra={"x-choice-labels": {"text": "Text", "image": "Image"}}
    )
    text: str = Field(default="CONFIDENTIAL", max_length=200, title="Text",
                      json_schema_extra={"x-show-if": {"kind": "text"}})
    image: str = Field(default="", max_length=6_000_000, title="Image",
                       json_schema_extra={"x-widget": "image-data", "x-show-if": {"kind": "image"}})
    size: int = Field(default=48, ge=6, le=300, title="Size",
                      description="Font size for text; percent of page width for images.")
    color: str = Field(default="#b42318", pattern=HEX_COLOR, title="Color",
                       json_schema_extra={"x-widget": "color", "x-show-if": {"kind": "text"}})
    opacity: int = Field(default=30, ge=5, le=100, title="Opacity (%)", json_schema_extra=QUALITY_SLIDER)
    position: Literal["diagonal", "center", "top-center", "bottom-center"] = Field(
        default="diagonal", title="Position",
        json_schema_extra={"x-choice-labels": {"diagonal": "Diagonal", "center": "Center", "top-center": "Top", "bottom-center": "Bottom"}},
    )
    pages: str = Field(default="all", max_length=500, title="Pages", json_schema_extra=PAGE_SELECT)


class PageNumberOptions(ToolOptions):
    position: Position9 = Field(default="bottom-center", title="Position", json_schema_extra=POSITION_LABELS)
    format: Literal["{n}", "Page {n}", "{n} / {total}", "Page {n} of {total}"] = Field(
        default="{n}", title="Format",
        json_schema_extra={"x-choice-labels": {"{n}": "1", "Page {n}": "Page 1", "{n} / {total}": "1 / 9",
                                               "Page {n} of {total}": "Page 1 of 9"}},
    )
    start: int = Field(default=1, ge=0, le=100_000, title="First number")
    size: int = Field(default=11, ge=6, le=48, title="Font size")
    pages: str = Field(default="all", max_length=500, title="Pages to number", json_schema_extra=PAGE_SELECT)


class HeaderFooterOptions(ToolOptions):
    header: str = Field(default="", max_length=300, title="Header text",
                        description="You can use {page}, {pages}, {date} and {file}.")
    footer: str = Field(default="Page {page} of {pages}", max_length=300, title="Footer text")
    align: Literal["left", "center", "right"] = Field(
        default="center", title="Alignment",
        json_schema_extra={"x-choice-labels": {"left": "Left", "center": "Center", "right": "Right"}},
    )
    size: int = Field(default=10, ge=6, le=36, title="Font size")
    pages: str = Field(default="all", max_length=500, title="Pages", json_schema_extra=PAGE_SELECT)


class CropPdfOptions(ToolOptions):
    box: CropBox = Field(default_factory=CropBox, title="Keep this area",
                         json_schema_extra={"x-widget": "pdf-cropper"})
    pages: str = Field(default="all", max_length=500, title="Pages", json_schema_extra=PAGE_SELECT)


class InsertPagesOptions(ToolOptions):
    after: int = Field(default=0, ge=0, le=100_000, title="Insert after page",
                       description="0 puts the pages at the very start. The second file's pages are inserted into the first.")
    pages: str = Field(default="all", max_length=500, title="Pages to insert (from the second file)")


class FillFormOptions(ToolOptions):
    values: dict[str, str | bool] = Field(default_factory=dict, json_schema_extra={"x-widget": "form-fields"})
    flatten: bool = Field(default=False, title="Lock the answers (flatten)")


class FormFieldSpec(_Placed):
    """One field drawn in the form builder (fractions of the displayed page)."""

    kind: Literal["text", "checkbox", "radio", "dropdown"]
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    name: str = Field(min_length=1, max_length=60)
    options: list[str] = Field(default_factory=list, max_length=20)
    value: str = Field(default="", max_length=500)
    multiline: bool = False

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if not value or "." in value or any(ord(ch) < 32 for ch in value):
            raise ValueError("Field names can't be empty or contain dots.")
        return value

    @field_validator("options")
    @classmethod
    def _options(cls, value: list[str]) -> list[str]:
        cleaned = [o.strip() for o in value if o.strip()]
        if any(len(o) > 60 for o in cleaned):
            raise ValueError("Keep each choice under 60 characters.")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("Choices must be different from each other.")
        return cleaned

    @model_validator(mode="after")
    def _choices_needed(self) -> FormFieldSpec:
        if self.kind == "radio" and len(self.options) < 2:
            raise ValueError("A radio group needs at least two choices.")
        if self.kind == "dropdown" and not self.options:
            raise ValueError("A dropdown needs at least one choice.")
        if self.x + self.width > 1.001 or self.y + self.height > 1.001:
            raise ValueError("A field goes past the edge of the page.")
        return self


class CreateFormOptions(ToolOptions):
    fields: list[FormFieldSpec] = Field(
        default_factory=list, max_length=300, json_schema_extra={"x-widget": "form-builder"}
    )


_TRANSLATE_LANGS = {
    "en": "English", "ur": "Urdu", "ar": "Arabic", "hi": "Hindi", "bn": "Bengali", "fa": "Persian",
    "zh": "Chinese (Simplified)", "es": "Spanish", "fr": "French", "de": "German", "tr": "Turkish",
    "ru": "Russian", "pt": "Portuguese", "id": "Indonesian", "ja": "Japanese", "ko": "Korean",
}
TranslateLang = Literal["en", "ur", "ar", "hi", "bn", "fa", "zh", "es", "fr", "de", "tr", "ru", "pt", "id", "ja", "ko"]


class TranslateOptions(ToolOptions):
    target: TranslateLang = Field(default="ur", title="Translate to",
                                  json_schema_extra={"x-choice-labels": dict[str, JsonValue](_TRANSLATE_LANGS)})
    source: Literal["auto", "en", "ur", "ar", "hi", "bn", "fa", "zh", "es", "fr", "de", "tr", "ru", "pt", "id", "ja", "ko"] = Field(
        default="auto", title="Document language",
        json_schema_extra={"x-choice-labels": dict[str, JsonValue]({"auto": "Detect automatically", **_TRANSLATE_LANGS})},
    )
    layout: Literal["translated", "side-by-side"] = Field(
        default="translated", title="Layout",
        json_schema_extra={"x-choice-labels": {"translated": "Translation only", "side-by-side": "Original and translation side by side"}},
    )
    consent: bool = Field(default=False, title="I agree that this document's text is sent to the translation service")


def _voice_schema(schema: JsonDict) -> None:
    from app.speech.engines import installed_voices

    voices = installed_voices()
    schema["enum"] = list[JsonValue](["auto", *(v.id for v in voices)])
    schema["x-choice-labels"] = dict[str, JsonValue](
        {"auto": "Pick for the document's language", **{v.id: v.label for v in voices}})


class PdfToAudioOptions(ToolOptions):
    voice: str = Field(default="auto", title="Voice", max_length=120, pattern=r"^(auto|piper:[\w.-]+|espeak:[a-z-]+)$",
                       json_schema_extra=_voice_schema)
    speed: Literal["0.75", "1", "1.25", "1.5"] = Field(
        default="1", title="Speed",
        json_schema_extra={"x-choice-labels": {"0.75": "Slow", "1": "Normal", "1.25": "Fast", "1.5": "Faster"}},
    )
    pages: str = Field(default="all", title="Pages", max_length=500, json_schema_extra=PAGE_SELECT)


class ProtectOptions(ToolOptions):
    password: str = _secret_field("Password to open", "Anyone opening the PDF will need this.")
    owner_password: str = _secret_field(
        "Owner password (optional)", "Needed to change permissions. Leave empty to use a random one.", optional=True
    )
    allow_printing: bool = Field(default=True, title="Allow printing")
    allow_copying: bool = Field(default=False, title="Allow copying text")
    allow_editing: bool = Field(default=False, title="Allow editing")


class UnlockOptions(ToolOptions):
    password: str = _secret_field("Password", "The password you use to open this PDF.")


class RedactOptions(ToolOptions):
    search: str = Field(default="", max_length=500, title="Text to remove",
                        description="Every match is removed. Separate several with commas.")
    regex: bool = Field(default=False, title="Treat as a pattern (regular expression)")
    preset: Literal["none", "emails", "phones", "numbers"] = Field(
        default="none", title="Also remove",
        json_schema_extra={"x-choice-labels": {"none": "Nothing else", "emails": "Email addresses",
                                               "phones": "Phone numbers", "numbers": "Long numbers (cards, IDs)"}},
    )
    areas: list[TextBoxArea] = Field(default_factory=list, max_length=500, json_schema_extra={"x-widget": "redact-areas"})


class CompareOptions(ToolOptions):
    """Compares the first file (old) with the second (new)."""

    method: Literal["words", "pixels"] = Field(
        default="words",
        title="Compare by",
        json_schema_extra={"x-choice-labels": {
            "words": "Text: added, removed and changed words",
            "pixels": "Look: any visual change",
        }},
    )
