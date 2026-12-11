.PHONY: setup services check test stop

setup:
	PYTHON=python3; if command -v python3.11 >/dev/null 2>&1; then PYTHON=python3.11; fi; $$PYTHON scripts/setup.py

services:
	docker compose up -d --wait

check:
	.venv/bin/python scripts/check_environment.py

test:
	.venv/bin/pytest

stop:
	docker compose down
