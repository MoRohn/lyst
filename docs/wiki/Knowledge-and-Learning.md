# Knowledge and learning

Lyst keeps what it knows as governed, versioned records, and gets better from use in ways that are measured,
recorded and reversible. Nothing here edits code, prompts or harness rules on its own.

## Governed knowledge

- **Metrics and a glossary.** Versioned definitions with owners and history; see
  [Working with data](Working-with-Data.md#approved-definitions).
- **Documents with citations.** Text, Markdown and PDF are split into passages and searched with BM25, gated by role,
  and cited in answers. With an embedding model (`LYST_EMBED_MODEL`), search becomes hybrid BM25 plus meaning, under the
  same external-provider policy and redaction; without one it stays keyword-only.
- **Layered memory with trust levels.** Memory records what it was learned from; approved or organization memory is
  taken back only by an admin; private memory is shared or removed only by its owner. Memory is flagged **"may no
  longer apply"** when a newer data version, a changed definition or age undermines it, and current memory ranks first.
- **Consistency.** Lyst compares an answer with prior answers to the same question for the same period, and discloses
  contradictory documents with the approved definition winning.

## The knowledge graph

Entities and relations live in DuckDB: automatic lineage from metric to dataset to column and from analysis to
artifact, plus the relationships the catalog finds between datasets. **Brain** draws it as a map you can filter,
search and pick from. **Brain › More › Graph** links datasets, metrics, terms, documents, memories and analyses
**only where Lyst recorded a relation**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/brain-dark.png">
  <img src="../images/brain.png" alt="Brain: a map of metrics, datasets, terms, memories and answers" width="100%">
</picture>

## Learning from your verdicts

| Signal | What changes | Who decides |
|---|---|---|
| A verified answer | Stored with its evidence as an `observed` memory; compiles into a reusable saved analysis | Lyst's own checks |
| **Wrong** | The answer leaves recall, stops being cited, and its saved analysis is held back (the same steps on the same data are never recompiled) | The person (editor or above to change reuse) |
| **Right** | Its memory becomes validated | The person |
| A correction | Becomes validated team memory, recalled ahead of observed memory | The person (editor or above) |
| Repeated failures of one job | A proposed harness rule | An admin approves |
| What people do with suggestions | Ranking weights per family, within bounds | Automatic, bounded |

Any verdict can be withdrawn, which restores reuse. A **learning report** (`GET /learning`) counts verdicts, reuse,
rule effect and memory health from stored records. Three scripted scenarios (reuse, dispute, withdraw) are in the
evaluation baseline, so **CI fails if the learning loop stops working**
([docs/LEARNING.md](https://github.com/MoRohn/lyst/blob/main/docs/LEARNING.md)).

## One analyst, many specializations

Lyst is one analyst with expertise assembled per request from **136 specialization profiles in 11 domains** (data
and analytics, statistics and science, AI and ML, software, cloud and infrastructure, security, finance and
operations, marketing and customer, media and information, scientific and industrial, emerging technology). They
share one library of methods and verification rules, and a router picks the profiles a request needs. Each
profile's representative task runs end to end on sample data in the test suite, which is **not the same as
validation on your data** ([docs/SPECIALIZATIONS.md](https://github.com/MoRohn/lyst/blob/main/docs/SPECIALIZATIONS.md)).

## Testing its own methods

Forecasting experiments compare **six methods** with rolling-origin backtests (MASE, MAE, RMSE, MAPE, sMAPE, bias,
coverage) and name a winner only when the difference is significant; otherwise the verdict is "no clear winner".
"How accurate were your last forecasts?" scores past forecasts against what arrived.

## Extending itself, under control

When a method is missing, the **Capability Foundry** drafts a skill (from a template, or a configured model against a
fixed contract), runs a static check, sandboxed tests with adversarial cases and a benchmark, and registers it **only
after another role approves**. Skill discovery reuses an existing skill before drafting a new one.

## Graph runs

**Runs** splits a goal written one job per line into branches. Builders run them in parallel as ordinary Lyst tasks;
an independent Checker grades each attempt against requirements a program can fail; a failed branch is repaired at
most three times, then escalated or merged. A graph edge that fails twice becomes a learned constraint on the
planner ([docs/GRAPH_RUNS.md](https://github.com/MoRohn/lyst/blob/main/docs/GRAPH_RUNS.md)).

**Next:** [Autonomy and automation](Autonomy-and-Automation.md)
