# Decisions

One line per decision, with the reason.

## Phase 1

- **Prefer pypdf/pikepdf over PyMuPDF wherever they can do the job.** Keeps AGPL code (PyMuPDF) limited to the few tools that need it (redaction, editor, table detection), so FREE PDF stays easy to relicense or sell later.
- **Registry entries are Python objects with an internal `options_model`; the API exposes its JSON Schema as `options_schema`.** One definition drives validation on the server and the options UI on the client.
- **A tool is `live` only if a processor is registered (enforced by `test_live_status_matches_registered_processors`).** Prevents fake "live" tools.
- **`POST /api/v1/jobs` returns 404 for unknown tools and 501 `tool_not_available` for coming-soon tools; job lookups return 404.** Real answers instead of fake success until Phase 3 builds the pipeline.
- **Engine plan set now: 8 page-organizing tools + image convert/resize/compress are `hybrid`, everything else `server`.** Phase 9 plugs into the existing field instead of reshaping the registry.
- **Subprocess runner starts each binary in its own process group and kills the group on timeout.** LibreOffice and Ghostscript spawn children that would otherwise survive a timeout.
- **Subprocess runner passes a minimal environment (PATH, HOME/TMPDIR = job workdir, UTF-8 locale).** Secrets in the API's env never reach external tools; LibreOffice gets a per-job profile dir for free.
- **Cleanup only deletes directories whose names are valid job IDs and never follows symlinks; age comes from `job.json`, falling back to mtime.** A misconfigured TEMP_ROOT can't wipe unrelated files.
- **Request-ID middleware is pure ASGI and accepts a client `X-Request-ID` only if it matches `[A-Za-z0-9-]{8,64}`.** Testable without FastAPI and blocks header/log injection.
- **JSON logging uses the standard library instead of structlog.** One less dependency; covers what we need.
- **Error responses are exactly `{code, message}`; the request ID travels in the `X-Request-ID` header.** Matches the spec's error shape.
- **Dark mode follows the system and can be forced with `data-theme` on `<html>`.** Phase 2's toggle just sets the attribute.
- **Brand colors: deep teal primary `#0e7c6b` (5.1:1 with white) and amber accent `#f2a541`.** Original palette, distinct from red-themed competitors; passes WCAG AA.
- **Homepage fetches tools at request time (`force-dynamic`, `cache: "no-store"`).** The tool list always matches the running API, and builds don't need the API up.
- **Web container calls the API via `API_INTERNAL_URL` (Docker service name); browsers use `NEXT_PUBLIC_API_BASE_URL`.** Works both inside Compose and in local dev.
- **One backend image for both `api` and `worker`.** Same code and dependencies; only the command differs.
- **System PDF engines are added to the Dockerfile by the phase that first uses them.** Keeps the Phase 1 image small; nothing is installed that isn't used yet.
- **Dependency pins: versions that exist in the build environment or were confirmed from release notes are exact; `redis`, `rq`, `ruff`, `httpx` and `@types/react*` could not be confirmed offline.** Package installs are blocked in the build environment; confirm on the first `npm install` / `pip install` and commit `package-lock.json`.
- **ESLint pinned to 9.39.5 rather than 10.x.** Safest match for `eslint-config-next`; revisit once its ESLint 10 support is confirmed.
- **Vitest pinned to 4.1.9 rather than 5.x.** Vitest 5 is new and parts of the ecosystem still pin to v4.

## Phase 2

- **Tool icons are per category, not per tool.** A per-tool icon map would be a second hardcoded tool list.
- **"Popular" is a registry flag (`popular`), not a frontend list.** Keeps the registry the single source of truth.
- **Tool page how-to and FAQ text is generated from registry fields (accepted types, max files, engine).** It can never contradict what the API accepts.
- **Every card links to its tool page, including coming-soon tools; the page shows a disabled upload area.** Users can see what's coming without any fake action.
- **Category filters are toggle buttons (`aria-pressed`) in a row that scrolls inside itself.** Simpler and more robust than an ARIA tablist for a filter; never causes page-level horizontal scroll.
- **No `overflow-x: hidden` on body.** It would hide layout bugs and make the Phase 10 scroll check meaningless.
- **Tool pages fetch the registry at request time.** Coming-soon → live changes show up without a rebuild.

## Phase 3

- **Uploads are parsed with python-multipart's streaming parser straight from `request.stream()`.** FastAPI's `UploadFile` spools whole files before the handler runs, so limits couldn't stop an oversized upload early.
- **The client sends the `tool` field before the files.** Keeps the form self-describing; validation still runs after the stream ends so a reordered form is handled too.
- **File type comes from magic bytes; text types (TXT/CSV/HTML) additionally require valid UTF-8 and a matching extension.** Text has no signature, so the extension can only choose among text types, never make binary acceptable.
- **Job status lives in Redis when reachable (`JOB_STORE=auto`), else in memory.** Local dev works without Redis; the worker always uses Redis.
- **Registry `heavy` flag decides inline vs RQ worker.** One field, no per-route logic.
- **Every output is reopened (pypdf/Pillow/python-docx/openpyxl/python-pptx/zipfile) before a job is marked done.** CLAUDE.md quality rule.
- **Output names are `<input stem>-<processor name>` (e.g. `Report-rotated.pdf`), de-duplicated for ZIPs.** Predictable for users; processors never see original names.
- **Rotation is written as normalized `/Rotate` (0-270).** pypdf's `rotate()` can leave 360.
- **Options forms are generated from each tool's Pydantic JSON Schema; choice labels come from `x-choice-labels`.** Adding a tool's options needs no frontend code.
- **pdf.js documents are released with `loadingTask.destroy()`.** `PDFDocumentProxy.destroy()` no longer exists in pdf.js 6; this was caught by the browser E2E.
- **Rate limiting is per process.** Behind several API replicas, also limit at the reverse proxy.

## Phase 4

- **All page tools use pypdf only.** No AGPL code for the most-used tools.
- **Compression falls back to pikepdf + Pillow when Ghostscript is missing, and always ends with pikepdf optimization.** The tool works everywhere; Ghostscript (AGPL) stays optional and swappable.
- **Images with transparency masks are never re-encoded.** JPEG has no alpha; re-encoding would change how the page looks.
- **Processors may leave a `summary.json` note (via `write_summary`) that the job status shows.** Gives compression its before/after sizes without changing the fixed `process()` signature.
- **Encrypted inputs get a clear message pointing to Unlock PDF instead of a password box in every tool.** One place to handle passwords (Phase 8), fewer places a password can leak.
- **Split "ranges" mode: each comma-separated part becomes its own file.** Same syntax as everywhere else, no second separator to learn.
- **Organize sends an explicit page list (`[{page, rotate}]`); the grid produces it.** Reorder, rotate and delete in one request; the server checks every page number.
- **Fields can be shown conditionally with `x-show-if`; hidden fields aren't sent.** Split's "Ranges" and "Pages per file" only appear for their mode.
- **An empty page range in the grid means "no pages", while the API treats empty as "all".** Found by browser E2E: deselecting the last page used to select everything. The grid now computes selection with the real page count.

## Phase 5

- **OCR uses OCRmyPDF when installed, else a built-in engine (pdftoppm + Tesseract `textonly_pdf` overlay).** The built-in path keeps the original page content untouched, so output looks identical; OCRmyPDF adds deskew and is used in Docker.
- **OCR language list comes from `tesseract --list-langs` at runtime and is validated server-side.** The picker never offers a language the server can't use. Docker installs English, Urdu, Arabic, Hindi and other major languages.
- **"Force" OCR on pages that already have text replaces the page with image + text (same as OCRmyPDF `--force-ocr`).** Avoids duplicate invisible text layers.
- **Processors report progress through a context-variable hook (`report_progress`).** Keeps the fixed `process()` signature.
- **Repair tries qpdf (pikepdf), then Ghostscript, then PyMuPDF, and only accepts a result whose every page reads.** A "repaired" file that still breaks is worse than a clear failure.
- **PDF/A is marked live but returns a clear 503 when neither OCRmyPDF nor Ghostscript is installed.** Both ship in the Docker image.
- **Poppler (`pdftoppm`) is GPL; it runs only as a separate program through the safe runner.** Recorded in LICENSES.md.

## Phase 6

- **Images to PDF uses img2pdf so JPEGs are embedded byte-for-byte.** "Never lower quality silently"; only images that need EXIF rotation or have transparency are rewritten, as lossless PNG.
- **HTML to PDF checks every request the headless browser makes, not just the first URL.** Uploaded HTML can contain scripts and images that point at internal addresses.
- **Uploaded HTML is loaded with `set_content` (no file:// base).** Local files can't be referenced from an upload.
- **Known gap: DNS rebinding.** The check resolves the hostname, then Chromium resolves it again. Run the worker in a network that can't reach internal services (see DEPLOYMENT.md, Phase 12).
- **PDF to Word prefers pdf2docx (AGPL, optional) and falls back to LibreOffice's PDF import.** Works without AGPL code; better layout when pdf2docx is installed.
- **PDF to Word runs OCR first on scans (switchable).** A scan has no text to convert otherwise.
- **PDF to Excel uses pdfplumber (MIT) rather than PyMuPDF.** Keeps the table tool AGPL-free; numbers like "1,200", "(12)" and "15%" are stored as numbers.
- **PDF to PowerPoint makes page images, and the result panel says so.** Honest about what the tool does.
- **LibreOffice filter names are passed without shell quotes.** Arguments are a list (no shell), so quotes would be part of the name; caught by a test.

## Phase 7

- **Images are made upright from EXIF first; the orientation tag is then reset to 1.** Every tool works on what the user sees; no double rotation in other apps.
- **ICC color profiles are always kept; other EXIF only if the user doesn't ask to remove it.** Colors stay right; privacy is one checkbox.
- **Rotating or cropping a JPEG re-encodes it at quality 95.** Pillow can't do lossless JPEG transforms; 95 is visually lossless.
- **PNG "compression" reduces to a 256-color palette (PNG has no quality setting).** It's the only way to shrink PNGs meaningfully; the user picked compression.
- **Crop area is sent as fractions of the image; a ratio preset re-fits the box on the server too.** One crop works across a batch of differently sized images.
- **Pillow's decompression-bomb warning (1–2× the limit) is treated as an error.** Pillow only raises above 2×.
- **The metadata checkbox is declared last in each image model.** Pydantic orders inherited fields first.

## Phase 8

- **The editor sends positions as fractions of the displayed page (top-left origin); the server maps them to PDF points, handling /Rotate.** Independent of zoom and screen size; rotated pages come out right.
- **Edits are drawn with ReportLab and merged with pypdf rather than PyMuPDF.** Keeps the editor AGPL-free.
- **Passwords are split out of the options before the job is stored and passed to the processor in memory only; such tools must not be "heavy".** CLAUDE.md: passwords are never logged or stored. Enforced by a test.
- **Redaction uses PyMuPDF `apply_redactions` when installed; otherwise each affected page is rasterized at 200 dpi with black boxes burned in.** Both truly remove the content. The fallback turns those pages into images (the result panel says so and suggests OCR). Every run re-extracts text to confirm the matches are gone.
- **Redaction drops annotations and metadata on the output.** They can hold the same text.
- **The runner accepts a locked PDF by checking its encryption dictionary and root; Protect itself verifies the file opens with the password.** The runner never has the password. Found by browser E2E.
- **Fill forms reads fields in the browser with pdf.js and fills them server-side with pypdf.** No extra upload round trip to list fields.
- **Compare renders pages at 72 dpi and highlights pixel differences; text changes come from a line diff.** Shows both layout and wording changes.

## Phase 9

- **Browser processors mirror the server's rules exactly (same page-range parser, names, errors) and are checked against the server on identical input.** The engine choice must never change the result.
- **Images with EXIF or a color profile are processed on the server unless the user asked to remove photo details.** Canvas re-encoding drops both; quietly losing them would break CLAUDE.md's quality rules.
- **PNG compression stays on the server.** It needs palette reduction, which canvas can't do.
- **Device limit: 80 MB total input; 40 MB at ≤4 GB memory; 15 MB at ≤2 GB.** Uses `navigator.deviceMemory` where available.
- **Only unexpected browser errors fall back to the server; input problems (bad page range, etc.) are shown directly.** The server would give the same answer, so a round trip would only waste time and upload the file.
- **A tiny built-in ZIP writer (stored entries) bundles device outputs.** Avoids a dependency for a few dozen lines; files are already compressed PDFs/images.

## Phase 10

- **Mobile settings: simple fields go in a bottom sheet; full-width widgets (page grid, editor, croppers, form fields) stay inline.** A sheet is a poor home for a document editor.
- **The bottom sheet is a native `<dialog>` opened with `showModal()`.** Free focus trap, Esc to close and an inert background, with no extra library.
- **Settings render once, chosen by a `matchMedia` hook (mobile-first, false on the server).** Rendering both and hiding one with CSS would mount the PDF editor twice.
- **The service worker never caches `/api/` or uploads; pages are network-first.** Users always get fresh tool status; offline they get the last copy or the offline page.
- **Token contrast is a unit test that reads globals.css.** Any future color change that breaks WCAG AA fails the build.
- **Screenshots are stored as 128-color PNGs (1.4 MB for 25).** CLAUDE.md: no large binaries in the repo.

## Phase 11

- **External programs get hard memory/CPU caps through `prlimit`, not `preexec_fn`.** `preexec_fn` isn't safe in a multi-threaded process (the API runs light jobs in threads).
- **Default cap is 3 GB of address space per external program.** LibreOffice and Ghostscript reserve a lot of virtual memory; the real ceiling is the container limit.
- **PDF page cap: 3,000; image pixel cap: 100 MP.** Clear 413 errors instead of a worker stuck for minutes.
- **API-wide limit 300 requests/min per IP, uploads 20/min.** Polling every 0.5–2 s stays far under the limit; abuse doesn't.
- **pypdf's duplicate-object pass is skipped above 150 pages.** Profiled: it was ~93% of the time on the 96 MB file and gained almost nothing there.
- **The tool × fixture matrix is a script that writes TEST_REPORT.md and also runs under `pytest -m slow`.** The fast suite stays ~20 s; the full matrix takes a few minutes.
- **Peak memory is read from `/proc/self/status` VmHWM in a fresh process.** `ru_maxrss` survives `exec` and reported the parent's peak.
- **The web CSP allows inline scripts.** Next.js needs them for hydration; documented in LIMITATIONS.md with the nonce upgrade path.

## Phase 12

- **Ruff line length 120, E501 ignored, `ruff format` is a separate `make format` step.** Ruff couldn't be installed in the build environment, so the code was never auto-formatted; run `make format` once after the first install.
- **Delivery is a ZIP of the project with no node_modules, .venv, caches, test outputs or .env.** A fresh unzip plus `make install` reproduces everything.

## v2 Stage 2 (defaults the user can change)

- **AI: pluggable provider — Anthropic Claude API or any OpenAI-compatible endpoint (incl. self-hosted Ollama). Off until configured.** No fake answers; the UI hides AI when the server says it's not configured.
- **Text goes to AI/translation only after a per-document consent tick.** Documents can be private.
- **Urdu audio only where an installed engine supports it, labelled with its quality.** Free Urdu voices are few and rely on eSpeak's weak Urdu phonemizer.
- **Network is blocked in the build environment**, so AI, translation and TTS calls are written carefully and marked untested.
- **Retrieval is own BM25 code, not a vector database.** No extra service; good enough for page-cited answers in one document.
- **Translated PDFs are rebuilt as HTML → Chromium PDF.** ReportLab can't shape Urdu/Arabic script; Chromium can.

## v2 Stage 3

- **Batch = run the same processor once per file.** No processor changed; the runner collects per-file outputs and errors.
- **Batch job counts as done if at least one file worked.** People get what worked plus a clear list of what didn't.
- **Merge, image tools and Insert pages aren't marked batch.** They already take several files and treat them as one job.
- **On-device batch hands the whole batch to the server on any non-input error.** Simpler and the server reports per file anyway.
- **Recent files live only in localStorage, names and sizes only.** No account and nothing new on the server; turning history off clears it.
- **Search: "shrink" now also finds Compress image.** Synonyms widen results; exact matches still rank first (an existing test was updated for this).

## v2 Stage 4

- **Language in a cookie, not the URL.** No route restructuring of the working app; server pages read the cookie so there's no flash of English. Trade-off: Urdu pages share URLs with English, so search engines index English (see LIMITATIONS.md).
- **No i18n library.** A typed dictionary and a 60-line helper cover it; Urdu missing a key is a type error.
- **Tool names come from the backend registry**, like everything else about tools; the frontend never hard-codes tool text.
- **Data text (option labels, worker errors) is translated by its English wording**; anything not in the table stays English rather than blank.
- **Server errors are translated by error code**; the English message is the fallback.
- **Western digits in Urdu** (common in Pakistani apps and matches file sizes/page ranges people type).
- **Font self-hosted from @fontsource (OFL), copied at install time**, so no request goes to a font CDN (privacy, CSP).
- **The switch reloads the page** so server-rendered parts switch too; the choice is remembered for a year.

## v2 Stage 5

- **Create PDF form is a new tool, not a mode of Fill.** Building and filling are different jobs; Fill stays as simple as it was.
- **Fields are written with pypdf's low-level objects, not ReportLab's acroForm.** Merging a ReportLab form page drops the field tree; writing widgets directly keeps existing fields and content.
- **A radio group is drawn as one box divided into rows**, one button per choice with its label printed on the page. Easier on a phone than placing each button.
- **The checkbox tick is a vector path, not a ZapfDingbats glyph.** Viewers without that font showed garbage.
- **Fill PDF form no longer forces NeedAppearances on.** It stays as the form had it, unless a value needs a font pypdf can't draw (non-WinAnsi). Changed behaviour of a v1 tool, done to fix wrong-looking ticks; covered by tests.
- **Compare defaults to words; pixels stays available.** Word changes are what people mean by "what changed"; scans automatically use the visual method.
- **Whole-document alignment (not page by page)** so text that moved pages isn't reported as removed + added. Above 60,000 words per file it falls back to page-by-page to keep time bounded.
- **The viewer draws highlights over the user's own files in the browser** (they are still on the device), so only a small JSON comes back from the server.

## v2 Stage 6

- **Standard-library HTTP client instead of an SDK.** No new dependency, works the same for Claude and OpenAI-compatible servers, and is testable with a fake transport.
- **`anthropic-version: 2026-10-21` and no `temperature`.** That version removed sampling parameters; nothing we send depends on them. Configurable via `AI_ANTHROPIC_VERSION`.
- **Default model `claude-haiku-5-5`.** Cheapest current model; good for document Q&A. Switch with `AI_MODEL`.
- **The assistant is an "interactive" registry tool with its own API**, not a job processor: conversations are request/response, not file in → file out.
- **Server keeps no conversation.** The browser sends the last 6 turns with a follow-up; only the page text is stored (for the retention period).
- **The PDF file is deleted as soon as its text is read.** Less to leak; the text is all the assistant needs.
- **Scans aren't OCR'd automatically** — the user is told to run OCR PDF first. Keeps the assistant fast and its cost predictable.
- **BM25 instead of embeddings.** No vector database or embedding API; exact terms (names, numbers, clause words) are what people ask about in documents.
- **Testing without network uses a local mock of the Messages API**, clearly separated from the product; the product has no fallback that invents answers.

## v2 Stage 7

- **Translation rebuilds the document as HTML and prints it with Chromium.** Re-placing translated text at original positions breaks for Urdu (longer text, right-to-left, needs shaping); ReportLab can't shape Arabic script. Images are not carried over (stated in the tool note).
- **The AI is the default translation engine**; LibreTranslate is optional because self-hosted installs often lack Urdu.
- **Translation and audio run in the worker** (`heavy`), so they read AI/voice settings from the environment the worker shares with the API.
- **Consent is a required option on Translate PDF** (the job is refused without it), matching the assistant's consent box.
- **eSpeak NG ships in the image; Piper is opt-in** because voice models are large and many have non-commercial licences.
- **Voices are listed in the tool's options at start-up**, like OCR languages, so the UI only offers voices that exist.
- **One MP3 per job**, not one per page: easier to listen to on a phone. Pick pages to make it shorter.

- **On timeout, Windows kills the process tree with `taskkill /F /T`** instead of `os.killpg` (POSIX-only, so it raised `AttributeError` and killed nothing): without it a timed-out job leaves an orphan holding the stdout pipe, so `communicate()` blocks until that orphan exits. Linux/Docker still uses one `killpg`.
- **Test counts come from the registry, not literals** (`len(all_tools())`, `len(Category)`): hardcoded 45/7 went stale when v2 added tools and the `ai` category.
