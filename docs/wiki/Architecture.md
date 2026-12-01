# Architecture

Lyst is a **modular monolith**: one engine process (FastAPI plus worker threads) that owns every DuckDB file, and a
Streamlit interface that talks to it only over HTTP. Distributed services come later, and only when measured load
calls for them.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/product-map-dark.svg">
  <img src="images/product-map-light.svg" alt="Lyst product map: inputs, the engine's layers and outputs" width="100%">
</picture>

```
 Streamlit UI (src/lyst/ui)  ──HTTP──▶  FastAPI  (src/lyst/api)
   Home · Data · Brain ·                 │
   Settings                              ├─ Guard: identity, roles, audit, redaction   (security/)
                                         ├─ Analyst engine + capability registry       (analyst/)
                                         ├─ Task runtime: workers, leases, checkpoints (runtime/)
                                         ├─ Data: ingest, catalog, SQL guard           (data/)
                                         ├─ Semantic: metrics, glossary                (semantic/)
                                         ├─ Memory: layers, trust, revocation          (memory.py)
                                         ├─ LLM gateway: OpenRouter or local, optional (llm/)
                                         └─ Store: encrypted DuckDB, one writer each   (store/)
                                                  control.duckdb  +  workspaces/<id>.duckdb
```

## Responsibilities

| Layer | Owns | Never does |
|---|---|---|
| Streamlit | Presentation, forms, live progress | Open a database, hold long-running work, decide permissions |
| FastAPI | Typed, versioned endpoints (`/v1/...`), authentication | Business logic beyond calling a service |
| Guard | Who may do what, in which workspace; the audit log | Trust a model's output for a permission |
| Analyst engine | Turning a request into a plan of capabilities and a verified answer | Produce a number that no query computed |
| Runtime | Leases, step checkpoints, resume, pause/cancel/retry, budgets, approvals, schedules | Re-run a finished step |
| Store | DuckDB files, serialized writes, migrations, encryption | Accept a second writer process |

Some of these are enforced by tests: the UI never imports the store, runtime, data or security layers, and backend
code never imports the UI.

## The analyst loop

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/analyst-loop-dark.svg">
  <img src="images/analyst-loop-light.svg" alt="The analyst loop" width="100%">
</picture>

`Understand → Contextualize → Plan → Investigate → Execute → Validate → Interpret/Deliver → Learn`

- **Understand** reads intent with rules and resolves metrics through the semantic layer. If a model is configured
  and the rules found no metric, the model may choose only among approved metric names.
- **Contextualize** loads the metric definitions with their dataset versions, recalls memory, and anchors the period
  on the data's latest date ("last quarter" is the last complete quarter in the data, stated as an assumption).
- **Plan** picks capabilities (`metric_value`, `driver_analysis`, `metric_series`, `anomaly_scan`, `forecast_metric`,
  `profile_dataset`, `quality_scan`, `run_sql`, …). An ambiguous or unknown metric becomes a blocker, and the answer
  asks instead of guessing.
- **Validate** is independent of the steps it checks: period coverage, freshness, every driver bridge closes to the
  metric's change (to 1e-6), and the metric recomputed from its parts in Python equals the SQL value.
- **Deliver** writes the answer, evidence, business implications, recommended actions and supporting work.
  Confidence is the validation outcome, never a model probability.
- **Learn** stores the analysis with its evidence and an episodic memory marked `observed`.

Specialist roles (lead analyst, business analyst, data discovery, analytics engineer, statistical analyst, data
scientist, quality, communications, knowledge curator) are labels on capabilities, not separate model processes.

**Reasoning depth.** `understand` sets fast, analytical, deep or project. A deep plan adds horizon series, change
points, related metrics and seven hypotheses (concentration, broad-based, mix, seasonality, single month, data
artifact, numerator vs denominator), each with a deterministic test. Nothing in this path calls a model.

## Durable execution

Tasks live in `control.duckdb`. A worker claims a task in one write transaction, renews its lease before each step,
and commits each step's output in the same transaction that marks it done. If the process dies, the lease expires
and another worker resumes from the first unfinished step. Steps that write key their writes on the task id, so a
re-run step does not duplicate them (proved by `test_h_resume_after_interruption`).

Plans are **DAGs**: each step declares what it needs, and every ready step of a wave runs concurrently on a small pool
(`LYST_TASK_PARALLELISM`, default 4). Optional steps skip on failure. Failures are classified: permission and input
errors fail at once, model and data errors are reported as such, transient errors retry.

## Data intelligence, assets and events

- `catalog.py` computes insights for every dataset version as it lands and relationships across datasets, stored per
  version and recorded in the knowledge graph. `contracts.py` checks each new version against its contract and lists
  downstream assets.
- `assets.py` registers every deliverable with its dependencies and re-assesses health after each ingest and
  definition change; repairs run as ordinary tasks.
- `events.py` is the event engine: canonical envelope, transactional outbox, durable consumers, chain depth limit
  and an SSE stream with replay.

## Why these choices

| Decision | Reason |
|---|---|
| [DuckDB, one writer per file](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0001-duckdb-single-writer.md) | Embedded analytics with no network hop; one writer is enough for a single engine process |
| [Rules first, model optional, numbers never from a model](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0002-rules-first-model-optional.md) | Correctness and cost do not depend on a provider |
| [Streamlit is a client of the API](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0003-streamlit-is-a-client.md) | One place decides permissions; any client gets the same guarantees |
| [AGPL-3.0-only](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0004-license.md) | Modifications offered as a network service stay open |
| [OpenRouter on Acumane's rails](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0005-openrouter-on-acumane-rails.md) | Many providers behind one proven gateway |
| [Users manage connections, Lyst manages secrets](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0006-credential-boundary.md) | No agent, skill or MCP tool can reach a credential |

**Not used, on purpose:** a separate metadata database (DuckDB holds it), an agent framework such as LangGraph (the
plan is data and the runtime checkpoints it itself), or Celery and Ray (one process with worker threads is enough;
the claim-and-lease protocol already works across processes).

## Repository map

| Path | What |
|---|---|
| `src/lyst/` | The product: store, security, secrets, data, semantic, analyst, runtime, llm, api, ui, dashkit |
| `tests/` | Unit and acceptance tests, including the adversarial scenarios |
| `docs/` | Architecture, models, security, capability matrix, decisions, this wiki's source |
| `sdk/python/` | The `lyst-client` SDK |
| `scripts/` | License gate, API contract, load test and benchmarks |
| `site/` | The marketing website (a separate build) |

[AGENTS.md](https://github.com/MoRohn/lyst/blob/main/AGENTS.md) is the map for coding agents and contributors.
The full design is in [docs/ARCHITECTURE.md](https://github.com/MoRohn/lyst/blob/main/docs/ARCHITECTURE.md).

**Next:** [Security and governance](Security-and-Governance.md)
