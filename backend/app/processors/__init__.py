"""Processor lookup by tool slug.

Each phase registers its processors at the bottom of this file and flips the
tool's registry status to live; tests/test_processors.py enforces that the
two always agree.
"""

from __future__ import annotations

from typing import Any

from app.processors.base import Processor
from app.registry import find_tool

_PROCESSORS: dict[str, Processor[Any]] = {}


def register(processor: Processor[Any]) -> None:
    if find_tool(processor.slug) is None:
        raise ValueError(f"Processor for unknown tool slug: {processor.slug}")
    if processor.slug in _PROCESSORS:
        raise ValueError(f"Processor already registered for: {processor.slug}")
    _PROCESSORS[processor.slug] = processor


def unregister(slug: str) -> None:
    _PROCESSORS.pop(slug, None)


def get_processor(slug: str) -> Processor[Any] | None:
    return _PROCESSORS.get(slug)


def registered_slugs() -> frozenset[str]:
    return frozenset(_PROCESSORS)


def _register_builtin() -> None:
    from app.processors.audio import PdfToAudioProcessor
    from app.processors.compare import CompareProcessor
    from app.processors.compress import CompressProcessor
    from app.processors.convert_from import (
        PdfToExcelProcessor,
        PdfToHtmlProcessor,
        PdfToJpgProcessor,
        PdfToPngProcessor,
        PdfToPowerpointProcessor,
        PdfToTextProcessor,
        PdfToWordProcessor,
    )
    from app.processors.convert_to import (
        CsvToPdfProcessor,
        ExcelToPdfProcessor,
        HtmlToPdfProcessor,
        ImageToPdfProcessor,
        PowerpointToPdfProcessor,
        TextToPdfProcessor,
        WordToPdfProcessor,
    )
    from app.processors.edit import EditPdfProcessor, SignPdfProcessor
    from app.processors.forms import CreateFormProcessor
    from app.processors.images import (
        CompressImageProcessor,
        ConvertImageProcessor,
        CropImageProcessor,
        ResizeImageProcessor,
        RotateImageProcessor,
    )
    from app.processors.marks import (
        CropPdfProcessor,
        HeaderFooterProcessor,
        InsertPagesProcessor,
        PageNumberProcessor,
        WatermarkProcessor,
    )
    from app.processors.ocr import OcrProcessor
    from app.processors.optimize import (
        FlattenProcessor,
        PdfaProcessor,
        RemoveMetadataProcessor,
        RepairProcessor,
    )
    from app.processors.organize import (
        AddBlankProcessor,
        DuplicateProcessor,
        ExtractProcessor,
        MergeProcessor,
        OrganizeProcessor,
        RemoveProcessor,
        SplitProcessor,
    )
    from app.processors.rotate import RotateProcessor
    from app.processors.security import (
        FillFormProcessor,
        ProtectProcessor,
        RedactProcessor,
        UnlockProcessor,
    )
    from app.processors.translate import TranslateProcessor

    builtin: tuple[Processor[Any], ...] = (
        RotateProcessor(),
        MergeProcessor(),
        SplitProcessor(),
        ExtractProcessor(),
        RemoveProcessor(),
        OrganizeProcessor(),
        AddBlankProcessor(),
        DuplicateProcessor(),
        CompressProcessor(),
        OcrProcessor(),
        RepairProcessor(),
        FlattenProcessor(),
        RemoveMetadataProcessor(),
        PdfaProcessor(),
        WordToPdfProcessor(),
        ExcelToPdfProcessor(),
        PowerpointToPdfProcessor(),
        ImageToPdfProcessor(),
        HtmlToPdfProcessor(),
        TextToPdfProcessor(),
        CsvToPdfProcessor(),
        PdfToWordProcessor(),
        PdfToExcelProcessor(),
        PdfToPowerpointProcessor(),
        PdfToJpgProcessor(),
        PdfToPngProcessor(),
        PdfToHtmlProcessor(),
        PdfToTextProcessor(),
        ConvertImageProcessor(),
        CompressImageProcessor(),
        ResizeImageProcessor(),
        CropImageProcessor(),
        RotateImageProcessor(),
        EditPdfProcessor(),
        SignPdfProcessor(),
        WatermarkProcessor(),
        PageNumberProcessor(),
        HeaderFooterProcessor(),
        CropPdfProcessor(),
        InsertPagesProcessor(),
        FillFormProcessor(),
        CreateFormProcessor(),
        TranslateProcessor(),
        PdfToAudioProcessor(),
        ProtectProcessor(),
        UnlockProcessor(),
        RedactProcessor(),
        CompareProcessor(),
    )
    for processor in builtin:
        register(processor)


_register_builtin()

__all__ = ["Processor", "get_processor", "register", "registered_slugs", "unregister"]
