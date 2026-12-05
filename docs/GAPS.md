# Known gaps and limits

What Lyst does not do yet, and the limits that are there by design. Every line is true of the code today; what is
built and how it is tested is in `docs/CAPABILITY_MATRIX.md`. Fixed edge cases are pinned by tests
(`tests/test_gaps.py` and others), not listed here.

Status words: **open** (not built), **waiting** (needs something only the owner or an environment can provide),
**by design** (a deliberate limit).

## Security and secrets

| # | Gap or limit | Status | Notes |
|---|---|---|---|
| S8 | OpenRouter keys cannot be revoked at the provider from Lyst; revoking in Lyst stops Lyst and says so | by design | The provisioning API could delete keys; not built, pending a decision on whether Lyst should hold a key that can delete other keys |
| S10 | OIDC exercised against a stub provider only | waiting | Run a real login against your IdP before go-live |
| S11 | The skill sandbox is process isolation with an allow-list, not a kernel sandbox | by design | Run the engine in the provided container (read-only filesystem, no network) and keep `skill.propose` to trusted roles |
| S12 | Plain HTTP; TLS at the proxy | by design | `docs/DEPLOYMENT.md` |
| S13 | Membership changes do not clear the broker's hourly access-decision cache (audit dedup only; access is re-checked on every call) | by design | No exposure |
| S14 | Publication signing secret is stored in the encrypted control database, not the credential store | open | |
| S15 | Masking (a hashed or partial value instead of a hidden column) is not built; column policies hide or show | open | |
| S16 | Retention per classification level is not enforced; network destinations are not checked against the classification of what they would carry | open | |
| S17 | Model providers see redacted metric names, definitions and computed findings | by design | Keep external providers off and run a local model if even that is too much |

## Models and voice

| # | Gap | Status | Notes |
|---|---|---|---|
| M1 | No real OpenRouter call has run end to end in CI | waiting | Needs a key; the path is covered by mocked tests |
| M2 | No local model run end to end | waiting | The path is covered by mocked tests |
| M3 | Voice has not run against a real duplex server or GPU; no latency or capacity is claimed | waiting | Profile on the target host first |
| M4 | Voice intent rules are English-only and word-based; stream tickets live in one API process's memory | by design | A multi-process deployment needs session affinity or a shared ticket store |

## Data and connectors

| # | Gap | Status | Notes |
|---|---|---|---|
| D1 | No MySQL, SQL Server, Snowflake, BigQuery, Redshift, Databricks, GraphQL, object-storage or SaaS-specific connectors | waiting | Needs servers to test against; the connector SDK is the path; many SaaS list APIs already work through `rest` |
| D3 | Dashboards built by a row-restricted user contain only that user's rows | by design | The manifest records who built it |
| D4 | A restore into an installation with a different master key leaves sealed credentials unreadable ("secret unavailable", never garbage) | by design | `lyst restore` checks the key against every file first |
| D5 | No OCR for scans or images, no tables inside PDFs, no .ods; workbook named ranges and Excel Tables are found by layout, not name | open | |
| D6 | Transformations are SQL only (Python goes through the skill sandbox) and are not scheduled on their own | open | |
| D7 | Recognition of columns and domains is lexical; cross-domain models across several datasets are not built | open | |
| D8 | Insights on very large tables run exact distinct counts; not measured beyond tens of millions of rows | open | |

## Analysis and evidence

| # | Gap | Status | Notes |
|---|---|---|---|
| A1 | Figures derived inline (a change in points between two traced values) show as untraced | open | |
| A2 | Reproduction compares row counts, not values: results are not hashed in `query_history` | open | |
| A3 | Routing accuracy for specializations is measured on the author's own cases; no independent set yet | open | |
| A4 | Metric matching sometimes maps a word to a governed metric loosely; the fit check catches some, not all | open | |
| A5 | A harness job is the normalised question text: two wordings are two jobs, so a learned rule does not carry over | by design | |
| A6 | Research reads named pages on approved hosts only and cannot search; document briefs are extractive | by design | |
| A7 | Not built: custom workspace specialization profiles, model-drafted capability proposals, CUSUM-style early warning, per-person learning | open | |

## Operations

| # | Gap | Status | Notes |
|---|---|---|---|
| O1 | Docker Compose never run | waiting | Needs a host with Docker |
| O2 | One engine process per set of database files | by design | `docs/DESIGN.md`; event dispatch and the outbox collector assume it too |
| O4 | Every dataset version's table is kept, so disk grows with each sync | by design (Rohn, 2026-11-06) | Any stored answer can be re-run on the exact data it used |
| O5 | The heartbeat cannot help if the whole process stalls longer than a lease; fencing keeps a stale worker from writing results, but a stalled step may run twice | by design | |
| O6 | Workspace packs have no incremental export and are built in the engine process; dashboards are not published as snapshots | open | |
