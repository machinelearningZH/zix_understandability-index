# AGENTS.md

## Domain invariants

- Keep ZIX scores backward-compatible. Do not change `_punctuate_lines` or the simplified `rix`
  calculation (Issue #6) unless explicitly evaluated and released as a versioned scoring update.
- Do not claim training-vs-scoring RIX parity: `utils_nlp.py` and `04_create_zix.ipynb` use
  `TextDescriptives`, while `zix` uses simplified RIX.

## Commands and workflow

- Use `uv` exclusively (`uv sync --locked`, `uv run ...`, or `make check`); never invoke bare
  `python`, `pip`, `pytest`, or `ruff`.
- `uv sync --locked` is pre-approved. Ask before adding dependencies, using external services, or
  performing destructive or irreversible operations.
- Never commit directly to `main`; use short-lived `feat/`, `fix/`, `refactor/`, or `docs/`
  branches.
- After substantial behavior or public-contract changes, get one independent read-only review
  (severity-ordered findings with file/line citations).
- After code changes, suggest one conventional commit message (`feat`, `fix`, `docs`, `refactor`,
  `test`, `chore`).
