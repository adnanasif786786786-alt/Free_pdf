# Deployment (Docker on a VPS)

## 1. Server
- Ubuntu 24.04 (or any Linux with Docker), 4 vCPU / 8 GB RAM minimum for OCR and Office conversion.
- Install Docker Engine + Compose plugin. Open ports 80/443 only.

## 2. Configure
```bash
git clone <your repo> free-pdf && cd free-pdf
cp .env.example .env
```
Set at least:
```
APP_ENV=production
CORS_ORIGINS=https://freepdf.example.com
NEXT_PUBLIC_API_BASE_URL=https://api.freepdf.example.com
NEXT_PUBLIC_SITE_URL=https://freepdf.example.com
```
`APP_ENV=production` hides `/docs`, turns on HSTS and refuses `CORS_ORIGINS=*`.

## 3. Build and run
```bash
docker compose up -d --build
docker compose ps            # api becomes healthy via /api/health
docker compose logs -f api   # JSON logs with request IDs
docker compose up -d --scale worker=3   # more heavy-job capacity
```

## 4. HTTPS reverse proxy
Put Caddy or Nginx in front (TLS, HTTP/2, request size limit ≥ 260 MB, upload timeouts ≥ 10 min).
Caddy example:
```
freepdf.example.com     { reverse_proxy localhost:3000 }
api.freepdf.example.com { request_body { max_size 260MB }  reverse_proxy localhost:8000 }
```
With several API replicas, add a rate limit at the proxy too (the app's limit is per process).

## What the images contain
- **api / worker** (`backend/Dockerfile`, Python 3.12, non-root): qpdf, Ghostscript, Poppler,
  OCRmyPDF, Tesseract + language packs (eng, urd, ara, hin, fra, deu, spa, por, ita, rus, tur,
  chi_sim, jpn, kor), LibreOffice (writer, calc, impress, draw), DejaVu/Liberation/Noto fonts,
  Playwright Chromium. Add languages with more `tesseract-ocr-<code>` packages.
- **web** (`frontend/Dockerfile`, Node 22, non-root): Next.js standalone server.
- **redis**: job queue and status (no persistence needed).

Containers run with `no-new-privileges`, all capabilities dropped, memory/CPU/PID limits; external
programs also get per-process memory and CPU caps (`prlimit`).

## Network isolation for workers (recommended)
URL-to-PDF fetches web pages. Put the worker on a network that can reach the internet but not
your private services (cloud metadata endpoints, databases, admin panels), e.g. a separate Docker
network with egress only, or firewall rules blocking RFC 1918 and 169.254.0.0/16 from that host.

## Updates and backups
- `git pull && docker compose up -d --build` (jobs in progress are lost; they're temporary anyway).
- Nothing to back up: there is no database, and uploaded files are deleted automatically.

## Licensing before going commercial
Ghostscript, PyMuPDF and pdf2docx are AGPL; see LICENSES.md. To ship without them, remove `ghostscript`
from the Dockerfile and `pdf2docx` from requirements.txt. Every tool except PDF to PDF/A still
works through its fallback engine (PDF/A needs Ghostscript, directly or through OCRmyPDF).

## v2: AI, translation and speech

**AI assistant and AI translation** are off until you set, on both the `api` and `worker` services:

```
AI_PROVIDER=anthropic          # or openai (any OpenAI-compatible server)
AI_API_KEY=sk-ant-...          # Claude Console key; keep it only in the server environment
AI_MODEL=claude-haiku-5-5
```

Set a monthly spend limit in the Claude Console. For no per-use cost, run a model yourself and use
`AI_PROVIDER=openai` with `AI_BASE_URL=http://ollama:11434/v1` and e.g. `AI_MODEL=llama3.1` (needs a
server with enough RAM or a GPU; Urdu quality varies by model).

**LibreTranslate** (optional, self-hosted, AGPL-3.0 as a separate service): run its container,
then `TRANSLATION_ENGINE=libretranslate` and `LIBRETRANSLATE_URL=http://libretranslate:5000`.
Check that the languages you need are installed in it (Urdu may not be by default).

**Speech voices.** The image includes eSpeak NG (robotic but covers Urdu). For natural voices:
1. Install Piper in the worker image (see the Piper project's releases) and set `PIPER_BIN`.
2. Download voice models (`*.onnx` and `*.onnx.json`) into a volume mounted at `/opt/piper-voices`.
3. Read each voice's licence (`MODEL_CARD`); many are for non-commercial use only.
4. Restart the API and worker: the voice list is read at start-up.

Run `python -m pytest tests/test_api_ai.py` once FastAPI is installed, then try the assistant,
Translate PDF and PDF to Audio with real files before going live.

