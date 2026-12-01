# Artifacts and deliverables

Dashboards, charts, briefings, slides, workbooks and saved analyses are **artifacts**. Each opens in a viewer made
for its kind, shows its evidence and versions, and can be refined in words ("break that down by region",
"every Monday").

## Downloads from any answer

**Download** under an answer gives the same content as the answer page: the headline, each chart with its actual
history, forecast and interval, the artifacts made in the answer, the evidence and what it means. Each opens in Lyst
on a live **Preview** first.

| Format | What you get |
|---|---|
| **PDF briefing** | Vector charts, ready to forward |
| **Deck** | Slides with native, editable charts |
| **Excel workbook** | Native, editable charts and the figures behind them |
| **Markdown** | Embedded SVG charts with their data |
| **Python** (`.py` or `.ipynb`) | For exploration, labeling and label-audit answers: the script that reproduces them ([more](Exploring-and-Labeling-Data.md#the-python-comes-with-the-answer)) |

## A dashboard from a sentence

**New dashboard** ("create an automated revenue and margin reporting dashboard by region, refreshed weekly") designs
on governed metrics, runs the compiled SQL through the guard, writes Parquet extracts, and generates a standalone
**Plotly Dash** app on Lyst's own kit: a navbar, scope header, KPI cards with delta and sparkline, a trend with a
forecast band, click-to-filter breakdowns, computed findings, a Data and method page, and MCP. A ratio ships its
numerator and denominator per period and member, so filters recompute it exactly.

Before it is offered, the app is checked in a **separate interpreter** (pages, ids, URLs and every callback). A
configured model may suggest the page's question, subtitle and KPI order; it never supplies a number. Refreshes
rebuild into a staging folder and replace the published extracts only when every check passes.

<table><tr>
<td width="55%"><img src="../images/dash-overview-light.png" alt="A generated dashboard: KPI cards, trend with forecast and breakdowns"><br><b>A dashboard from a sentence</b></td>
<td width="45%"><img src="../images/report-rebuild.png" alt="A report whose metric definition changed, with the reason and a Rebuild it button"><br><b>Needs rebuilding</b>: the reason and one-click repair</td>
</tr></table>

## Everything stays current

One registry records what each artifact was built from (owner, visibility, versions, validation, dependencies).
Every data load or definition change re-assesses it, and a row is marked **Out of date**, **Needs rebuilding** or
**Broken** only when it needs attention, with one button to **Refresh it** or **Rebuild it**. Repairs run as
ordinary tasks; **only a verified result becomes a new version**, and previous versions are kept.

## Saved analyses

A verified analysis compiles into a **saved analysis**: a typed, versioned workflow with its period input,
dependencies, permissions, required checks and budget. Matching requests reuse it without re-reading, and a changed
schema or metric version invalidates and recompiles it. A "Wrong" verdict holds it back.

## Publishing

**Share › Publish** turns an answer into a **read-only, versioned page** for the workspace or, for an admin, an
**expiring link** (only a fingerprint of the link is stored). Publishing is refused when the analysis read restricted
data, pages carry a strict content security policy, and a publication can be republished or revoked, with view
counts.

## Lyst Apps

Lyst Apps turn one sentence into a small interactive app (KPI, trend, breakdown, table, filter, what-if, note) built
from a **closed catalog of blocks**. The model writes a spec, never code and never a number: every value is a binding
resolved through the semantic layer and the guard, and the app is drawn in a locked-down sandboxed frame with no
network, storage or page access. Lyst Apps and the live answer component are built and tested but **not yet placed on
a page**; today they are reached through the API. See [API, SDK and integrations](API-SDK-and-Integrations.md#ai-sdk).

**Next:** [Knowledge and learning](Knowledge-and-Learning.md)
