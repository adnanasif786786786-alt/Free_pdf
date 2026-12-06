"""Build the translated document as HTML (Chromium turns it into PDF with proper shaping)."""

from __future__ import annotations

import html

from app.translation.engines import LANGUAGES, RTL
from app.translation.extract import Block

FONTS = ('"Noto Nastaliq Urdu", "Noto Naskh Arabic", "Noto Sans Arabic", "Noto Sans", "Noto Sans CJK SC", '
         '"DejaVu Sans", "FreeSerif", sans-serif')

CSS = """
@page { size: A4; margin: 16mm; }
body { font-family: %(fonts)s; font-size: 11.5pt; line-height: 1.6; color: #111; }
:lang(ur) { line-height: 2.1; }
h1 { font-size: 13pt; color: #555; margin: 0 0 8mm; }
h2 { font-size: 14.5pt; margin: 5mm 0 2mm; }
p { margin: 0 0 3mm; }
.page { break-before: page; }
.page:first-of-type { break-before: auto; }
.pno { font-size: 8.5pt; color: #777; margin-bottom: 3mm; }
table { border-collapse: collapse; width: 100%%; margin: 2mm 0 4mm; font-size: 10pt; }
td, th { border: 1px solid #bbb; padding: 1.5mm 2mm; vertical-align: top; }
.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; margin-bottom: 3mm; }
.pair > div { min-width: 0; }
.orig { color: #555; }
.note { font-size: 8.5pt; color: #666; border-top: 1px solid #ddd; margin-top: 8mm; padding-top: 2mm; }
"""


def _dir(lang: str) -> str:
    return "rtl" if lang in RTL else "ltr"


def _text_block(block: Block, text: str, lang: str) -> str:
    tag = "h2" if block.kind == "heading" else "p"
    return f'<{tag} lang="{lang}" dir="{_dir(lang)}">{html.escape(text)}</{tag}>'


def _table(rows: list[list[str]], lang: str) -> str:
    body = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f'<table lang="{lang}" dir="{_dir(lang)}">{body}</table>'


def build_html(blocks: list[Block], translated: list[Block], *, source: str, target: str, title: str,
               side_by_side: bool, engine_note: str) -> str:
    src_lang = source if source != "auto" else "und"
    parts = [f'<!DOCTYPE html><html lang="{target}" dir="{_dir(target)}"><head><meta charset="utf-8">',
             f"<style>{CSS % {'fonts': FONTS}}</style></head><body>",
             f"<h1>{html.escape(title)} — {html.escape(LANGUAGES[target])}</h1>"]
    page = 0
    for original, done in zip(blocks, translated, strict=True):
        if original.page != page:
            if page:
                parts.append("</section>")
            page = original.page
            parts.append(f'<section class="page"><div class="pno">{page}</div>')
        if side_by_side:
            left = _table(original.rows, src_lang) if original.kind == "table" else _text_block(original, original.text, src_lang)
            right = _table(done.rows, target) if done.kind == "table" else _text_block(done, done.text, target)
            parts.append(f'<div class="pair" dir="ltr"><div class="orig">{left}</div><div>{right}</div></div>')
        else:
            parts.append(_table(done.rows, target) if done.kind == "table" else _text_block(done, done.text, target))
    if page:
        parts.append("</section>")
    parts.append(f'<p class="note" dir="ltr">{html.escape(engine_note)}</p></body></html>')
    return "".join(parts)
