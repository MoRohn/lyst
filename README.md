<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="site/brand/lyst-logo-on-dark.svg">
    <img src="site/brand/lyst-logo.svg" alt="Lyst" width="160">
  </picture>
</p>

<p align="center">
  <b>An AI analyst that does the work, checks its own numbers, and shows you the evidence.</b><br>
  Self-hosted · Python 3.12+ · DuckDB · Streamlit · FastAPI · AGPL-3.0-only
</p>

<p align="center">
  <a href="https://github.com/MoRohn/lyst/actions/workflows/ci.yml"><img src="https://github.com/MoRohn/lyst/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://morohn.github.io/lyst/">Website</a> ·
  <a href="https://github.com/MoRohn/lyst/wiki"><b>Wiki</b></a> ·
  <a href="docs/CAPABILITY_MATRIX.md">What works today</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/SECURITY.md">Security</a>
</p>

---

You describe a question or a piece of work. Lyst plans it, runs it on approved data definitions with SQL and
Python, verifies the result independently, and returns a decision-ready answer with every query, check and
assumption behind it. Every number comes from a query, whether or not a model is involved. New here? The
[wiki](https://github.com/MoRohn/lyst/wiki) walks through Lyst page by page.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/analyst-dark.png">
    <img src="docs/images/analyst-light.png" alt="Lyst answering why operating margin declined: the Verified badge, then the finding in one sentence (operating margin fell 3.5 points, from 36.0% to 32.5%, and EMEA accounts for more than all of the fall), a short explanation of why EMEA leads although North America is larger, the trust line, a chart titled EMEA drove all of the fall with EMEA highlighted, and what to do">
  </picture>
</p>

- **Verified, not plausible.** Every figure is recomputed independently from approved data, and each answer shows
  the checks it passed, the data version it used and the assumptions it made.
- **Does the work, asks before it changes anything.** Lyst investigates, prepares recurring work and reacts to
  events inside limits you set. Anything consequential waits for a person.
- **Yours to run.** Self-hosted, encrypted at rest, works with OpenRouter, a local model or no model at all.

**Contents:** [Quick start](#quick-start) · [The interface](#the-interface) · [Every answer](#every-answer) ·
[What you can ask](#what-you-can-ask) · [Your data](#your-data) · [What Lyst makes](#what-lyst-makes) ·
[Knowledge and learning](#knowledge-and-learning) · [Autonomy](#autonomy-with-a-person-in-charge) ·
[Governance](#governance-and-trust) · [Teams and integration](#teams-and-integration) · [AI SDK](#build-on-lyst-with-the-ai-sdk) ·
[Models](#models) · [Security](#security) · [Operations](#operations) · [Commands](#commands) ·
[Development](#development)

## Quick start

You need [uv](https://docs.astral.sh/uv/) on macOS or Linux.

**1. Install**

```bash
git clone https://github.com/MoRohn/lyst.git && cd lyst
uv sync --all-extras
```

**2. Create your encryption key** (once)

```bash
uv run lyst init
```

`lyst init` stores the encryption key in your OS credential store and prints a recovery copy once: keep it
somewhere safe and offline.

If this folder was used before (for example with `lyst start --demo`), `lyst init` says so and changes nothing.
`uv run lyst init --fresh` moves the old data aside (to `var.before-<date>`, nothing is deleted) so Lyst starts
empty; **Settings › Advanced › Start fresh** does the same from the interface at the next start.

**3. Start Lyst**

```bash
uv run lyst start
```

Lyst opens in your browser at **http://localhost:8501**, signed in as you, the owner. There is no token to create or
paste: on the first start Lyst makes your account and a workspace, and every start after signs you straight back in.
Ctrl-C stops it. If the browser doesn't open, open the address on the `Lyst is running at` line yourself.

If a Lyst is already running on this computer (from this folder or another clone), `lyst start` opens that one
instead of starting a second, and says where its data is. `uv run lyst start --alongside` runs this copy as well, on
the next free ports. When another program holds port 8770 or 8501, Lyst names it and moves to the next free port;
the address it prints is the one to use.

**4. Add your data and ask**

Home's first step is **Add a spreadsheet or connect a database**. Upload a spreadsheet, CSV, Parquet or document, or
connect PostgreSQL, SQLite or a REST API. Lyst shows what it found before loading, studies it, and suggests
definitions to confirm. Then ask a question about your own data, such as "Why did revenue change last quarter?"

No AI model is needed to start: without one, Lyst answers with rules and templates, and adding one in
**Settings › Models & Voice** improves understanding and wording, never the numbers.

**Next time**: `uv run lyst start`. For a team, connect a sign-in provider (OIDC) instead, and people sign in as
themselves.

| If you need to | Run |
|---|---|
| See whether Lyst is running, and where | `uv run lyst status` |
| Stop it from another terminal | `uv run lyst stop` |
| Check for a problem before starting | `uv run lyst start --check` |

## The interface

Four areas (Home, Data, Brain and Settings) share one visual language in light and dark: raised surfaces, sheets
that rise over the page, the system typeface and motion that respects reduced-motion settings. One set of design
tokens drives every widget and chart, every screen is checked with WCAG 2.2 AA scanning, and layouts adapt to
desktop, tablet and phone. Ids, codes and errors read in plain words.

| Area | What you do there |
|---|---|
| **Home** | One question, "What should Lyst work on?", and a composer that grows as you write. Lyst's mark above it shows its state: still, working, listening, or amber when something waits on you. Below are up to three starters from your approved metrics, at most one line for the thing that most needs you, and a dock with work in progress, **Get started** and **Recent** |
| **Data** | Opens on **Coverage**: every dataset's rows per month on one time axis, flagged rows (shared keys, missing values) marked where they fall, and one line naming the main pattern ("All 4 datasets cover Jan 2024 to Sep 2026… P&L from the ledger has flagged rows in 2 months"). Pick a bar and its records open, flagged rows first, counted against the bar, with each approved metric for that period; arrows, Home/End and Escape work from the keyboard, and the pick is kept in the link. **Flow** is one toggle away: sources, datasets (each drawn as its column *shape*) and the approved metrics they feed, where hovering lights up a whole path. Any source, dataset or metric opens as a sheet with Preview, Columns, Quality, Relationships, SQL and Contract. **More** holds Sources, Dashboards, Saved analyses, SQL with a sandboxed Python tab, and How the data connects |
| **Brain** | A map of what Lyst knows: metrics, datasets, terms, memories and answers, with filters and a search that matches as you type. It shows what changed: a new dataset version, a revised definition or a new document is marked on the map and ripples once as it lands, beside "N changes since you came" (or the last 24 hours or 7 days) in plain words ("v2 loaded: 396 → 408 rows"). Larger things are connected to more. Pick a thing to see only its relationships, its value and trend, **Ask about it**, **Open** and, for a dataset, **See what it covers** in Data. **Work** holds what needs you, activity and recurring work; **More** holds Definitions, Documents, Memory, Graph and Specializations |
| **Settings** | Seven sections: Account, Workspaces, Connections, Models & Voice, Privacy & Security, Preferences and Advanced. Lyst checks the setup itself and opens the section that fixes a problem. Details sit behind help icons, technical controls open as sheets, and the audit trail reads in words ("A memory saved · Avery Lin · 2 min ago") |

Outside Home, the **Lyst agent bar** sits at the top of every page: ask by typing or speaking (the answer opens in a
panel without leaving the page), go anywhere by name ("go to SQL"), and watch running work step by step: **Watch** opens the run itself,
its live steps and then the answer, and a run whose steps are done reads **Finishing** while its answer is checked.
Ctrl/⌘+K opens a palette for questions, sections, datasets, metrics and workspaces. Data, Brain and Settings share an
**activity board** (Suggested, Needs you, In progress, Done) that sits under the header when something needs you and
folds to one quiet line otherwise; cards can be opened, acted on, or dragged to propose a move, and every change goes
through the usual approvals. A slim icon rail carries navigation, search, notifications, help and your account.

<table>
  <tr>
    <td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/home-dark.png">
  <img src="docs/images/home.png" alt="Home: Lyst's mark over What should Lyst work on?, the composer, three starter questions, the dock with Get started and Recent, and the slim icon rail">
</picture><br><b>Home</b>: one composer, one next thing</td>
    <td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/data-dark.png">
  <img src="docs/images/data.png" alt="Data on Coverage: All 4 datasets cover Jan 2024 to Sep 2026, Monthly P&L runs on to Oct 2026, and P&L from the ledger has flagged rows in 2 months; four rows of monthly bars on one time axis, with a red dot where rows share a key and an amber dot where a value is missing">
</picture><br><b>Data</b>: what the data covers, month by month</td>
  </tr>
  <tr>
    <td><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/brain-dark.png">
  <img src="docs/images/brain.png" alt="Brain: a field of metrics, datasets, terms, memories and answers gathered by kind, with Monthly P&L marked as changed, and beside it 1 change since you came at 15:34: Monthly P&L, v2 loaded, 396 to 408 rows, just now">
</picture><br><b>Brain</b>: what Lyst knows, and what changed since you came</td>
    <td><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/settings-dark.png">
  <img src="docs/images/settings.png" alt="Settings: seven sections in a native list (Account, Workspaces, Connections, Models & Voice, Privacy & Security, Preferences, Advanced), with 1 thing to look at from Lyst's own check of the setup">
</picture><br><b>Settings</b>: seven sections, and Lyst's own check</td>
  </tr>
  <tr>
    <td><img src="docs/images/brain-picked.png" alt="Brain with Operating margin picked: only its link to Monthly P&L is drawn, and a panel shows 32.4%, its trend, its definition, what it connects to, Ask about it and Open"><br><b>Pick a thing</b>: only its relationships are drawn</td>
    <td><img src="docs/images/data-path.png" alt="Data flow with Monthly P&L under the pointer: its source and the five metrics it feeds light up while everything else steps back"><br><b>Flow</b>: hover a dataset and its whole path lights up</td>
  </tr>
  <tr>
    <td colspan="2" align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/data-evidence-dark.png">
  <img src="docs/images/data-evidence.png" alt="Coverage with March 2026 of P&L from the ledger picked: below the chart, its evidence with chips for dataset, time and unit, 13 rows that match the bar, 2 flagged and shown first as Shares its key" width="85%">
</picture><br><b>Pick a bar</b>: its records, flagged first, counted against the bar</td>
  </tr>
</table>

New workspaces get a short **Get started** guide: a progress ring over four essentials (connect data, let Lyst study
it, confirm the definitions, ask a first question), with optional extras kept apart and a one-time "You're set up"
screen at the end.

## Every answer

An answer leads with the finding in one sentence a busy reader can stop at: "Operating margin fell 3.5 points, from
36.0% in Q2 2026 to 32.5% in Q3 2026, and EMEA accounts for more than all of the fall." The detail sits right under
it as a short paragraph or a numbered list (why the largest region is not the one driving the change, the offset
from the others, the part mix played), then the **Verified** badge's trust line ("All 10 checks passed: every
figure was recomputed independently from approved data"), any caveats, one chart whose title states the takeaway
with the named bar highlighted, and **What to do**. Changes read as "up 1.3%" or "down 3.5 points", never a bare
signed number, and a plain lookup ("What was revenue last quarter?") is one sentence. **Why, and the details** opens
the evidence and the explanations tested; **Method, checks and queries** opens every source, check and governed
query. **Brief** gives a two-line version and a PDF ready to forward.

- **Year-over-year, region by region.** "Compare revenue by region last quarter with the same quarter last year"
  reads as Q3 2025 against Q3 2026: the total move, who added the most and who grew fastest, then each region's two
  values and change.
- **Size is not the same as growth.** "What drove the change in revenue?" names the driver's share of the move and
  says whether it leads because it is the largest category or because it grew fastest.
- **Which model, and what it used.** The details open with **Model and tokens**: the model that worked on the
  answer through OpenRouter, the provider that served it, and the calls, tokens in and out, and cost as the provider
  measured them. A call that reported no usage makes the totals a stated lower bound, never zero, and an answer
  computed by rules says no model was used. Every download carries the same section.

- **Four menus.** **Keep watch** monitors the metric or repeats the question. **Download** gives a PDF briefing, a
  deck, an Excel workbook or Markdown with native charts (exploration, labeling and label-audit answers also give
  the pandas script that reproduces them, as `.py` or a notebook), and each opens in Lyst on a live Preview first. **Share** assigns,
  requests a review or publishes. **More** holds Discuss, What if, Compare options and How this ran.
- **One Next block.** Lyst's top-ranked suggestion as a card with one button (Run now, Watch it), then one row of
  follow-ups that never repeats what the answer already shows.
- **How was this figured?** The definition in words (**Operating margin = Operating income ÷ revenue**, with its
  version), each figure's steps, the datasets it read, whether the data has changed since, and whether a rerun
  returns the same rows.
- **Is this right?** Mark it **Right**, **Partly** or **Wrong**, add a correction, and **Undo** any time. A wrong
  answer stops being reused or cited; a right one becomes validated memory.
- **When Lyst needs you, it asks one question with choices.** An ambiguous term reads "“Margin” matches more than one
  approved metric: COGS ratio or operating margin", then offers each metric with its definition, a way to map the
  word for everyone (approved by another admin), or your own words. The choices come from the workspace, never a
  model's guess, and every pick is re-checked and audited. An item that no longer matters clears with the **×** in
  Brain › Work › Needs you ("Not needed any more"), with **Undo**; the answer itself stays in Activity.

<table>
  <tr>
    <td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/compare-dark.png">
  <img src="docs/images/compare.png" alt="Compare revenue by region last quarter with the same quarter last year: Revenue rose in every region from Q3 2025 to Q3 2026, up $2.69M (11.8%) in total; North America added the most, $974.0K (11.6%). North America added the most because it is the largest; APAC grew fastest, 13.1%. A numbered list of each region's two values and change, and a chart titled North America added the most revenue with its bar highlighted">
</picture><br><b>Year over year</b>: the finding first, each region under it</td>
    <td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/model-tokens-dark.png">
  <img src="docs/images/model-tokens.png" alt="Why, and the details, opening with Model and tokens: the model via OpenRouter and the provider that served it, 1 call, 436 tokens (395 in, 41 out) and its cost, measured as OpenRouter reported them, then the evidence">
</picture><br><b>Model and tokens</b>: measured by the provider, not estimated</td>
  </tr>
</table>

<p align="center">
  <img src="docs/images/verdict.png" alt="Under an answer: Keep watch, Download, Share and More, and Is this right? with Right, Partly (selected), Wrong and Undo" width="85%">
</p>

<p align="center">
  <img src="docs/images/needs-clear.png" alt="Brain, Work, Needs you: Cleared What was gross margin in October? Not needed any more, the answer stays in Activity, with Undo; below, two items waiting on you, each with Needs your input, Resolve, Open and an ×" width="85%">
</p>

<p align="center">
  <img src="docs/images/needs-you.png" alt="An answer that needs your input, saying Margin matches more than one approved metric: COGS ratio or operating margin, then Which gross margin do you mean? with I mean COGS ratio, I mean operating margin, Always read gross margin as either one, Not needed any more and Something else" width="70%">
</p>

Not every question needs a number. Ask what exists, how to do something or what a metric means, and Lyst replies in
conversation from what the workspace holds, read with your permissions. A reply computes nothing, so it is never
marked Verified; when it offers to do something, "yes" or "the second one" runs that offer through the same pipeline
and approvals.

## What you can ask

Lyst answers the way the question was asked, names the period it used, and says plainly when it cannot answer.

| Ask | What Lyst does |
|---|---|
| What is in the data? | "Give me an executive summary of the data" or "What is the data about?" reads the data itself: what one row is, what describes and measures it, the period, the highlights and a 2×2 grid of charts drawn from every row (rows over time, the most common values, the spread of the main numbers). With a model, the summary is written in business terms from that computed material, and any figure it cannot back is dropped for the computed one |
| Values, breakdowns, rankings | Prior-period and year-ago comparisons, a figure with its recent history, "top 3 regions by operating income", "which clients bring in the most income?", two named quarters compared region by region, year to date against the same months last year |
| Trends and peaks | The window you ask for, one line per member ("revenue trend by region"), the biggest move named, "which month had the highest revenue in 2025?" |
| Why did it change? | Exact rate and mix attribution, led by each segment's share of the move; a single segment ("Why did COGS ratio change in EMEA?") is investigated within that segment. "Is the drop significant?" is judged against the metric's usual movement, and Lyst says it is not a formal test |
| What should we do? | "What should we do about EMEA?" investigates the figure that moved most the wrong way and turns it into recommended actions, or says nothing went wrong |
| Forecasts | Backtested forecasts that skip a partly loaded month and read against the last complete quarter. "How accurate were your last forecasts?" scores past forecasts against what arrived, including the biggest miss and the real error against the backtest's claim |
| What if? | A driver model from governed data, labelled hypothetical, with its inputs, assumptions and ranges, sensitivity, best/base/worst cases and a seeded Monte Carlo. A driver the model lacks is "Not modelled", never guessed. **What if…? Explore** opens sliders, and scenarios can be saved and rerun |
| Decisions | Options compared on weighted criteria under uncertainty, budgets allocated with an exact solver, and "no clear winner" when that is the truth. A decision record moves from analyzed to approved by a person; nothing is executed |
| Briefs | "Give me a weekly KPI brief" reads every approved metric for the last complete period, flags what moved more than usual and the segment behind it, and lists open alerts, approvals and data freshness. "Every Monday" schedules it after approval |
| Close checks | "Is August 2026 ready to close?" checks that the period arrived complete, is clean, ties out to any second source within 0.5%, and lists flux lines that need a comment. Lyst reports only and never posts, edits or closes |
| Small business | From invoicing and expense exports: "Who owes me money?" (what each client owes, how late, who to remind first) and "What was my profit last quarter?" across separate exports. Lyst never contacts a client |
| Explore and label messy data | "Explore the support_tickets dataset" reads each column as a person would (`$1.5k`, `(300)`, mixed date formats, `N/A` meaning missing), lists each problem with its fix, and proposes a cleaning plan. "Suggest labels for the support tickets" groups text into named topics, drafts keyword labeling functions with their coverage and conflicts, and picks the rows to label by hand first; tables without text get segments and unusual rows. Lyst suggests only and never changes the dataset |
| Annotation QA | "How consistent are the annotators?" measures agreement (Krippendorff's alpha), names confused label pairs, the outlying annotator and the items to adjudicate. Lyst drafts datasheets and guidelines but never relabels |
| Incidents and changes | Time to restore, incidents by severity and service, the change failure rate, and the changes behind incidents (a change is the cause only when the incident names it) |
| Staffing, events, specialists | Headcount from the demand forecast, event impact with stated assumptions, and requests routed across 136 analyst specializations |

<table>
  <tr>
    <td colspan="2" align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/data-summary-dark.png">
  <img src="docs/images/data-summary.png" alt="Give me an executive summary of the data, with any highlights or graphical info: a verified answer saying what one row of Metadata is, what describes and measures it, the period and the highlights, with a caveat that no dataset was named so Lyst used the latest one, and four charts: rows per month, the most common split, the most common label and how file size is spread" width="70%">
</picture><br><b>An executive summary of the data</b>: computed, with charts from every row</td>
  </tr>
  <tr>
    <td width="45%"><img src="docs/images/what-if.png" alt="A what-if answer labelled hypothetical, with the assumed labor share, observed inputs as evidence, and What if and Compare options under the answer"><br><b>A what-if answer</b>: hypothetical, with its inputs</td>
    <td width="55%"><img src="docs/images/what-if-explore.png" alt="The What if explorer: driver sliders, operating margin 36.0% to 34.9% marked Worse, what moves it most, worst/base/best cases and a 90% range from 2,000 simulations"><br><b>What if…? Explore</b>: move the drivers, see what moves it most</td>
  </tr>
</table>

Behind every answer:

- **It checks its own work.** Validation scales with consequence (high-stakes answers are recomputed from raw rows in
  pandas). Join fan-out, stale sources, ambiguous terms and segments the data does not have ("Revenue in Atlantis")
  are surfaced instead of guessed, model wording is checked against the computed numbers, and a question a governed
  metric cannot answer is flagged rather than answered with the nearest number.
- **It shows its working.** Any figure traces through the step, SQL, metric version and dataset version that produced
  it. Ask what it rests on or what would change it, or have Lyst reproduce it under your current permissions.
- **It follows up.** "Now by region" or "what about Q1 2026" builds on the earlier verified answer and records what
  changed. A verified analysis compiles into a saved analysis that matching requests reuse until its inputs change.
- **It speaks your calendar.** A fiscal year start in the business profile drives "last quarter", "FY2026" and every
  quarterly chart, forecast and monitor.
- **It can listen.** Ask out loud and hear the verified answer read back. Voice runs as you under the same
  permissions, cannot approve, delete, send or export anything, and keeps no audio unless an admin turns that on
  ([docs/VOICE.md](docs/VOICE.md)).

## Your data

**Add data** uploads Excel (every table on every sheet), CSV, JSON, Parquet, Word, PowerPoint, HTML, Markdown and PDF
text, and shows what it found before anything loads: each table's rows and range, whether a total row adds up, and a
preview. Macros, embedded objects and formulas are reported, never run. Connectors cover PostgreSQL, SQLite, REST JSON
and files at a URL, with incremental syncs, classified failures and schema-drift checks. Given an API's OpenAPI
document, Lyst drafts a connection per endpoint, dry-tests it without loading data, and connects only after another
admin approves.

- **Lyst knows your data.** Every version is profiled on arrival: grain, keys, column meaning, duplicates, outliers,
  gaps and staleness, ranked by what to check first. Datasets carry a chip (**Trusted**, **N to fix**, **Contract
  broken**), their sensitivity in words, and a **Source of truth** mark that settles which of two equal definitions
  answers.
- **Contracts and lineage.** Lyst drafts a data contract from the data and checks it on every refresh; a breaking
  change names the metrics, dashboards and analyses it affects. Each metric shows where its number comes from, its
  versions and what uses it.
- **Data quality review.** Flagged rows (duplicates, empty cells, stray negatives, one label spelled two ways, blank labels) sit in
  one table to mark **Valid**, **Fix** or **Exclude**. **Let Lyst resolve** proposes fixes from the data itself, such
  as an identity the other rows satisfy. Approved fixes become a new dataset version with **Undo**. "Is our data
  clean?" checks every dataset you can read.
- **Sources that say what is wrong.** Each connection shows a health chip and the one thing to do, with the cause in
  plain words and every table it feeds.
- **Verified derived datasets.** A derived dataset is a governed `SELECT`, run and checked before it is saved (keys
  unique, joins do not multiply rows, totals reconcile), designed from a sentence if a model is configured, and rerun
  when an input changes.
- **Your own Python and SQL.** A sandboxed workbench runs your Python on data already filtered by your permissions,
  with no network or access to Lyst's keys, and records every run so it can be reproduced.

<table>
  <tr>
    <td colspan="2" align="center"><img src="docs/images/quality-review.png" alt="P&L from the ledger as a sheet over Data, on its Quality view: 3 of 3 flagged rows need review (a duplicate, a negative, an empty cell), Let Lyst resolve, and a table where the negative COGS cell is lit with Lyst suggesting 165,915.02 at high confidence, with Valid, Fix and Exclude" width="85%"><br><b>Data quality review</b>: Lyst proposes, a person decides</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/upload-review.png" alt="Add data: a workbook with two tables found, a total row that does not add up called out, editable dataset names, and Load it or Discard"><br><b>A look before loading</b></td>
    <td width="50%"><img src="docs/images/source-health.png" alt="A degraded source's dialog: the action, the cause, failures and retries, and the table it feeds"><br><b>A degraded source</b>: the action, the cause and what it feeds</td>
  </tr>
  <tr>
    <td><img src="docs/images/dataset-contract.png" alt="The contract Lyst drafted for a dataset: columns, types, required flags and allowed values"><br><b>Contract</b>: drafted from the data</td>
    <td><img src="docs/images/metric-lineage.png" alt="A metric definition: how it is calculated, where the number comes from, versions and retirement"><br><b>Definition</b>: where the number comes from</td>
  </tr>
</table>

## What Lyst makes

Dashboards, charts, briefings, slides, workbooks and saved analyses are artifacts: each opens in a viewer made for
its kind, shows its evidence and versions, and can be refined in words ("break that down by region", "every
Monday"). **New dashboard** turns a sentence into a Plotly Dash app on Lyst's own kit, with governed metrics and
verified SQL, checked in a separate interpreter before it is offered.

Everything Lyst makes stays current. One registry records what each artifact was built from, and every data load or
definition change re-assesses it: a row is marked **Out of date**, **Needs rebuilding** or **Broken** only when it
needs attention, with one button to **Refresh it** or **Rebuild it**. Only a verified result becomes a new version.
**Share › Publish** turns an answer into a read-only, versioned page for the workspace or, for an admin, an expiring
link, refused when the analysis read restricted data.

<table>
  <tr>
    <td width="55%"><img src="docs/images/dash-overview-light.png" alt="A generated dashboard: KPI cards, trend with forecast and breakdowns"><br><b>A dashboard from a sentence</b></td>
    <td width="45%"><img src="docs/images/report-rebuild.png" alt="A report whose metric definition changed, with the reason and a Rebuild it button"><br><b>Needs rebuilding</b>: the reason and one-click repair</td>
  </tr>
</table>

## Knowledge and learning

- **Governed knowledge.** Versioned metrics and a glossary, documents with citations, and layered memory with trust
  levels. Each memory records what it was learned from and is flagged "may no longer apply" when its source changes.
- **Learns from your verdicts.** A wrong verdict pulls the answer from recall and holds back the saved analysis it
  used; a correction becomes validated team memory; any verdict can be withdrawn. A learning report counts what
  happened from stored records, and CI fails if reuse, dispute or withdrawal stops working
  ([docs/LEARNING.md](docs/LEARNING.md)).
- **One analyst, many specializations.** 136 specialization profiles in 11 domains share one library of methods and
  verification rules. Each one's representative task runs end to end on sample data in the test suite, which is not
  the same as validation on your data ([docs/SPECIALIZATIONS.md](docs/SPECIALIZATIONS.md)).
- **Tests its own methods.** Forecasting experiments compare six methods with rolling-origin backtests and name a
  winner only when the difference is significant.
- **Graph and graph runs.** Brain › More › **Graph** links datasets, metrics, terms, documents, memories and
  analyses only where Lyst recorded a relation. **Runs** splits a goal written one job per line into branches that
  are built as ordinary analyses, checked, repaired at most three times, then escalated or merged
  ([docs/GRAPH_RUNS.md](docs/GRAPH_RUNS.md)).

## Autonomy, with a person in charge

Each workspace picks a level: Off, Suggest (the default, nothing executes), Prepare, Investigate or Automate, with
daily budgets.

- **Works ahead.** Before a scheduled run, Lyst checks as its owner that the data is new, connections are healthy and
  definitions are unchanged, and warns once before anything breaks. It also foresees expiring credentials, failing
  connections and schema changes that would break approved metrics, drafting a fix for approval
  ([docs/ANTICIPATION.md](docs/ANTICIPATION.md)).
- **Watches what moved.** Monitors watch a metric or one segment of it ("Watch operating margin in EMEA"), and an
  early warning needs two kinds of evidence to agree. Monitors and schedules start only after an admin approves them,
  and editors can pause a recurring question at any time; resuming needs approval again.
- **Reacts to events.** Every change becomes one durable event. **Event rules** turn events into activities (notify,
  investigate, retry, propose a repair), each with a ceiling, a daily cap and a dry run
  ([docs/EVENTS.md](docs/EVENTS.md)).
- **Knows what can be done, and by whom.** Every object offers only the actions the current person may take, the
  server re-checks each one, and every task reports one lifecycle status.
- **Runs under a contract.** Each task gets a hashed contract, a budget and a retry cap, and leaves a receipt of the
  context, model route, checks, cost and rollback point ([docs/HARNESS.md](docs/HARNESS.md)). Requests can become a
  project spec whose requirements are met only by linked evidence.
- **Runs durably and fairly.** Checkpoints and resume after a crash, per-workspace quotas, people's questions ahead of
  background work, and calendar schedules that hold local time and never double a run
  ([docs/OPERATIONS.md](docs/OPERATIONS.md)).
- **Extends itself under control.** When a method is missing, the Capability Foundry drafts and sandbox-tests a skill
  that registers only after another role approves.

<table>
  <tr>
    <td width="50%"><img src="docs/images/work.png" alt="Brain, Work: needs you, activity filters (Running, Done, Stopped, Automatic, Decisions, Published) and recurring"><br><b>Brain › Work</b>: needs you, activity and recurring runs</td>
    <td width="50%"><img src="docs/images/event-rules.png" alt="Settings, Workspace, Event rules: three rules with their ceiling and risk, two on and one waiting for approval, and templates to start from"><br><b>Event rules</b>: each with a ceiling, risk and approval</td>
  </tr>
</table>

## Governance and trust

- **Data classification, enforced in code.** Four levels plus personal, financial and regulated tags. A versioned
  policy decides who reads each level and what may reach an external model or an export, enforced in the data
  service, model gateway and exporters rather than prompts.
- **Approvals that explain themselves.** Each states the action, why, what it affects, how to undo it and its risk.
  Shared definitions and contracts change only when an admin other than the proposer approves.
- **Cost and value, without invented ROI.** Model cost, tokens, compute and connector work by person, task or
  purpose, beside verified answers and reuse.
- **A quality gate on every pull request.** 24 evaluation cases with independently computed answers run against a
  recorded baseline; a change that makes an answer wrong, slower or costlier fails the build. Fault-injection tests
  check that a failure part-way leaves nothing half done.

## Teams and integration

- **Collaboration.** Comments, `@mentions`, change requests, recorded decisions, assignments with due dates, sharing
  and ownership handover, and per-person notifications.
- **Ready for a new organization.** Lyst studies metadata only (never rows), recognises business areas from fourteen
  industry packages, and suggests metrics, terms, privacy limits and starter questions that become official only
  when an admin accepts them ([docs/ADAPTABILITY.md](docs/ADAPTABILITY.md)).
- **Speaks to your stack.** Signed webhooks with retries and replay, a live event stream, a versioned API with a
  recorded contract, an MCP server at `/mcp`, and the Python SDK `lyst-client` (`pip install ./sdk/python`).
- **Moves a workspace in one sealed file.** A passphrase-encrypted pack carries data, definitions, knowledge and
  history but never credentials; importing creates a new workspace with schedules paused.

<table>
  <tr>
    <td width="45%"><img src="docs/images/discuss.png" alt="An answer's discussion: a mention, an open change request with Mark resolved, and a recorded decision"><br><b>Discuss</b>: comments, change requests and decisions</td>
    <td width="55%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/get-started-dark.png"><img src="docs/images/get-started.png" alt="Get started: a progress ring at 2 of 4 with Two essentials left, the essentials with Let Lyst study the data lit as next up with Study it, and Make it yours (optional) with invite the team, objectives and connect a model"></picture><br><b>Get started</b>: four essentials, extras apart</td>
  </tr>
</table>

The [capability matrix](docs/CAPABILITY_MATRIX.md) lists each capability with its state and the test that proves
it, and [known gaps](docs/GAPS.md) lists what is missing.

## Build on Lyst with the AI SDK

Lyst's engine speaks the [AI SDK](https://ai-sdk.dev)'s UI message stream, so any AI SDK client can ask Lyst and
watch the work while every model call still goes through Lyst's gateway and guard. The package's own parser checks
the stream in CI.

```ts
const { messages, sendMessage, addToolApprovalResponse } = useChat({
  id: chatId,
  resume: true,
  transport: new DefaultChatTransport({
    api: `${LYST}/v1/workspaces/${ws}/chat`,
    headers: { Authorization: `Bearer ${token}` },
  }),
});
```

- **Streaming, figure-checked answers.** Steps arrive as tool parts and the answer as text while it is written. A
  figure appears only once it matches a value Lyst computed, and the stored, verified answer has the last word.
- **Approvals in the chat.** A step that needs a person arrives as an AI SDK tool approval, applied only as the
  person who sent it under the usual role checks.
- **A live answer component and Lyst Apps.** A Streamlit component draws the answer as it forms, holding only a
  15-minute chat ticket. Lyst Apps turn one sentence into a small app built from a closed catalog of blocks, where
  every value comes from an approved metric and the app is drawn in a locked-down sandbox. Both are built and tested
  but not yet placed on a page; today they are reached through the API ([docs/AI_SDK.md](docs/AI_SDK.md)).

## Models

Lyst calls models through OpenRouter on a gateway ported from Acumane's: workload routing, admission, adaptive
limits, retries with fallback, and the cost of every call. Each workspace picks a level, built daily from
OpenRouter's live catalog (prices, availability) and Lyst's chosen lineups:

| Level | Models | Use it for |
|---|---|---|
| **Economy** | GPT-6 Luna, Claude Haiku 5.5, MiMo-V2.6-Flash | High volume, simple questions |
| **Balanced** (default) | Gemini 4 Neon, Claude Sonnet 5.5, GPT-6.1 Sol | Most work |
| **Frontier** | Claude Opus 5.5, GPT-6.2 Astra, Gemini 4 Argon (best first) | Hard investigations |
| **Open Source** | The best-performing open-weight models, one per lab, best value first (DeepSeek, Inkling, GLM, MiMo, Hy4, Kimi) | Keeping to models whose weights are published |

An administrator sets the default and a ceiling (Open Source is allowed while its dearest model fits under it),
and Settings › Models & Voice shows prices, cost per call and 30-day spend. Routing learns from Lyst's own call
records, and an empty reply fails over to the next model. A local OpenAI-compatible server (Ollama, llama.cpp,
vLLM) works instead: set `LYST_LLM_BASE_URL` and `LYST_LLM_MODEL` ([docs/MODELS.md](docs/MODELS.md)).

## Security

- **Credentials are never configuration.** Keys and passwords are entered once in Settings › Connections, tested,
  sealed with AES-256-GCM envelope encryption and never shown again. `.env` files refuse secret-shaped names, and
  OpenBao is supported.
- **The master key lives outside the data**, in the OS credential store, a mounted secret file or OpenBao. `lyst init`
  sets it up and `lyst rotate-master-key` re-keys everything.
- **Encrypted at rest.** Every workspace is its own encrypted DuckDB file with a derived key.
- **Governed access.** Roles, workspace isolation, a read-only SQL guard with column and row policies, redaction
  before text reaches an external model (dataset rows are never sent), OIDC sign-in and a hash-chained credential
  audit trail.

The threat model, autonomy levels and residual risks are in [docs/SECURITY.md](docs/SECURITY.md).

## Operations

- **Deployment profiles.** `LYST_PROFILE` picks `local` (default), `offline` (a local model only, no catalog refresh
  or telemetry, webhooks to private addresses only), `server` (OIDC and TLS at the proxy) or `portable`. See
  [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for Docker Compose.
- **Health.** `lyst doctor` checks the installation end to end and gives the fix for each problem, without printing
  any key, token, path or data. Settings › Advanced › **Health** shows the same checks.
- **Backups.** Atomic, encrypted, schedulable backups that never contain the master key, each followed by a restore
  drill, with the measured recovery point and time against your targets.

## Commands

| Command | What it does |
|---|---|
| `lyst start [--no-browser] [--check]` | Encryption, engine and interface in one terminal; safe to rerun |
| `lyst status [--json]` / `lyst stop` | Show or stop the Lyst that `lyst start` launched here |
| `lyst serve` / `lyst ui` | Run the API and workers (`:8770`) or the interface (`:8501`) on their own |
| `lyst token EMAIL [--owner-of WS]` | Issue an API token, optionally creating a workspace |
| `lyst init [--recovery] [--fresh]` / `lyst rotate-master-key` | Initialise or restore encryption (`--fresh` moves old data aside first); re-key everything (engine stopped) |
| `lyst doctor [--json] [--no-network]` | Check the installation and say how to fix each problem |
| `lyst export WS FILE` / `lyst import FILE` | Seal a workspace into a pack; bring one in as a new workspace |
| `lyst backup DEST` / `lyst restore SRC` | Encrypted backup while running; verified restore (engine stopped) |
| `lyst prune` | Apply retention to events, calls, query history and notifications |
| `lyst eval` | Score the question bank against independent answers |

Prefix each with `uv run` in a checkout. Ports move with `LYST_PORT` and `LYST_UI_PORT`, data lives in `LYST_HOME`
(default `./var`), and other settings are documented at the top of [`src/lyst/config.py`](src/lyst/config.py).

## Development

```bash
uv run pytest                                                  # the full suite
uv run lyst eval --baseline docs/quality/eval-baseline.json    # 24 cases against independent answers
uv run ruff check src tests scripts                            # lint
uv run python scripts/licenses.py                              # regenerate docs/SBOM.md, fail on a disallowed license
```

CI runs all four on every pull request and every push to main.

| Path | What |
|---|---|
| `src/lyst/` | The product: store, security, secrets, data, semantic, analyst, runtime, llm, api, ui, dashkit |
| `tests/` | Unit and acceptance tests, including the adversarial scenarios |
| `docs/` | Architecture, models, security, capability matrix, decisions |
| `scripts/` | License gate, load test and benchmarks |
| `site/` | The marketing website (a separate build; see its README) |

**Documents:** [Wiki](https://github.com/MoRohn/lyst/wiki) · [Architecture](docs/ARCHITECTURE.md) · [Data platform](docs/PLATFORM.md) ·
[Capability matrix](docs/CAPABILITY_MATRIX.md) · [Known gaps](docs/GAPS.md) · [Roadmap](docs/ROADMAP.md) ·
[Models](docs/MODELS.md) · [Security](docs/SECURITY.md) · [Connectors](docs/CONNECTORS.md) · [Skills](docs/SKILLS.md) ·
[DuckDB design](docs/DUCKDB.md) · [Deployment](docs/DEPLOYMENT.md) · [Performance](docs/PERFORMANCE.md) ·
[Operations](docs/OPERATIONS.md) · [Anticipation](docs/ANTICIPATION.md) · [Adaptability](docs/ADAPTABILITY.md) ·
[Extensibility](docs/EXTENSIBILITY.md) · [Specializations](docs/SPECIALIZATIONS.md) ·
[Specializations audit](docs/SPECIALIZATIONS_AUDIT.md) · [Graph runs](docs/GRAPH_RUNS.md) · [Learning](docs/LEARNING.md) ·
[Events](docs/EVENTS.md) · [Harness](docs/HARNESS.md) · [Voice](docs/VOICE.md) · [AI SDK](docs/AI_SDK.md) ·
[UX strategy](docs/UX_STRATEGY.md) · [Product excellence](docs/PRODUCT_EXCELLENCE.md) ·
[Engineering excellence](docs/ENGINEERING_EXCELLENCE.md) · [Acumane audit](docs/ACUMANE_AUDIT.md) ·
[SBOM](docs/SBOM.md) · [Decisions](docs/decisions/)

## License

[GNU AGPL-3.0-only](LICENSE). If you run a modified Lyst as a network service, you must offer its users the
modified source (AGPL section 13). Every dependency is AGPL-compatible ([SBOM](docs/SBOM.md)). Vendored analytics
in `src/lyst/analytics/` come from the same author's ai-analytics project and are relicensed with Lyst.
