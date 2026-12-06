# Known limitations

## By design
- **Files are kept for at most `FILE_RETENTION_MINUTES` (default 60).** Job links stop working after that.
- **Upload limits:** 100 MB per file, 250 MB per job, 3,000 pages per PDF, 100 megapixels per image (all configurable).
- **Passwords:** Unlock needs the correct password. There is no password cracking.
- **PDF to PowerPoint** makes one picture per page (with the text in the notes), not editable slides.
- **Redaction without PyMuPDF** turns each redacted page into an image (nothing can be recovered, but that page's remaining text is no longer selectable until you run OCR).
- **On-device processing** (Phase 9) is used only for small jobs on capable devices and only for images without EXIF/color profiles, so nothing is lost; everything else runs on the server.

## Conversion quality
- **Office to PDF** uses LibreOffice. Fonts missing on the server are substituted (Docker installs DejaVu, Liberation and Noto), so line breaks can move.
- **PDF to Word** without pdf2docx (AGPL, optional) uses LibreOffice's PDF import: text comes through, but complex layouts and tables may become text boxes.
- **PDF to Excel** finds tables with ruling lines or clear column spacing; free-floating text tables may merge or split.
- **HTML to PDF** can't render pages behind a login or bot protection.
- **OCR** quality depends on scan quality and the chosen language. Without OCRmyPDF there is no deskew.

## Security
- **DNS rebinding:** URL-to-PDF checks every address before the browser loads it, but the browser resolves names itself. Run workers in a network that can't reach internal services (see DEPLOYMENT.md).
- **Rate limits are per process.** With several API replicas, also limit at the reverse proxy.
- **Content Security Policy** allows `'unsafe-inline'` scripts, which Next.js needs for hydration. Move to nonces if you add third-party content.

## Not verified in the build environment
See TESTING.md: FastAPI route tests, `next build`, ESLint, axe-core, Lighthouse, Redis/RQ,
Ghostscript, OCRmyPDF, PyMuPDF, pdf2docx, veraPDF and the Docker build all need a machine with
network access. Real-phone testing is still needed.

## v2 — Batch and recent files

- In a batch, page-based settings (page ranges, page picks from the preview) come from the first file and apply to every file; a range that doesn't exist in one file fails just that file.
- Results processed on the device can't be downloaded again from Recent files: they never reached the server.
- Recent files is per browser. Clearing site data, private windows or another device show a different list.
- The list stores file names on the device; anyone using the same browser profile can see them (turn history off on shared computers).

## v2 — Urdu interface

- **All Urdu text was drafted for this build and needs a native speaker's review before launch** (`frontend/src/i18n/*.ts`, `backend/app/registry/i18n_ur.py`).
- Language is chosen with a cookie, so `/tools/...` URLs are the same for both languages; search engines will see English. Separate `/ur/...` URLs (with hreflang) are a later step.
- Some server text is still English in Urdu mode: detailed processing messages without a pattern (e.g. engine names), and file names. The progress line shows a generic Urdu "processing" instead of the server's English step text.
- Recent files keeps the tool name in the language used when the file was processed.
- The Nastaliq web font is ~1 MB+ and only downloads for Urdu text (unicode-range); until `npm install` copies it, Urdu uses the device's Arabic-script font.
- Page images, the editor canvas and crop boxes are not mirrored (documents keep their own direction).

## v2 — Forms and comparison

- Radio choice labels printed on the page use DejaVu Sans: Urdu/Arabic labels are not joined correctly (same for field values drawn into appearances; those fall back to the viewer drawing them).
- Field values typed into the PDF by the server use Helvetica (WinAnsi). Other scripts are shown by the viewer, which must support NeedAppearances (Acrobat, Chrome and pdf.js do; some phone viewers don't).
- Form builder: no signature fields, no required/validation rules, no field formatting (dates, numbers).
- Word comparison reads text in pdfplumber's order; multi-column layouts can produce extra "changed" runs. Formatting-only changes (bold, colour) aren't reported; use the visual method for those.
- Highlights assume unrotated pages; on rotated pages boxes may be offset in the report and viewer.

## v2 — AI assistant

- **Never tested against the real Claude API or a real Ollama server** (no network in the build environment). Request format follows the current docs; verify with a real key before launch.
- Answer quality, citation accuracy and resistance to instructions hidden in documents depend on the model; they were not measured here.
- Scanned PDFs need OCR PDF first. Tables and charts are read as plain text only (no images are sent).
- The daily limit is per API process (in memory); behind several API replicas, use a shared limit (Redis or the proxy).
- Answers aren't streamed; long summaries of big documents can take 30 seconds or more.
- Urdu answers depend on the model's Urdu; small self-hosted models may answer poorly in Urdu.

## v2 — Translation and audio

- Translated PDFs don't keep the original layout or images; text, headings and tables are rebuilt in reading order. Multi-column pages may read in the wrong order.
- Scanned PDFs need OCR PDF first (for both tools).
- Translation quality depends on the AI model; check legal, medical and financial text against the original.
- Translate PDF handles up to `TRANSLATE_MAX_PAGES` (50) pages per job; very long documents can take minutes.
- Urdu audio: free Urdu voices are few. eSpeak NG's Urdu is understandable but robotic; Piper's Urdu voices rely on eSpeak's Urdu phonemes and haven't been listened to in this build.
- Real Piper and eSpeak NG output were never produced here (not installable); only the pipeline around them was tested with a stub.
- Long audio (hundreds of pages) is capped by `TTS_MAX_CHARS`; the job time limit also applies.

