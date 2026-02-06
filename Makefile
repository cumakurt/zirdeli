# zirdeli - Easy setup and run targets
# Use: make install, make test, make docker-run URL=https://www.example.com

PYTHON   ?= python3
PIP      ?= $(PYTHON) -m pip
VENV     := .venv
VENV_BIN := $(VENV)/bin
ifeq ($(shell test -d $(VENV) && echo 1),1)
  PYTHON := $(VENV_BIN)/python
  PIP    := $(VENV_BIN)/pip
endif

# Default target
.PHONY: help
help:
	@echo "zirdeli - targets:"
	@echo "  make install      - Create venv and install package (editable)"
	@echo "  make install-dev  - Install with [dev] (pytest, coverage, ruff)"
	@echo "  make test         - Run pytest"
	@echo "  make test-cov     - Run pytest with coverage report"
	@echo "  make docker-build - Build Docker image 'zirdeli'"
	@echo "  make docker-run        - Run with Docker; reports in ./reports (set URL=...)"
	@echo "  make docker-run-config - Same + mount ./config.yaml"
	@echo "  make clean             - Remove .venv, __pycache__, .pytest_cache"

# --- Local install ---
.PHONY: install
install:
	$(PYTHON) -m venv $(VENV)
	$(VENV_BIN)/pip install -e .

.PHONY: install-dev
install-dev:
	$(PYTHON) -m venv $(VENV) 2>/dev/null || true
	$(VENV_BIN)/pip install -e ".[dev]"

# --- Tests ---
.PHONY: test
test:
	$(PYTHON) -m pytest tests/ -v

.PHONY: test-cov
test-cov:
	$(PYTHON) -m pytest tests/ -v --cov=src/zirdeli --cov-report=term-missing

# --- Docker (reports in current directory) ---
.PHONY: docker-build
docker-build:
	docker build -t zirdeli .

# Run with Docker; reports appear in ./reports of current directory.
# Uses host user (id -u / id -g) so mounted dirs are writable (avoids PermissionError).
# Example: make docker-run URL=https://www.example.com
# Optional: make docker-run URL=https://example.com SKIP_STRESS=1
URL ?= https://www.example.com
SKIP_STRESS :=
DOCKER_EXTRA :=
ifdef SKIP_STRESS
  DOCKER_EXTRA := --skip-stress
endif

.PHONY: docker-run
docker-run:
	@mkdir -p reports .zirdeli_data
	docker run --rm --user "$$(id -u):$$(id -g)" \
	  -v "$(CURDIR)/reports:/app/reports" \
	  -v "$(CURDIR)/.zirdeli_data:/app/.zirdeli_data" \
	  zirdeli $(URL) --accept-responsibility $(DOCKER_EXTRA)
	@echo "Reports written to $(CURDIR)/reports/"

# Run with custom config (mount config.yaml from current dir)
.PHONY: docker-run-config
docker-run-config:
	@mkdir -p reports .zirdeli_data
	docker run --rm --user "$$(id -u):$$(id -g)" \
	  -v "$(CURDIR)/config.yaml:/app/config.yaml" \
	  -v "$(CURDIR)/reports:/app/reports" \
	  -v "$(CURDIR)/.zirdeli_data:/app/.zirdeli_data" \
	  zirdeli $(URL) --config /app/config.yaml --accept-responsibility $(DOCKER_EXTRA)
	@echo "Reports written to $(CURDIR)/reports/"

# --- Clean ---
.PHONY: clean
clean:
	rm -rf $(VENV)
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
