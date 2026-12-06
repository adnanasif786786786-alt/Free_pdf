# FREE PDF

Free, mobile-first PDF and image tools. No login, no watermark, files deleted automatically.
English and Urdu (اردو) interface.

**49 tools, all live.** The original 45: organize (merge, split, extract, remove, organize, rotate, add blank,
duplicate), optimize (compress, repair, flatten, remove metadata, OCR, PDF/A), convert to PDF
(Word, Excel, PowerPoint, images, HTML/URL, TXT, CSV), convert from PDF (Word, Excel,
PowerPoint, JPG, PNG, HTML, TXT), images (convert, compress, resize, crop, rotate), edit (editor,
watermark, page numbers, header/footer, crop, sign, fill forms, insert pages) and security
(protect, unlock, redact, compare).

**Added in v2:** Create PDF form, AI PDF Assistant, Translate PDF, PDF to Audio; batch processing
(up to 20 files, per-file results), Recent files (on the device), Urdu interface with right-to-left
layout, word-level PDF comparison with a side-by-side viewer, before/after previews.
The AI features are **off until you configure a provider** (see `.env.example`): the Claude API,
or a self-hosted OpenAI-compatible server such as Ollama. Keys stay on the server.
What's new, what changed, and how it was tested: [docs/V2_DELIVERABLES.md](docs/V2_DELIVERABLES.md).

Status per feature, with how each was tested: [docs/PROGRESS.md](docs/PROGRESS.md).
Test results: [docs/TEST_REPORT.md](docs/TEST_REPORT.md). Known limits: [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Stack

- **Frontend:** Next.js (App Router), TypeScript strict, Tailwind CSS 4, lucide-react, pdf.js, pdf-lib (Web Workers)
- **Backend:** Python 3.12, FastAPI, Pydantic v2, pydantic-settings
- **Jobs:** Redis + RQ worker for heavy work; light jobs run in the API, or on the user's device
- **Engines:** pypdf, pikepdf/qpdf, Ghostscript, Tesseract/OCRmyPDF, LibreOffice, Chromium (Playwright), pdfplumber, img2pdf, Pillow, ReportLab, python-docx/openpyxl/python-pptx
- **v2 (optional services):** Claude API or an OpenAI-compatible server (AI assistant, translation), LibreTranslate (translation), eSpeak NG / Piper (speech), FFmpeg (MP3)
- **Deploy:** Docker Compose (web, api, worker, redis)

Project rules for contributors and Claude Code: [CLAUDE.md](CLAUDE.md).

## Quick start (local)

Needs Python 3.12+, Node 22+. For all tools also install: `qpdf`, `poppler-utils`,
`tesseract-ocr` (+ languages), `libreoffice`, `ghostscript`, `ocrmypdf` (see `make check-env`).

```bash
cp .env.example .env
make install          # backend venv + frontend packages
cd backend && .venv/bin/playwright install chromium && cd ..   # for HTML to PDF
make dev              # API on :8000, web on :3000 (Redis optional: jobs then run in-process)
```

Open http://localhost:3000 — API docs at http://localhost:8000/docs.

Without `make`:

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
JOB_STORE=memory .venv/bin/uvicorn app.main:app --reload --port 8000
# second terminal
cd frontend && npm install && npm run dev
# optional third terminal, with redis-server running: heavy jobs in a worker
cd backend && .venv/bin/python -m app.workers.worker
```

## Quick start (Docker)

```bash
cp .env.example .env
docker compose up --build
```

Web: http://localhost:3000 · API: http://localhost:8000/api/health · Production: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Scripts

```bash
make test        # backend pytest (~20 s) + frontend vitest
make lint        # ruff + eslint
make typecheck   # mypy --strict + tsc --noEmit
make check-env   # which engines (gs, qpdf, soffice, tesseract…) are installed
cd backend && .venv/bin/python -m tests.matrix   # all tools × all fixtures + 100 MB run → TEST_REPORT.md
cd frontend && npm run test:e2e                  # Playwright (starts API + web)
./scripts/check-secrets.sh                       # no secrets in the repo
```

Details: [docs/TESTING.md](docs/TESTING.md).

## Layout

```
backend/
  app/
    api/          HTTP only: health, v1/tools, v1/jobs, error handlers, dependencies
    core/         settings, JSON logging, request IDs, security headers, errors
    registry/     THE tool registry (tools.py) and option models (options.py)
    processors/   one processor per tool, all process(inputs, options, workdir) -> outputs
    converters/   LibreOffice and Chromium engines
    security/     safe subprocess runner, magic-byte detection, SSRF guard, limits, filenames
    services/     uploads, job store/runner/dispatch, storage, cleanup, page ranges, downloads
    workers/      RQ worker entrypoint and tasks
  tests/          pytest suite, fixture generators, tool × fixture matrix
frontend/
  src/app/        routes: home, /tools/[slug], offline, sitemap, robots, manifest, OG image
  src/components/ UI: tool runner, page grid, PDF editor, signature pad, croppers, ...
  src/lib/        API client, options-schema → form, page ranges, client engine (pdf-lib, canvas)
  src/workers/    Web Worker for on-device processing
  e2e/            Playwright specs
shared/           test vectors shared by backend and frontend (page ranges)
docs/             PROGRESS, DECISIONS, TEST_REPORT, API, TESTING, DEPLOYMENT, LIMITATIONS, LICENSES, screenshots
scripts/          check-env.sh, check-secrets.sh
```

## Adding a tool

1. Add an options model to `backend/app/registry/options.py`.
2. Write a processor in `backend/app/processors/` and register it in `processors/__init__.py`.
3. Add or update the entry in `backend/app/registry/tools.py` with `status=_LIVE, options=...`.
4. Write tests on generated fixtures, and add a row to `tests/matrix.py`.

The homepage, tool page, options form, API validation and sitemap pick it up automatically.

## Licensing

FREE PDF's own code: license not chosen yet. Ghostscript, PyMuPDF and pdf2docx are AGPL and
optional; see [docs/LICENSES.md](docs/LICENSES.md) before running this as a commercial service.
