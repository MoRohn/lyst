# Tour of the interface

Four areas, Home, Data, Brain and Settings, share one visual language in light and dark: raised surfaces, sheets
that rise over the page, the system typeface and motion that respects reduced-motion settings. One set of design
tokens drives every widget and chart, every screen is checked with WCAG 2.2 AA scanning, and layouts adapt to
desktop, tablet and phone. Ids, codes and errors read in plain words.

The interface is a Streamlit app that talks to the engine only over HTTP; it never opens a database
([decision 0003](https://github.com/MoRohn/lyst/blob/main/docs/decisions/0003-streamlit-is-a-client.md)).

## Home

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/home-dark.png">
  <img src="../images/home.png" alt="Home: Lyst's mark over What should Lyst work on?, the composer, three starter questions and the dock" width="100%">
</picture>

One question, **"What should Lyst work on?"**, and a composer that grows as you write. Lyst's mark above it shows
its state: still, working, listening, or amber when something waits on you. Below are up to three starters from
your approved metrics, at most one line for the thing that most needs you, and a dock with work in progress,
**Get started** and **Recent**. An open answer has a "← Home" control, and the rail's Home icon returns to the front
page.

## Data

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/data-dark.png">
  <img src="../images/data.png" alt="Data on Coverage: every dataset's rows per month on one time axis, with flagged months marked" width="100%">
</picture>

Data opens on **Coverage**: every dataset's rows per month on one time axis, flagged rows (shared keys, missing
values) marked where they fall, and one line naming the main pattern. Pick a bar and its records open below, flagged
rows first, counted against the bar, with each approved metric for that period; the pick is kept in the link and
**Show in Brain** opens that dataset on the map. **Flow** is one toggle away: from where data comes from, through the
datasets (each drawn as its column *shape*), to the approved metrics they feed, and hovering lights up a whole path.
Click a source, dataset or metric and it opens as a sheet
with its details, **Preview**, **Columns**, **Quality**, **Relationships**, **SQL** and **Contract**, plus
**Analyze** and **Ask about it**. **More** holds Sources, Dashboards, Saved analyses, SQL with a sandboxed Python
tab, and How the data connects.

## Brain

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/brain-dark.png">
  <img src="../images/brain.png" alt="Brain: a field of what Lyst knows, with a changed dataset marked and 1 change since you came beside it" width="100%">
</picture>

A map of what Lyst knows: metrics, datasets, terms, memories and answers, with filters and a search that matches as
you type. Brain shows what changed: a new dataset version, a revised definition or a new document is marked and
ripples once as it lands, beside "N changes since you came" (or the last 24 hours or 7 days) in plain words ("v2
loaded: 396 → 408 rows"). Pick a thing to see only its relationships, its value and trend, **Ask about it**,
**Open** and, for a dataset, **See what it covers**.
**Work** holds what needs you, activity and recurring work; **More** holds Definitions, Documents, Memory, Graph and
Specializations.

| | |
|---|---|
| <img src="../images/brain-picked.png" alt="Brain with Operating margin picked: only its link to Monthly P&L is drawn"><br>**Pick a thing**: only its relationships are drawn | <img src="../images/work.png" alt="Brain, Work: needs you, activity filters and recurring"><br>**Brain › Work**: needs you, activity and recurring runs |

## Settings

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../images/settings-dark.png">
  <img src="../images/settings.png" alt="Settings: seven sections with one thing to look at from Lyst's own check of the setup" width="100%">
</picture>

Seven sections: **Account**, **Workspaces**, **Connections**, **Models & Voice**, **Privacy & Security**,
**Preferences** and **Advanced**. Lyst checks the setup itself and opens the section that fixes a problem. Details
sit behind help icons, technical controls open as sheets, and the audit trail reads in words ("A memory saved ·
Avery Lin · 2 min ago"). **Advanced › Health** shows the same checks as `lyst doctor`.

## On every page

- **The Lyst agent bar.** Outside Home it sits at the top of every page: ask by typing or speaking (the answer opens
  in a panel without leaving the page), go anywhere by name ("go to SQL"), and watch running work step by step.
- **The command palette.** Ctrl/⌘+K opens a palette for questions, sections, datasets, metrics and workspaces.
- **The activity board.** Data, Brain and Settings share a board (Suggested, Needs you, In progress, Done) that sits
  under the header when something needs you and folds to one quiet line otherwise. Cards can be opened, acted on, or
  dragged to propose a move, and every change goes through the usual approvals.
- **The rail.** A slim icon rail carries navigation, search, notifications, help and your account.

## Accessibility and languages

Screens are scanned for WCAG 2.2 AA. Number, currency, percent, compact and date formatting is locale-aware across
eight locales, with screen-reader descriptions of series and tables (tested in `test_i18n.py`; adoption across the
interface is still in progress, per the
[capability matrix](https://github.com/MoRohn/lyst/blob/main/docs/CAPABILITY_MATRIX.md)).

**Next:** [Asking Lyst](Asking-Lyst.md)
