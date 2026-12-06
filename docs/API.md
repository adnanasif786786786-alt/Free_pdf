# FREE PDF API

Interactive docs (Swagger UI): `http://localhost:8000/docs` (hidden when `APP_ENV=production`).
Every response carries `X-Request-ID`; send your own (8–64 letters, digits, dashes) to trace a request.

## Errors

All errors are JSON with the same shape, and messages are safe to show to users:

```json
{ "code": "unsupported_file_type", "message": "\"photo.pdf\" isn't a file Rotate PDF can use. Check the file type and try again." }
```

| Status | Typical codes |
|---|---|
| 404 | `tool_not_found`, `job_not_found`, `not_found` |
| 409 | `job_not_ready` |
| 413 | `file_too_large`, `too_many_pages` |
| 415 | `unsupported_file_type` |
| 422 | `invalid_options`, `invalid_page_range`, `pdf_encrypted`, `wrong_password`, `no_files`, `too_many_files`, … |
| 429 | `rate_limited` |
| 501 | `tool_not_available` |
| 503 | `engine_unavailable` (a converter isn't installed on that server) |

## Endpoints

### `GET /api/health`
`{"status": "ok", "version": "0.1.0"}` — not rate limited (for load balancers).

### `GET /api/v1/tools`
Every tool from the registry, the categories, and upload limits:

```json
{
  "categories": [{"slug": "organize", "name": "Organize"}, …],
  "tools": [{
    "slug": "rotate-pdf", "name": "Rotate PDF", "category": "organize",
    "description": "…", "keywords": ["turn", …],
    "accepted_mime_types": ["application/pdf"], "max_files": 1, "min_files": 1,
    "engine": "hybrid", "status": "live", "popular": false, "note": null,
    "options_schema": { JSON Schema of the tool's options }
  }, …],
  "limits": {"max_file_size_mb": 100, "max_job_size_mb": 250, "retention_minutes": 60}
}
```

`options_schema` is Pydantic JSON Schema with a few UI hints: `x-widget` (`page-select`, `page-order`,
`slider`, `color`, `cropper`, `pdf-cropper`, `pdf-editor`, `pdf-signer`, `redact-areas`, `form-fields`,
`image-data`, `password`), `x-choice-labels`, `x-show-if`, and `x-secret` (passwords: never stored).

### `GET /api/v1/tools/{slug}`
One tool, same shape as above.

### `POST /api/v1/jobs` → 202
`multipart/form-data`, streamed to disk:

| Field | |
|---|---|
| `tool` | tool slug (send it first) |
| `options` | JSON object matching `options_schema` (default `{}`) |
| `files` | one per file, in order (Merge uses this order) |

Files are checked by content (magic bytes), not by name. Returns the job status (below).

### `GET /api/v1/jobs/{job_id}`

```json
{
  "job_id": "…", "tool": "compress-pdf",
  "status": "queued | running | done | failed",
  "progress": 0, "message": "Reading page 3 of 10",
  "error": null | {"code": "…", "message": "…"},
  "inputs": [{"name": "Report.pdf", "size": 386201}],
  "outputs": [{"name": "Report-compressed.pdf", "size": 120334, "mime": "application/pdf",
               "source": null, "url": "/api/v1/jobs/…/files/0"}],
  "file_results": [],
  "summary": null | {"message": "Your PDF is 39% smaller.", "details": {"Before": "377 KB", "After": "230 KB"}},
  "download_url": "/api/v1/jobs/…/download",
  "created_at": "2026-12-06T10:00:00+00:00", "expires_at": "2026-12-06T11:00:00+00:00"
}
```

**Batch tools** (`"batch": true` in the tool list) accept up to 20 files and process each on its
own. `file_results` then has one entry per input:
`{"input": "a.pdf", "ok": false, "error": {"code": "…", "message": "…"}, "outputs": [], "summary": null}`,
and each output has `source` (the input it came from). The job is `done` if at least one file worked.

Poll every 0.5–2 s. Jobs and their files are deleted after `FILE_RETENTION_MINUTES`.

### `GET /api/v1/jobs/{job_id}/download`
The result with `Content-Disposition` (ASCII + UTF-8 file names). Several outputs come as one ZIP.

### `GET /api/v1/jobs/{job_id}/files/{index}`
One output (the `url` in `outputs`). 404 if the index doesn't exist.

### `DELETE /api/v1/jobs/{job_id}` → 204
Deletes the job's files and record now. 409 `job_busy` while queued/running; 404 if already gone.

### AI assistant (v2; off unless `AI_PROVIDER` is set)

`GET /api/v1/ai/status` → `{"enabled": true, "provider": "anthropic", "model": "claude-haiku-5-5", "max_pages": 300}`
(never the key).

`POST /api/v1/ai/sessions` (multipart: `file` = one PDF, `consent` = `true`) → 201
`{"session_id", "name", "pages", "words", "mode": "full"|"retrieval", "expires_at"}`.
Errors: `consent_required` 422, `no_text` 422 (scan: run OCR first), `too_many_pages` 413,
`ai_not_configured` 503.

`POST /api/v1/ai/sessions/{id}/messages` (JSON):
`{"action": "ask"|"summary"|"key_points"|"explain"|"quiz", "question"?, "passage"?, "language": "en"|"ur", "history"?: [{"role","content"}], "count"?}`
→ `{"answer", "pages": [cited pages], "sources", "mode", "truncated", "usage": {"input_tokens","output_tokens","calls"}}`.
Limited per IP per day (`AI_DAILY_REQUESTS_PER_IP`, 429 `rate_limited`). AI errors: `ai_busy` 503,
`ai_unreachable` 503, `ai_not_configured` 503, `ai_too_long` 413, `ai_no_answer` 422, `ai_failed` 502.

`DELETE /api/v1/ai/sessions/{id}` → 204 (deletes the stored page text now).

### v2 tools through `/api/v1/jobs`

`create-pdf-form` (`fields`: list of `{kind, page, x, y, width, height, name, options, value, multiline}`),
`translate-pdf` (`target`, `source`, `layout`, `consent: true` required), `pdf-to-audio` (`voice`,
`speed`, `pages`; output `audio/mpeg`), `compare-pdf` (`method`: `words` (default; also returns
`changes.json`) or `pixels`). Tools with `"interactive": true` in the tool list (the assistant)
can't be used through jobs.

## Example

```bash
curl -F tool=rotate-pdf -F 'options={"angle":90,"pages":"1-2"}' -F files=@report.pdf \
     http://localhost:8000/api/v1/jobs
curl http://localhost:8000/api/v1/jobs/<job_id>
curl -OJ http://localhost:8000/api/v1/jobs/<job_id>/download
```
