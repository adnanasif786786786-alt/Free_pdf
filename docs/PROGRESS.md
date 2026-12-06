# Progress

Updated at the end of every phase. "Tested" means a test ran and passed in
the build environment; anything else says why not.

**Status: all 12 phases built. v2 (advanced features): all 9 stages done. 49 tools live (the original 45 + 4 new). Not deployed.**
v2 summary, file list and test results: [V2_DELIVERABLES.md](V2_DELIVERABLES.md).

| Check | Result in the build environment |
|---|---|
| Backend pytest | 305 passed, 11 skipped (engines or packages missing here), 1 slow matrix test deselected (v1 at the end of Phase 12: 241 passed) |
| Tool × fixture matrix | 285 pass, 93 clear messages, 0 crashes, 9 untested (no Ghostscript/OCRmyPDF here) |
| Large file (220 pages, 96 MB) | 10 tools, all done; ≤ 11 s and ≤ 453 MB each |
| Frontend unit tests | 147 passed (offline Vitest shim) |
| Browser E2E (Chrome, phone viewports, offline harness) | Phases 3–10 flows and v2 Stages 3–7 pass; v1 flows A/B-checked against the v1 checkpoint |
| mypy --strict (71 backend files), tsc --strict (24 non-React frontend files) | Clean |
| Viewport + accessibility audit (5 widths × light/dark) | Clean; WCAG AA contrast on every token pair |
| **Still to run with network access** | FastAPI route tests, `next build`, ESLint, Ruff, real Vitest/Playwright/axe, Lighthouse, Redis/RQ, Docker build, pip-audit/npm audit, Ghostscript/OCRmyPDF/PyMuPDF/pdf2docx paths, real phones |

## How frontend checks run in the build environment

Package installs are blocked there, so frontend checks use two offline
harnesses that live outside the repo (not real Vitest / Next):
- **Unit tests:** every `*.test.ts` runs on Node's test runner via a small
  Vitest-compatible shim.
- **Render check:** pages are server-rendered with React 19 and stubbed
  `next/link` / `lucide-react`, styled with the real Tailwind 4.3 compiler,
  then opened in Chrome via Playwright to screenshot and measure
  `scrollWidth` at several widths in light and dark mode.
Real `npm test`, `npm run lint`, `tsc` and `next build` still need to be run
after `npm install`.

## Phase log

### Phase 2 — Brand and UI: Done
| Feature | Status | Tests |
|---|---|---|
| Logo (SVG mark + wordmark), favicon, tokens (color, radius, shadow, touch size) | Done | Render-checked |
| Light/dark: system default + toggle saved in localStorage, no-flash init script | Done | Render-checked both themes; toggle click untested (needs real Next runtime) |
| Navbar with mobile drawer (Esc closes, focus returns) | Done | Rendered; interaction untested |
| SearchBar (name, keywords, description; ranked) | Done | Tested (6 unit tests) |
| CategoryTabs, ToolCard, Button, Badge, FAQ accordion (native details), Footer | Done | Rendered |
| Homepage: hero, popular, all tools by category, why, how it works, FAQ | Done | Render-checked at 360/1024 px, no horizontal scroll |
| /tools/[slug] shared ToolPage: title, description, upload area, how-to, FAQ; coming-soon disabled | Done | Render-checked; content helpers tested (3 unit tests) |
| SEO: per-tool metadata, sitemap.xml, robots, Open Graph image | Done | Untested - needs Next runtime |
| Motion: subtle rise-in, disabled by prefers-reduced-motion | Done | Rendered |
| Lighthouse scores | — | Untested - needs Next build + Lighthouse |


## Foundation (Phase 1)

| Feature | Status | Tests |
|---|---|---|
| Folder layout | Done | n/a |
| Tool registry (45 tools, all coming-soon) | Done | Tested (9 tests) |
| Processor interface + lookup, live⇔processor invariant | Done | Tested (7 tests) |
| Safe subprocess runner (no shell, timeout, process-group kill, minimal env, stderr hints) | Done | Tested (9 tests) |
| Filename sanitizing | Done | Tested (15 cases) |
| Job storage (UUID dirs, job.json, symlink-safe lookup) | Done | Tested |
| Retention cleanup + background loop | Done | Tested (expired dir deleted, fresh kept, non-job/symlink ignored) |
| JSON logging with request IDs | Done | Tested |
| Request-ID middleware (pure ASGI) | Done | Tested |
| Settings via pydantic-settings | Done | Untested - needs pydantic-settings installed |
| FastAPI app, routes, `{code,message}` error handlers | Done | Untested - needs fastapi + httpx (tests written: tests/test_api.py) |
| RQ worker entrypoint | Done | Untested - needs redis-py + rq |
| Next.js app shell, design tokens (light/dark), homepage listing tools | Done | Untested - needs next, react types, tailwind postcss |
| Typed API client + grouping helper | Done | tsc passed; logic smoke-checked with tsx; Vitest suite untested - needs vitest |
| ESLint config | Done | Untested - needs eslint + eslint-config-next |
| Dockerfiles (non-root), docker-compose | Done | `docker compose config` valid; build untested - Docker daemon not available |
| Makefile, .env.example, README, docs | Done | n/a |

## Tools

Status values: Not started / Partial / Done. All tools are registered and
shown as "Coming soon".

| Category | Tool | Status | Tests |
|---|---|---|---|
| Organize | Merge PDF | Done (pypdf) | Tested (3) + browser E2E: reorder then merge |
| Organize | Split PDF | Done (pypdf) | Tested (4) + E2E: ranges → ZIP, mode switch |
| Organize | Extract pages | Done (pypdf) | Tested + E2E: pick pages on grid |
| Organize | Remove pages | Done (pypdf) | Tested (2) |
| Organize | Organize pages | Done (pypdf) | Tested (2) + E2E: rotate, remove, drag |
| Organize | Rotate PDF | Done (pypdf) | Tested: 6 processor tests + runner + browser E2E (harness) |
| Organize | Add blank pages | Done (pypdf) | Tested (2) |
| Organize | Duplicate pages | Done (pypdf) | Tested (2) |
| Optimize | Compress PDF | Done (pikepdf + Pillow; Ghostscript path when installed) | Tested (5) + E2E summary; Ghostscript path untested - needs gs |
| Optimize | Repair PDF | Done (qpdf → Ghostscript → PyMuPDF) | qpdf path tested on truncated PDF; gs/PyMuPDF paths untested - need gs / pymupdf |
| Optimize | Flatten PDF | Done (pikepdf) | Tested + E2E |
| Optimize | Remove metadata | Done (pikepdf) | Tested (Info + XMP gone, bytes checked) + E2E |
| Optimize | OCR PDF | Done (OCRmyPDF when installed, else built-in pdftoppm + Tesseract overlay) | Built-in engine tested (4) + E2E; OCRmyPDF path untested - needs ocrmypdf |
| Optimize | PDF to PDF/A | Done (OCRmyPDF or Ghostscript; veraPDF check if installed) | Untested - needs ocrmypdf or gs (honest 503 when missing is tested) |
| Convert to PDF | Word to PDF | Done (LibreOffice) | Tested + E2E |
| Convert to PDF | Excel to PDF | Done (LibreOffice) | Tested |
| Convert to PDF | PowerPoint to PDF | Done (LibreOffice) | Tested (1 page per slide) |
| Convert to PDF | Images to PDF | Done (img2pdf, lossless) | Tested (order, JPEG byte-for-byte, EXIF, alpha, A4/Letter, margins) + E2E |
| Convert to PDF | HTML to PDF | Done (Playwright Chromium) | Tested (CSS + image pixels, footer page numbers, SSRF) + E2E |
| Convert to PDF | Text to PDF | Done (ReportLab, DejaVu font) | Tested (Unicode, wrapping, multi-page) |
| Convert to PDF | CSV to PDF | Done (ReportLab table) | Tested (pagination, repeated header) |
| Convert from PDF | PDF to Word | Done (pdf2docx if installed, else LibreOffice; OCR first for scans) | LibreOffice path tested (heading, paragraph, table text survive; scan OCR'd first); pdf2docx path untested - needs pdf2docx |
| Convert from PDF | PDF to Excel | Done (pdfplumber) | Tested (numbers stored as numbers) + E2E |
| Convert from PDF | PDF to PowerPoint | Done (python-pptx, page images + notes) | Tested |
| Convert from PDF | PDF to JPG | Done (pdftoppm, 72/150/300 dpi) | Tested + E2E (ZIP) |
| Convert from PDF | PDF to PNG | Done (pdftoppm) | Tested |
| Convert from PDF | PDF to HTML | Done (pdftohtml single file; text fallback) | Tested |
| Convert from PDF | PDF to Text | Done (pypdf plain/layout) | Tested |
| Images | Convert image | Done (Pillow) | Tested (3 formats, transparency, EXIF, metadata) + E2E |
| Images | Compress image | Done | Tested (quality vs size, target size, never grows) + E2E |
| Images | Resize image | Done (Lanczos) | Tested (7 size rules, batch) + E2E |
| Images | Crop image | Done (cropper + presets) | Tested (free box, 3 presets) + E2E drag |
| Images | Rotate image | Done | Tested (rotate, mirror) |
| Edit | Edit PDF | Done (editor + pypdf/ReportLab overlay) | Tested (coordinates incl. rotated pages, shapes, image, path) + E2E |
| Edit | Watermark PDF | Done | Tested (text on chosen pages, image) |
| Edit | Add page numbers | Done | Tested (format, start, position) |
| Edit | Header and footer | Done | Tested (tokens) |
| Edit | Crop PDF | Done (visual cropper over page 1) | Tested |
| Edit | Sign PDF | Done (draw / type / upload) | Tested + E2E (drawn) |
| Edit | Fill PDF form | Done (fields detected with pdf.js) | Tested (values saved, flatten) + E2E |
| Edit | Insert pages | Done | Tested |
| Security | Protect PDF | Done (AES-256, permissions) | Tested + E2E (password never stored or logged) |
| Security | Unlock PDF | Done (correct password only) | Tested |
| Security | Redact PDF | Done (PyMuPDF if installed, else page-to-image burn-in) | Image path tested (text and bytes gone, verified) + E2E; PyMuPDF path untested - needs pymupdf |
| Security | Compare PDF | Done (visual + text diff report) | Tested + E2E |

### Phase 3 — Upload, jobs and download: Done
| Feature | Status | Tests |
|---|---|---|
| FileDropzone (drag/drop, browse, mobile picker, accept from registry, multiple) | Done | Browser E2E (harness) |
| File list: name, size, PDF first-page thumbnail (pdf.js) / image preview, remove, reorder | Done | Browser E2E: thumbnail renders |
| Client validation from registry + limits (type, count, size, total) | Done | Tested (6 unit tests) + E2E |
| Real upload progress (XHR bytes), status polling with backoff, result panel, retry, start over | Done | Tested (5 unit tests) + E2E |
| Options form generated from each tool's JSON Schema | Done | Tested (2 unit tests) + E2E |
| Streamed multipart upload to disk, per-file and per-job limits enforced mid-stream | Done | Tested (6 tests) |
| Type detection by magic bytes (.exe renamed .pdf rejected) | Done | Tested (8 tests) + E2E |
| Filename sanitizing, "../" neutralized, UUID storage names | Done | Tested |
| Job status store: Redis (shared with worker) or in-memory fallback | Done | Memory store tested; Redis store untested - needs redis-py |
| Inline runner for light tools, RQ queue for heavy tools | Done | Inline tested; RQ enqueue tested with fake queue; real RQ untested - needs rq + Redis |
| Output validation (reopen PDF/image/Office/ZIP) before marking done | Done | Tested |
| Download with Content-Type + RFC 5987 Content-Disposition; many outputs → ZIP | Done | Tested (helpers); HTTP route untested - needs fastapi |
| Per-IP upload rate limit (sliding window) | Done | Tested |
| Shared page-range parser (backend + frontend, same JSON cases) | Done | Tested (21 backend + 21 frontend cases) |
| Rotate PDF live through the pipeline | Done | Tested + E2E |
| Playwright E2E specs (mobile + desktop projects) | Written | Run via an offline harness with the same backend services on Starlette and Chrome (Pixel 7): upload → rotate 180° → download → all pages 180°; fake PDF rejected; no horizontal scroll. Real `npm run test:e2e` untested - needs @playwright/test + fastapi |

### Phase 4 — Core PDF tools: Done
| Feature | Status | Tests |
|---|---|---|
| Merge, Split (ranges / every N / each page → ZIP), Extract, Remove, Organize, Add blank, Duplicate | Done | 17 tests on generated multi-page, mixed-size (A4/Letter/landscape), image fixtures: page count, order (by text), rotation, size, `qpdf --check` |
| Rotate completed with page picking on the grid | Done | Tested |
| Compress: 3 levels; Ghostscript presets when installed, else pikepdf + Pillow image re-encoding; pikepdf structural optimization always | Done | Output valid, smaller, text extractable at every level; stronger level is smaller; already-small file returns original with a note. Ghostscript path untested - needs gs |
| Size summary (before / after / % saved) shown in the result panel | Done | Browser E2E |
| Shared PageGrid (pdf.js thumbnails, lazy rendering): tap-to-select synced with the range box; order mode with drag (pointer events, touch + mouse), move buttons, rotate, remove, reset | Done | 6 unit tests + browser E2E (Pixel 7) |
| Shared page-range parser used by both grid and API | Done | Shared JSON cases |
| Encrypted input | Done | Clear message pointing to Unlock PDF (tested) |

### Phase 5 — Optimize and OCR: Done
| Feature | Status | Tests |
|---|---|---|
| OCR: language picker from installed Tesseract languages (20 here), skip/force pages with text, auto-rotate, deskew (OCRmyPDF only), runs in worker with per-page progress | Done | Scanned fixture becomes searchable with expected words; original image and page size unchanged; sideways scan detected and rotated; pages with text skipped; unknown language rejected; browser E2E |
| Repair: qpdf, then Ghostscript, then PyMuPDF; reports which worked | Done | Truncated PDF (xref cut off) repaired; hopeless file gives clear failure |
| Flatten: form fields + annotations into page content | Done | No fields remain, value still visible |
| Remove metadata: Info dictionary + XMP + page-level metadata; before/after summary | Done | Author/title/XMP gone, even from raw bytes |
| PDF/A-2b via OCRmyPDF or Ghostscript; veraPDF validation or "not validated" label | Done | Untested - needs ocrmypdf or gs |
| Long option lists render as a dropdown | Done | Browser E2E |
| Processor progress hook (`report_progress`) | Done | Used by OCR and Repair |

### Phase 6 — Conversion engine: Done
| Feature | Status | Tests |
|---|---|---|
| Office → PDF via LibreOffice headless: per-job user profile, timeout, one retry | Done | Word/Excel/PowerPoint fixtures convert; corrupt file fails clearly |
| Images → PDF (img2pdf): EXIF orientation, fit/A4/Letter, auto orientation, margins, user order, JPEG kept byte-for-byte | Done | 3 tests + E2E |
| HTML (upload or URL) → PDF via Chromium: size, orientation, margins, backgrounds, header/footer with page numbers, print CSS | Done | Red banner and blue image verified by pixel; footer "Page 1 of 1" |
| SSRF protection: URL checked; every browser sub-request checked (private, loopback, link-local, metadata, file:, credentials blocked) | Done | 12 tests incl. an uploaded page that tries to fetch 127.0.0.1 (0 hits) + E2E |
| TXT / CSV → PDF (ReportLab, Unicode font, paginated table with repeated header) | Done | Tested |
| PDF → Word (pdf2docx, LibreOffice fallback, OCR first for scans) | Done | LibreOffice path tested |
| PDF → Excel (pdfplumber tables, one sheet per table, numbers as numbers) | Done | Tested |
| PDF → PowerPoint (one slide per page image; text in notes; honest summary) | Done | Tested |
| PDF → JPG/PNG (72/150/300 dpi, page selection, many pages → ZIP), HTML, TXT | Done | Tested |
| "What may not convert perfectly" note per converter (registry `note`) | Done | E2E |
| HTML to PDF works without a file (URL only; registry `min_files: 0`) | Done | E2E |
| Real-browser E2E: Word→PDF, images→PDF reordered, PDF→JPG ZIP, PDF→Excel, HTML→PDF, private URL refused | Done | Harness |

### Phase 7 — Image tools: Done
| Feature | Status | Tests |
|---|---|---|
| Convert JPG/PNG/WebP (all directions); HEIC input when pillow-heif is installed | Done | 3 formats tested; HEIC untested - needs pillow-heif |
| Compress: quality slider, optional target size (binary search), PNG palette reduction, never returns a bigger file | Done | Tested |
| Resize: pixels or %, aspect lock on, no upscaling unless asked, Lanczos | Done | 7 rule cases + batch |
| Crop: touch cropper (drag box, 44px corner handle) with Free / 1:1 / 4:3 / 16:9; same area for each image in a batch | Done | 4 server tests, 4 crop-math unit tests, browser drag |
| Rotate/flip | Done | Tested |
| EXIF orientation applied, ICC profile kept, optional metadata strip | Done | Tested |
| Transparency kept for PNG/WebP; JPG flattened on chosen background (color picker, default white) | Done | Tested + E2E (field hidden for WebP) |
| Batch → ZIP | Done | E2E |
| Decompression-bomb guard (100 MP) | Done | Tested |
| Image to PDF / PDF to image reuse the Phase 6 converters | Done | — |

### Phase 8 — Editor and security: Done (all 45 tools live)
| Feature | Status | Tests |
|---|---|---|
| Editor: pdf.js page view, page navigation, zoom buttons + two-finger pinch, toolbar (text with size/color, image, rectangle, ellipse, highlight, freehand, signature), select/move/resize/delete, undo/redo, touch | Done | 3 state unit tests + browser E2E (text position checked in output, rectangle, undo/redo) |
| Save: browser sends an edit list (page fractions); server draws it with ReportLab and maps it onto rotated pages correctly | Done | Coordinates verified on normal and rotated pages |
| Sign: draw / type / upload signature pad, placed and movable on the page | Done | E2E (drawn) |
| Watermark (text/image, opacity, position, pages), Page numbers (position, format, start), Header/footer ({page}, {pages}, {date}), Crop PDF (visual), Insert pages | Done | Tested |
| Fill forms: fields detected in the browser (pdf.js), filled server-side, optional flatten | Done | Tested + E2E |
| Protect (AES-256, user/owner passwords, print/copy/edit permissions) / Unlock (correct password only, no cracking) | Done | Tested + E2E |
| Passwords: masked inputs, never stored in the job record or logs, passed to the processor in memory only; tools with passwords always run inline | Done | Tested (record JSON, server log, registry rule) |
| Redact by search text, regex, presets (emails, phones, long numbers) or drawn boxes; true removal; verified by re-extracting text | Done | Tested + E2E |
| Compare: side-by-side pages with changes highlighted in red + text diff | Done | Tested + E2E |
| Regression: locked PDFs pass the runner's output check | Fixed | Found by browser E2E; test added |

### Phase 9 — Browser-side processing: Done
| Feature | Status | Tests |
|---|---|---|
| pdf-lib processors in a Web Worker: Merge, Split, Rotate, Extract, Remove, Organize, Add blank, Duplicate (same options, names and errors as the server) | Done | 6 unit tests + byte-level parity check against the Python processors on the same fixture: page order, page size, rotation and file names match for all 8 tools |
| Image tools on the device via OffscreenCanvas: convert, resize, compress (JPEG/WebP) | Done | Resize arithmetic shares the server's test cases; browser E2E (PNG resize on device) |
| Engine selector from the registry `engine` field + total size + `navigator.deviceMemory`; images with EXIF/ICC (or PNG compression, HEIC) go to the server so nothing is lost | Done | 3 unit tests + E2E (EXIF JPEG went to the server) |
| Automatic fallback to the server when browser processing fails; input problems are shown instead | Done | E2E: worker blocked → completed on the server |
| Same options UI for both engines; "Processed on your device" badge; ZIP built in the browser for many outputs | Done | E2E; ZIP CRC unit test |
| Heavy tools (OCR, Office, PDF to Word…) stay on the server | Done | Engine unit test |
| Merge with the API blocked (proves local) | Done | Harness E2E: 0 API calls; spec in e2e/device.spec.ts |

### Phase 10 — Mobile UX polish: Done
| Feature | Status | Tests |
|---|---|---|
| One flow on every tool with a step indicator (Select tool › Upload › Configure › Process › Preview › Download) | Done | Browser E2E |
| Mobile: sticky bottom action button (safe-area aware), large drop area, simple settings in a native-dialog bottom sheet (Esc, focus trap), big widgets (page grid, editor, croppers) inline | Done | Browser E2E at 360px |
| Result preview (first-page thumbnail or image) and Web Share API where supported | Done | Preview E2E; Share needs a real phone - untested |
| PWA: manifest, PNG + maskable icons, service worker (cache-first static, network-first pages), offline page; on-device tools keep working offline on pages opened before | Done | Manifest/icons generated; service worker untested - needs a production `next build` |
| Accessibility: labels, names, alt text, focus order, visible focus, reduced motion, 44px touch targets; WCAG AA contrast for every token pair in light and dark | Done | 24 contrast unit tests; audit found and fixed small page-grid buttons |
| Audit at 360 / 390 / 768 / 1024 / 1440 px with device emulation (Galaxy S8, iPhone 13, iPad Mini, desktop), light + dark | Done | `scrollWidth <= innerWidth` on all 40 combinations; offline accessibility audit clean; 25 screenshots in docs/screenshots/ |
| axe-core (serious/critical) | Written (e2e/mobile-audit.spec.ts) | Untested - needs @axe-core/playwright; an equivalent offline check (names, labels, alt, duplicate ids, target size, focus) passed |

**Real-device testing is still needed** (iOS Safari and Android Chrome on actual phones): emulation doesn't cover real touch latency, on-screen keyboards, the share sheet, PWA install prompts or memory limits on low-end devices.

### Phase 11 — Testing, security and performance: Done
| Feature | Status | Tests |
|---|---|---|
| Fixture generator: text, images, tables, multi-page, several fonts (incl. Unicode TTF), mixed sizes (A4/Letter/landscape), scanned, multi-column, encrypted, corrupted, large (220 pages, ~96 MB) | Done | Used by the matrix |
| Every tool against every relevant fixture → docs/TEST_REPORT.md | Done | 0 crashes; found and fixed 1 bug (Unlock on a damaged file) |
| Upload validation review | Done | Magic bytes, size limits mid-stream, page cap (3,000), pixel cap (100 MP), path traversal, filename sanitizing |
| Rate limits on all endpoints (per IP: 300/min API-wide, 20/min uploads) | Done | Limiter tested; HTTP test written (needs fastapi) |
| Subprocess audit: no shell anywhere, timeouts, process-group kill, `prlimit` memory + CPU caps, container limits (mem, CPU, PIDs, no-new-privileges, all capabilities dropped) | Done | Audit test scans the app for shell use; a runaway 1 GB allocation is stopped |
| SSRF tests for URL to PDF; path traversal tests | Done | Tested |
| Decompression bombs: Pillow pixel limit (warning band treated as error), PDF page-count cap | Done | Tested |
| Security headers on API (CSP `default-src 'none'`, nosniff, DENY, Referrer-Policy, HSTS in production) and web (CSP, nosniff, DENY, Permissions-Policy, HSTS) | Done | Middleware tested |
| CORS locked to the frontend origin; `*` refused in production | Done | Settings validator; HTTP test written |
| Secrets check (`scripts/check-secrets.sh`) | Done | Clean |
| pip-audit / npm audit | — | Untested - need network access (run before release) |
| Heavy jobs only in the worker; inline (light) jobs capped by a semaphore (`INLINE_JOB_CONCURRENCY`) | Done | Dispatcher tests |
| Streamed uploads and downloads; file type detection moved off the event loop | Done | — |
| Large-file run with memory profile; hotspot fixed (pypdf duplicate-object pass skipped above 150 pages: rotate on 96 MB went from 10.7 s to ~1 s) | Done | See TEST_REPORT.md |

### Phase 12 — Final packaging: Done
| Check | Result |
|---|---|
| `python -m compileall` | Passed |
| `tsc` | Strict check passed on all non-React code; full `tsc --noEmit` needs `npm install` (React/Next types) |
| Dependency lists | Every backend import is in requirements.txt and every frontend import is in package.json (checked by script) |
| `docker compose config` | Valid; `docker compose build` untested - Docker daemon not available |
| Full test run | See summary at the top and TEST_REPORT.md |
| Docs | README, API, TESTING, DEPLOYMENT, LIMITATIONS, LICENSES, DECISIONS, PROGRESS, TEST_REPORT |
| Clean ZIP | No node_modules, .venv, caches, test outputs or .env; fresh unzip re-tested |

## v2 — Advanced features

### Stage 1 — Gap report: Done
`docs/FEATURE_GAP_REPORT.md`.

### Stage 2 — Architecture, libraries, costs: Done
`docs/V2_ARCHITECTURE.md`; default decisions in DECISIONS.md.

### Stage 3 — Batch processing + recent files + UX: Done
| Feature | Status | Tests |
|---|---|---|
| `batch` flag on 20 single-file tools (up to 20 files, each processed on its own) | Done | Tested (registry test) |
| Per-file results: one bad file doesn't fail the others; job fails only if all fail | Done | Tested (runner tests: per-file outputs, partial failure, all fail, duplicate names) |
| `GET /api/v1/jobs/{id}/files/{n}` (one output) and `DELETE /api/v1/jobs/{id}` (delete now) | Done | Tested through the Starlette harness in Chrome; FastAPI route tests written, skipped here (no FastAPI) |
| Job status adds `inputs`, `outputs[].source/url`, `file_results`, `created_at`, `expires_at` | Done | Tested (runner + E2E) |
| On-device batch for browser tools (rotate etc.); falls back to the server on any non-input error | Done | E2E: 3 files with API blocked; broken file → server batch "2 of 3 done" |
| Result panel: per-file list with own download, failed files listed, "Download all (ZIP)", before/after sizes and % | Done | E2E (server + device) |
| Before/after preview (input vs result, first page or image) | Done | E2E: both previews rendered |
| "Delete from server now" on results and in Recent files | Done | E2E: delete → status 404 |
| Recent files (device-only, 30 entries, re-download while on server, expiry shown, remove, clear, turn off = clear) | Done | 8 unit tests + E2E on `/recent` |
| Recently used tools row on the home page | Done | Unit tests; row render untested in Chrome (home page isn't hydrated by the harness) |
| Better search: typo tolerance (swap counts as one edit), synonyms, non-Latin letters kept (for Urdu) | Done | 6 new unit tests |
| Checks after Stage 3 | Backend pytest 247 passed, 10 skipped; frontend 123 unit tests pass; tsc --strict clean on lib files; E2E `e2e-stage3` 6/6 pass, no page errors | |

### Stage 4 — Urdu interface + right-to-left: Done
| Feature | Status | Tests |
|---|---|---|
| English default; one-tap switch (shows "اردو" / "English"), saved in a cookie for a year | Done | E2E: switch sets `fp_locale`, page reloads with `lang="ur" dir="rtl"`; switch back |
| Typed catalogs: 236 interface strings; Urdu must cover every key (type + test check placeholders match) | Done | Unit tests |
| Tool names, descriptions, keywords and notes in Urdu from the backend registry (single source) | Done | Backend test: every tool and category has Urdu; note presence matches English |
| Option labels, choices and help (186 phrases incl. errors and summaries), on-device errors, result summaries translated; unknown text stays English | Done | Unit tests |
| Server errors shown in Urdu by error code (all 49 backend codes covered) | Done | Unit test + E2E (Protect PDF weak password) |
| RTL layout: logical CSS (start/end), mirrored arrows/chevrons, mixed-direction values isolated (`<bdi>`) | Done | E2E: search icon on the right; no sideways scroll at 360/390/768, light + dark |
| Search finds tools by Urdu or English text in either language | Done | Unit test |
| Noto Nastaliq Urdu self-hosted from `@fontsource` (copied on `npm install`), falls back to system Arabic-script fonts | Written | **Untested**: package can't be installed here; screenshots use the system's fallback font |
| Checks after Stage 4 | Backend 248 passed; frontend 133 unit tests; tsc --strict clean on lib + i18n; E2E stage 4 (7 checks) and stage 3 (English regression) pass, no page errors | |

### Stage 5 — Form creation + advanced comparison: Done
| Feature | Status | Tests |
|---|---|---|
| New tool **Create PDF form** (46 tools now): text boxes (one or several lines), checkboxes, radio groups, dropdowns; real AcroForm fields | Done | 16 backend tests; E2E: place 3 fields on a phone, download, fields read back |
| Fields keep existing page content and existing form fields; clashing names get a number | Done | Tested (create twice on the same PDF) |
| Own appearance streams (border, value, vector tick, radio dots) so fields look right without viewer help; viewers are asked to redraw only for text outside WinAnsi (e.g. Urdu) | Done | Tested: rendered with Poppler, checked box visibly darker |
| Rotated pages: field positions mapped onto the page and `/MK /R` set | Done | Tested (rect stays on page, R=90); visual check on rotated pages untested |
| Form builder in the editor ("form" mode): tap or drag to place, move/resize, rename, choices, starting value; checks names and choices before sending | Done | 9 unit tests + E2E |
| Fill PDF form: radio groups (server + browser), starting values shown | Done | Backend round-trip test; E2E fills text, radio and checkbox |
| Fill PDF form keeps the form's own appearances unless text needs the viewer (fixes ticks drawn with a missing font) | Done | Tested |
| **Compare PDF**: word-level method (new default) — added / removed / changed with positions, aligned across the whole document (moved text still matches) | Done | 7 backend tests |
| Report PDF: old and new pages side by side with green/red/amber boxes and numbered changes, then a change list | Done | Tested (text in report); checked visually |
| `changes.json` + interactive viewer: counts, previous/next change, highlights on both pages, list of all changes; stacked on phones | Done | E2E |
| Visual (pixel) method kept as an option; used automatically when a PDF has no text | Done | v1 test pinned to `method="pixels"`; fallback tested |
| Multi-file results list each file with its own download (first 20) | Done | E2E (compare report download) |
| **Bug fixed (v1):** CSV to PDF crashed if another tool had used the shared font first in the same worker process | Fixed | Regression test |
| Checks after Stage 5 | Backend 272 passed; frontend 144 unit tests; E2E stages 3, 4, 5 all pass on a fresh harness, no page errors | |

### Stage 6 — AI PDF Assistant: Done (real-service calls untested here)
| Feature | Status | Tests |
|---|---|---|
| New tool **AI PDF Assistant** (47 tools), new "AI tools" category; own page, not a file job | Done | Registry tests (all 45 v1 tools still present) |
| Providers: Claude Messages API and any OpenAI-compatible endpoint (self-hosted Ollama); off by default; key only in server env | Done | Request shape, headers (`x-api-key`, `anthropic-version: 2026-10-21`), parsing tested with a fake transport |
| Retries follow `retry-after` / `x-should-retry` (max 2), clear errors for 401/403/413/429/529, refusals and empty answers are errors (never made-up text) | Done | Tested |
| Real network code path over HTTP | Done | Tested against a **local HTTP server** that speaks the Messages API shape — **not** the real Claude API (no network here) |
| Consent required per document; PDF deleted right after its text is read; text deleted with the normal cleanup or "End and delete" | Done | Tested + E2E |
| Short PDFs whole in a cached system prompt; long PDFs: BM25 retrieval for questions, map-reduce (≤10 calls) for summaries | Done | Tested |
| Actions: ask (with follow-up history), summary, key information, explain a paragraph, practice questions; answer in English or Urdu | Done | Tested + E2E |
| Page citations parsed and checked against the real page count; shown as page chips | Done | Tested + E2E |
| Document text treated as untrusted (inside `<document>`, rules say never follow it) | Done | Tested that the text stays inside the tags; model behaviour itself untested |
| Daily per-IP limit (`AI_DAILY_REQUESTS_PER_IP`), page cap, output cap, request size caps | Done | Limiter tested; FastAPI route tests written, skipped here |
| Browser never calls an AI service directly | Done | E2E: all non-site requests blocked, none attempted |
| When AI is off: plain message, nothing to click | Done | E2E |
| Answers rendered from light Markdown into React text (no HTML injection), `dir="auto"` for Urdu answers | Done | Unit tests + E2E |
| Checks after Stage 6 | Backend + AI tests pass; frontend unit tests pass; E2E stage 6 (5 checks) pass with no page errors | |
| **Still to do on a machine with network** | Set `AI_PROVIDER`, `AI_API_KEY`; run `tests/test_api_ai.py`; try real questions and check answer quality and citations | |

### Stage 7 — Translation + PDF to Audio: Done (real AI service and real voices untested here)
| Feature | Status | Tests |
|---|---|---|
| New tool **Translate PDF** (48 tools): 16 languages incl. Urdu↔English, auto-detect source, "translation only" or "side by side" | Done | 8 backend tests + E2E |
| Reads headings, paragraphs and tables in reading order (tables translated cell by cell) | Done | Tested |
| Engines: the AI provider (default, best for Urdu) or a self-hosted LibreTranslate | Done | AI path tested with a fake model and over HTTP to the local mock in E2E; LibreTranslate client tested with a fake transport — **neither real service tried** |
| Model output must be a same-length JSON array; bad replies are split and retried, then fail clearly (never partial or invented text) | Done | Tested |
| Output PDF built as HTML and printed by Chromium: correct Urdu/Arabic shaping and right-to-left layout | Done | Tested with real Chrome; checked visually |
| Consent box required before any text is sent | Done | Tested + E2E |
| New tool **PDF to Audio** (49 tools): pick pages, voice and speed; one MP3 with a player on the result | Done | 7 backend tests + E2E |
| Voices found at start-up: Piper (natural) and eSpeak NG (basic, incl. Urdu); "auto" picks by the text's script | Done | Tested with a **stub Piper** that writes real WAVs; eSpeak listing parser tested — **no real voice engine here** |
| Text cleanup for listening: running headers/footers removed, hyphenation and line wraps joined, sentence-sized chunks (Urdu "۔" too) | Done | Tested |
| MP3 encoding with ffmpeg (mono, 64 kbit/s), MP3 output type and validation | Done | Tested with real ffmpeg |
| `run_binary` can pass text on stdin (default unchanged) | Done | Existing runner tests pass |
| Docker image: espeak-ng, ffmpeg; Noto Nastaliq/Naskh already via fonts-noto-core | Written | Docker build untested here |
| Result panel: before/after only when input and output are the same kind; audio player full width | Done | E2E |
| Checks after Stage 7 | Backend 303 passed; frontend 147 unit tests; E2E stage 7 (3 checks) pass, no page errors | |

### Stage 8 — Test everything: Done
| Check | Result | Notes |
|---|---|---|
| Backend pytest | 305 passed, 11 skipped | Skips: FastAPI route tests (FastAPI not installed here), engines missing here |
| Tool × fixture matrix incl. the 4 new tools | **310 pass**, 101 handled with a clear message, **0 fail**, 9 untested (PDF/A needs Ghostscript) | See TEST_REPORT.md |
| Large file (220 pages, 96 MB) | 10 tools OK | |
| Frontend unit tests | 147 passed | tsc --strict clean |
| E2E v2 stages | Stage 3: 6, Stage 4: 6, Stage 5: 3, Stage 6: 5, Stage 7: 3 — all pass | No page errors |
| Regression of the original 45 tools | v1 browser scripts run against the v1 checkpoint and v2 (A/B): same results except intended changes | One Phase 8 signing step fails identically on v1: script issue |
| Repo spec `e2e/rotate.spec.ts` | Fixed (was broken since v1 Phase 10 on phones); 5/5 | |
| Viewport + accessibility audit | Clean, 15 pages × 5 widths × light/dark, incl. Urdu | Fixed: header shrink, toggle tap size, `/recent` heading, checkbox target |
| Bugs found and fixed | URL-only job crash in the new runner (regression test added); translate on encrypted/damaged PDFs now a clear message | |

### Stage 9 — Documentation and final package: Done
| Item | Status |
|---|---|
| V2_DELIVERABLES.md (features, files, results, limits, licences, setup) | Done |
| README, API, TESTING, PROGRESS, LIMITATIONS, LICENSES, DECISIONS updated | Done |
| Lint-only reformatting of untouched v1 files reverted (no behaviour changes in v1 files beyond the listed ones) | Done; suite re-run: 305 passed |
| Final ZIP | Done |

