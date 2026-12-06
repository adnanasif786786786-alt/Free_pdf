# FREE PDF — Project Rules

## Product
FREE PDF is an original, free, mobile-first web app for PDF and image tools.
No login for basic tools. Original brand: never copy iLovePDF or any
competitor's design, wording, icons or colors.

## Fixed stack (do not change without asking)
- Frontend: Next.js (App Router), TypeScript (strict), Tailwind CSS, lucide-react icons.
- Backend: Python 3.12, FastAPI, Pydantic v2, pydantic-settings.
- Jobs: Redis + RQ worker for heavy work (OCR, Office conversion, PDF to Word).
  Light tasks may run inline.
- PDF/image: pypdf, pikepdf (qpdf), PyMuPDF, Ghostscript, OCRmyPDF + Tesseract,
  LibreOffice headless, pdf2docx, python-docx, openpyxl, python-pptx,
  Playwright (Chromium), Pillow, ReportLab.
- Browser-side: pdf-lib, pdfjs-dist, Web Workers.
- Tests: pytest (backend); Vitest + Playwright (frontend and e2e).
- Deploy: Docker + docker-compose (web, api, worker, redis).

## Architecture rules
1. TOOL REGISTRY is the single source of truth. One entry per tool:
   slug, name, category, description, keywords, accepted MIME types,
   max files, options schema, engine (browser | server | hybrid),
   status (live | coming-soon). Homepage cards, tool pages, routes and
   API validation all read it. Never hardcode tool lists anywhere else.
2. Every server processor uses one interface:
   process(inputs: list[Path], options: OptionsModel, workdir: Path) -> list[Path]
   Processors never touch HTTP. API routes never touch PDF libraries.
3. One generic job API:
   POST /api/v1/jobs (tool slug + files + options) -> job_id
   GET  /api/v1/jobs/{id} (status, progress %, error)
   GET  /api/v1/jobs/{id}/download (single file, or ZIP for many)
   GET  /api/v1/tools and GET /api/health
4. All external binaries (gs, qpdf, soffice, tesseract) run through ONE
   safe subprocess helper: argument lists only (never shell=True),
   timeout, per-job working dir, captured stderr mapped to clear errors.
5. Storage: one directory per job under a configurable temp root,
   UUID filenames, original names used only for display and download
   (sanitized). A cleanup task deletes jobs older than
   FILE_RETENTION_MINUTES (default 60).
6. All config via environment variables, documented in .env.example.

## Quality rules
- No fake features. No button, progress bar or result that does not do
  real work. Unbuilt tools show "Coming soon" and are disabled.
- Validate every output (reopen it, check type and page count) before
  marking a job done.
- Never lower quality silently: keep text as text, keep image resolution
  unless the user picks compression.
- Mobile-first: design at 360px wide first, touch targets at least 44px,
  no horizontal scroll.
- Accessible: semantic HTML, keyboard use, visible focus, alt text,
  WCAG AA contrast, respect prefers-reduced-motion.
- Error messages say what happened and what to do next. No stack traces.

## Working rules
- Preserve working code. Extend, don't rewrite. Never remove features.
- Small modules, type hints everywhere, no dead code.
- Write tests WITH each feature, not later. Generate test fixtures
  (PDF, images, DOCX, scanned pages) with scripts in
  backend/tests/fixtures/. Do not commit large binaries.
- HONESTY: a feature is "tested" only if its test ran and passed here.
  If a dependency (LibreOffice, Tesseract, Ghostscript, Redis, Docker)
  is missing, still write the real code, mark it
  "untested - needs X", and say so in the report.
- Make sensible decisions without asking. Ask only when a choice is
  irreversible or changes scope. Log each decision in
  docs/DECISIONS.md (one line + why).
- Licensing: PyMuPDF, pdf2docx and Ghostscript are AGPL. Keep them
  behind processors so they can be swapped. Record in docs/LICENSES.md.

## Tracking files (update every phase)
- docs/PROGRESS.md: every tool/feature as Done / Partial / Not started,
  and Tested / Untested (with reason).
- docs/DECISIONS.md
- README.md: setup, run, test.

## End-of-phase report (always this format, then STOP and wait)
1. Built: what now works, by feature.
2. Verified: exact commands run and results (test counts, pass/fail).
3. Untested: what and why.
4. Known issues and limitations.
5. Files changed (short summary).
6. Next phase preview + any decision you need from me.
