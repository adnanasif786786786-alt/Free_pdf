"""The tool registry: the ONLY place the list of tools is defined.

Homepage cards, tool pages, routes and API validation all read from here.
A tool becomes "live" only when its processor exists (enforced by tests).
"""

from __future__ import annotations

from importlib.util import find_spec

from app.registry.models import Category, Engine, ToolDefinition, ToolOptions, ToolStatus
from app.registry.options import (
    AddBlankOptions,
    CompareOptions,
    CompressImageOptions,
    CompressOptions,
    ConvertImageOptions,
    CreateFormOptions,
    CropImageOptions,
    CropPdfOptions,
    CsvToPdfOptions,
    DuplicateOptions,
    EditPdfOptions,
    ExtractOptions,
    FillFormOptions,
    FlattenOptions,
    HeaderFooterOptions,
    HtmlToPdfOptions,
    ImageToPdfOptions,
    InsertPagesOptions,
    MergeOptions,
    OcrOptions,
    OfficeToPdfOptions,
    OrganizeOptions,
    PageNumberOptions,
    PdfaOptions,
    PdfToAudioOptions,
    PdfToExcelOptions,
    PdfToHtmlOptions,
    PdfToImageOptions,
    PdfToPowerpointOptions,
    PdfToTextOptions,
    PdfToWordOptions,
    ProtectOptions,
    RedactOptions,
    RemoveMetadataOptions,
    RemoveOptions,
    RepairOptions,
    ResizeImageOptions,
    RotateImageOptions,
    RotateOptions,
    SignPdfOptions,
    SplitOptions,
    TextToPdfOptions,
    TranslateOptions,
    UnlockOptions,
    WatermarkOptions,
)

PDF = ("application/pdf",)
WORD = (
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
)
EXCEL = (
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)
POWERPOINT = (
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
)
JPG_PNG = ("image/jpeg", "image/png")
WEB_IMAGES = ("image/jpeg", "image/png", "image/webp")
# HEIC (iPhone photos) is accepted only when pillow-heif is installed.
IMAGE_INPUTS = WEB_IMAGES + (("image/heic",) if find_spec("pillow_heif") else ())

MAX_BATCH = 20

#: Single-file tools that also accept up to MAX_BATCH files and run once per file.
BATCH_TOOLS = frozenset({
    "compress-pdf", "rotate-pdf", "repair-pdf", "flatten-pdf", "remove-metadata", "ocr-pdf",
    "pdf-to-pdfa", "watermark-pdf", "add-page-numbers", "header-footer", "protect-pdf",
    "word-to-pdf", "excel-to-pdf", "powerpoint-to-pdf", "txt-to-pdf", "csv-to-pdf",
    "pdf-to-word", "pdf-to-jpg", "pdf-to-png", "pdf-to-txt",
})
POPULAR = frozenset(
    {
        "merge-pdf", "split-pdf", "compress-pdf", "pdf-to-word",
        "word-to-pdf", "image-to-pdf", "pdf-to-jpg", "protect-pdf",
    }
)
MAX_MERGE = 50


def _tool(
    slug: str,
    name: str,
    category: Category,
    description: str,
    keywords: tuple[str, ...],
    mime: tuple[str, ...],
    *,
    max_files: int = 1,
    engine: Engine = Engine.SERVER,
    status: ToolStatus = ToolStatus.COMING_SOON,
    options: type[ToolOptions] = ToolOptions,
    heavy: bool = False,
    min_files: int = 1,
    note: str | None = None,
    interactive: bool = False,
) -> ToolDefinition:
    batch = slug in BATCH_TOOLS
    if batch:
        max_files = MAX_BATCH
    return ToolDefinition(
        interactive=interactive,
        batch=batch,
        slug=slug,
        name=name,
        category=category,
        description=description,
        keywords=keywords,
        accepted_mime_types=mime,
        max_files=max_files,
        engine=engine,
        popular=slug in POPULAR,
        status=status,
        options_model=options,
        heavy=heavy,
        min_files=min_files,
        note=note,
    )


_O = Category.ORGANIZE
_OPT = Category.OPTIMIZE
_TO = Category.CONVERT_TO_PDF
_FROM = Category.CONVERT_FROM_PDF
_IMG = Category.IMAGES
_ED = Category.EDIT
_SEC = Category.SECURITY
_AI = Category.AI
_HY = Engine.HYBRID
_LIVE = ToolStatus.LIVE

TOOLS: tuple[ToolDefinition, ...] = (
    # Organize
    _tool("merge-pdf", "Merge PDF", _O, "Join several PDFs into one file, in the order you choose.",
          ("combine", "join", "append", "together"), PDF, max_files=MAX_MERGE, engine=_HY,
          status=_LIVE, options=MergeOptions),
    _tool("split-pdf", "Split PDF", _O, "Break a PDF into smaller files by page ranges or every few pages.",
          ("separate", "divide", "break", "ranges"), PDF, engine=_HY,
          status=_LIVE, options=SplitOptions),
    _tool("extract-pages", "Extract pages", _O, "Pull the pages you pick into a new PDF.",
          ("select", "pick", "copy pages", "subset"), PDF, engine=_HY,
          status=_LIVE, options=ExtractOptions),
    _tool("remove-pages", "Remove pages", _O, "Delete unwanted pages and keep the rest.",
          ("delete", "drop", "cut pages"), PDF, engine=_HY,
          status=_LIVE, options=RemoveOptions),
    _tool("organize-pages", "Organize pages", _O, "Reorder pages by dragging them into place.",
          ("reorder", "sort", "arrange", "move pages"), PDF, engine=_HY,
          status=_LIVE, options=OrganizeOptions),
    _tool("rotate-pdf", "Rotate PDF", _O, "Turn some or all pages by 90, 180 or 270 degrees.",
          ("turn", "orientation", "landscape", "portrait"), PDF, engine=_HY,
          status=_LIVE, options=RotateOptions),
    _tool("add-blank-pages", "Add blank pages", _O, "Insert empty pages wherever you need space.",
          ("insert blank", "empty page", "spacer"), PDF, engine=_HY,
          status=_LIVE, options=AddBlankOptions),
    _tool("duplicate-pages", "Duplicate pages", _O, "Copy pages and place the copies where you want.",
          ("copy", "repeat", "clone pages"), PDF, engine=_HY,
          status=_LIVE, options=DuplicateOptions),
    # Optimize
    _tool("compress-pdf", "Compress PDF", _OPT, "Make a PDF smaller while keeping it readable.",
          ("reduce size", "shrink", "smaller", "optimize"), PDF,
          status=_LIVE, options=CompressOptions),
    _tool("repair-pdf", "Repair PDF", _OPT, "Try to recover a damaged or broken PDF.",
          ("fix", "recover", "corrupt", "broken"), PDF,
          status=_LIVE, options=RepairOptions),
    _tool("flatten-pdf", "Flatten PDF", _OPT, "Merge form fields and comments into the page so they can't change.",
          ("lock forms", "annotations", "burn in"), PDF,
          status=_LIVE, options=FlattenOptions),
    _tool("remove-metadata", "Remove metadata", _OPT, "Strip author, title and other hidden document details.",
          ("privacy", "clean", "properties", "xmp"), PDF,
          status=_LIVE, options=RemoveMetadataOptions),
    _tool("ocr-pdf", "OCR PDF", _OPT, "Make scanned PDFs searchable and selectable.",
          ("scan", "text recognition", "searchable", "tesseract"), PDF,
          status=_LIVE, options=OcrOptions, heavy=True),
    _tool("pdf-to-pdfa", "PDF to PDF/A", _OPT, "Convert a PDF into PDF/A for long-term archiving.",
          ("archive", "pdfa", "iso", "long term"), PDF,
          status=_LIVE, options=PdfaOptions, heavy=True),
    # Convert to PDF
    _tool("word-to-pdf", "Word to PDF", _TO, "Turn DOC and DOCX documents into PDF.",
          ("docx", "doc", "document", "office"), WORD,
          status=_LIVE, options=OfficeToPdfOptions, heavy=True,
          note="Fonts that aren't installed on our server are replaced with similar ones, which can shift line breaks."),
    _tool("excel-to-pdf", "Excel to PDF", _TO, "Turn XLS and XLSX spreadsheets into PDF.",
          ("xlsx", "xls", "spreadsheet", "sheet"), EXCEL,
          status=_LIVE, options=OfficeToPdfOptions, heavy=True,
          note='Each sheet is printed with its own print settings; very wide sheets may be split across pages.'),
    _tool("powerpoint-to-pdf", "PowerPoint to PDF", _TO, "Turn PPT and PPTX slides into PDF.",
          ("pptx", "ppt", "slides", "presentation"), POWERPOINT,
          status=_LIVE, options=OfficeToPdfOptions, heavy=True,
          note="Animations and transitions aren't kept; each slide becomes one page."),
    _tool("image-to-pdf", "Images to PDF", _TO, "Put JPG and PNG images into one PDF, in your order.",
          ("jpg", "jpeg", "png", "photo", "picture"), JPG_PNG, max_files=MAX_BATCH,
          status=_LIVE, options=ImageToPdfOptions),
    _tool("html-to-pdf", "HTML to PDF", _TO, "Save a web page or HTML file as a PDF.",
          ("web page", "url", "website", "html"), ("text/html",),
          status=_LIVE, options=HtmlToPdfOptions, heavy=True, min_files=0,
          note='Pages that need you to log in, or block automated browsers, may not render fully.'),
    _tool("txt-to-pdf", "Text to PDF", _TO, "Turn plain text files into clean, readable PDFs.",
          ("txt", "plain text", "notes"), ("text/plain",),
          status=_LIVE, options=TextToPdfOptions),
    _tool("csv-to-pdf", "CSV to PDF", _TO, "Turn CSV data into a paginated PDF table.",
          ("csv", "table", "data"), ("text/csv",),
          status=_LIVE, options=CsvToPdfOptions,
          note='Very wide tables get narrow columns; try landscape or a smaller font.'),
    # Convert from PDF
    _tool("pdf-to-word", "PDF to Word", _FROM, "Turn a PDF into an editable DOCX document.",
          ("docx", "editable", "document"), PDF,
          status=_LIVE, options=PdfToWordOptions, heavy=True,
          note='Complex layouts (many columns, overlapping text boxes) may need some tidying in Word.'),
    _tool("pdf-to-excel", "PDF to Excel", _FROM, "Pull tables from a PDF into an XLSX spreadsheet.",
          ("xlsx", "tables", "spreadsheet"), PDF,
          status=_LIVE, options=PdfToExcelOptions,
          note='Only tables are copied. Tables without clear lines or spacing may come out merged or split.'),
    _tool("pdf-to-powerpoint", "PDF to PowerPoint", _FROM, "Turn each PDF page into a PPTX slide.",
          ("pptx", "slides", "presentation"), PDF,
          status=_LIVE, options=PdfToPowerpointOptions, heavy=True,
          note='Slides are images of your pages, not editable text boxes. Page text goes into the slide notes.'),
    _tool("pdf-to-jpg", "PDF to JPG", _FROM, "Save PDF pages as JPG images.",
          ("jpeg", "image", "picture", "export pages"), PDF,
          status=_LIVE, options=PdfToImageOptions),
    _tool("pdf-to-png", "PDF to PNG", _FROM, "Save PDF pages as sharp PNG images.",
          ("png", "image", "export pages", "transparent"), PDF,
          status=_LIVE, options=PdfToImageOptions),
    _tool("pdf-to-html", "PDF to HTML", _FROM, "Turn a PDF into an HTML page.",
          ("web", "html", "webpage"), PDF,
          status=_LIVE, options=PdfToHtmlOptions,
          note="Text is positioned to match the PDF, so the page isn't responsive like a normal web page."),
    _tool("pdf-to-txt", "PDF to Text", _FROM, "Pull the plain text out of a PDF.",
          ("txt", "extract text", "plain text"), PDF,
          status=_LIVE, options=PdfToTextOptions,
          note='Only text is copied; images and formatting are left out.'),
    # Images
    _tool("convert-image", "Convert image", _IMG, "Switch images between JPG, PNG and WebP.",
          ("jpg", "png", "webp", "format", "heic"), IMAGE_INPUTS, max_files=MAX_BATCH, engine=_HY,
          status=_LIVE, options=ConvertImageOptions),
    _tool("compress-image", "Compress image", _IMG, "Shrink image file size with a quality you choose.",
          ("reduce", "smaller", "optimize photo"), IMAGE_INPUTS, max_files=MAX_BATCH, engine=_HY,
          status=_LIVE, options=CompressImageOptions),
    _tool("resize-image", "Resize image", _IMG, "Change image dimensions by pixels or percent.",
          ("scale", "dimensions", "width", "height"), IMAGE_INPUTS, max_files=MAX_BATCH, engine=_HY,
          status=_LIVE, options=ResizeImageOptions),
    _tool("crop-image", "Crop image", _IMG, "Trim images to a free shape or a set ratio.",
          ("trim", "cut", "aspect ratio", "square"), IMAGE_INPUTS, max_files=MAX_BATCH,
          status=_LIVE, options=CropImageOptions),
    _tool("rotate-image", "Rotate image", _IMG, "Turn or flip images.",
          ("turn", "flip", "mirror"), IMAGE_INPUTS, max_files=MAX_BATCH,
          status=_LIVE, options=RotateImageOptions),
    # Edit
    _tool("edit-pdf", "Edit PDF", _ED, "Add text, images, shapes and highlights to a PDF.",
          ("annotate", "write on pdf", "draw", "highlight"), PDF,
          status=_LIVE, options=EditPdfOptions),
    _tool("watermark-pdf", "Watermark PDF", _ED, "Stamp text or an image across your pages.",
          ("stamp", "brand", "confidential", "logo"), PDF,
          status=_LIVE, options=WatermarkOptions),
    _tool("add-page-numbers", "Add page numbers", _ED, "Number your pages with the position and style you pick.",
          ("numbering", "paginate", "page count"), PDF,
          status=_LIVE, options=PageNumberOptions),
    _tool("header-footer", "Header and footer", _ED, "Add a header or footer to every page.",
          ("top", "bottom", "title", "date"), PDF,
          status=_LIVE, options=HeaderFooterOptions),
    _tool("crop-pdf", "Crop PDF", _ED, "Trim the margins of your PDF pages.",
          ("trim", "margins", "cut edges"), PDF,
          status=_LIVE, options=CropPdfOptions),
    _tool("sign-pdf", "Sign PDF", _ED, "Draw, type or upload a signature and place it on the page.",
          ("signature", "e-sign", "autograph"), PDF,
          status=_LIVE, options=SignPdfOptions),
    _tool("fill-pdf-form", "Fill PDF form", _ED, "Fill in the fields of a PDF form.",
          ("form", "fields", "acroform", "fill in"), PDF,
          status=_LIVE, options=FillFormOptions),
    _tool("create-pdf-form", "Create PDF form", _ED,
          "Add text boxes, checkboxes, choice buttons and dropdowns to make a fillable PDF.",
          ("fillable", "form builder", "text field", "checkbox", "radio", "dropdown"), PDF,
          status=_LIVE, options=CreateFormOptions),
    _tool("insert-pages", "Insert pages", _ED, "Add pages from another PDF at any position.",
          ("add pages", "combine at position"), PDF, max_files=2,
          status=_LIVE, options=InsertPagesOptions, min_files=2),
    # Security
    _tool("protect-pdf", "Protect PDF", _SEC, "Lock a PDF with a password and set permissions.",
          ("password", "encrypt", "lock", "aes"), PDF,
          status=_LIVE, options=ProtectOptions),
    _tool("unlock-pdf", "Unlock PDF", _SEC, "Remove a password you know from a PDF.",
          ("remove password", "decrypt", "open"), PDF,
          status=_LIVE, options=UnlockOptions),
    _tool("redact-pdf", "Redact PDF", _SEC, "Permanently remove sensitive text and areas.",
          ("black out", "hide", "censor", "privacy"), PDF,
          status=_LIVE, options=RedactOptions,
          note='Pages with redactions may become images (so nothing can be recovered) unless the PyMuPDF engine is installed.'),
    _tool("compare-pdf", "Compare PDF", _SEC, "See the differences between two PDFs side by side.",
          ("diff", "changes", "versions"), PDF, max_files=2,
          status=_LIVE, options=CompareOptions, min_files=2, heavy=True),
    # -- AI tools (v2) -----------------------------------------------------------------
    _tool("ai-pdf-assistant", "AI PDF Assistant", _AI,
          "Ask your PDF questions, get a summary and key points, and have hard parts explained simply.",
          ("chat", "ask", "summary", "summarize", "explain", "questions", "ai"), PDF,
          status=_LIVE, interactive=True,
          note="Your document's text is sent to an AI service, only after you agree. Answers can be wrong; check the cited pages."),
    _tool("translate-pdf", "Translate PDF", _AI,
          "Translate a PDF into Urdu, English and other languages, as a new PDF.",
          ("translate", "translation", "urdu", "english", "language"), PDF,
          status=_LIVE, heavy=True, options=TranslateOptions,
          note="The layout is rebuilt (text, headings and tables; images aren't copied). Scans need OCR first. Machine translation can be wrong."),
    _tool("pdf-to-audio", "PDF to Audio", _AI,
          "Listen to your PDF: turn its text into an MP3 read aloud, in English, Urdu and more.",
          ("audio", "listen", "read aloud", "speech", "mp3", "tts"), PDF,
          status=_LIVE, heavy=True, options=PdfToAudioOptions,
          note="Voices depend on what this server has installed; basic voices sound robotic. Scans need OCR first."),
)
