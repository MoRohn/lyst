# Core concepts

Nine ideas explain almost everything Lyst does. Each links to the page that goes deeper.

## 1. Workspaces

A **workspace** is a team's own space: its datasets, metric definitions, knowledge, artifacts, schedules and
history. Each workspace is **its own encrypted DuckDB file with its own derived key**, so isolation is physical, not
just a filter. A query can name only datasets of its own workspace.

People join a workspace with a role, in increasing order: **viewer < editor < admin < owner**. Every service call
checks the role through the Guard in code; unknown actions are denied and denials are audited. A workspace also
carries its own autonomy level, model level, fiscal calendar and data policy. A whole workspace can move to another
installation as one passphrase-sealed **workspace pack** that never contains credentials.

## 2. Governed definitions

Business questions are answered only from **approved, versioned metric definitions** (simple, ratio or filtered),
with an owner, grain and currency, and a **glossary** of terms. When two equal definitions exist, a **Source of
truth** mark settles which one answers, and the answer says so. When a word matches more than one approved metric,
Lyst asks instead of guessing. Shared definitions change only when an admin other than the proposer approves.
See [Working with data](Working-with-Data.md).

## 3. The analyst loop

Every request runs through eight phases, each a registered capability with an owning specialist role and a
permission:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/analyst-loop-dark.svg">
    <img src="images/analyst-loop-light.svg" alt="The analyst loop: Understand, Contextualize, Plan, Investigate, Execute, Validate, Deliver, Learn, around the rule that every number comes from a query" width="100%">
  </picture>
</p>

The plan is data: the runtime stores it with the task, so a resumed task follows the same plan. **Validate is
independent of the steps it checks.** Confidence is the validation outcome ("verified", "verified with warnings",
"not verified"), never a model probability. See [Architecture](Architecture.md).

## 4. Verified answers and evidence

An answer leads with what matters: the **Verified** badge, the finding, why it matters, the trust line ("All 10
checks passed: every figure was recomputed independently from approved data"), caveats, one chart and **What to do**.
Behind it sit every query, check, dataset version and assumption. Any figure traces through the step, SQL, metric
version and dataset version that produced it, and can be reproduced under your current permissions.
See [Asking Lyst](Asking-Lyst.md).

## 5. Artifacts

Dashboards, charts, briefings, slides, workbooks and saved analyses are **artifacts**. Each opens in a viewer made
for its kind, shows its evidence and versions, and can be refined in words. One registry records what each was built
from, so a data load or definition change marks it **Out of date**, **Needs rebuilding** or **Broken** only when it
needs attention. Only a verified result becomes a new version. See
[Artifacts and deliverables](Artifacts-and-Deliverables.md).

## 6. Autonomy, with a person in charge

Each workspace picks an **autonomy level**: Off, **Suggest** (the default, nothing executes), Prepare, Investigate or
Automate, with daily budgets. Monitors, schedules and event rules start only after approval. Every object offers
only the actions the current person may take, and the server re-checks each one. Anything irreversible or
outward-facing waits for a person, and the proposer of a capability cannot approve it.
See [Autonomy and automation](Autonomy-and-Automation.md).

## 7. Tasks, contracts and receipts

Every piece of work is a **task** in a durable runtime: leased by a worker, checkpointed step by step, resumable
after a crash without re-running finished steps. Each task gets a frozen, hashed **contract** (goal, inputs, output,
constraints, done-when), a cost budget and a retry cap, and leaves a **receipt** of the context, model route, tools,
checks, cost and rollback point. See [Architecture](Architecture.md#durable-execution).

## 8. The knowledge graph and memory

Lyst records what it knows as entities and relations: metric → dataset → column, analysis → artifact, terms,
documents, memories and answers. Brain draws this as a map, and **Brain › More › Graph** links things only where Lyst
recorded a relation. **Memory** is layered with trust levels; each memory records what it was learned from and is
flagged "may no longer apply" when its source changes. See [Knowledge and learning](Knowledge-and-Learning.md).

## 9. Events

Every change becomes one durable **event** in the workspace's stream: a new dataset version, a finished task, a
decided approval, a schema change. Webhooks, the SDK, the interface, anticipation and **event rules** all read the
same stream. Events never carry answer text or data rows. See
[Autonomy and automation](Autonomy-and-Automation.md#events-and-rules).

## The four areas

| Area | Holds |
|---|---|
| **Home** | One question, "What should Lyst work on?", starters from your approved metrics and the one thing that most needs you |
| **Data** | Sources, datasets and the metrics they feed, drawn as a flow, plus quality, contracts, SQL and the Python workbench |
| **Brain** | A map of what Lyst knows, with **Work** (what needs you, activity and recurring work) and definitions, documents, memory, graph and specializations |
| **Settings** | Account, Workspaces, Connections, Models & Voice, Privacy & Security, Preferences and Advanced |

See [Tour of the interface](Tour-of-the-Interface.md).

**Next:** [Tour of the interface](Tour-of-the-Interface.md) · [Glossary](Glossary.md)
