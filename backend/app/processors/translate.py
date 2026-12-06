"""Translate PDF: text blocks → AI or LibreTranslate → HTML → PDF (Chromium shapes Urdu/Arabic)."""

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path

from app.ai.env import ai_config_from_env, libretranslate, translate_max_pages, translation_engine
from app.ai.providers import make_provider
from app.core.errors import AppError
from app.processors.base import Processor, report_progress, write_summary
from app.processors.pdf_common import open_pdf
from app.registry.options import TranslateOptions
from app.services.output_validation import validate_output
from app.translation.engines import LANGUAGES, AITranslator, LibreTranslator, Translator
from app.translation.extract import Block, extract_blocks
from app.translation.render import build_html

logger = logging.getLogger(__name__)


def make_translator() -> tuple[Translator, str]:
    """The configured translator and a note for the document footer."""
    if translation_engine() == "libretranslate":
        url, key = libretranslate()
        if not url:
            raise AppError("Translation isn't switched on for this site.", code="ai_not_configured", status_code=503)
        return LibreTranslator(url, key), "Machine translation (LibreTranslate). Check important details."
    provider = make_provider(ai_config_from_env())
    if provider is None:
        raise AppError("Translation isn't switched on for this site.", code="ai_not_configured", status_code=503)
    return AITranslator(provider, progress=lambda f: report_progress(0.2 + 0.6 * f, "Translating")), \
        "Machine translation by an AI service. Check important details against the original."


class TranslateProcessor(Processor[TranslateOptions]):
    slug = "translate-pdf"
    options_model = TranslateOptions
    translator_factory = staticmethod(make_translator)  # tests swap this

    def process(self, inputs: list[Path], options: TranslateOptions, workdir: Path) -> list[Path]:
        if not options.consent:
            raise AppError("Tick the box to agree that the text is sent to the translation service.",
                           code="consent_required", status_code=422)
        if options.source == options.target:
            raise AppError("Pick a different language to translate to.", code="invalid_options", status_code=422)
        open_pdf(inputs[0])  # clear messages for encrypted or damaged files, before anything else
        translator, note = self.translator_factory()
        report_progress(0.05, "Reading the text")
        blocks = extract_blocks(inputs[0], translate_max_pages())

        # Flatten every string (paragraphs and table cells) into one list, translate, then put back.
        texts: list[str] = []
        for block in blocks:
            texts.extend(cell for row in block.rows for cell in row) if block.kind == "table" else texts.append(block.text)
        report_progress(0.2, "Translating")
        done = translator.translate(texts, options.source, options.target)
        translated: list[Block] = []
        k = 0
        for block in blocks:
            if block.kind == "table":
                rows = []
                for row in block.rows:
                    rows.append(done[k:k + len(row)])
                    k += len(row)
                translated.append(replace(block, rows=rows))
            else:
                translated.append(replace(block, text=done[k]))
                k += 1

        report_progress(0.85, "Making the PDF")
        title = inputs[0].stem if not inputs[0].stem.isalnum() or len(inputs[0].stem) < 30 else "Document"
        page_html = build_html(blocks, translated, source=options.source, target=options.target,
                               title=title, side_by_side=options.layout == "side-by-side", engine_note=note)
        (workdir / "translated.html").write_text(page_html, encoding="utf-8")
        from app.converters.html import render_pdf

        out = render_pdf(workdir / f"translated-{options.target}.pdf", html=page_html, margin_mm=0)
        validate_output(out, "application/pdf")
        (workdir / "translated.html").unlink()
        pages = len({b.page for b in blocks})
        write_summary(workdir, f"Translated {len(texts)} text blocks from {pages} pages into {LANGUAGES[options.target]}.")
        return [out]
