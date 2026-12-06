#!/usr/bin/env bash
# Fails if the repo contains a real .env or anything that looks like a secret.
set -u
cd "$(dirname "$0")/.."
status=0
skip=(--exclude-dir=node_modules --exclude-dir=.next --exclude-dir=.venv --exclude-dir=.git --exclude-dir=screenshots)
if find . -name ".env" -not -path "*/node_modules/*" | grep -q .; then
  echo "A real .env file is present. Keep secrets out of the repo (.env.example only)."; status=1
fi
# Key-shaped secrets: checked everywhere.
keys='AKIA[0-9A-Z]{16}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----|ghp_[A-Za-z0-9]{36}|sk-[A-Za-z0-9]{32,}|xox[baprs]-[A-Za-z0-9-]{10,}'
if grep -rEnI "${skip[@]}" "$keys" . ; then echo "Possible keys found above."; status=1; fi
# Hard-coded passwords/tokens: tests use obvious fake values, so they are skipped here.
assign='(password|secret|api_key|token)[A-Za-z_]*\s*[:=]\s*["'"'"'][^"'"'"'{}$ ]{8,}["'"'"']'
if grep -rEnIi "${skip[@]}" --exclude-dir=tests --exclude-dir=e2e "$assign" backend/app frontend/src docker-compose.yml .env.example ; then
  echo "Possible hard-coded secrets found above."; status=1
fi
[ $status -eq 0 ] && echo "No secrets found."
exit $status
