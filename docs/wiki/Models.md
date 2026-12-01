# Models

Lyst can run with **no model at all**: understanding falls back to rules and wording to templates, and every number
still comes from SQL. A model improves understanding and wording, never the numbers. If a model's text contains a
number no tool produced, Lyst keeps its own text.

## The gateway

Every model call goes through one gateway (`src/lyst/llm/gateway.py`), a Python port of Acumane's AcuRout: workload
routing, admission limits, adaptive per-model limits, retries with fallback through the level's models, and a
recorded row and **cost for every call**. Routing learns from Lyst's own call records: models failing a workload
recently move behind healthy ones. An **empty reply** counts as a failed attempt and fails over to the next model.

## Four levels

Each workspace picks a level, built daily from OpenRouter's live catalog (policy `latest-flagship-2026-12`):

| Level | Models | Use it for |
|---|---|---|
| **Economy** | Each provider's fast line (Claude Haiku, GPT Luna, Gemini Flash Lite, Muse Ember, DeepSeek Flash, Mistral Small) | High volume, simple questions |
| **Balanced** (default) | The mid lines (Claude Sonnet, GPT Sol, Gemini 4 Hydrogen, Muse Spark, Grok's value line, DeepSeek Pro, Mistral Large) | Most work |
| **Frontier** | The flagships (Claude Fable, GPT Astra, Gemini 4 Argon, Muse Wonder, Grok) | Hard investigations |
| **Open Source** | The best-performing open-weight models, one per lab, strongest first (Kimi, Tencent Hy4, DeepSeek, GLM, …) | Keeping to models whose weights are published |

How the levels are built:

- Only models that call tools, are not deprecated or expiring, have a sane published price and at least 8,000 tokens
  of context are placed, one per provider. The newest model of a role wins, so a new line replaces the old one as
  soon as OpenRouter lists it.
- Economy, Balanced and Frontier are ordered by the cost of a typical call (800 input and 400 output tokens),
  cheapest first. **Auto** uses the first and falls back down the list; a specific model is used alone.
- **Open Source** admits a model only when OpenRouter's live listing publishes its Hugging Face weights. OpenRouter
  publishes no quality signal, so they are ranked by the Artificial Analysis Intelligence Index from its open-weights
  leaderboard, taking the best model of each of the six best labs. Open weights does not mean every licence is
  OSI-approved: check a model's licence before relying on it outside OpenRouter.
- A release is validated (every level filled, one model per provider, economy < balanced < frontier on price, every
  Open Source model publishing its weights) before it is used; a failed refresh keeps the last good release.

The snapshot shipped with Lyst and the full rules are in
[docs/MODELS.md](https://github.com/MoRohn/lyst/blob/main/docs/MODELS.md).

## Who chooses, and what it costs

An installation administrator sets the default level, an optional pinned model, and a **ceiling**: the highest
level a workspace may choose (Open Source is allowed while its dearest model fits under it). A workspace admin picks
a level, or one specific model within the ceiling. **Settings › Models & Voice** shows prices, cost per call and
30-day spend. Quick calls (mapping a question to a metric, extraction, short rewording) run with the model's thinking
off or at its lowest effort.

## Configuration

| Variable | Meaning |
|---|---|
| OpenRouter key | Connected in Settings, tested with OpenRouter, sealed and never shown again. Use a key of its own for Lyst |
| `LYST_LLM_TIER` | `economy`, `balanced` (default), `frontier` or `open_source` |
| `LYST_LLM_MAX_TIER` | The highest level a workspace may choose |
| `LYST_LLM_MODEL` | Pin one model for every workspace |
| `LYST_LLM_BASE_URL` + `LYST_LLM_MODEL` | A local OpenAI-compatible server instead (Ollama, llama.cpp, vLLM) |
| `LYST_EMBED_MODEL` | An embedding model, which turns on semantic search over documents and memory |
| `LYST_CATALOG_AUTO=0` | Stop the daily catalog refresh (air-gapped installations) |
| `LYST_EXTERNAL_LLM_DEFAULT` | Whether new workspaces may use an external provider |

## What a model may see

External model endpoints receive nothing unless the workspace allows it, and then only **redacted** text. **Dataset
rows are never sent.** User text and retrieved content reach a model wrapped as data, and no permission ever depends
on model output. An owner or admin can turn external providers off for a workspace. The `offline` deployment profile
uses a local model only.

## Status

Real OpenRouter calls were verified live on 2026-11-04 (Economy and a pinned frontier model; reported cost equals the
catalog price), and catalog refresh and routing are verified live. A local model has not yet been exercised end to
end on the development machine; that path is covered by mocked tests.

**Next:** [Architecture](Architecture.md)
