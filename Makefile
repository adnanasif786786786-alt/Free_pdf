# FREE PDF developer commands. Run `make help` for the list.
SHELL := /bin/bash
PY ?= python3
VENV := backend/.venv
VPY := $(VENV)/bin/python

.PHONY: help install dev dev-api dev-web dev-worker test test-api test-web lint lint-api lint-web format typecheck typecheck-api typecheck-web check-env

help:
	@grep -E '^[a-z-]+:' Makefile | cut -d: -f1 | sort | sed 's/^/  make /'

install:            ## Create backend venv and install frontend packages
	$(PY) -m venv $(VENV)
	$(VPY) -m pip install -r backend/requirements-dev.txt
	cd frontend && npm install

dev:                ## Run API and web together (Ctrl+C stops both)
	$(MAKE) -j2 dev-api dev-web

dev-api:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

dev-web:
	cd frontend && npm run dev

dev-worker:         ## Needs a local redis-server
	cd backend && .venv/bin/python -m app.workers.worker

test: test-api test-web

test-api:
	cd backend && .venv/bin/python -m pytest

test-web:
	cd frontend && npm test

lint: lint-api lint-web

lint-api:
	cd backend && .venv/bin/ruff check .

format:             ## Auto-format backend code (run once after the first install)
	cd backend && .venv/bin/ruff format .

lint-web:
	cd frontend && npm run lint

typecheck: typecheck-api typecheck-web

typecheck-api:
	cd backend && .venv/bin/mypy app tests

typecheck-web:
	cd frontend && npm run typecheck

check-env:          ## List required system tools and their versions
	./scripts/check-env.sh
