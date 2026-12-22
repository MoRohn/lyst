# AGENTS.md

## Run

- `uv run ruff check src tests scripts` and `LYST_ENCRYPT=0 uv run pytest -q` (the variable matters only where
  DuckDB cannot download its encryption extension, such as a cloud container).
- Answer quality: `uv run lyst eval --baseline docs/quality/eval-baseline.json`. API changes: regenerate
  `docs/api/contract.txt` with `scripts/api_contract.py`.
