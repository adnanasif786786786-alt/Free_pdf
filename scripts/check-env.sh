#!/usr/bin/env bash
# Lists the tools FREE PDF uses and whether they are installed.
set -u

check() {
  local label="$1"; shift
  if command -v "$1" >/dev/null 2>&1; then
    printf '  %-22s %s\n' "$label" "$("$@" 2>&1 | head -n1)"
  else
    printf '  %-22s MISSING\n' "$label"
  fi
}

echo "FREE PDF environment check"
check "python3"            python3 --version
check "node"               node --version
check "npm"                npm --version
check "docker"             docker --version
check "redis-server"       redis-server --version
check "soffice"            soffice --version
check "tesseract"          tesseract --version
check "gs (Ghostscript)"   gs --version
check "qpdf"               qpdf --version
if command -v npx >/dev/null 2>&1 && [ -d "${HOME}/.cache/ms-playwright" ]; then
  printf '  %-22s %s\n' "playwright browsers" "$(ls "${HOME}/.cache/ms-playwright" | tr '\n' ' ')"
else
  printf '  %-22s MISSING (run: npx playwright install chromium)\n' "playwright browsers"
fi
