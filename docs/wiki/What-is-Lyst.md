# What is Lyst

Lyst is a self-hosted AI analyst. You give it a question ("Why did operating margin decline last quarter?") or a
piece of work ("Give me a weekly KPI brief", "Is August 2026 ready to close?"). It plans the work, runs it on your
approved data definitions with SQL and Python, checks the result independently, and hands back a decision-ready
answer with every query, check and assumption that produced it.

It is not a chatbot that writes plausible prose about your data, and it is not a dashboard builder. It is one
analyst engine with a governed runtime around it: the analysis is real computation, the checks are real checks,
and anything that would change something waits for a person.

## The problem it solves

Most of an analyst's week goes to work that is necessary but repetitive: pulling the numbers, reconciling them,
explaining a movement, preparing the same brief again, checking whether the data is clean, and answering
"how did you get that?" Language models can help with the words, but a number a model made up is worse than no
number. Lyst keeps the two apart:

- **Numbers come from queries.** Every figure is computed by SQL or Python over governed datasets and approved,
  versioned metric definitions, then recomputed independently before it is shown
  ([decision 0002](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0002-rules-first-model-optional.md)).
- **A model is optional.** Without one, Lyst runs on rules and templates. Adding one improves understanding and
  wording, never the numbers; if a model's text contains a number no tool produced, Lyst keeps its own text.
- **Evidence travels with the answer.** Each answer shows the checks it passed, the dataset versions it read, the
  definition it used and how to reproduce it.

## Who it is for

| Person | What Lyst gives them |
|---|---|
| **An analyst or a small data team** | A colleague that does the first pass on every question, shows its working, keeps recurring work running and flags what moved |
| **A finance, operations or business lead** | Answers in plain words with a Verified badge, one chart and what to do, plus a PDF or deck to forward |
| **A data or analytics engineer** | Contracts, lineage, quality review, derived datasets and a sandboxed workbench, all versioned and reproducible |
| **An administrator or security owner** | Encryption at rest, roles and row policies enforced in code, approvals that explain themselves, an audit trail, and self-hosting |
| **A small business owner** | "Who owes me money?" and "What was my profit last quarter?" straight from invoicing and expense exports |
| **A developer or another agent** | A versioned REST API, a Python SDK, an MCP server and an AI SDK stream, all under the caller's own permissions |

## What makes it different

1. **Verification is a phase, not a promise.** The analyst loop has a Validate phase that is independent of the
   steps it checks: period coverage, freshness, driver bridges that close to the metric's change, and the metric
   recomputed from its parts. Confidence is the validation outcome, never a model's probability. See
   [Architecture](Architecture.md).
2. **Governed definitions, not guesses.** Business words resolve to approved metrics. When a word matches two
   metrics, Lyst asks one question with choices taken from the workspace instead of picking one. See
   [Asking Lyst](Asking-Lyst.md).
3. **Autonomy with a person in charge.** Each workspace sets a level from Off to Automate with daily budgets;
   monitors, schedules and event rules start only after approval; every task runs under a hashed contract and
   leaves a receipt. See [Autonomy and automation](Autonomy-and-Automation.md).
4. **Everything it makes stays current.** Dashboards, briefings, decks and workbooks are artifacts with
   dependencies; a data load or definition change marks the ones that need attention and offers a one-click
   rebuild. See [Artifacts and deliverables](Artifacts-and-Deliverables.md).
5. **It learns from people, under control.** A "Wrong" verdict stops an answer being reused or cited; a correction
   becomes validated team memory; nothing edits code, prompts or rules on its own. See
   [Knowledge and learning](Knowledge-and-Learning.md).
6. **It is yours.** One engine process, one encrypted DuckDB file per workspace, OpenRouter or a local model, and
   AGPL-3.0-only source. See [Security and governance](Security-and-Governance.md).

## What Lyst does not do

The repository is explicit about limits, and so is this wiki:

- Lyst reports; it does not post journal entries, relabel data, contact your clients or close a period.
- Consequential steps (connecting a drafted source, starting a monitor or schedule, activating an event rule,
  registering a new skill, changing a shared definition) wait for a person, and shared definitions and contracts
  change only when an admin other than the proposer approves.
- Connectors for MySQL, SQL Server, warehouses and GraphQL are planned, not built
  ([capability matrix](https://github.com/MoRohn/lyst/blob/main/docs/CAPABILITY_MATRIX.md)).
- The Docker Compose stack is written but has not yet been run on a Docker host, and OIDC has been tested against a
  stub provider ([known gaps](https://github.com/MoRohn/lyst/blob/main/docs/GAPS.md)).

## Where it came from

Lyst is built from Acumane, the same author's earlier platform. Its model gateway is a Python port of Acumane's
AcuRout ([decision 0005](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0005-openrouter-on-acumane-rails.md)),
its roles follow Acumane's membership model, and the reuse decisions are recorded in
[docs/ACUMANE_AUDIT.md](https://github.com/MoRohn/lyst/blob/main/docs/ACUMANE_AUDIT.md).

**Next:** [Getting started](Getting-Started.md)
