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

Ask a business question in plain words. Lyst plans the work, runs it with SQL and Python on your approved data
definitions, recomputes every figure independently, and answers with the finding first, a chart that makes the
point, what to do next, and every query and check behind it.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/analyst-dark.png">
    <img src="docs/images/analyst-light.png" alt="Lyst answering Why did operating margin decline last quarter?: the Verified badge, the finding in one sentence (operating margin fell 3.5 points, from 36.0% to 32.5%, and EMEA accounts for more than all of the fall), why EMEA leads although North America is larger, All 10 checks passed, a chart titled EMEA drove all of the fall with EMEA highlighted, What to do, the details and method sections, and Keep watch, Download, Share, More and Is this right? under the answer" width="88%">
  </picture>
</p>

- **Verified, not plausible.** Every number comes from a query, never from a model. Each answer shows the checks it
  passed, the data version it used and the assumptions it made.
- **Does the work, asks before it changes anything.** Lyst investigates, watches metrics and prepares recurring work
  inside limits you set. Anything consequential waits for a person.
- **Yours to run.** Self-hosted and encrypted at rest. Works with OpenRouter, a local model, or no model at all.

## Quick start

You need [uv](https://docs.astral.sh/uv/) on macOS or Linux.

```bash
git clone https://github.com/MoRohn/lyst.git && cd lyst
uv sync --all-extras
uv run lyst start --demo
```

Lyst opens at **http://lyst.localhost:8501** with a sample company, Northwind, loaded. Try
"Why did operating margin decline last quarter?"

- **No token to paste.** On this computer you are signed straight in as the owner. The first start creates your
  encryption key in the OS credential store and shows a recovery copy once: keep it offline.
- **Connect a model when you are ready.** On a fresh install Home asks for an
  [OpenRouter](https://openrouter.ai/settings/keys) key and a model level. **Not now** is fine: without a model,
  plans follow rules and answers come from templates, and every number still comes from your data.
- **Your own data.** Run `uv run lyst start` (without `--demo`). In Home's composer, **Add data** attaches a
  spreadsheet like a chat attachment and your next question reads it; Data › **Add data** and connectors handle
  databases, APIs and larger files.

`uv run lyst status` shows where Lyst is running, `uv run lyst stop` stops it, and `uv run lyst start --check` looks
for problems first. To begin again without the demo, `uv run lyst init --fresh` moves the old data aside (nothing is
deleted). Teams sign in through OIDC instead. The [Getting started](https://github.com/MoRohn/lyst/wiki/Getting-Started)
page has every step.

## Four places

<table>
  <tr>
    <td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/home-dark.png">
  <img src="docs/images/home.png" alt="Home: Lyst's mark over What should Lyst work on?, the composer, three starter questions, the dock with Get started and Recent, and the slim icon rail">
</picture><br><b>Home</b>: ask, attach a file, see what needs you</td>
    <td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/data-dark.png">
  <img src="docs/images/data.png" alt="Data on Coverage: All 4 datasets cover Jan 2024 to Sep 2026, Monthly P&L runs on to Oct 2026, and P&L from the ledger has flagged rows in 2 months; four rows of monthly bars on one time axis, with a red dot where rows share a key and an amber dot where a value is missing">
</picture><br><b>Data</b>: what your data covers, and what to fix</td>
  </tr>
  <tr>
    <td><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/brain-dark.png">
  <img src="docs/images/brain.png" alt="Brain: a field of metrics, datasets, terms, memories and answers gathered by kind, with Monthly P&L marked as changed, and beside it 1 change since you came at 15:34: Monthly P&L, v2 loaded, 396 to 408 rows, just now">
</picture><br><b>Brain</b>: what Lyst knows, and what changed</td>
    <td><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/settings-dark.png">
  <img src="docs/images/settings.png" alt="Settings: seven sections in a native list (Account, Workspaces, Connections, Models & Voice, Privacy & Security, Preferences, Advanced), with 1 thing to look at from Lyst's own check of the setup">
</picture><br><b>Settings</b>: models, access, and Lyst's own setup check</td>
  </tr>
</table>

The [Tour of the interface](https://github.com/MoRohn/lyst/wiki/Tour-of-the-Interface) walks through each page.

## What Lyst does

| | |
|---|---|
| **Answers** | Values, trends, rankings, year-over-year comparisons, "why did it change?" with rate and mix attribution, backtested forecasts, what-if scenarios and decision comparisons. Answers lead with the finding, name the period, and say plainly when they cannot answer. [Asking Lyst](https://github.com/MoRohn/lyst/wiki/Asking-Lyst) |
| **Understands your data** | Excel, CSV, Parquet, JSON, documents, PostgreSQL, SQLite and REST APIs. Every version is profiled; "Give me an executive summary of the data" returns a computed summary with sample rows and charts. Flagged rows go to a quality review where Lyst proposes fixes and a person decides. [Working with data](https://github.com/MoRohn/lyst/wiki/Working-with-Data) |
| **Makes things that stay current** | PDF briefings, decks, Excel workbooks, Markdown and dashboards from a sentence, each with a live preview. Anything built on data that later changes is marked and can be rebuilt in one click. [Artifacts](https://github.com/MoRohn/lyst/wiki/Artifacts-and-Deliverables) |
| **Learns and remembers** | Governed metrics, a glossary, documents and memory. Mark an answer Right, Partly or Wrong: a wrong one stops being reused, a correction becomes team memory. [Knowledge and learning](https://github.com/MoRohn/lyst/wiki/Knowledge-and-Learning) |
| **Works ahead, with a person in charge** | Monitors, schedules, event rules and early warnings, each under an autonomy level, a budget and approvals. When something is ambiguous Lyst asks one question with choices. [Autonomy](https://github.com/MoRohn/lyst/wiki/Autonomy-and-Automation) |
| **Fits your stack** | A versioned API, signed webhooks, an MCP server at `/mcp`, the Python SDK and an [AI SDK](https://ai-sdk.dev) stream. [API and integrations](https://github.com/MoRohn/lyst/wiki/API-SDK-and-Integrations) |

The [capability matrix](docs/CAPABILITY_MATRIX.md) lists each capability with its state and the test that proves
it, and [known gaps](docs/GAPS.md) lists what is missing.

## Models

Lyst reaches models through OpenRouter, routing each step within the level a workspace chooses. Levels are rebuilt
daily from OpenRouter's live catalog, and each answer's details show the model used and the tokens and cost the
provider measured.

| Level | Models | Use it for |
|---|---|---|
| **Open Source** | The best open-weight model from each lab, best value first (DeepSeek, Inkling, GLM, MiMo, Hy4, Kimi) | Models whose weights are published |
| **Economy** | GPT-6 Luna, Claude Haiku 5.5, MiMo-V2.6-Flash | High volume, simple questions |
| **Balanced** (default) | Gemini 4 Neon, Claude Sonnet 5.5, GPT-6.1 Sol | Most work |
| **Frontier** | Claude Opus 5.5, GPT-6.2 Astra, Gemini 4 Argon | Hard investigations |

A local OpenAI-compatible server (Ollama, llama.cpp, vLLM) works instead: set `LYST_LLM_BASE_URL` and
`LYST_LLM_MODEL`. See [docs/MODELS.md](docs/MODELS.md).

## Security

Credentials are entered once in Settings, sealed with AES-256-GCM envelope encryption and never shown again. The
master key lives outside the data (OS credential store, a mounted secret or OpenBao), and every workspace is its own
encrypted DuckDB file. Roles, row and column policies and a read-only SQL guard are enforced in code, and dataset
rows are never sent to an external model. Details in [docs/SECURITY.md](docs/SECURITY.md) and
[Security and governance](https://github.com/MoRohn/lyst/wiki/Security-and-Governance).

## Commands

| Command | What it does |
|---|---|
| `lyst start [--demo] [--no-browser] [--check]` | Encryption, engine (`:8770`) and interface (`:8501`) in one terminal; safe to rerun |
| `lyst status` / `lyst stop` | Show or stop the Lyst that `lyst start` launched here |
| `lyst init [--recovery] [--fresh]` | Set up or restore encryption; `--fresh` moves old data aside first |
| `lyst doctor` | Check the installation and say how to fix each problem |
| `lyst backup DEST` / `lyst restore SRC` | Encrypted backup while running; verified restore |
| `lyst export WS FILE` / `lyst import FILE` | Move a workspace as one sealed file |
| `lyst token EMAIL` | Issue an API token for scripts and the SDK |

Prefix each with `uv run` in a checkout. Data lives in `LYST_HOME` (default `./var`); other settings are documented
at the top of [`src/lyst/config.py`](src/lyst/config.py). Deployment profiles and Docker Compose are in
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), and day-to-day running in [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Development

```bash
uv run pytest                                                  # the full suite
uv run lyst eval --baseline docs/quality/eval-baseline.json    # 24 cases against independent answers
uv run ruff check src tests scripts                            # lint
uv run python scripts/licenses.py                              # regenerate docs/SBOM.md, fail on a disallowed license
```

CI runs all four on every pull request and every push to main. Start with [AGENTS.md](AGENTS.md) for a map of the
code; the product lives in `src/lyst/`, tests in `tests/`, documents in `docs/` and the website in `site/`.

**More to read:** [Wiki](https://github.com/MoRohn/lyst/wiki) · [Architecture](docs/ARCHITECTURE.md) ·
[Capability matrix](docs/CAPABILITY_MATRIX.md) · [Known gaps](docs/GAPS.md) · [Roadmap](docs/ROADMAP.md) ·
[Security](docs/SECURITY.md) · [Models](docs/MODELS.md) · [Deployment](docs/DEPLOYMENT.md) ·
[Operations](docs/OPERATIONS.md) · [Decisions](docs/decisions/) · [All documents](docs/)

## License

[GNU AGPL-3.0-only](LICENSE). If you run a modified Lyst as a network service, you must offer its users the
modified source (AGPL section 13). Every dependency is AGPL-compatible ([SBOM](docs/SBOM.md)). Vendored analytics
in `src/lyst/analytics/` come from the same author's ai-analytics project and are relicensed with Lyst.
