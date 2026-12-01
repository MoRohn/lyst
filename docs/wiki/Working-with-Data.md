# Working with data

Lyst answers only from data it has looked at and definitions a person approved. This page covers how data gets in,
how Lyst understands it, and how it stays trustworthy.

## Adding data

**Add data** uploads files and shows what it found **before anything loads**: each table's rows and range, whether a
total row adds up, and a preview. Macros, embedded objects and formulas are reported, never run.

| Format | What Lyst reads |
|---|---|
| Excel | Every table on every sheet; titles and footnotes kept apart; merged and two-row headers; units and scale read from headers; formula columns reported as derived; total rows removed and checked against the rows; hidden sheets and rows |
| CSV, TSV, JSON/NDJSON, Parquet | Records and tables, with encoding and delimiter detection for CSV |
| Word, PowerPoint | Tables, slide tables and speaker notes |
| HTML, Markdown | Tables |
| PDF | Text |

Tables become dataset versions with a source hash; text becomes cited knowledge, linked in lineage. Legacy Office
files, password-protected files and images (there is no OCR) are refused in plain words.

<table><tr>
<td width="50%"><img src="../images/upload-review.png" alt="Add data: two tables found, a total row that does not add up called out, Load it or Discard"><br><b>A look before loading</b></td>
<td width="50%"><img src="../images/source-health.png" alt="A degraded source's dialog: the action, the cause, failures and retries, and the table it feeds"><br><b>A degraded source</b>: the action, the cause and what it feeds</td>
</tr></table>

## Connectors

A connector gives Lyst isolated, least-privilege, **read-only** access to a source system. Connections belong to a
workspace, are tested before they are saved, and keep their secrets in the credential service, never in
configuration.

| Kind | Reads | Incremental |
|---|---|---|
| `postgres` | Tables and views in the listed schemas, every transaction `READ ONLY` | Yes, by a cursor column |
| `sqlite` | Tables and views of a SQLite file, opened read-only | Yes, by a cursor column |
| `rest` | A JSON list endpoint with page or cursor pagination, GET and https only, hosts allow-listed | Yes, with a `since` parameter |
| `http_file` | One CSV, TSV, Parquet or JSON file at a URL | Yes, by cursor column |
| `files` | CSV, TSV and Parquet files in one directory under the import root | No |

Every sync is a new dataset version with a hash, so earlier states stay reproducible. Failures are classified (auth,
permission, rate limit, timeout, network, source, not found, schema, config) with one sentence saying what to do;
transient ones retry with backoff that honours `Retry-After`. Each connection shows a health chip and the one thing
to do. **Drafts from an API description**: given an OpenAPI document, Lyst drafts a connection per list endpoint,
dry-tests it without loading data, and connects only after **another admin** approves.

MySQL, SQL Server, warehouses, GraphQL and SaaS-specific adapters are planned, not built. Details:
[docs/CONNECTORS.md](https://github.com/MoRohn/lyst/blob/main/docs/CONNECTORS.md).

## How Lyst understands a dataset

Every version is **profiled on arrival**: grain, keys, duplicates at the grain, column meaning, robust outliers,
missingness, time-series gaps and freshness, ranked by what to check first. Across datasets Lyst finds foreign-key
candidates, shared dimensions, inconsistent definitions and overlapping sources reconciled by totals, and records
them in the knowledge graph. Datasets carry a chip (**Trusted**, **N to fix**, **Contract broken**), their
sensitivity in words, and a **Source of truth** mark.

**Recognising the business.** Lyst studies metadata only (dataset and column names, catalog types, document titles;
never rows), recognises business areas from fourteen industry packages (finance and FP&A, sales, marketing,
procurement, workforce, manufacturing, customer service, product, logistics, IT operations, healthcare operations,
professional services, financial services and small business), and suggests metrics, terms, privacy limits and
starter questions that become official only when an admin accepts them.

## Approved definitions

Metrics are versioned (simple, ratio or filtered) with an owner, grain and currency, plus a glossary. Deprecation
names a replacement that requests and terms follow. A **semantic audit** finds duplicates, conflicting sources,
ambiguous synonyms, dangling terms and stale definitions. Each metric shows **where its number comes from**: the
definition, compiled SQL, source and origin, contract, quality and everything downstream.

<table><tr>
<td width="50%"><img src="../images/dataset-contract.png" alt="The contract Lyst drafted for a dataset"><br><b>Contract</b>: drafted from the data</td>
<td width="50%"><img src="../images/metric-lineage.png" alt="A metric definition: how it is calculated, where the number comes from, versions"><br><b>Definition</b>: where the number comes from</td>
</tr></table>

## Contracts and lineage

Lyst drafts a **data contract** from the data and checks it on every refresh. A breaking change names the metrics,
dashboards and analyses it affects and raises one inbox finding. A column that changes type on an incremental sync
triggers a full reload, so a version never mixes types.

## Data quality review

Flagged rows (duplicates, empty cells, stray negatives, one label spelled two ways, blank labels) sit in one table
to mark **Valid**, **Fix** or **Exclude**. **Let Lyst resolve** proposes fixes from the data itself, such as an
identity the other rows satisfy, each with a reason and a confidence. Approved fixes become a new dataset version with
**Undo**. "Is our data clean?" checks every dataset you can read, worst first.

<p align="center"><img src="../images/quality-review.png" alt="Quality view with Lyst suggesting a value at high confidence and Valid, Fix and Exclude" width="85%"></p>

## Derived datasets

A derived dataset is a governed `SELECT`, **run and checked before it is saved**: non-empty, keys unique, joins do not
multiply rows, totals reconcile. It can be designed from a sentence when a model is configured, runs incrementally
by column, keeps versioned runs and lineage, and reruns when an input changes.

## Your own SQL and Python

The **workbench** (Data › More › SQL, with a Python tab) runs guarded SQL and sandboxed Python on data already
filtered by your permissions, with no network and no access to Lyst's keys. Every run is recorded with its
environment so it can be reproduced, and a result can be saved as a derived dataset with lineage. The SQL guard
parses each statement with SQLGlot and allows one read-only statement, with column and row policies applied. See
[Security and governance](Security-and-Governance.md).

## Versions are kept

Every dataset version's table is kept, so any stored answer can be re-run on the exact data it used. Disk grows with
each sync; this is a deliberate decision recorded in
[docs/GAPS.md](https://github.com/MoRohn/lyst/blob/main/docs/GAPS.md) (O4).

**Next:** [Exploring and labeling data](Exploring-and-Labeling-Data.md)
