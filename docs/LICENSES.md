# Licenses

FREE PDF's own code: license not chosen yet (decide before public release).

## AGPL components (planned)

These are AGPL-licensed. If FREE PDF is offered as a network service, AGPL
requires offering the source of the whole combined program to its users,
unless a commercial license is bought. Each is used only behind a processor,
so it can be replaced without touching routes or the UI.

| Component | License | Planned use | Replaceable by |
|---|---|---|---|
| PyMuPDF (fitz) | AGPL-3.0 / commercial | Redaction, editor save, table detection, thumbnails on server | pypdf + pikepdf (most tools), pdfplumber (tables) |
| pdf2docx | AGPL-3.0 (depends on PyMuPDF) | PDF to Word | LibreOffice import |
| Ghostscript | AGPL-3.0 / commercial | Compression presets, repair, PDF/A | qpdf/pikepdf optimization, OCRmyPDF |

Decision: use pypdf/pikepdf wherever they can do the job (see DECISIONS.md).

## Other external programs (run as separate processes)

| Program | License | Use |
|---|---|---|
| qpdf | Apache-2.0 | Repair, structure checks (also inside pikepdf) |
| Poppler (pdftoppm) | GPL-2.0/3.0 | Page rendering for built-in OCR |
| Tesseract | Apache-2.0 | OCR |
| OCRmyPDF | MPL-2.0 | OCR, PDF/A |
| LibreOffice | MPL-2.0 | Office conversions |
| Chromium (Playwright) | BSD / Apache-2.0 | HTML to PDF |
| veraPDF (optional) | GPL-3.0 / MPL-2.0 | PDF/A validation |

## Dependencies

| Package | License |
|---|---|
| FastAPI, Starlette, Pydantic, pydantic-settings, uvicorn, python-multipart | MIT / BSD |
| redis-py | MIT |
| RQ | BSD-2-Clause |
| Next.js, React | MIT |
| Tailwind CSS | MIT |
| lucide-react | ISC |
| pdf-lib | MIT |
| pdfjs-dist (pdf.js) | Apache-2.0 |
| @axe-core/playwright (tests only) | MPL-2.0 |
| TypeScript | Apache-2.0 |
| ESLint, Vitest | MIT |
| pytest, mypy, ruff | MIT |
| python-docx, python-pptx, openpyxl, img2pdf | MIT / LGPL-3.0 (img2pdf) |
| pdfplumber, pdfminer.six | MIT |
| ReportLab | BSD |
| Playwright | Apache-2.0 |
| pikepdf | MPL-2.0 |
| pypdf, Pillow | BSD / MIT-CMU |

## v2 additions

| Package / asset | License | Use |
|---|---|---|
| @fontsource/noto-nastaliq-urdu (Noto Nastaliq Urdu font) | SIL OFL 1.1 (package MIT) | Urdu interface font, self-hosted |
| eSpeak NG | GPL-3.0 (separate program, run as a process) | PDF to Audio, basic voices |
| FFmpeg (Debian build) | LGPL-2.1+/GPL (separate program) | MP3 encoding |
| Noto Nastaliq Urdu, Noto Naskh Arabic (fonts-noto-core) | SIL OFL 1.1 | Translated PDFs |
| Piper (optional, not in the image) | MIT engine; **each voice has its own licence, many non-commercial** | Natural voices |
| LibreTranslate (optional, separate service) | AGPL-3.0 | Self-hosted translation |
| Claude API / OpenAI-compatible servers (optional) | Provider terms | AI assistant and translation (no SDK; plain HTTPS) |

No new Python or npm packages were added for the AI, translation or audio features.

