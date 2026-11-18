.DEFAULT_GOAL := help

.PHONY: help sync format format-check lint test check

help: ## Show available targets
	@awk 'BEGIN {FS = ":.*## "; print "Usage: make [target]\n\nTargets:"} /^[a-z-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' "$(strip $(MAKEFILE_LIST))"

sync: ## Install locked dependencies
	uv sync --locked

format: ## Format Python files with Ruff
	uv run --locked ruff format .

format-check: ## Check Python formatting with Ruff
	uv run --locked ruff format --check .

lint: ## Check Python lint rules with Ruff
	uv run --locked ruff check .

test: ## Run the test suite
	uv run --locked pytest tests/

check: format-check lint test ## Run formatting checks, lint, and tests
