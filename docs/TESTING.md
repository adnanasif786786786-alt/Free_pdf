# Testing

## Quick reference

```bash
make test                          # backend pytest + frontend vitest
cd backend && .venv/bin/pytest     # backend (fast suite, ~20 s)
cd backend && .venv/bin/pytest -m slow           # full tool × fixture matrix (~4 min)
cd backend && .venv/bin/python -m tests.matrix   # matrix + 100 MB file run → docs/TEST_REPORT.md
cd frontend && npm test            # vitest unit tests
cd frontend && npx playwright install chromium && npm run test:e2e   # starts API + web itself
make lint && make typecheck        # ruff + eslint, mypy --strict + tsc
./scripts/check-secrets.sh         # no .env, keys or hard-coded passwords in the repo
```

## What is covered

**Backend (pytest).** Every processor has tests on generated fixtures (nothing large is committed;
see `backend/tests/fixtures/`): page count, order, rotation, page size, text survival, output
re-validation, `qpdf --check`. Security: magic-byte checks, path traversal, size limits, SSRF
block list and an uploaded page that tries to reach 127.0.0.1, passwords never stored, redacted
text unrecoverable, subprocess audit (no shell anywhere), memory caps on external programs.
API tests (`tests/test_api.py`) run when FastAPI and httpx are installed.

**Tool × fixture matrix (`tests/matrix.py`).** Runs all 45 tools against text, image, table,
multi-page, multi-font, mixed-size, scanned, multi-column, form, encrypted and corrupted PDFs (and
Office/HTML/text/image inputs for converters). Every cell must be a valid output or a clear
user-facing error; a crash fails. Also runs a 220-page, ~100 MB file through the heavy page tools
and records time and peak memory. Results: [TEST_REPORT.md](TEST_REPORT.md).

**Frontend (Vitest).** API client, search, page-range parser (shared JSON cases with the backend),
file checks, options-schema → form mapping, crop math, editor undo/redo, browser PDF engine
(pdf-lib) semantics, ZIP writer, engine choice, WCAG contrast of every design-token pair.

**End to end (Playwright).** `frontend/e2e/`: rotate flow on a phone viewport, fake PDF rejected,
merge with the API blocked (runs on the device), fallback to the server when the worker breaks,
axe-core + no horizontal scroll at 360/390/768/1024/1440 px.

## How it was verified in the build environment

Package installs were blocked there, so some suites ran through stand-ins. That is noted in
PROGRESS.md for each feature:

- Vitest specs ran on Node's test runner through a small Vitest-compatible shim.
- Pages were server-rendered with React and the real Tailwind compiler, served by a Starlette app
  that calls the same backend services as the FastAPI routes, and driven in Chrome with
  Playwright: the same steps as the e2e specs.
- Not run there (need the real packages): FastAPI route tests, `next build`, ESLint, axe-core,
  Lighthouse, Redis/RQ, Docker build. Run `make install && make test && make lint && make typecheck`
  and `npm run test:e2e` on a machine with network access.

**Real phones**: emulation is not a substitute. Before launch, check iOS Safari and Android Chrome:
uploads from the photo library, the share sheet, PWA install, pinch zoom in the editor, and big
files on a low-memory device.

## v2 additions

**Backend (pytest):** `test_batch_and_history.py`, `test_forms.py`, `test_compare_words.py`,
`test_ai.py`, `test_translate.py`, `test_audio.py`; FastAPI route tests `test_api_batch.py` and
`test_api_ai.py` (skipped without FastAPI). AI providers are tested with a fake transport and a
local HTTP server that speaks the Messages API shape; translation with a fake model; speech with a
stub `piper` that writes real WAV files. The matrix (`python -m tests.matrix`) now includes the
v2 tools: translation runs with an echo translator and audio with the stub voice, so every PDF
fixture (encrypted, damaged, scanned…) goes through them.

**Frontend (Vitest):** i18n catalogs (every Urdu key present, placeholders match), phrases and
error codes, search (typos, synonyms, Urdu), history store, result view, form builder, compare
data, answer formatting.

**Browser (offline harness, Chrome, phone viewport):** one script per v2 stage — batch + recent
files, Urdu/RTL, forms + comparison, assistant (against a local mock of the Messages API; the
script also checks that the browser never contacts anything but the site), translation + audio.
The v1 browser scripts were re-run against **both the v1 checkpoint and v2** (A/B): v2 matches v1
everywhere except intentional changes ("3 files are ready", before/after previews, per-file
download links), whose expectations were updated. The viewport + accessibility audit covers 15
pages (incl. Urdu) × 5 widths × light/dark: clean.

**Repo Playwright specs:** `e2e/rotate.spec.ts` was fixed (it clicked a setting that lives in the
phone settings sheet since v1 Phase 10). Still to add as real specs: the v2 stage scripts.

**Needs a machine with network:** real Claude/Ollama/LibreTranslate calls, real Piper and eSpeak NG
voices, FastAPI route tests, `next build`, ESLint, real Vitest/Playwright/axe, Docker build.

