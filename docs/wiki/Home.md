<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/lyst-logo-on-dark.svg">
    <img src="images/lyst-logo.svg" alt="Lyst" width="150">
  </picture>
</p>

<h3 align="center">An AI analyst that does the work, checks its own numbers, and shows you the evidence.</h3>

<p align="center">
  Self-hosted · Python 3.12+ · DuckDB · Streamlit · FastAPI · OpenRouter or a local model · AGPL-3.0-only
</p>

<p align="center">
  <a href="Getting-Started.md"><b>Get started</b></a> ·
  <a href="Product-Overview.md"><b>One-page overview</b></a> ·
  <a href="Capabilities.md"><b>What works today</b></a> ·
  <a href="https://morohn.github.io/lyst/"><b>Website</b></a>
</p>

---

You describe a question or a piece of work. Lyst plans it, runs it on approved data definitions with SQL and
Python, verifies the result independently, and returns a decision-ready answer with every query, check and
assumption behind it. **Every number comes from a query, whether or not a model is involved.**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/product-map-dark.svg">
    <img src="images/product-map-light.svg" alt="Lyst product map: requests arrive from Home, the agent bar, schedules, events and the API; the engine's Guard, analyst loop, runtime, data, semantic and knowledge layers and the encrypted store turn them into verified answers, evidence, artifacts, Python, approvals and events" width="100%">
  </picture>
</p>

## Three promises

| | |
|---|---|
| **Verified, not plausible** | Every figure is recomputed independently from approved data, and each answer shows the checks it passed, the data version it used and the assumptions it made. |
| **Does the work, asks before it changes anything** | Lyst investigates, prepares recurring work and reacts to events inside limits you set. Anything consequential waits for a person. |
| **Yours to run** | Self-hosted, encrypted at rest, and works with OpenRouter, a local model or no model at all. |

## Start here

| If you want to… | Read |
|---|---|
| Understand what Lyst is and who it is for | [What is Lyst](What-is-Lyst.md) · [One-page overview](Product-Overview.md) |
| Run it on your machine in a few minutes | [Getting started](Getting-Started.md) |
| Learn the ideas the product is built on | [Core concepts](Core-Concepts.md) · [Glossary](Glossary.md) |
| Find your way around the screens | [Tour of the interface](Tour-of-the-Interface.md) |
| Know what to ask and what an answer contains | [Asking Lyst](Asking-Lyst.md) |
| Bring in data and keep it trustworthy | [Working with data](Working-with-Data.md) · [Exploring and labeling data](Exploring-and-Labeling-Data.md) |
| Use what Lyst makes | [Artifacts and deliverables](Artifacts-and-Deliverables.md) |
| Let Lyst work ahead, safely | [Autonomy and automation](Autonomy-and-Automation.md) · [Knowledge and learning](Knowledge-and-Learning.md) |
| Choose models and control cost | [Models](Models.md) |
| Evaluate the design | [Architecture](Architecture.md) · [Security and governance](Security-and-Governance.md) |
| Deploy and operate it | [Operations and deployment](Operations-and-Deployment.md) |
| Build on it | [API, SDK and integrations](API-SDK-and-Integrations.md) |
| Check a claim | [Capabilities](Capabilities.md) · [FAQ](FAQ.md) |

## Lyst at a glance

| | |
|---|---|
| **4** areas | Home, Data, Brain and Settings, in light and dark, checked with WCAG 2.2 AA scanning |
| **8** phases per request | Understand, Contextualize, Plan, Investigate, Execute, Validate, Deliver, Learn |
| **5** autonomy levels | Off, Suggest (default), Prepare, Investigate, Automate, with daily budgets |
| **4** model levels | Economy, Balanced (default), Frontier and Open Source, built daily from OpenRouter's live catalog |
| **136** specializations | In 11 domains, sharing one library of methods and verification rules |
| **14** industry packages | Used to recognise business areas from metadata only, never rows |
| **24** evaluation cases | Run against a recorded baseline on every pull request |
| **1** encrypted DuckDB file | Per workspace, each with its own derived key |

Each number above is taken from the repository's own documents: the
[README](https://github.com/MoRohn/lyst#readme), [docs/MODELS.md](https://github.com/MoRohn/lyst/blob/main/docs/MODELS.md),
[docs/ARCHITECTURE.md](https://github.com/MoRohn/lyst/blob/main/docs/ARCHITECTURE.md) and
`src/lyst/domains/packages/`.

## See it

<table>
  <tr>
    <td width="50%"><picture>
      <source media="(prefers-color-scheme: dark)" srcset="../images/analyst-dark.png">
      <img src="../images/analyst-light.png" alt="Lyst answering why operating margin declined, with the verified finding first">
    </picture><br><b>A verified answer</b>: finding, trust line, one chart, what to do</td>
    <td width="50%"><picture>
      <source media="(prefers-color-scheme: dark)" srcset="../images/data-dark.png">
      <img src="../images/data.png" alt="Data on Coverage: every dataset's rows per month, with flagged months marked">
    </picture><br><b>Data</b>: from source to the metrics it feeds</td>
  </tr>
  <tr>
    <td><picture>
      <source media="(prefers-color-scheme: dark)" srcset="../images/brain-dark.png">
      <img src="../images/brain.png" alt="Brain: a map of metrics, datasets, terms, memories and answers">
    </picture><br><b>Brain</b>: a map of what Lyst knows</td>
    <td><img src="../images/quality-review.png" alt="Data quality review with Lyst proposing a fix and a person deciding"><br><b>Data quality review</b>: Lyst proposes, a person decides</td>
  </tr>
</table>

## About this wiki

This wiki is written from the code and documents in the repository, and claims nothing beyond the
[capability matrix](https://github.com/MoRohn/lyst/blob/main/docs/CAPABILITY_MATRIX.md). Its source lives in
[`docs/wiki/`](https://github.com/MoRohn/lyst/tree/main/docs/wiki); a change merged there is published here by the
`Wiki` workflow.
