.PHONY: setup services check test stop

PYTHON ?= $(shell command -v python3.11 || command -v python3)

setup services check test stop:
	"$(PYTHON)" scripts/ir.py $@
