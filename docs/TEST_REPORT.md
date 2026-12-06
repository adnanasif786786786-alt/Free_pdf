# Test report

Generated 2026-12-05 21:23 UTC by `python -m tests.matrix` in the build environment.

## Summary

- Backend unit/integration tests: **305 passed, 11 skipped, 1 deselected in 34.99s**
- Tool × fixture matrix: **310 pass**, 101 handled with a clear message, **0 fail**, 9 untested (engine not installed here).
- Frontend: unit tests and browser E2E are listed in docs/TESTING.md and PROGRESS.md.

Legend: ✅ pass (output produced and re-validated) · ⚠️ handled: clear user-facing error, expected for that input (e.g. encrypted file, nothing to remove, scan with no text) · ❌ bug · ⏸ untested (needs an engine that isn't installed here) · blank = not applicable.

## Tool × fixture matrix

| Tool | text | images | tables | multipage | fonts | mixed-sizes | scanned | multicolumn | form | encrypted | corrupted | docx | xlsx | pptx | html | txt | csv | jpg | jpg-exif | png-alpha |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| merge-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| split-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| extract-pages | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| remove-pages | ✅ | ✅ | ⚠️ `no_pages_left` | ✅ | ⚠️ `no_pages_left` | ✅ | ⚠️ `no_pages_left` | ✅ | ⚠️ `no_pages_left` | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| organize-pages | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| rotate-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| add-blank-pages | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| duplicate-pages | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| compress-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| repair-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `repair_failed` | ✅ |  |  |  |  |  |  |  |  |  |
| flatten-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| remove-metadata | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| ocr-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-pdfa | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⏸ `engine_unavailable` | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| word-to-pdf |  |  |  |  |  |  |  |  |  |  |  | ✅ |  |  |  |  |  |  |  |  |
| excel-to-pdf |  |  |  |  |  |  |  |  |  |  |  |  | ✅ |  |  |  |  |  |  |  |
| powerpoint-to-pdf |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ |  |  |  |  |  |  |
| image-to-pdf |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ | ✅ |
| html-to-pdf |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ |  |  |  |  |  |
| txt-to-pdf |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ |  |  |  |  |
| csv-to-pdf |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ |  |  |  |
| pdf-to-word | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-excel | ⚠️ `no_tables` | ⚠️ `no_tables` | ✅ | ⚠️ `no_tables` | ⚠️ `no_tables` | ⚠️ `no_tables` | ⚠️ `no_tables` | ✅ | ⚠️ `no_tables` | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-powerpoint | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-jpg | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-png | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-html | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-txt | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `no_text` | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| convert-image |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ | ✅ |
| compress-image |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ | ✅ |
| resize-image |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ | ✅ |
| crop-image |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ | ✅ |
| rotate-image |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | ✅ | ✅ | ✅ |
| edit-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| watermark-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| add-page-numbers | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| header-footer | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| crop-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| sign-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| fill-pdf-form | ⚠️ `no_form` | ⚠️ `no_form` | ⚠️ `no_form` | ⚠️ `no_form` | ⚠️ `no_form` | ⚠️ `no_form` | ⚠️ `no_form` | ⚠️ `no_form` | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| create-pdf-form | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| insert-pages | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| protect-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| unlock-pdf | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ⚠️ `not_encrypted` | ✅ | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| redact-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| compare-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| translate-pdf | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `no_text` | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |
| pdf-to-audio | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ `no_text` | ✅ | ✅ | ⚠️ `pdf_encrypted` | ⚠️ `pdf_unreadable` |  |  |  |  |  |  |  |  |  |

### Untested here

These need an engine missing from the build environment (all are in the Docker image): `pdf-to-pdfa`.

## Large file

Fixture: 220 pages, 95.7 MB (text + an incompressible photo on every page), generated in 4.7 s. Each tool runs in its own process; limit 600 s (the worker's job timeout).

| Tool | Result | Time (s) | Peak memory (MB) |
|---|---|---|---|
| rotate-pdf | ✅ done | 0.4 | 347 |
| extract-pages | ✅ done | 7.6 | 293 |
| split-pdf | ✅ done | 15.5 | 390 |
| merge-pdf | ✅ done | 0.4 | 346 |
| watermark-pdf | ✅ done | 2.0 | 379 |
| add-page-numbers | ✅ done | 1.7 | 378 |
| remove-metadata | ✅ done | 0.5 | 258 |
| protect-pdf | ✅ done | 0.7 | 346 |
| compress-pdf | ✅ done | 2.9 | 177 |
| pdf-to-txt | ✅ done | 0.3 | 253 |
