# Capabilities

A summary of what Lyst does today. The authoritative list is the
[capability matrix](https://github.com/MoRohn/lyst/blob/main/docs/CAPABILITY_MATRIX.md): each capability with its
state and the test that proves it. "Tested" there means an automated test in `tests/` exercises it; nothing marked
planned exists in code. Open items are in [known gaps](https://github.com/MoRohn/lyst/blob/main/docs/GAPS.md).

**Legend:** ✅ tested · 🟡 built, verification pending · ⚪ planned

## Analysis

| Capability | State |
|---|---|
| Values with prior-period and year-ago comparisons, breakdowns, rankings, trends | ✅ |
| Driver attribution: exact rate and mix for ratios, contribution for totals | ✅ |
| Deep investigation: change points, seven competing hypotheses decided by computation | ✅ |
| Backtested forecasts with intervals; forecast track record | ✅ |
| Forecast-method experiments (six methods, rolling origin, significance) | ✅ |
| What-if driver models with sensitivity, best/base/worst and seeded Monte Carlo | ✅ |
| Decisions: weighted multi-criteria comparison, budget allocation with an exact solver, decision records | ✅ |
| Business briefs, period-close checks, receivables, profit across separate exports | ✅ |
| Incident and change review | ✅ |
| Explore messy data, suggest labels, label audit (Krippendorff's alpha), datasheets | ✅ |
| Conversation for questions that need no figure | ✅ |
| Independent validation by consequence; high-stakes recomputed from raw rows in pandas | ✅ |
| Adversarial accuracy suite (conflicting definitions, fan-out, stale sources, prompt injection, …) | ✅ |
| 136 specializations in 11 domains, each with a representative task passing on sample data | ✅ |

## Data

| Capability | State |
|---|---|
| Ingestion with a look first: Excel, CSV/TSV, JSON, Parquet, Word, PowerPoint, HTML, Markdown, PDF text | ✅ |
| Connectors: PostgreSQL, SQLite, REST JSON lists, files at a URL, a confined files connector | ✅ |
| Connector drafts from an OpenAPI description, promoted by another admin | ✅ |
| MySQL, SQL Server, warehouses, GraphQL, SaaS-specific adapters | ⚪ |
| Catalog insights, relationships across datasets, search | ✅ |
| Data contracts with downstream impact; metric lineage | ✅ |
| Data quality review and resolve, with Undo | ✅ |
| Verified derived datasets | ✅ |
| Workbench: guarded SQL and sandboxed Python (macOS sandbox-exec verified; Linux bubblewrap written) | ✅ |

## Knowledge and learning

| Capability | State |
|---|---|
| Versioned metrics, glossary, source precedence, fiscal calendars | ✅ |
| Knowledge graph, documents with citations, semantic recall with an embedding model | ✅ |
| Layered memory with trust, continuity flags and retention | ✅ |
| Verdicts, corrections and the learning report, in the evaluation gate | ✅ |
| Saved analyses (workflow compiler) with reuse and invalidation | ✅ |
| Governed skills and the Capability Foundry | ✅ |
| Graph runs | ✅ |

## Autonomy and operations

| Capability | State |
|---|---|
| Durable runtime: leases, checkpoints, resume after crash, DAG plans, budgets | ✅ |
| Approval-gated, calendar-correct schedules with pause and resume | ✅ |
| Monitors and segment watches with automatic investigation | ✅ |
| Anticipation with autonomy levels and daily budgets | ✅ |
| Event engine, event rules and activities, signed webhooks | ✅ |
| Task harness: contracts, receipts, failure classes, harness rules | ✅ |
| Quotas, priority, fairness, supervisor, operations report | ✅ |
| Backups with restore drills, workspace packs, deployment profiles, `lyst doctor` | ✅ |
| Docker Compose stack, including air-gapped | 🟡 written, not yet run on a Docker host |

## Deliverables

| Capability | State |
|---|---|
| PDF, deck, Excel and Markdown with native charts, parity with the answer page | ✅ |
| Python script and notebook that reproduce exploration and labeling answers | ✅ |
| Dashboards from a sentence (Dash, on Lyst's own kit), refreshed safely | ✅ |
| Asset registry with health and verified repair | ✅ |
| Publishing as versioned pages or expiring links | ✅ |
| Lyst Apps and the live answer component | ✅ tested; not yet placed on a page |

## Platform, models and security

| Capability | State |
|---|---|
| Encrypted DuckDB per workspace; envelope-encrypted secrets; OpenBao; master-key rotation | ✅ |
| Roles, isolation, column and row policies, data classification, redaction | ✅ |
| OIDC sign-in | ✅ against a stub provider; real IdP pending |
| OpenRouter gateway with four levels including Open Source | ✅; real calls verified live |
| Local model end to end | 🟡 covered by mocked tests |
| Versioned REST API with a compatibility record, Python SDK, MCP server, AI SDK stream | ✅ |
| Voice: ask out loud, hear the answer, never authorise | ✅ |
| Locale-aware formatting in 8 locales, screen-reader descriptions | ✅ tested; UI adoption pending |
| OpenTelemetry, Prometheus metrics, JSON logs | ✅ |

**Next:** [Glossary](Glossary.md) · [FAQ](FAQ.md)
