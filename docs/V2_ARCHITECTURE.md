# FREE PDF v2 — Architecture, libraries and costs (Stage 2)

Builds on the existing design (registry → processors → generic jobs). Nothing existing is
replaced. Research sources are listed at the end.

## Defaults chosen (user can change any of them)

| Decision | Default | Why |
|---|---|---|
| AI provider | Pluggable: **Anthropic Claude API** or any **OpenAI-compatible** endpoint (covers a self-hosted **Ollama** model). Off until configured | Quality when paid, zero-cost option when self-hosted, no lock-in |
| Sending document text to AI/translation | Only after the user ticks a consent box for that document | Privacy; documents can be sensitive |
| Urdu audio | Offered only when an installed engine supports Urdu, with a quality label | Honest; free Urdu voices are scarce |
| Network in the build environment | Blocked | Stages 6–7 built carefully and marked untested where they need a live service |

## Components

```
backend/app/
  ai/                     NEW  provider interface + Anthropic + OpenAI-compatible clients
    providers.py               chat(messages, system, max_tokens) -> text (+ streaming)
    chunking.py                page-aware chunks with page numbers
    retrieval.py               BM25 ranking (pure Python, no vector DB)
    assistant.py               summary / key info / explain / Q&A / ask, with page citations
    sessions.py                short-lived document sessions (same TTL as files)
  translation/            NEW  translate(blocks, src, dst) via AI provider or LibreTranslate
  speech/                 NEW  TTS engines (Piper, espeak-ng) + ffmpeg join → MP3
  i18n/                   NEW  server error-code catalog is NOT needed: client maps codes
  registry/tools.py       +batch flag, +localized names, +4 tools
  services/job_runner.py  +per-file batch results
  api/v1/ai.py            NEW  sessions + messages endpoints
  api/v1/jobs.py          +DELETE job, +GET /files/{n}
frontend/src/
  i18n/                   NEW  en/ur catalogs, locale provider, dir="rtl"
  components/RecentFiles  NEW  device-only history
  components/Assistant    NEW  chat UI
  components/CompareView  NEW  interactive diff viewer
  components/FormBuilder  NEW  (editor mode) place form fields
```

## Feature designs

### Batch processing (Stage 3)
- Registry field `batch: bool`. When true, `max_files` rises to `MAX_BATCH` (20) and the runner
  calls the processor **once per file**, collecting outputs and per-file errors. One bad file
  doesn't fail the others; the job is `done` if at least one file succeeded, with a per-file list.
- Turned on for: compress-pdf, rotate-pdf, watermark-pdf, add-page-numbers, header-footer,
  remove-metadata, flatten-pdf, repair-pdf, protect-pdf, pdf-to-jpg, pdf-to-png, pdf-to-txt,
  ocr-pdf, word/excel/powerpoint-to-pdf. (Merge and image tools already take many files.)
- `GET /api/v1/jobs/{id}/files/{index}` downloads one output; the ZIP stays for "Download all".
- `DELETE /api/v1/jobs/{id}` removes files and record now (user privacy control).

### Recent files (Stage 3)
- Stored **only on the device** (`localStorage`, max 30 entries): job id, tool, names, sizes,
  created/expiry time. No account, nothing new stored on the server.
- Panel checks each job's status on open; expired jobs show "Expired" and can be removed.
- Controls: open/download again, delete from server, remove from list, clear all, turn history off.
- On-device (Phase 9) results can't be re-downloaded later (they never reached the server);
  they're listed as "processed on this device" without a link.

### Urdu interface + RTL (Stage 4)
- No i18n library: a small typed dictionary (`en`, `ur`) + React context; locale saved in a
  cookie and `localStorage`; English default; `<html lang dir>` set before paint (like the theme).
- Registry gains `i18n: {ur: {name, description, keywords}}` per tool, so tool names come from
  the single source; the API returns them; search uses both languages.
- Error codes → translated messages on the client; server keeps English messages as fallback.
- RTL: Tailwind logical utilities (`ms-/me-/ps-/pe-/start/end`), `rtl:` variant for icons that
  must mirror (arrows/chevrons). Font: Noto Nastaliq Urdu (OFL, self-hosted in `public/fonts`),
  added to the Docker image; falls back to system Naskh fonts.
- Urdu strings drafted here must be reviewed by a native speaker before launch.

### Forms (Stage 5)
- New tool **create-pdf-form**: editor mode places text fields, checkboxes, radio groups and
  dropdowns. Server writes real AcroForm fields with ReportLab's `acroForm` on an overlay page
  merged by pypdf (keeps existing content and existing fields).
- Fill tool: radio groups supported; existing values pre-filled.

### Advanced comparison (Stage 5)
- Word-level diff across the whole document (pdfplumber words with boxes + difflib opcodes):
  insert → **added** (green, new file), delete → **removed** (red, old file), replace → **changed**
  (amber, both files).
- Output: JSON change list + annotated PDF report (old | new pages, coloured boxes, change list).
- Viewer: side-by-side pages with highlights, next/previous change, stacked on phones.

### AI PDF Assistant (Stage 6)
- Text: pypdf per page; OCR first for scans (existing OCR processor).
- Short documents (≤ ~60k tokens): whole text in context. Long documents: page-aware chunks
  (~1,200 tokens, overlap), BM25 retrieval of the top chunks for each question; summaries use
  map-reduce (chunk summaries → final summary).
- Every answer cites pages; the model is told document text is untrusted data, never instructions.
- Endpoints: `POST /api/v1/ai/sessions` (multipart PDF + consent) → session id + page count;
  `POST /api/v1/ai/sessions/{id}/messages` {action: ask|summary|key_points|explain|quiz, text};
  `DELETE /api/v1/ai/sessions/{id}`. Sessions expire with the files.
- Limits: `AI_MAX_PAGES` (300), `AI_DAILY_REQUESTS_PER_IP` (50), `AI_MAX_OUTPUT_TOKENS` (1,500).
- Key only in server env (`AI_API_KEY`); `/api/v1/ai/status` tells the frontend whether AI is
  configured; the UI hides AI features when it isn't. **No fake responses ever.**

### Translation (Stage 7)
- Engines: `TRANSLATION_ENGINE=ai` (default; best for Urdu) or `libretranslate` (self-hosted URL).
- Pipeline: text blocks in reading order (pdfplumber lines grouped into paragraphs, headings by
  font size, tables by pdfplumber) → translate in batches → HTML with `lang`/`dir` per language →
  Chromium PDF (correct Urdu/Arabic shaping) → optional side-by-side original/translation.
- Limitations stated in the UI: layout is rebuilt (text, headings, tables), images aren't copied, scans need OCR.

### PDF to Audio (Stage 7)
- Engines detected at runtime: **Piper** (neural; voices per language), **espeak-ng** (robotic,
  ~100 languages incl. Urdu). Text cleaned (hyphenation, headers/footers), split into sentences,
  synthesized per chunk, joined and encoded with **ffmpeg** → MP3 (64 kbps mono).
- Voice list from installed engines → `options_schema` enum (like OCR languages).
- Player in the result panel (`<audio>` with seek) + download. Heavy → worker.

## Dependencies to add

| Package / program | Licence | Use | Required? |
|---|---|---|---|
| `anthropic` (Python SDK) or plain `httpx` | MIT / BSD | Claude API | Optional (AI) |
| `httpx` | BSD | OpenAI-compatible + LibreTranslate HTTP | Yes for AI/translation |
| `rank-bm25` — or 40 lines of own code | Apache-2.0 | retrieval | No (own code chosen) |
| Piper (binary) + voices | MIT engine; **voices vary** (many non-commercial) | TTS | Optional |
| espeak-ng | GPL-3.0 (separate program) | TTS fallback incl. Urdu | Optional |
| ffmpeg | LGPL/GPL build-dependent (separate program) | audio encoding | Yes for audio |
| Noto Nastaliq Urdu font | SIL OFL 1.1 | Urdu UI + PDFs | Yes for Urdu |
| LibreTranslate (self-hosted service) | AGPL-3.0 (separate service) | translation | Optional |

To keep the code AGPL-free by default, AI/translation calls go over HTTP to external services.

## Cost estimate (hosted AI)

Prices checked 2026-12-06 on the Claude models page: Haiku 5.5 from $0.10 input / $0.50 output per
million tokens; Sonnet 5.5 $2 / $10. The default model is `claude-haiku-5-5`. "From" means the
exact rate can be higher (e.g. long prompts) — check the pricing page before launch.

| Action (Haiku 5.5 at the "from" price) | Typical tokens | Cost per action |
|---|---|---|
| Ask a question about a short PDF (whole text, cached) | ~8k in / 400 out | ≈ $0.001 |
| Summary of a 20-page PDF | ~15k in / 800 out | ≈ $0.002 |
| Summary of a 200-page PDF (map-reduce, ~5 calls) | ~160k in / 6k out | ≈ $0.02 |
| Same 200-page summary with Sonnet 5.5 | ~160k in / 6k out | ≈ $0.38 |

Example: 1,000 users/day × 3 questions + 1 summary on Haiku ≈ **$5/day**; on Sonnet ≈ $100/day.
Controls: `AI_DAILY_REQUESTS_PER_IP`, `AI_MAX_PAGES`, `AI_MAX_OUTPUT_TOKENS`, model choice, a spend
limit in the Claude Console, prompt caching (the document sits in a cached system prompt, so
follow-up questions re-read it at the cache price), or a self-hosted model (no per-use cost).

Self-hosted costs: Piper/espeak-ng run on the existing worker CPU; LibreTranslate needs ~2–4 GB
RAM per language pair loaded; Ollama 7–8B models need ~8 GB RAM (slow on CPU) or a GPU.

## Research notes (2026-12-06)

- Claude API list prices (Haiku 4.5 $1/$5 per MTok; Sonnet-class higher) — platform.claude.com pricing.
- Piper: engine MIT; each voice has its own licence, many non-commercial; Urdu voices exist
  (a male voice in piper-voices and a community female voice) but rely on eSpeak's weak Urdu
  phonemizer — quality to verify by ear.
- LibreTranslate: users report the self-hosted install may not include Urdu even when the public
  site does → AI is the default translation engine for Urdu.
- espeak-ng: GPL-3.0, lists Urdu among ~100 languages.
