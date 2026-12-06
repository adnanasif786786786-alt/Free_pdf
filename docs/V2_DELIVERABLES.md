# FREE PDF v2 — Deliverables

Date: 2026-12-06. Covers the "Advanced Features Planning & Development" brief (Stages 1–9).
"Tested" below means a test actually ran and passed in the build environment. Anything that
could not run there is listed under **Untested** with the reason.

## 1. New features

| # | Feature | Where | Status |
|---|---|---|---|
| 1 | **Batch processing** — up to 20 files through one tool; per-file results and download links, one ZIP for all; one bad file doesn't stop the rest | 20 tools (`batch: true` in the registry) | Done, tested |
| 2 | **Recent files** — last results and tools kept on the device only (IndexedDB), a `/recent` page, "clear all"; nothing stored on the server | Home + `/recent` | Done, tested |
| 3 | **Urdu interface (اردو)** — every screen, tool name, option and error message; right-to-left layout; language toggle; Urdu search | Whole site | Done, tested (Nastaliq web font itself not tried, see below) |
| 4 | **Create PDF form** (new tool) — place text fields, checkboxes, radio groups, dropdowns, signature boxes on pages; real AcroForm fields | Tool #46 | Done, tested |
| 5 | **Fill forms improved** — radio groups, checkbox states, Unicode check | Existing tool | Done, tested |
| 6 | **Advanced comparison** — word-level diff (default) with a side-by-side viewer, change list and `changes.json`; old pixel method kept | Compare PDF | Done, tested |
| 7 | **AI PDF Assistant** (new tool) — ask questions with page citations, summary, key information, explain a passage, practice questions; English or Urdu answers | Tool #47 | Done; **real AI untested (no network)** |
| 8 | **Translate PDF** (new tool) — 16 languages incl. Urdu↔English, "translation only" or "side by side", tables cell by cell | Tool #48 | Done; **real AI / LibreTranslate untested** |
| 9 | **PDF to Audio** (new tool) — choose pages, voice, speed; MP3 with a player | Tool #49 | Done; **real voices untested** |
| 10 | **Before/after previews** and per-file result lists on every result screen | Result panel | Done, tested |

Privacy and safety for the AI features: off until an admin sets `AI_PROVIDER`; keys only in
server environment variables (never in frontend code or API responses); a consent box per
document before any text leaves the server; document text wrapped as untrusted data; per-IP daily
limit, page and size caps; AI session text deleted when the session expires (the file retention time) or on request. Providers: the
Claude API (default model `claude-haiku-5-5`) or any OpenAI-compatible server (e.g. Ollama, free
and self-hosted). No paid PDF API is required anywhere.

All **45 original tools are preserved**. A v1-vs-v2 A/B run of the original browser scripts and
the full tool × fixture matrix confirm they still behave as before.

## 2. Files

**56 files created** (plus 45 new screenshots in `docs/screenshots/`),
**80 files changed** (plus updated screenshots), **0 files removed**.
Changes to v1 files were additive; lint-only reformatting of untouched v1 files was reverted.

### Created
- `backend/app/ai/__init__.py`
- `backend/app/ai/assistant.py`
- `backend/app/ai/document.py`
- `backend/app/ai/env.py`
- `backend/app/ai/providers.py`
- `backend/app/ai/retrieval.py`
- `backend/app/ai/service.py`
- `backend/app/api/v1/ai.py`
- `backend/app/processors/audio.py`
- `backend/app/processors/compare_words.py`
- `backend/app/processors/forms.py`
- `backend/app/processors/translate.py`
- `backend/app/registry/i18n_ur.py`
- `backend/app/speech/__init__.py`
- `backend/app/speech/engines.py`
- `backend/app/speech/text.py`
- `backend/app/translation/__init__.py`
- `backend/app/translation/engines.py`
- `backend/app/translation/extract.py`
- `backend/app/translation/render.py`
- `backend/tests/test_ai.py`
- `backend/tests/test_api_ai.py`
- `backend/tests/test_api_batch.py`
- `backend/tests/test_audio.py`
- `backend/tests/test_batch_and_history.py`
- `backend/tests/test_compare_words.py`
- `backend/tests/test_forms.py`
- `backend/tests/test_translate.py`
- `docs/FEATURE_GAP_REPORT.md`
- `docs/V2_ARCHITECTURE.md`
- `frontend/scripts/copy-fonts.mjs`
- `frontend/src/app/recent/page.tsx`
- `frontend/src/components/AssistantPanel.tsx`
- `frontend/src/components/CompareView.tsx`
- `frontend/src/components/LanguageToggle.tsx`
- `frontend/src/components/RecentFiles.tsx`
- `frontend/src/i18n/client.tsx`
- `frontend/src/i18n/errors.ts`
- `frontend/src/i18n/i18n.test.ts`
- `frontend/src/i18n/index.ts`
- `frontend/src/i18n/locale.ts`
- `frontend/src/i18n/messages.ts`
- `frontend/src/i18n/phrases.ts`
- `frontend/src/i18n/server.ts`
- `frontend/src/lib/answer-format.test.ts`
- `frontend/src/lib/answer-format.ts`
- `frontend/src/lib/api/ai.ts`
- `frontend/src/lib/compare-data.test.ts`
- `frontend/src/lib/compare-data.ts`
- `frontend/src/lib/form-builder.test.ts`
- `frontend/src/lib/form-builder.ts`
- `frontend/src/lib/history/recent-tools.ts`
- `frontend/src/lib/history/store.test.ts`
- `frontend/src/lib/history/store.ts`
- `frontend/src/lib/result-view.test.ts`
- `frontend/src/lib/result-view.ts`

### Changed
- `.env.example`
- `README.md`
- `backend/Dockerfile`
- `backend/app/api/v1/__init__.py`
- `backend/app/api/v1/jobs.py`
- `backend/app/core/config.py`
- `backend/app/processors/__init__.py`
- `backend/app/processors/compare.py`
- `backend/app/processors/convert_to.py`
- `backend/app/processors/security.py`
- `backend/app/registry/__init__.py`
- `backend/app/registry/models.py`
- `backend/app/registry/options.py`
- `backend/app/registry/tools.py`
- `backend/app/security/file_types.py`
- `backend/app/security/subprocess_runner.py`
- `backend/app/services/job_runner.py`
- `backend/app/services/job_store.py`
- `backend/app/services/jobs.py`
- `backend/app/services/output_validation.py`
- `backend/app/services/rate_limit.py`
- `backend/pyproject.toml`
- `backend/tests/matrix.py`
- `backend/tests/test_convert_to.py`
- `backend/tests/test_edit_security.py`
- `backend/tests/test_job_creation.py`
- `backend/tests/test_processors.py`
- `backend/tests/test_registry.py`
- `docs/API.md`
- `docs/DECISIONS.md`
- `docs/DEPLOYMENT.md`
- `docs/LICENSES.md`
- `docs/LIMITATIONS.md`
- `docs/PROGRESS.md`
- `docs/TESTING.md`
- `docs/TEST_REPORT.md`
- `frontend/.gitignore`
- `frontend/e2e/helpers.ts`
- `frontend/e2e/rotate.spec.ts`
- `frontend/package.json`
- `frontend/src/app/globals.css`
- `frontend/src/app/layout.tsx`
- `frontend/src/app/not-found.tsx`
- `frontend/src/app/offline/page.tsx`
- `frontend/src/app/page.tsx`
- `frontend/src/app/tools/[slug]/page.tsx`
- `frontend/src/components/BottomSheet.tsx`
- `frontend/src/components/CategoryIcon.tsx`
- `frontend/src/components/CategoryTabs.tsx`
- `frontend/src/components/ComingSoonPanel.tsx`
- `frontend/src/components/Cropper.tsx`
- `frontend/src/components/FileDropzone.tsx`
- `frontend/src/components/FileList.tsx`
- `frontend/src/components/Footer.tsx`
- `frontend/src/components/Navbar.tsx`
- `frontend/src/components/OptionWidgets.tsx`
- `frontend/src/components/OptionsForm.tsx`
- `frontend/src/components/PageGrid.tsx`
- `frontend/src/components/PdfEditor.tsx`
- `frontend/src/components/ResultPanel.tsx`
- `frontend/src/components/ResultPreview.tsx`
- `frontend/src/components/SearchBar.tsx`
- `frontend/src/components/SignaturePad.tsx`
- `frontend/src/components/StepIndicator.tsx`
- `frontend/src/components/ThemeToggle.tsx`
- `frontend/src/components/ToolCard.tsx`
- `frontend/src/components/ToolExplorer.tsx`
- `frontend/src/components/ToolPageLayout.tsx`
- `frontend/src/components/ToolRunner.tsx`
- `frontend/src/lib/api/jobs.ts`
- `frontend/src/lib/api/types.ts`
- `frontend/src/lib/client/run-local.ts`
- `frontend/src/lib/editor-state.ts`
- `frontend/src/lib/files.ts`
- `frontend/src/lib/options-schema.test.ts`
- `frontend/src/lib/options-schema.ts`
- `frontend/src/lib/pdf-pages.ts`
- `frontend/src/lib/search.test.ts`
- `frontend/src/lib/search.ts`
- `frontend/src/lib/tool-content.ts`

## 3. Test results (actually run, 2026-12-06)

| Check | Result |
|---|---|
| Backend pytest | **305 passed**, 11 skipped (FastAPI not installed here), 1 slow matrix test deselected |
| Tool × fixture matrix (49 tools × all fixtures) | **310 pass**, 101 handled with a clear message, **0 fail**, 9 untested (PDF/A needs Ghostscript) |
| Large file (220 pages, 96 MB) | 10 tools OK |
| Frontend unit tests (offline Vitest shim) | **147 passed** |
| tsc --strict (lib + i18n) | Clean |
| Browser E2E, Chrome, phone viewport | Stage 3: 6/6 · Stage 4: 6/6 · Stage 5: 3/3 · Stage 6: 5/5 · Stage 7: 3/3 · rotate spec: 5/5 · Phase 10: 3/3 |
| v1 regression (A/B: v1 checkpoint vs v2, same scripts) | v2 = v1 for every flow; only intended changes differ. One Phase 8 signing step fails the same way on v1 (script problem, not the app) |
| Viewport + accessibility audit | Clean: 15 pages (incl. Urdu) × 5 widths × light/dark |
| Bug found and fixed during Stage 8 | URL-only jobs (HTML to PDF from a link) crashed in the new runner; fixed, regression test added |

## 4. Remaining limitations / untested

- **Real AI calls** (Claude API, Ollama), **LibreTranslate**, **Piper and eSpeak NG voices**: the
  network is blocked here, so they were tested only against local mocks and stubs that follow the
  real request/response shapes. Answer quality, translation quality and real voices need a try
  on a machine with network and an API key.
- Urdu audio exists only with an engine that has an Urdu voice (eSpeak NG's is basic; check
  Piper's voice list for Urdu). Otherwise the tool says so.
- The Noto Nastaliq Urdu web font is copied at install time (`scripts/copy-fonts.mjs`); here the
  site fell back to a system font.
- Not run here: FastAPI route tests (written, skipped), `next build`, ESLint, real
  Vitest/Playwright/axe, Docker build, Ghostscript/OCRmyPDF paths, real phones.
- Scanned PDFs need OCR before the assistant, translation or audio can read them (clear message).
- Translation keeps text structure, not the exact original page layout.
- Full list: [LIMITATIONS.md](LIMITATIONS.md).

## 5. Progress

All 9 stages done. Details per stage with how each item was tested: [PROGRESS.md](PROGRESS.md).
Decisions made along the way: [DECISIONS.md](DECISIONS.md). Architecture and running costs:
[V2_ARCHITECTURE.md](V2_ARCHITECTURE.md). Not deployed (as instructed).

## 6. Licensing and dependencies

No new Python or npm packages: the AI and translation clients use the existing `httpx`. New
optional system programs: eSpeak NG (GPL-3.0, run as a separate process), FFmpeg (LGPL/GPL,
separate process), Piper (MIT; **each voice has its own licence, many non-commercial — check
before use**), LibreTranslate (AGPL-3.0, separate self-hosted service). The Claude API is a paid
service under Anthropic's terms; Ollama is free and self-hosted. Full table: [LICENSES.md](LICENSES.md).

## 7. Setup for the new features

```bash
# .env (server only)
AI_PROVIDER=anthropic            # or: openai (any OpenAI-compatible server, e.g. Ollama); default: none
AI_API_KEY=...                   # never put this in the frontend
AI_MODEL=claude-haiku-5-5        # Ollama example: AI_BASE_URL=http://ollama:11434/v1, AI_MODEL=llama3.1
TRANSLATION_ENGINE=ai            # or: libretranslate + LIBRETRANSLATE_URL
```
Speech: eSpeak NG and FFmpeg are in the Docker image; for natural voices install Piper and put
voice files in `PIPER_VOICES_DIR`. See `.env.example` for every setting.
