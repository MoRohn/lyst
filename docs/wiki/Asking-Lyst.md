# Asking Lyst

Ask on Home, in the agent bar on any page, out loud, or through the API. Lyst answers the way the question was
asked, names the period it used, and says plainly when it cannot answer.

## What you can ask

| Ask | What Lyst does |
|---|---|
| **Values, breakdowns, rankings** | Prior-period and year-ago comparisons, a figure with its recent history, "top 3 regions by operating income", "which clients bring in the most income?", two named quarters compared region by region, year to date against the same months last year |
| **Trends and peaks** | The window you ask for, one line per member ("revenue trend by region"), the biggest move named, "which month had the highest revenue in 2025?" |
| **Why did it change?** | Exact rate and mix attribution, led by each segment's share of the move; a single segment ("Why did COGS ratio change in EMEA?") is investigated within that segment. "Is the drop significant?" is judged against the metric's usual movement, and Lyst says it is not a formal test |
| **What should we do?** | "What should we do about EMEA?" investigates the figure that moved most the wrong way and turns it into recommended actions, or says nothing went wrong |
| **Forecasts** | Backtested forecasts that skip a partly loaded month and read against the last complete quarter. "How accurate were your last forecasts?" scores past forecasts against what arrived |
| **What if?** | A driver model from governed data, labelled hypothetical, with its inputs, assumptions and ranges, sensitivity, best/base/worst cases and a seeded Monte Carlo. A driver the model lacks is "Not modelled", never guessed. **What if…? Explore** opens sliders, and scenarios can be saved and rerun |
| **Decisions** | Options compared on weighted criteria under uncertainty, budgets allocated with an exact solver, and "no clear winner" when that is the truth. A decision record moves from analyzed to approved by a person; nothing is executed |
| **Briefs** | "Give me a weekly KPI brief" reads every approved metric for the last complete period, flags what moved more than usual and the segment behind it, and lists open alerts, approvals and data freshness. "Every Monday" schedules it after approval |
| **Close checks** | "Is August 2026 ready to close?" checks that the period arrived complete, is clean, ties out to any second source within 0.5%, and lists flux lines that need a comment. Lyst reports only and never posts, edits or closes |
| **Small business** | From invoicing and expense exports: "Who owes me money?" and "What was my profit last quarter?" across separate exports. Lyst never contacts a client |
| **Explore and label messy data** | "Explore the support_tickets dataset" and "Suggest labels for the support tickets", with the Python that reproduces them. See [Exploring and labeling data](Exploring-and-Labeling-Data.md) |
| **Annotation QA** | "How consistent are the annotators?" measures agreement (Krippendorff's alpha), names confused label pairs, the outlying annotator and the items to adjudicate. Lyst drafts datasheets and guidelines but never relabels |
| **Incidents and changes** | Time to restore, incidents by severity and service, the change failure rate, and the changes behind incidents (a change is the cause only when the incident names it) |
| **Data quality** | "Is our data clean?" runs the quality review over every dataset you may read, worst first |
| **Staffing, events, specialists** | Headcount from the demand forecast, event impact with stated assumptions, and requests routed across 136 analyst specializations |

<table>
  <tr>
    <td width="45%"><img src="../images/what-if.png" alt="A what-if answer labelled hypothetical, with its inputs"><br><b>A what-if answer</b>: hypothetical, with its inputs</td>
    <td width="55%"><img src="../images/what-if-explore.png" alt="The What if explorer with driver sliders and a 90% range from 2,000 simulations"><br><b>What if…? Explore</b>: move the drivers, see what moves it most</td>
  </tr>
</table>

## Anatomy of an answer

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/analyst-dark.png">
  <img src="../images/analyst-light.png" alt="An answer: the finding in one sentence, the explanation under it, the trust line, a chart that states the takeaway and what to do" width="100%">
</picture>

| Part | What it holds |
|---|---|
| **Verified badge and finding** | The headline, stated in the words of the question, with the period it used |
| **Why it matters** | The business implication |
| **Trust line** | "All 10 checks passed: every figure was recomputed independently from approved data", plus any caveats |
| **One chart and What to do** | The clearest picture and the recommended action |
| **Why, and the details** | The evidence and the explanations tested |
| **Method, checks and queries** | Every source, check and governed query |
| **Brief** | A two-line version and a PDF ready to forward |
| **How was this figured?** | The definition in words (**Operating margin = Operating income ÷ revenue**, with its version), each figure's steps, the datasets it read, whether the data has changed since, and whether a rerun returns the same rows |

Under every answer are four menus and one block of next steps:

- **Keep watch** monitors the metric or repeats the question.
- **Download** gives a PDF briefing, a deck, an Excel workbook or Markdown with native charts, each opened in Lyst on
  a live Preview first. Exploration, labeling and label-audit answers also give the Python that reproduces them.
- **Share** assigns, requests a review or publishes.
- **More** holds Discuss, What if, Compare options and How this ran.
- **Next** shows Lyst's top-ranked suggestion as a card with one button (Run now, Watch it), then one row of
  follow-ups that never repeats what the answer already shows.

<p align="center"><img src="../images/verdict.png" alt="Keep watch, Download, Share and More, and Is this right? with Right, Partly, Wrong and Undo" width="85%"></p>

## Is this right?

Mark an answer **Right**, **Partly** or **Wrong**, add a correction, and **Undo** any time. A wrong answer stops being
reused or cited; a right one becomes validated memory. See [Knowledge and learning](Knowledge-and-Learning.md).

## When Lyst needs you

It asks **one question with choices**. An ambiguous term reads "“Margin” matches more than one approved metric:
COGS ratio or operating margin", then offers each metric with its definition, a way to map the word for everyone
(approved by another admin), or your own words. The choices come from the workspace, never a model's guess, and
every pick is re-checked and audited.

<p align="center"><img src="../images/needs-you.png" alt="An answer asking which margin you mean, with choices" width="70%"></p>

A segment the data does not have ("Revenue in Atlantis last quarter") stops the question and lists the members that
exist, instead of answering for the whole metric as if it were that segment.

## Behind every answer

- **It checks its own work.** Validation scales with consequence: high-stakes answers are recomputed from raw rows in
  pandas. Join fan-out, stale sources, ambiguous terms and missing segments are surfaced instead of guessed, model
  wording is checked against the computed numbers, and a question a governed metric cannot answer is flagged rather
  than answered with the nearest number.
- **It shows its working.** Any figure traces through the step, SQL, metric version and dataset version that
  produced it. Ask what it rests on or what would change it, or have Lyst reproduce it under your current permissions.
- **It follows up.** "Now by region" or "what about Q1 2026" builds on the earlier verified answer and records what
  changed. A verified analysis compiles into a saved analysis that matching requests reuse until its inputs change.
- **It speaks your calendar.** A fiscal year start in the business profile drives "last quarter", "FY2026" and every
  quarterly chart, forecast and monitor.
- **It thinks as deeply as the question needs.** Fast for values and breakdowns, analytical for one-period "why",
  trends and forecasts, deep for "why" over a horizon (seven competing hypotheses, each decided by computation), and
  project for build or automate requests.

## Conversation

Not every question needs a number. Ask what exists ("What datasets do we have?"), how to do something ("How do I
add data?") or what a metric means, and Lyst replies in conversation from what the workspace holds, read with your
permissions. A reply computes nothing, so it is never marked Verified; when it offers to do something, "yes" or "the
second one" runs that offer through the same pipeline and approvals.

## Voice

Ask out loud and hear the verified answer read back. Voice runs as you under the same permissions, goes through the
same analyst entry point as typing, and cannot approve, delete, send or export anything. When the recogniser's
confidence is below 0.6 nothing starts: Lyst says what it heard and offers "Ask this". The microphone is
push-to-talk only, and no audio is kept unless an admin turns that on
([docs/VOICE.md](https://github.com/MoRohn/lyst/blob/main/docs/VOICE.md)).

**Next:** [Working with data](Working-with-Data.md)
