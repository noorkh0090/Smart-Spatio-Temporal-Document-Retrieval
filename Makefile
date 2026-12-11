.PHONY: setup services test

setup:
	PYTHON=python3; if command -v python3.11 >/dev/null 2>&1; then PYTHON=python3.11; fi; $$PYTHON scripts/setup.py

services:
	docker compose up -d --wait

test:
	.venv/bin/pytest
