# FREE PDF v2 — Feature gap report (Stage 1)

Inspected 2026-12-06 in the browser build environment. **No code was changed in this stage.**

## Starting point (verified today)

- Project intact: 234 files; all 45 tools live (registry: `backend/app/registry/tools.py`).
- Backend suite re-run today: **241 passed, 9 skipped** (same as the Phase 12 release).
- Architecture to build on: one tool registry, one `process(inputs, options, workdir)` processor
  interface, one generic job API (`POST /api/v1/jobs`, status, download), Redis/RQ for heavy
  jobs, options forms generated from each tool's JSON Schema, on-device engine for light tools.

## Build environment limits that affect v2

| Capability | Here | Effect |
|---|---|---|
| Package installs (pip/npm) | Blocked | New libraries can be written against but not run here |
| Outbound calls to AI / translation APIs | Blocked from the shell | AI and translation can't be tested end to end here |
| Text-to-speech engines (Piper, espeak-ng) | Not installed | PDF to Audio can't be tested here |
| ffmpeg (MP3/AAC/Opus encoders) | Installed | Audio encoding and joining can be tested |
| Tesseract Urdu (`urd`) | Not installed (`ara`, `hin`, `eng` are) | Urdu OCR untested here; the Docker image installs it |
| Urdu fonts | Only DejaVu Sans / FreeSerif (Naskh-style Arabic script); no Nastaliq | RTL layout testable; true Nastaliq look needs Noto Nastaliq Urdu (Docker) |
| Arabic-script shaping in ReportLab | No (uharfbuzz missing) | Urdu PDFs must be made with Chromium (which shapes correctly), not ReportLab |
| Chromium + Playwright | Installed | Urdu/RTL rendering, translated-PDF output and browser E2E are testable |

## Gap by feature

Legend — **Effort:** S (≤1 day), M (2–4 days), L (1–2 weeks) of focused work.
**Testable here:** ✅ fully · 🟡 partly (logic yes, real service no) · ❌ no.

### 1. AI PDF Assistant — *missing entirely*
| | |
|---|---|
| Exists today | Text extraction (pypdf, pdfplumber), OCR for scans, job pipeline, server-side settings for secrets (pydantic-settings) |
| Gap | No AI provider client, no chat/session model, no chunking/retrieval for long documents, no streaming responses, no chat UI, no per-user AI quota |
| Needs | Provider-agnostic `ai/` service (one interface; Claude API, OpenAI-compatible endpoint, or a local model via Ollama); document text → chunks → retrieval (BM25 needs no extra service; embeddings optional); answers with page citations; summaries via map-reduce for long files; Q&A generation; key only in server env; strict AI rate limits and size caps; clear notice that document text is sent to the chosen provider |
| Fits the architecture? | Partly. Summary / key info / Q&A generation fit the job API (one request → one result). **Chat doesn't**: it needs a short-lived document session + `POST /api/v1/ai/sessions/{id}/messages` (streamed). New endpoints, same validation, storage and cleanup |
| Testable here | 🟡 Chunking, retrieval, prompt building, citation mapping, limits and UI are testable with a *test-only* stand-in provider. Real answers can't be produced here (network blocked) |
| Risks | Cost per question; privacy (documents leave the server); answer quality on scans (OCR first); prompt injection from document text (treat document text as data, never as instructions) |
| Effort | **L** |

### 2. PDF Translator — *missing entirely*
| | |
|---|---|
| Exists today | Text extraction with positions (pdfplumber), PDF→Word, HTML→PDF via Chromium, Tesseract (`ara`/`hin`; `urd` in Docker) |
| Gap | No translation engine; no RTL-aware PDF output; no layout reconstruction |
| Needs | Translation engine behind one interface: the AI provider (best quality, costs money) or self-hosted LibreTranslate/Argos (free, open source; quality for Urdu to verify in Stage 2). Output strategy: (a) **reflowed document** — extract blocks in reading order, translate, render HTML with headings/lists/tables kept, print with Chromium (correct Urdu shaping and RTL); (b) optional **side-by-side** original/translation. Exact in-place layout replacement isn't realistic for Urdu (text length and direction change) and will be stated as a limitation |
| Testable here | 🟡 Block extraction, HTML/RTL rendering to PDF, chunking: yes. Real translations: no |
| Risks | Urdu needs a Nastaliq font for a natural look; scanned PDFs need OCR first; tables can break when text length changes |
| Effort | **L** |

### 3. PDF to Audio — *missing entirely*
| | |
|---|---|
| Exists today | Text extraction; ffmpeg present; job pipeline with progress; download |
| Gap | No text-to-speech engine, no audio player, no voice/language options |
| Needs | Server TTS engine (open-source options to confirm in Stage 2: Piper for English and many languages; espeak-ng as a lower-quality fallback that covers Urdu). Sentence chunking, per-chunk synthesis, ffmpeg join → MP3; audio player with seek; download. Optional free path: the browser's built-in speech (Web Speech API), which plays only (no download) and has device-dependent Urdu support |
| Testable here | 🟡 Text cleanup, chunking, ffmpeg joining, player UI: yes. Real speech: no engine installed |
| Risks | **Good open-source Urdu voices are scarce**; some high-quality voices are non-commercial-only. Must be checked before promising Urdu audio |
| Effort | **M** |

### 4. Batch Processing — *partly exists*
| | |
|---|---|
| Exists today | Merge takes up to 50 PDFs; image convert/compress/resize/crop/rotate take up to 20 images and return a ZIP; several outputs always download as one ZIP |
| Gap | Compress PDF and Rotate PDF accept **one** file; no generic "run this tool on each file"; can't download outputs **individually**; no per-file status (one bad file fails the whole job) |
| Needs | Registry flag `batch: true` on suitable single-file tools (compress, rotate, watermark, page numbers, protect, PDF→JPG, OCR…); job runner loops inputs with per-file results and errors (one failure doesn't sink the rest); `GET /api/v1/jobs/{id}/files/{n}` for individual downloads; result list UI with per-file download + "Download all (ZIP)" |
| Testable here | ✅ |
| Risks | Bigger jobs: needs per-job file-count and total-size caps and worker routing (already in place to extend) |
| Effort | **M** |

### 5. Advanced PDF Comparison — *basic version exists*
| | |
|---|---|
| Exists today | Compare PDF: page images side by side with pixel differences in red, plus a line-level text diff, as a downloadable report PDF |
| Gap | No **word-level** classification into added / removed / changed; highlights aren't tied to text; no interactive in-browser side-by-side view; no navigation between changes |
| Needs | Word-level diff with positions (pdfplumber words + difflib on token sequences) → coloured highlight boxes (green added, red removed, amber changed) on both pages; JSON change list; interactive viewer (synced scroll, next/previous change, mobile: stacked or swipe); keep the downloadable report |
| Testable here | ✅ |
| Risks | Reflowed text (a sentence moves to the next page) needs document-level, not page-level, diffing |
| Effort | **M** |

### 6. Advanced PDF Forms — *filling exists, creation doesn't*
| | |
|---|---|
| Exists today | Fill PDF form (text, checkbox, choice fields detected with pdf.js), optional flatten; the PDF editor (place/move/resize objects on pages) |
| Gap | Can't **create** fields; radio buttons not handled when filling; existing values not pre-filled in the UI in all cases |
| Needs | "Create PDF form" tool: editor mode that places text field / checkbox / radio group / dropdown with name, options, required flag; backend writes AcroForm fields (pypdf annotations or ReportLab `acroForm` overlay merged into pages); fill tool extended for radio groups and to keep existing values |
| Testable here | ✅ (fields verified by reading them back with pypdf and pdf.js) |
| Risks | Appearance streams differ between viewers; test output in pdf.js + Chrome's viewer here, Acrobat later |
| Effort | **M–L** |

### 7. Recent Files — *missing*
| | |
|---|---|
| Exists today | Job records with TTL (expire with files); download endpoint; automatic cleanup after `FILE_RETENTION_MINUTES` |
| Gap | No history list, no way to find a past job, no user delete |
| Needs | **Device-only history** (no account): job IDs + names + expiry kept in `localStorage`; "Recent files" panel that checks each job's status and shows "expired" when gone; "Remove" and "Clear history" (local); `DELETE /api/v1/jobs/{id}` so users can delete files from the server before the timer. On-device results kept only for the session (blob URLs can't persist) |
| Privacy | Nothing stored server-side beyond today's TTL; job IDs are unguessable (UUID4) but act as access keys, so history must stay on the device |
| Testable here | ✅ |
| Effort | **S–M** |

### 8. Urdu Website Interface — *missing*
| | |
|---|---|
| Exists today | All UI text hard-coded in English components; tool names/descriptions in the registry (English); server error messages in English |
| Gap | No i18n layer, no locale routing, no RTL styles, no Urdu font, no translated tool names or messages |
| Needs | Message catalogs (`en`, `ur`); locale via URL prefix (`/ur/...`) or cookie with `lang`/`dir` on `<html>`; logical CSS (`ms-/me-`, `ps-/pe-`, `start/end`) instead of left/right; mirrored icons where meaningful (arrows, not logos); Noto Nastaliq Urdu (self-hosted) for Urdu text; registry gains translated `name`/`description`/keywords per language (keeps the registry the single source); API error **codes** mapped to Urdu messages on the client; Urdu search keywords; English stays default |
| Testable here | ✅ (layout, RTL, screenshots, no horizontal scroll); Nastaliq rendering only once the font file is in the repo |
| Risks | Translation quality: AI-drafted Urdu UI text **must be reviewed by a native speaker** before launch; Nastaliq is tall, so line heights need tuning |
| Effort | **L** (touches almost every component) |

### 9. Better User Experience — *partly exists*
| Item | Today | Gap |
|---|---|---|
| Before/after previews | Result preview (after) only | Side-by-side before/after (thumbnails + sizes); slider for images |
| Upload/download | Drag/drop, real progress, retries | Paste from clipboard, cancel upload, resume nothing (fine), clearer per-file errors in batches |
| File sizes & compression % | Compress PDF/Image show before/after/% | Show sizes for **every** tool result and per batch file |
| Recently used tools | None | Device-only list on the homepage |
| Search & discovery | Ranked search over names/keywords/descriptions | Synonyms and typo tolerance; Urdu keywords; "related tools" on each tool page; search results by intent ("make smaller" → Compress) |
| Speed / mobile | Audited at 5 widths, 44 px targets | Keep; re-audit every new screen (RTL too) |
| Testable here | ✅ | |
| Effort | **M** |

### 10. Future-Ready Architecture — *mostly in place*
| Requirement | Status |
|---|---|
| Python/FastAPI backend, Next.js/TS/Tailwind frontend | ✅ in place |
| Open-source libraries, no mandatory paid PDF APIs | ✅ today; v2 keeps every paid service optional |
| Optional, configurable AI services | ❌ needs a provider interface + settings (`AI_PROVIDER`, `AI_MODEL`, `AI_API_KEY`, limits); features hide themselves when not configured (no fake fallback) |
| Keys/secrets on the server only | ✅ pattern exists (settings + secret-option handling); extend to AI keys, never `NEXT_PUBLIC_*` |
| Validation, privacy, rate limits, cleanup | ✅ for files; ❌ separate, stricter AI quotas (per IP per day, max pages/characters) and a data-use notice |

## Cross-cutting changes v2 will need

1. **Registry:** new tools (AI assistant, Translate, PDF to Audio, Create form) as new entries; `batch` flag; per-language names. Tool count grows from 45 to ~49.
2. **New API surface:** AI sessions/messages (streamed), per-file batch downloads, job delete. All behind the same limits.
3. **Privacy text:** a page explaining retention, on-device history, and which features send text to third-party AI/translation services (and that they can be turned off).
4. **Costs:** AI and possibly translation are per-use paid if a hosted provider is chosen; self-hosted options cost server RAM/CPU instead. Quantified in Stage 2.
5. **Licences:** check each new engine/voice/model licence (some TTS voices and translation models are non-commercial).

## Recommended order (unchanged from your plan, with one note)

| Stage | Why this order | Testable here |
|---|---|---|
| 3 Batch + Recent files | Builds directly on existing code; low risk | ✅ |
| 4 Urdu + RTL | Touches all components; do before adding more UI | ✅ |
| 5 Forms + Comparison | Pure open-source, no services | ✅ |
| 6 AI Assistant | Needs your provider decision and a key | 🟡 |
| 7 Translation + Audio | Reuses the AI provider and Stage 4's RTL work | 🟡 |

Note: doing Stage 4 early means every later screen is built bilingual and RTL-safe from the start, instead of retrofitted.

## Decisions needed from you before Stage 2 is final

1. **AI provider:** a hosted API (better quality, pay per use — you'd create the key and set a spending limit) or a free local model (Ollama on your own server: no per-use cost, needs a strong server, lower quality)? Or support both?
2. **Is it acceptable that, for AI and translation, document text is sent to that provider** (shown clearly to users, with opt-in per document)?
3. **Urdu audio:** acceptable to start with a robotic-sounding open-source Urdu voice (if no good free one exists), or hide Urdu audio until a good engine is available?
4. **Network access:** with package installs and outbound HTTPS allowed in a new chat, Stages 6–8 could be tested for real instead of marked untested.
