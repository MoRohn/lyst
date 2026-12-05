# AGENTS.md

Only what the checks cannot catch. The code, its types and the tests are the reference; `tests/test_repo_rules.py`
and `tests/test_harness_boundaries.py` hold the repository's rules and fail CI when one breaks.

## Run

- `uv run ruff check src tests scripts` and `LYST_ENCRYPT=0 uv run pytest -q` (the variable matters only where
  DuckDB cannot download its encryption extension, such as a cloud container).
- Answer quality: `uv run lyst eval --baseline docs/quality/eval-baseline.json`. API changes: regenerate
  `docs/api/contract.txt` with `scripts/api_contract.py`.

## Judgment the checks cannot make

- Every service call checks permission through `Guard.require`; the model can never grant itself access.
- Irreversible or outward-facing steps wait for a person's approval, and the proposer of a capability cannot approve it.
- A model's confidence is never evidence. Done means the task contract's checks passed on stored records. Numbers in
  answers come from tools, never from a model.
- Work that must happen because of an event is a durable consumer (`events.consume`), idempotent by event id.
- Never log or store a secret; queries go through the read-only SQL guard.
- Speech never authenticates or authorizes; audio is ephemeral.
- Claim nothing beyond `docs/CAPABILITY_MATRIX.md`; update it when a capability ships.

## When something fails

Fix the class of failure, not the one output: add a test, a lint, a type or a permission gate. Do not add prose here.
The reasons behind the design are in `docs/DESIGN.md`; known limits in `docs/GAPS.md`.
