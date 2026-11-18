.DEFAULT_GOAL := help

.PHONY: help sync test check

help: ## Show available targets
	@awk 'BEGIN {FS = ":.*## "; print "Usage: make [target]\n\nTargets:"} /^[a-z-]+:.*## / {printf "  %-16s %s\n", $$1, $$2}' "$(strip $(MAKEFILE_LIST))"

sync: ## Install locked dependencies
	uv sync --locked

test: ## Run the test suite
	uv run --locked pytest tests/

check: test ## Run the quality checks
