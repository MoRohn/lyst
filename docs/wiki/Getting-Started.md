# Getting started

Lyst runs on macOS or Linux from a checkout. You need [uv](https://docs.astral.sh/uv/) and Python 3.12 or newer
(uv installs it for you if needed). No model is required to start: without one, Lyst runs on rules and templates,
and every number still comes from SQL.

## 1. Install

```bash
git clone https://github.com/MoRohn/lyst.git && cd lyst
uv sync --all-extras
```

## 2. Create your encryption key (once)

```bash
uv run lyst init
```

`lyst init` stores the encryption key in your operating system's credential store (macOS Keychain, Windows
Credential Manager or Secret Service) and prints a **recovery copy once**: keep it offline and apart from your
backups, because without the master key the data cannot be opened, by design.

If this folder already holds Lyst data from an earlier run (the demo, for instance), `lyst init` names it and
changes nothing. To begin with none, run `uv run lyst init --fresh`: it moves the old folder to `var.before-<date>`
(nothing is deleted, and moving it back restores everything). Installation administrators can ask for the same
from **Settings › Advanced › Start fresh**; it happens at the next `lyst start`.

## 3. Start Lyst

```bash
uv run lyst start
```

Lyst opens in your browser at **http://localhost:8501** (any browser: Safari, Chrome, Firefox, Edge), signed in as
you, the owner. There is no token to create or paste:
on the first start (and after a fresh start) Lyst makes your account and a workspace, "My workspace", and every
start after signs you straight back in. It runs the engine and the interface from one
terminal, and **Ctrl-C stops everything**.

If the browser doesn't open, open the address on the `Lyst is running at` line yourself. If a Lyst is already running
on this computer, from this folder or another clone, `lyst start` opens that one rather than starting a second and
says where its data is; `uv run lyst start --alongside` runs this copy as well on the next free ports. When another
program holds port 8770 or 8501, Lyst names it and moves on; the printed address is always the one to use.

- **Safe to rerun.** It reuses a running Lyst, moves to the next free port when a default one is busy, and names the
  program holding the data if one is.
- **Next time**: `uv run lyst start`. An old `LYST_TOKEN` left in the terminal is not needed; if it belongs to data
  that was moved aside, Lyst says so and ignores it.
- **Signing in automatically is for this computer only.** It happens only when `lyst start` runs the engine and the
  interface on loopback with no sign-in provider. A proxied or network-reachable interface, or `lyst serve` on its
  own, always asks people to sign in. `lyst token` still issues tokens for scripts, the SDK and other people.
- **For a team**, connect a sign-in provider instead (Keycloak, Authentik, Dex, Zitadel or any OIDC provider): see
  [Operations and deployment](Operations-and-Deployment.md#sign-in).

| If you need to | Run |
|---|---|
| See whether Lyst is running, and where (`--json` for scripts) | `uv run lyst status` |
| Stop it from another terminal | `uv run lyst stop` |
| Check for a problem before starting | `uv run lyst start --check` |

Run commands through `uv run` from the checkout, or `source .venv/bin/activate` first to type plain `lyst`.

## 4. Follow Get started

A new workspace opens with a short **Get started** guide: a progress ring over four essentials, with optional extras
kept apart and a one-time "You're set up" screen at the end.

| Essential | What happens |
|---|---|
| **Connect data** | Home's first step is **Add a spreadsheet to ask about**: the file attaches right in Home's composer, loads into Data in the background, and your next question is about it (up to 50 MB there; larger files and databases through Data). Data › **Add data** takes Excel, CSV, JSON, Parquet, Word, PowerPoint, HTML, Markdown and PDF text, and shows what it found before anything loads. Or connect PostgreSQL, SQLite, a REST API or files at a URL |
| **Let Lyst study it** | Every dataset version is profiled: grain, keys, column meaning, duplicates, outliers, gaps and staleness. Lyst recognises business areas from metadata only and proposes metrics, terms and starter questions |
| **Confirm the definitions** | You accept the metric definitions Lyst proposed. Only approved definitions answer business questions |
| **Ask a first question** | Type it on Home: "What should Lyst work on?" |

The optional extras are inviting the team, setting objectives and connecting a model.

## 5. Ask

Some first questions that work on most business data once metrics are approved:

- "What was revenue last quarter?" (value, prior period and a year earlier)
- "Why did operating margin change last quarter?" (rate and mix attribution, led by each segment's share)
- "Revenue trend by region" and "Forecast revenue for next quarter"
- "Explore the support_tickets dataset" (a first look at messy data, with the Python that reproduces it)
- "Is our data clean?" (the quality review across every dataset you can read)
- "Give me a weekly KPI brief"

See [Asking Lyst](Asking-Lyst.md) for everything Lyst answers and what each answer contains.

## 6. Connect a model (optional)

In **Settings › Models & Voice**, connect an OpenRouter key (tested, sealed and never shown again) and pick a level:
Economy, Balanced (the default), Frontier or Open Source. To use a local OpenAI-compatible server instead (Ollama,
llama.cpp, vLLM), set `LYST_LLM_BASE_URL` and `LYST_LLM_MODEL`. See [Models](Models.md).

## Want sample data first?

`uv run lyst start --demo` also seeds a sample workspace, Northwind, with a known story planted in its data
(`src/lyst/demo.py`). Ask "Why did operating margin decline last quarter?" and Lyst finds that operating margin fell
from 36.0% in Q2 2026 to 32.5% in Q3 2026, that EMEA's own margin drop (36.8% to 24.0%) explains it, and reconciles
the bridge exactly. The test suite checks that Lyst recovers it.

## Where things live

| Setting | Default | Change it with |
|---|---|---|
| Interface | `http://localhost:8501` | `LYST_UI_PORT` |
| Engine (API and workers) | `http://127.0.0.1:8770` | `LYST_PORT` |
| Data folder | `./var` | `LYST_HOME` |
| Everything else | documented at the top of [`src/lyst/config.py`](https://github.com/MoRohn/lyst/blob/main/src/lyst/config.py) | environment variables |

## If something goes wrong

- `uv run lyst start --check` checks Python, the data folder, the key, the database lock and the ports.
- `uv run lyst doctor` checks the installation end to end and gives the fix for each problem, without printing any
  key, token, path or data. **Settings › Advanced › Health** shows the same checks.
- Lyst holds each database with one writer process. If another program holds the data folder, `lyst start` names it.

**Next:** [Core concepts](Core-Concepts.md) · [Tour of the interface](Tour-of-the-Interface.md)
