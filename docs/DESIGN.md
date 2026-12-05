# Design judgments

Why Lyst is built the way it is: the trade-offs that the code and its tests cannot state. What the code does is in
the code; what is checked is in `tests/test_repo_rules.py` and `tests/test_harness_boundaries.py`; what is still open
is in `docs/GAPS.md`.

## Shape

- **A modular monolith.** One engine process (FastAPI plus worker threads) owns every DuckDB file; the Streamlit UI
  talks to it only over HTTP. Distributed services come only when measured load calls for them.
- **DuckDB with one writer per file** (`docs/decisions/0001-duckdb-single-writer.md`) and **Streamlit as a client of
  the API** (`docs/decisions/0003-streamlit-is-a-client.md`).
- **No agent framework, queue or broker yet.** The plan is data and the runtime checkpoints each step, which is what
  durable resume needs (LangGraph or PydanticAI could sit behind one capability later). Celery or Ray are not needed
  for one process; the claim-and-lease protocol already works across processes. An event broker is not justified
  until Lyst runs as more than one process.
- **The engine speaks the AI SDK protocol; the AI SDK runs only in the client.** Every model call goes through one
  gateway (admission, concurrency, retries, routing, cost ledger), every action through `Guard.require`, every task
  through a contract and a receipt. A Node server running `streamText` would bypass all of that and need each
  guarantee rebuilt in a second language.

## Models

- **Rules first, model optional, numbers never from a model** (`docs/decisions/0002-rules-first-model-optional.md`);
  **OpenRouter on Acumane's rails** (`docs/decisions/0005-openrouter-on-acumane-rails.md`).
- **A model's confidence is never evidence.** Evidence that can gate a step is a check a program can fail on stored
  records. A reviewer agent approving is weak evidence and never a gate; "it looks good" or "no errors" is noise.
- **Specialist roles are labels on capabilities**, not separate model processes. Nothing runs that the plan did not
  ask for. A specialization changes verification and disclosure, not the computation.

## Autonomy and learning

- The model reasons and proposes; the harness decides what it sees, what it may touch, what survives between
  sessions, what counts as evidence and when a run must stop.
- A loop makes one unit of work correct without a person; a graph decides which units exist and where a person
  signs. A person approves the one step that cannot be undone. Graph runs do nothing a person's own question could
  not: they do not write code, deploy or move money.
- Corrections have two return paths: the short one fixes this run (back to the builder); the long one lands in the
  planner's brief and fixes later runs.
- Learning never edits code, prompts or harness rules on its own. Holding something back is automatic and
  undoable; promoting something is a person's decision. A dispute holds back reuse; it does not find the right
  answer.
- Harness rule proposals are drafted by templates, not a model; the approver is expected to reword them.

## Events

- Retries are not ordered against newer events for the same subject: a handler that keeps state compares versions
  or `seq`, never arrival order.
- Work that must happen because of an event is a durable consumer, idempotent by event id. The in-memory
  `subscribers` list is a best-effort nudge only.
- Handlers should queue tasks rather than do slow work; handler timeouts are not enforced.

## Security

- Defence in depth: permissions are checked in code at every service boundary, never left to a prompt. Model
  output is advisory, and prompts are data.
- **Users manage connections; Lyst manages secrets; a separate boundary protects the keys**
  (`docs/decisions/0006-credential-boundary.md`). Loss of the master key
  makes databases and stored secrets unrecoverable, by design: keep its recovery copy offline and apart from backups.
- Speech never authenticates or authorizes; audio is ephemeral. A duplex voice model never improvises numbers or
  agrees to actions: answers are spoken from Lyst's verified text.

## Interface

- Answer first, method on request: every screen leads with the business conclusion; how it was computed is one
  click away and never removed.
- Every recommendation is a button: if Lyst says "watch this", the answer offers it in place.
- Progressive disclosure by depth, not by role; the depth a person picks is remembered. Experts lose nothing.
- One place per job: no new areas and no duplicated screens. Data and Brain show objects and how they relate;
  values live in artifacts. Autonomy is not a page: each object offers what Lyst can do with it, where it is.

## Honesty

- Claim nothing beyond `docs/CAPABILITY_MATRIX.md`. "Operational" means a representative task passes on controlled
  sample data, not that a role is validated on real data. Unmeasured numbers (latency, capacity) are not stated.
- An untested connector is not shipped.
- Never describe Lyst with claims about general or superhuman intelligence in copy or docs (checked by `tests/test_repo_rules.py`).
