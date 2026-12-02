# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Explore a fresh, messy dataset and suggest labels for it, with the Python that reproduces every number.

"Explore the support_tickets dataset", "Do an EDA of tickets" and "How should I clean tickets?" ask for a first
look at data nobody has described yet. "Suggest labels for the tickets", "Cluster the messages into topics" and
"Write labeling functions for tickets" ask Lyst to start the annotation of unlabeled data. Lyst reads the dataset
as the asker through the SQL guard and runs ``eda_kit`` on it:

* **Explore**: each column read as a person would (numbers and dates written as text, yes/no flags, placeholders that
  mean missing), how full it is, its values and range, the problems (spellings of one value, mixed date formats,
  extreme values, duplicate and near-duplicate rows, empty and constant columns) with a fix for each, the strongest
  relationships between columns, and a cleaning plan.
* **Label**: on the cleaned data, free text is grouped by topic (TF-IDF and k-means, k by silhouette) and each group
  named from its distinctive words; those words become keyword labeling functions whose votes give every row a weak
  label (weak supervision); the rows a person should label first (functions disagree, or the row sits between two
  groups) and a seed set of typical rows per label follow, with coverage, overlap and conflict for each function. A
  table without text is grouped on its numbers and categories, each group described by what sets it apart, with
  unusual rows flagged.

Every answer carries the Python (``supporting.code``) that reproduces it with pandas and NumPy only: the same
``eda_kit`` functions, the cleaning plan and labeling functions as editable literals, ready to paste into a notebook or
download as a ``.py`` script or ``.ipynb`` notebook. Lyst suggests; it does not relabel or change the dataset (fixes go
through the data quality review, where each is approved and can be undone).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd

from ..semantic import _q
from . import annotations as ann
from . import brief as brief_mod
from . import eda_kit as kit
from . import pycode
from .registry import REGISTRY, Context, capability

EXPLORE = re.compile(
    r"\b(explor(e|ing|ation|atory)|eda|first look|get to know|getting to know|what('?s| is) in (the |this |my |our )?"
    r"[\w ]{0,40}?(data|dataset|table|file)|summari[sz]e (the |this |my |our )?[\w ]{0,40}?(data|dataset|table)|"
    r"(clean(ing)?|tidy) (code|plan|script|steps)|how (should|do|can|would) (i|we) clean|"
    r"clean (up )?(the |this |my |our )?[\w ]{0,40}?(data|dataset|table|file)\b(?! (is|are) )|"
    r"(python|pandas|notebook|jupyter) (code )?(to|for) (explore|profile|clean|look at))", re.I)
LABEL = re.compile(
    r"\b((suggest|propose|draft|design|create|build|find|generate)\w* (a |the |some )?(labels?|label (set|schema|taxonomy)|"
    r"taxonomy|categories|topics|classes|annotation schema)|label(l?ing)? (schema|taxonomy|set|functions?)|"
    r"(auto|pseudo|weak)[- ]?(label\w*|supervision)|"
    r"(label|annotate|tag|categori[sz]e|classify) (the |this |these |my |our |each |every )?[\w ]{0,40}?"
    r"(data|dataset|rows|records|tickets|messages|texts?|reviews|comments|items|examples|responses|emails|notes)|"
    r"cluster(ing)? (the |this |these |my |our )[\w ]{0,40}?(data|dataset|rows|records|tickets|messages|texts?|reviews|"
    r"comments|items|examples|responses|emails|notes|customers|users)\b|"
    r"(cluster|group)\w* [\w ]{0,60}?into (groups|topics|clusters|segments|categories|themes)|"
    r"topics? (in|of) (the |this |my |our )[\w ]{0,40}?(data|dataset|tickets|messages|texts?|reviews|comments|"
    r"responses|emails|notes)\b|unlabell?ed)", re.I)
# "Give me an executive summary of the data, with any highlights or graphical info" / "Chart the sales data" asks for a
# computed overview of a dataset with its charts, never a reply about what Lyst can do
_DATA = r"(the |this |my |our |that |these )?[\w ]{0,40}?(data|dataset|datasets|table|file|spreadsheet|csv|sheet)\b"
SUMMARY = re.compile(
    r"\b((executive |exec |high[- ]level |quick |short |brief |overall |key )?(summary|overview|highlights|snapshot|"
    r"key (facts|stats|statistics|numbers|points|takeaways)|takeaways|insights) (of|for|from|on|about|in) " + _DATA + "|"
    r"(summari[sz]e|overview|describe) " + _DATA + "|"
    r"(chart|graph|plot|visuali[sz]e|graphs? of|charts? of|plots? of|visuals? (of|for)) " + _DATA + ")", re.I)
# "What is the data about?" / "What does this dataset contain?" asks what the data holds: Lyst reads it and says so
ABOUT = re.compile(
    r"\b(what('?s| is| are)|tell me|describe|explain)\b[\w ,']{0,40}?\b(data|dataset|datasets|table|file|columns|fields)\b"
    r"[\w ,']{0,20}?\b(about|represent|represents|mean|means|cover|covers|look like|describe|describes)\b|"
    r"\bwhat (kind|type|sort)s? of (data|information|records|rows)\b|"
    r"\bwhat (does|do|is) (the |this |my |our |that |these )?[\w ]{0,40}?(data|dataset|table|file)s? "
    r"(show|shows|contain|contains|hold|holds|say|says|tell|tells|represent|cover|track|record|measure)\b|"
    r"\b(anything|something) (interesting|unusual|notable|worth knowing) (in|about) " + _DATA + "|"
    r"\b(patterns|trends|insights|highlights) (in|from|of) " + _DATA, re.I)
_NOT_OURS = re.compile(r"\b(is|are) (the |our |my )?[\w ]{0,30}(data|dataset)s? clean\b|\bclean\?", re.I)
MAX_ROWS = 50_000
REVIEW_LISTED = 25
SEED_LISTED = 40
SAMPLE_LISTED = 30
ROWS_SHOWN = 10  # rows of the table itself shown in the answer, picked evenly from first to last


def asks(text: str) -> str | None:
    """"label" when the question asks to start labeling, "summary" for an overview with highlights and charts, "explore"
    for a first look or cleaning plan, else None."""
    t = text or ""
    if ann.asks_for_audit(t) or brief_mod.ELSEWHERE.search(t) or _NOT_OURS.search(t):
        return None  # a label audit, a question about documents, or "is our data clean?" (the quality review)
    if LABEL.search(t):
        return "label"
    if SUMMARY.search(t) or ABOUT.search(t):
        return "summary"
    if EXPLORE.search(t):
        return "explore"
    return None


def about_data(text: str, names: list[str]) -> bool:
    """Whether a request that asked for no metric is about the data itself: it says data, dataset, table or columns, or
    names a dataset. Such a request is answered by reading the data (a summary), never by a reply that computed nothing."""
    t = (text or "").lower()
    if not t or brief_mod.ELSEWHERE.search(t) or _NOT_OURS.search(t):
        return False
    if re.search(r"\b(data|dataset|datasets|table|tables|columns|rows|records|spreadsheet|csv)\b", t):
        return True
    return any(re.search(rf"\b({re.escape(n.lower())}|{re.escape(n.lower().replace('_', ' '))})\b", t) for n in names if n)


def pick(datasets: list[dict[str, Any]], question: str, mode: str,
         attached: list[str] | None = None) -> dict[str, Any] | None:
    """The dataset the question names (name, name with spaces, or title), else the one attached to the question (Home's
    composer), else the only one, else, for labeling, the only one with free text."""
    q = question.lower()

    def named(d: dict[str, Any]) -> bool:
        n = d["name"].lower()
        return bool(re.search(rf"\b({re.escape(n)}|{re.escape(n.replace('_', ' '))})\b", q)
                    or (d.get("title") and d["title"].lower() in q))

    hits = [d for d in datasets if named(d)]
    if hits:
        return max(hits, key=lambda d: len(d["name"]))
    for name in attached or []:  # attached with the question: the person means this one
        if found := next((d for d in datasets if d["name"] == name), None):
            return found
    if len(datasets) == 1:
        return datasets[0]
    if mode == "summary" and datasets:  # "the data" with several: the one added or refreshed last, named in the answer
        return max(datasets, key=lambda d: str(d.get("refreshed_at") or ""))
    if mode == "label":
        texty = [d for d in datasets if any(c.get("name", "").lower() in ann._TEXT for c in d.get("columns", []))]
        if len(texty) == 1:
            return texty[0]
    return None


def understanding(text: str, mode: str, dataset: str | None, datasets: list[str], *, latest: bool = False) -> dict[str, Any]:
    return {**brief_mod.understanding(text), "intent": "explore", "mode": mode, "dataset": dataset,
            "candidates": datasets, "latest": latest}


def picked_latest(datasets: list[dict[str, Any]], question: str, mode: str, picked: dict[str, Any] | None,
                  attached: list[str] | None = None) -> bool:
    """Whether a summary's dataset was chosen as the latest of several rather than named or attached."""
    return bool(picked) and mode == "summary" and len(datasets) > 1 \
        and pick(datasets, question, "explore", attached) is None


def _typed(df: pd.DataFrame, types: dict[str, str]) -> pd.DataFrame:
    """Rows as Lyst stores them: dates as datetimes, numbers as numbers, so a typed column is not read as text."""
    for c in df.columns:
        t = (types.get(c) or "").upper()
        if t.startswith(("DATE", "TIMESTAMP")):
            df[c] = pd.to_datetime(df[c], errors="coerce")
        elif t.startswith(("BIGINT", "INT", "SMALLINT", "TINYINT", "HUGEINT", "UBIGINT", "UINTEGER", "DOUBLE", "FLOAT",
                           "REAL", "DECIMAL", "NUMERIC")):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        elif t.startswith("BOOL"):
            df[c] = df[c].map(lambda v: None if v is None else bool(v))
    return df


def text_column(prof: dict[str, Any], question: str) -> str | None:
    """The free-text column to label: the one the question names, else the wordiest."""
    texts = [c for c in prof["columns"] if c["kind"] == "text"]
    q = question.lower()
    named = [c for c in texts if re.search(rf"\b{re.escape(str(c['column']).lower())}\b", q)]
    if named:
        return named[0]["column"]
    return max(texts, key=lambda c: c.get("mean_words", 0))["column"] if texts else None


@capability(REGISTRY, "explore_dataset", agent="data_scientist", phase="investigate", permission="data.query",
            description="Explore a messy dataset (column kinds, missing values, spellings, formats, outliers, duplicates, "
                        "relationships, a cleaning plan) and, when asked, suggest labels: topic clusters, keyword "
                        "labeling functions with weak labels, rows to label first; with the Python that reproduces it.")
def explore_dataset(ctx: Context, args: dict[str, Any]) -> dict[str, Any]:
    u = ctx.outputs["understand"]
    s = ctx.services
    meta = {d["name"]: d for d in ann.metadata(ctx)}
    d = meta.get(u.get("dataset") or "")
    if d is None:
        return {"empty": True, "datasets": sorted(meta)}
    from .engine import _evidence  # noqa: PLC0415

    cols = [c["name"] for c in d.get("columns", [])]
    if not cols:
        return {"empty": True, "datasets": sorted(meta)}
    total = s.data.query(ctx.actor, ctx.workspace_id, f"SELECT count(*) AS n FROM {_q(d['name'])}", task_id=ctx.task_id)
    n_total = int(total.rows[0][0])
    sql = f"SELECT {', '.join(_q(c) for c in cols)} FROM {_q(d['name'])} LIMIT {MAX_ROWS}"
    r = s.data.query(ctx.actor, ctx.workspace_id, sql, task_id=ctx.task_id, max_rows=MAX_ROWS)
    evidence = [_evidence(total, f"{d['name']}: row count"), _evidence(r, f"{d['name']}: every column, every row read")]
    df = _typed(pd.DataFrame(r.rows, columns=cols), {c["name"]: c.get("type") for c in d.get("columns", [])})
    prof = kit.profile(df)
    audit, shape_line = kit.audit(df)
    top_col = audit.columns[-1]
    audit_rows = [[str(name), str(r["dtype"]), int(r["nulls"]), float(r["null_pct"]), int(r["unique"]),
                   None if kit.is_missing(r["sample"]) else str(r["sample"])[:80],
                   ", ".join(str(v) for v in r[top_col])[:200]] for name, r in audit.iterrows()]
    out: dict[str, Any] = {"dataset": d["name"], "title": d.get("title") or d["name"], "rows_total": n_total,
                           "rows_read": len(df), "profile": prof,
                           "audit": {"line": shape_line, "top": top_col, "rows": audit_rows}, "evidence": evidence, "mode": u.get("mode", "explore"),
                           "types": {c["name"]: c.get("type") for c in d.get("columns", [])}}
    try:
        full = s.data.catalog(ctx.actor, ctx.workspace_id)
        ver = next((x for x in full if x["name"] == d["name"]), {})
        out["version"] = ver.get("version")
        out["hidden"] = max(0, len(ver.get("schema") or []) - len(cols))
    except Exception:  # noqa: BLE001 - the version is a label on the code, not needed for the analysis
        out["version"], out["hidden"] = None, 0
    out["sample"] = sample_rows(cols, r.rows, n_total)
    if out["mode"] != "label":
        out["visuals"] = visuals(df, prof, out["title"])
        if out["mode"] == "summary":
            out["ranked"] = ranked(df, prof, u["question"])
        return out
    cleaned = kit.clean(df, prof["plan"])
    out["rows_cleaned"] = len(cleaned)
    tcol = text_column(prof, u["question"])
    ids = [c["column"] for c in prof["columns"] if c["kind"] == "id" and c["column"] in cleaned]
    out["id_column"] = ids[0] if ids else None
    try:
        if tcol:
            lab = kit.label_text(cleaned[tcol])
            out["method"], out["text_column"] = "text", tcol
        else:
            lab = kit.label_rows(cleaned.drop(columns=ids))
            out["method"], out["text_column"] = "rows", None
    except ValueError as exc:
        out["label_error"] = str(exc)
        return out
    rows = lab["rows"]
    show = cleaned.reset_index(drop=True)

    def who(i: int) -> str:
        return str(show.iloc[i][out["id_column"]]) if out["id_column"] else f"row {i + 1}"

    def what(i: int) -> str:
        if tcol:
            return str(show.iloc[i][tcol])[:160]
        return ", ".join(f"{c}={show.iloc[i][c]}" for c in show.columns if c not in ids)[:160]

    out["labels"] = {
        "k": lab["k"], "k_scores": {int(k): float(v) for k, v in (lab.get("k_scores") or {}).items()},
        "silhouette": lab["silhouette"], "groups": lab["groups"], "fit_rows": lab["fit_rows"],
        "lfs": lab.get("lfs") or {},
        "lf_summary": lab["lf_summary"].to_dict("records") if isinstance(lab.get("lf_summary"), pd.DataFrame) else [],
        "sources": rows["source"].value_counts().to_dict() if "source" in rows else {},
        "confidence": rows["confidence"].value_counts().to_dict(),
        "counts": rows["label"].value_counts().to_dict(), "unusual": lab.get("unusual"),
        "review_total": len(lab["review"]),
        "review": [{"row": who(i), "text": what(i), "suggested": rows.iloc[i]["label"], "cluster": rows.iloc[i]["cluster"],
                    "why": _why(rows.iloc[i]), "margin": float(rows.iloc[i]["margin"])} for i in lab["review"][:REVIEW_LISTED]],
        "seed": [{"row": who(i), "text": what(i), "label": rows.iloc[i]["cluster"]} for i in lab["seed"][:SEED_LISTED]],
        "sample": [{"row": who(i), "text": what(i), "label": rows.iloc[i]["label"], "confidence": rows.iloc[i]["confidence"]}
                   for i in range(min(SAMPLE_LISTED, len(rows)))],
    }
    if not tcol:  # a table's groups name rows by id, not by text
        for g in out["labels"]["groups"]:
            g["examples"] = [who(int(i)) for i in g["examples"]]
    return out


def _cell(v: Any) -> Any:
    """A value as the table holds it, kept readable in an answer: numbers and flags as they are, the rest as text
    (a long text cut at 120 characters)."""
    if v is None or isinstance(v, bool | int):
        return v
    if isinstance(v, float):
        return v if np.isfinite(v) else None
    text = str(v)
    return text if len(text) <= 120 else text[:119] + "…"


def sample_rows(cols: list[str], rows: list, total: int) -> dict[str, Any]:
    """A few of the table's own rows, as stored, spread evenly from the first row read to the last (so a sorted table
    shows its range, not only its start); each keeps its row number."""
    n = len(rows)
    picks = sorted({round(i * (n - 1) / (ROWS_SHOWN - 1)) for i in range(ROWS_SHOWN)}) if n > ROWS_SHOWN else list(range(n))
    return {"columns": ["#", *cols], "rows": [[i + 1, *(_cell(v) for v in rows[i])] for i in picks], "total": total,
            "read": n}


def _why(r: pd.Series) -> str:
    if r.get("unusual"):
        return f"unusual {r.get('unusual_in')}"
    if r.get("conflict") and r.get("vote") is None:
        return "keyword rules tie"
    if isinstance(r.get("vote"), str) and r["vote"] != r["cluster"]:
        return "keywords and topic disagree"
    if r.get("conflict"):
        return "keyword rules disagree"
    return "between two groups"


def _pct(v: float | None) -> str:
    return "n/a" if v is None else f"{v:.0%}"


def _num(v: float | None) -> str:
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "n/a"
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.4g}"


def _separation(s: float | None) -> str:
    if s is None:
        return "not measured"
    if s >= 0.5:
        return "well separated"
    if s >= 0.25:
        return "reasonably separated"
    if s >= 0.1:
        return "loosely separated; read the examples before trusting the names"
    return "barely separated; treat the groups as a starting point only"


def result(ctx: Context) -> dict[str, Any]:
    o = ctx.outputs
    u, e = o["understand"], o["explore"]
    mode = u.get("mode", "explore")
    if e.get("empty"):
        names = ", ".join(e.get("datasets") or []) or "none yet"
        verb = {"label": "suggest labels for", "summary": "summarize"}.get(mode, "explore")
        answer = f"Which dataset should Lyst {verb}? Name one: {names}."
        out = brief_mod._shape(u["question"], u, answer, [], [], [], [], [], [], {}, status="needs_input")
        out["mode"] = "explore"
        return out
    p, ds, name = e["profile"], e["dataset"], e["title"]
    issues = p["issues"]
    findings, actions, implications = [], [], []
    tables, charts = [], []
    latest_note: list[str] = []
    kinds: dict[str, int] = {}
    for c in p["columns"]:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    shape = (f"{name}: {e['rows_total']:,} rows and {len(p['columns'])} columns "
             f"({', '.join(f'{v} {k}' for k, v in sorted(kinds.items(), key=lambda kv: -kv[1]))})")
    fixable = [i for i in issues if i["issue"] not in ("missing values", "extreme values", "implausible dates")]
    if issues:
        top = "; ".join(f"{i['column']}: {i['issue']} ({i['rows']:,})" for i in issues[:3])
        explore_line = f"{shape}. Lyst found {len(issues)} thing{'s' if len(issues) != 1 else ''} to clean or check, most rows first: {top}."
    else:
        explore_line = f"{shape}. Lyst found nothing to clean: every column reads as one kind, with no duplicates."

    # --- exploration: columns, issues, numbers, relationships
    for c in p["columns"]:
        line = f"{c['column']} ({c['kind']}): {1 - c['missing_share']:.0%} filled, {c['distinct']:,} distinct"
        if c["kind"] == "number":
            line += (f"; {_num(c['min'])} to {_num(c['max'])}, median {_num(c['median'])}"
                     + (f", {c['unusual']:,} unusual" if c.get("unusual") else ""))
        elif c["kind"] == "date":
            line += f"; {c['first'][:10]} to {c['last'][:10]}"
        elif c["kind"] in ("category", "boolean") and c["top"]:
            if c.get("variants"):
                line += f" ({c['variants']} value{'s' if c['variants'] != 1 else ''} spelled several ways)"
            line += "; mostly " + ", ".join(f"{v} ({k:,})" for v, k in c["top"][:3])
        elif c["kind"] == "text":
            line += f"; about {c.get('mean_words', 0):.0f} words each"
        findings.append(line + ".")
    for rel in p["relationships"][:3]:
        findings.append(f"{rel['a']} and {rel['b']} move together ({rel['measure']} {rel['value']:.2f} over "
                        f"{rel['rows']:,} rows).")
    if au := e.get("audit"):  # the one-glance audit first: dtype, nulls, null %, distinct, a sample and the top values
        findings.insert(0, au["line"] + ("" if e.get("rows_read", 0) >= e["rows_total"] else
                                         f" (first {e['rows_read']:,} of {e['rows_total']:,} rows)") + ".")
        tables.append({"title": f"Column audit · {au['line']}",
                       "columns": ["column", "dtype", "nulls", "null_pct", "unique", "sample", au["top"]],
                       "rows": au["rows"]})
    if (sm := e.get("sample")) and sm["rows"] and mode != "label":
        # the table itself, a few rows of it, under the finding: what the summary describes, as it is stored
        shown = len(sm["rows"])
        how = "every row" if shown >= e["rows_total"] else f"{shown} of {e['rows_total']:,} rows, spread evenly"
        tables.insert(0 if mode == "summary" else len(tables), {"title": f"A sample of {name} · {how}", "columns": sm["columns"], "rows": sm["rows"],
                          "inline": True, "raw": True})
    tables.append({"title": "Columns", "columns": ["column", "kind", "stored as", "filled", "distinct", "values"],
                   "rows": [[c["column"], c["kind"], e["types"].get(c["column"]) or c["stored_as"],
                             round(1 - c["missing_share"], 4), c["distinct"], _values(c)] for c in p["columns"]]})
    if issues:
        tables.append({"title": "What to clean or check", "columns": ["column", "issue", "rows", "detail", "fix"],
                       "rows": [[i["column"], i["issue"], i["rows"], i["detail"], i["fix"]] for i in issues]})
    nums = [c for c in p["columns"] if c["kind"] == "number"]
    if nums:
        tables.append({"title": "Numbers", "columns": ["column", "min", "median", "mean", "max", "skew", "unusual", "extreme"],
                       "rows": [[c["column"], c["min"], c["median"], round(c["mean"], 4), c["max"], round(c["skew"], 3),
                                 c["unusual"], c["extreme"]] for c in nums]})
    if p["relationships"]:
        tables.append({"title": "Relationships", "columns": ["column", "with", "measure", "value", "rows"],
                       "rows": [[r["a"], r["b"], r["measure"], r["value"], r["rows"]] for r in p["relationships"][:15]]})
    if any(c["missing_share"] > 0 for c in p["columns"]):
        filled = sorted(p["columns"], key=lambda c: 1 - c["missing_share"])
        charts.append({"type": "bar", "title": f"How full each column of {name} is",
                       "x": [c["column"] for c in filled], "y": [round(1 - c["missing_share"], 4) for c in filled],
                       "format": "percent"})
    if fixable:
        actions.append(f"Apply the cleaning plan ({len(fixable)} fix{'es' if len(fixable) != 1 else ''}): the clean() step in "
                       "the Python below, or the quality review of " + ds + " to fix it in Lyst with approval and undo.")
    if any(i["issue"] == "extreme values" for i in issues):
        cols = sorted({i["column"] for i in issues if i["issue"] == "extreme values"})
        actions.append(f"Check the extreme values in {', '.join(cols)} with the data owner before modelling; clean() keeps them.")
    if any(i["issue"] == "dates in several formats" and "day-first" in i["detail"] for i in issues):
        actions.append("Confirm whether dates like 03/04/2026 are day-first or month-first; they were read month-first.")
    if e.get("rows_read", 0) < e["rows_total"]:
        implications.append(f"Lyst read the first {e['rows_read']:,} of {e['rows_total']:,} rows; the Python runs on all of them.")

    label = e.get("labels")
    if mode == "label" and e.get("label_error"):
        answer = (f"Lyst could not suggest labels for {name}: {e['label_error']}. " + explore_line)
    elif mode == "label" and label:
        groups = label["groups"]
        lead = ", ".join(f"\"{g['label']}\" ({g['share']:.0%})" for g in sorted(groups, key=lambda g: -g["rows"])[:4])
        what_ = f"the {e['text_column']} text" if e["method"] == "text" else "its numbers and categories"
        answer = (f"Lyst suggests {label['k']} labels for the {e['rows_cleaned']:,} cleaned rows of {name}, grouped on "
                  f"{what_}: {lead}{', and more' if len(groups) > 4 else ''}. ")
        if e["method"] == "text":
            covered = label["sources"].get("keywords", 0) / max(e["rows_cleaned"], 1)
            answer += (f"Keyword labeling functions label {covered:.0%} of rows; the topic fills in the rest. ")
        elif label.get("unusual"):
            answer += f"{label['unusual']:,} rows are unusual on at least one number and are labeled \"unusual\". "
        answer += (f"{label['review_total']:,} rows need a person first (table below), and a seed set of "
                   f"{len(label['seed']):,} typical rows confirms the schema. The groups are "
                   f"{_separation(label['silhouette']).split(';')[0]} (silhouette {label['silhouette'] or 0:.2f}).")
        findings = _label_findings(e, label) + findings
        tables = _label_tables(e, label) + tables
        charts = [{"type": "bar", "title": f"Suggested labels in {name}", "x": [g["label"] for g in groups],
                   "y": [g["rows"] for g in groups], "format": "number"}] + charts
        if label["k_scores"]:
            charts.append({"type": "bar", "title": "How many labels: separation (silhouette) for each number of groups",
                           "x": [str(k) for k in label["k_scores"]], "y": [round(v, 4) for v in label["k_scores"].values()],
                           "format": "number"})
        actions = [f"Hand-label the {len(label['seed'])} seed rows and rename each suggested label to what it means; "
                   "merge or split labels where the examples say so.",
                   f"Label the {label['review_total']:,} rows to review next, hardest first: they are where the rules "
                   "and the topics disagree."] + actions
        if e["method"] == "text":
            weak = [f for f in label["lf_summary"] if f["conflict"] > 0.15]
            if weak:
                actions.append(f"Tighten the keyword rules that clash most ({', '.join(f['function'][3:] for f in weak[:2])}): "
                               "edit LFS in the Python and re-run the vote.")
        implications.insert(0, "These are suggestions to start annotation, not ground truth: a person confirms the "
                               "schema, then the weak labels can train a first model or speed up review.")
    elif mode == "summary":
        about, highlights = summary_lines(e, name)
        answer = " ".join([about] + highlights[:2])
        findings = [*highlights, *findings]
        if rk := e.get("ranked"):  # the question named a number and a category: its answer leads
            lead = ranked_line(rk)
            answer = f"{lead} {about}"
            findings = [lead, *findings]
            tables.insert(0, {"title": f"{rk['measure'].capitalize()} by {rk['by']} in {name}", "columns": [rk["by"], rk["measure"], "share"],
                              "rows": rk["rows"][:50]})
            charts.insert(0, {"type": "bar", "title": f"{rk['measure'].capitalize()} by {rk['by']} in {name}",
                              "x": [r[0] for r in rk["rows"][:TOP_BARS]], "y": [r[1] for r in rk["rows"][:TOP_BARS]],
                              "format": "number", "lead": True})
        if u.get("latest"):
            others = [c for c in u.get("candidates") or [] if c != ds]
            latest_note.append(f"No dataset was named, so Lyst assumed {name}, the one added or refreshed most recently; "
                               f"ask about {_join(others, 4)} by name for theirs.")
    else:
        answer = explore_line
    lead_charts = [c for c in charts if c.get("lead")]
    charts = [*({k: v for k, v in c.items() if k != "lead"} for c in lead_charts), *(e.get("visuals") or []),
              *(c for c in charts if not c.get("lead"))]
    checks = [{"name": "numbers_backed", "passed": True, "severity": "error",
               "detail": f"every figure comes from the recorded queries of {ds}"},
              {"name": "rows_read", "passed": e.get("rows_read", 0) >= e["rows_total"], "severity": "warning",
               "detail": f"{e.get('rows_read', 0):,} of {e['rows_total']:,} rows read"},
              {"name": "duplicates", "passed": not p["duplicates"] or (mode == "label" and bool(label)),
               "severity": "warning", "detail": f"{p['duplicates']:,} duplicate rows"
               + (" dropped before labeling" if mode == "label" and label and p["duplicates"] else "")}]
    if e.get("hidden"):
        checks.append({"name": "columns_visible", "passed": False, "severity": "warning",
                       "detail": f"{e['hidden']} column(s) left out: not visible with your access"})
    if mode == "label" and label:
        checks.append({"name": "groups_separate", "passed": (label["silhouette"] or 0) >= 0.1, "severity": "warning",
                       "detail": f"silhouette {label['silhouette'] or 0:.3f} over {label['fit_rows']:,} rows"})
        smallest = min((g["share"] for g in label["groups"]), default=0)
        checks.append({"name": "labels_balanced", "passed": smallest >= 0.02, "severity": "warning",
                       "detail": f"smallest suggested label holds {smallest:.1%} of rows"})
        if e["method"] == "text" and label["lf_summary"]:
            conflict = max(f["conflict"] for f in label["lf_summary"])
            checks.append({"name": "rules_agree", "passed": conflict <= 0.25, "severity": "warning",
                           "detail": f"most-clashing keyword rule conflicts on {conflict:.0%} of rows"})
    assumptions = [f"Columns are read as a person would: numbers and dates written as text, yes/no flags and placeholders "
                   f"({', '.join(repr(x) for x in sorted(kit.MISSING_TOKENS - {''})[:6])} …) that mean missing.",
                   "Unusual means beyond 1.5 interquartile ranges from the quartiles, extreme beyond 3 (Tukey's fences); "
                   "nothing is dropped for being unusual.",
                   "Lyst suggests; it does not change the dataset. Fixes in Lyst go through the data quality review."]
    assumptions = latest_note + assumptions
    if mode == "label" and label:
        assumptions.append("Labels come from seeded k-means (k chosen by silhouette from 2 to 8) on "
                           + ("TF-IDF of the words" if e["method"] == "text" else "standardised numbers and one-hot categories")
                           + ", so the same data gives the same labels; names are the most distinctive words, for a person to rename.")
    code = pycode.explore_script(e, u["question"], ctx.workspace_id)
    out = brief_mod._shape(u["question"], u, answer, findings, implications, actions, tables, charts, checks,
                           {"evidence": e["evidence"]}, status="complete", assumptions=assumptions)
    out["mode"] = "explore"
    sup = out["supporting"]
    sup["plan"] = [{"capability": "explore_dataset", "agent": "data_scientist"}]
    sup["workflow"]["strategy"] = "explore"
    sup["brief"] = None
    sup["sources"] = [{"dataset": ds, "version": e.get("version"), "rows": e["rows_total"]}]
    sup["code"] = code
    sup["reproduce"] = ("Run the Python under Code (or download it as a script or notebook): it applies the same "
                        "functions to your copy of the data.")
    if mode == "summary":
        sup["charts_inline"] = 4  # asked for highlights and graphical info: the charts lead, not one under the details
    sup["explore"] = {"mode": mode, "issues": len(issues), "duplicates": p["duplicates"],
                      "labels": None if not label else {"k": label["k"], "silhouette": label["silhouette"],
                                                         "review": label["review_total"]},
                      "generated_at": datetime.now(UTC).isoformat(timespec="seconds")}
    return out


VISUAL_CATEGORIES = 2  # category columns charted by their most common values
VISUAL_NUMBERS = 2  # number columns charted as a distribution
TOP_BARS = 8


def visuals(df: pd.DataFrame, prof: dict[str, Any], name: str) -> list[dict[str, Any]]:
    """Charts that show what a dataset holds, from every row read: rows over time for its date column, the most
    common values of its main categories, and how its main numbers are spread."""
    out: list[dict[str, Any]] = []
    cols = {c["column"]: c for c in prof["columns"]}
    dates = [c for c in cols.values() if c["kind"] == "date"]
    if dates:
        col = dates[0]["column"]
        d = kit.read_column(df[col])["parsed"].dropna()
        if len(d):
            span = (d.max() - d.min()).days
            freq, fmt, word = ("MS", "%Y-%m", "month") if span > 92 else ("D", "%Y-%m-%d", "day")
            per = pd.Series(1, index=pd.DatetimeIndex(d)).resample(freq).sum()
            if len(per) >= 2:
                out.append({"type": "line", "title": f"Rows of {name} per {word} by {col}",
                            "x": [i.strftime(fmt) for i in per.index], "y": [int(v) for v in per.values],
                            "format": "number"})
    cats = [c for c in cols.values() if c["kind"] in ("category", "boolean") and 2 <= c["distinct"] <= 200
            and c["missing_share"] < 0.5][:VISUAL_CATEGORIES]  # in the dataset's own order: its first are its main ones
    for c in cats:
        counts = kit.read_column(df[c["column"]])["parsed"].dropna().astype(str).value_counts().head(TOP_BARS)
        out.append({"type": "bar", "title": f"Most common {c['column']} in {name}",
                    "x": [str(v) for v in counts.index], "y": [int(v) for v in counts.values], "format": "number"})
    nums = sorted([c for c in cols.values() if c["kind"] == "number" and c["distinct"] >= 3],
                  key=lambda c: (c["missing_share"], -c["distinct"]))[:VISUAL_NUMBERS]
    for c in nums:
        v = kit.read_column(df[c["column"]])["parsed"].dropna().astype(float)
        v = v[np.isfinite(v)]
        if len(v) < 3:
            continue
        hist, edges = np.histogram(v, bins=min(10, max(3, int(np.sqrt(len(v))))))
        out.append({"type": "bar", "title": f"How {c['column']} is spread across {name}",
                    "x": [f"{_num(float(edges[i]))}–{_num(float(edges[i + 1]))}" for i in range(len(hist))],
                    "y": [int(h) for h in hist], "format": "number"})
    return out


_RANK_WORDS = re.compile(r"\b(most|highest|top|largest|biggest|best|greatest|lowest|least|smallest|worst|fewest)\b", re.I)
_LOW_WORDS = re.compile(r"\b(lowest|least|smallest|worst|fewest)\b", re.I)


def _named_col(columns: list[dict[str, Any]], q: str) -> dict[str, Any] | None:
    hits = [c for c in columns if re.search(rf"\b({re.escape(c['column'].lower())}|{re.escape(c['column'].lower().replace('_', ' '))})s?\b", q)]
    return max(hits, key=lambda c: len(c["column"])) if hits else None


def ranked(df: pd.DataFrame, prof: dict[str, Any], question: str) -> dict[str, Any] | None:
    """A question about a dataset that names one of its numbers and one of its categories ("Which region brought in the
    most revenue?", "revenue by product") is answered directly: the number summed for each value of the category, from
    every row read, largest first (smallest first when it asks for the lowest)."""
    q = (question or "").lower()
    cols = prof["columns"]
    num = _named_col([c for c in cols if c["kind"] == "number"], q)
    cat = _named_col([c for c in cols if c["kind"] in ("category", "boolean") and 2 <= c["distinct"] <= 200], q)
    if not num or not cat or not (_RANK_WORDS.search(q) or re.search(rf"\b(by|per|across|each)\s+{re.escape(cat['column'].lower().replace('_', ' '))}", q)):
        return None
    keys = kit.read_column(df[cat["column"]])["parsed"].astype("string")
    vals = pd.to_numeric(kit.read_column(df[num["column"]])["parsed"], errors="coerce")
    sums = pd.DataFrame({"k": keys, "v": vals}).dropna().groupby("k")["v"].sum()
    if len(sums) < 2:
        return None
    low = bool(_LOW_WORDS.search(q))
    sums = sums.sort_values(ascending=low)
    total = float(sums.sum())
    return {"measure": num["column"], "by": cat["column"], "low": low, "total": total,
            "rows": [[str(k), round(float(v), 4), round(float(v) / total, 4) if total else None] for k, v in sums.items()]}


def ranked_line(r: dict[str, Any]) -> str:
    (k, v, share), (k2, v2, _) = r["rows"][0], r["rows"][1]
    word = "least" if r["low"] else "most"
    return (f"{k} has the {word} {r['measure']}: {_num(v)}" + (f" ({share:.0%} of {_num(r['total'])})" if share is not None else "")
            + f", {'below' if r['low'] else 'ahead of'} {k2} at {_num(v2)}.")


def summary_lines(e: dict[str, Any], name: str) -> tuple[str, list[str]]:
    """(what the dataset is about, its highlights), read from the profile: what one row is, what it is described by,
    what is measured and over what period, then the facts that stand out."""
    p = e["profile"]
    cols = p["columns"]
    by = {k: [c for c in cols if c["kind"] == k] for k in ("id", "category", "boolean", "number", "date", "text", "constant",
                                                          "empty")}
    row = f"one per {by['id'][0]['column']}" if by["id"] else "one per record"
    parts = [f"{name} holds {e['rows_total']:,} rows ({row}) across {len(cols)} columns"]
    if by["category"] or by["boolean"]:
        parts.append("described by " + _join([c["column"] for c in by["category"] + by["boolean"]]))
    if by["number"]:
        parts.append("measuring " + _join([c["column"] for c in by["number"]]))
    if by["text"]:
        parts.append("with free text in " + _join([c["column"] for c in by["text"]]))
    about = ", ".join(parts)
    if by["date"]:
        d = by["date"][0]
        about += f", from {d['first'][:10]} to {d['last'][:10]}"
    about += "."
    hi: list[str] = []
    cats = []
    for c in sorted(by["category"] + by["boolean"], key=lambda c: c["missing_share"])[:2]:
        if c["top"]:
            v, k = c["top"][0]
            filled = max(1, round(e["rows_total"] * (1 - c["missing_share"])))
            cats.append(f"The most common {c['column']} is {v} ({k:,} of {filled:,} rows, {k / filled:.0%}).")
    nums = [f"{c['column']} runs from {_num(c['min'])} to {_num(c['max'])}, median {_num(c['median'])}"
            + (f", with {c['unusual']:,} unusual values." if c.get("unusual") else ".")
            for c in sorted(by["number"], key=lambda c: c["missing_share"])[:2]]
    for i in range(2):  # a category, then a number, so the first two highlights say different kinds of things
        hi += [x[i] for x in (cats, nums) if len(x) > i]
    for rel in p["relationships"][:1]:
        hi.append(f"{rel['a']} and {rel['b']} move together ({rel['measure']} {rel['value']:.2f}).")
    fixed = by["constant"] + by["empty"]
    if fixed:
        hi.append(f"{len(fixed)} column{'s' if len(fixed) != 1 else ''} carry no information (one value or none): "
                  f"{_join([c['column'] for c in fixed], 4)}.")
    elif p["issues"]:
        hi.append(f"Lyst found {len(p['issues'])} thing{'s' if len(p['issues']) != 1 else ''} to clean or check; "
                  "see What to clean or check.")
    return about, hi


def _join(items: list[str], limit: int = 5) -> str:
    items = [str(x) for x in items]
    shown = items[:limit] + ([f"{len(items) - limit} more"] if len(items) > limit else [])
    return shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]


def _values(c: dict[str, Any]) -> str:
    if c["kind"] == "number":
        return f"{_num(c['min'])} to {_num(c['max'])}"
    if c["kind"] == "date":
        return f"{c['first'][:10]} to {c['last'][:10]}"
    return ", ".join(v for v, _ in c["top"][:3])[:80]


def _label_findings(e: dict[str, Any], label: dict[str, Any]) -> list[str]:
    out = []
    for g in sorted(label["groups"], key=lambda g: -g["rows"]):
        ex = f" e.g. \"{g['examples'][0][:90]}\"" if e["method"] == "text" and g["examples"] else ""
        out.append(f"\"{g['label']}\": {g['rows']:,} rows ({g['share']:.0%}), marked by {', '.join(g['words'][:5]) or 'no single trait'};{ex}.")
    for f in label["lf_summary"][:8]:
        out.append(f"Rule {f['function'][3:]}: labels {f['coverage']:.0%} of rows, overlaps another on {f['overlap']:.0%}, "
                   f"disagrees on {f['conflict']:.0%}.")
    return out


def _label_tables(e: dict[str, Any], label: dict[str, Any]) -> list[dict[str, Any]]:
    text = e["method"] == "text"
    t = [{"title": "Suggested labels", "columns": ["label", "rows", "share", "marked by", "example"],
          "rows": [[g["label"], g["rows"], round(g["share"], 4), ", ".join(g["words"][:5]),
                    (g["examples"][0] if g["examples"] else "")] for g in sorted(label["groups"], key=lambda g: -g["rows"])]}]
    if text and label["lf_summary"]:
        t.append({"title": "Keyword labeling functions", "columns": ["label", "keywords", "coverage", "overlap", "conflict"],
                  "rows": [[f["function"][3:], ", ".join(label["lfs"].get(f["function"][3:], [])), round(f["coverage"], 4),
                            round(f["overlap"], 4), round(f["conflict"], 4)] for f in label["lf_summary"]]})
    t.append({"title": f"Label these first ({label['review_total']:,} in all, hardest first)",
              "columns": ["row", "text" if text else "values", "suggested", "why"],
              "rows": [[r["row"], r["text"], r["suggested"], r["why"]] for r in label["review"]]})
    t.append({"title": "Seed set to hand-label", "columns": ["row", "text" if text else "values", "suggested label"],
              "rows": [[r["row"], r["text"], r["label"]] for r in label["seed"]]})
    t.append({"title": "Weak labels, first rows", "columns": ["row", "text" if text else "values", "label", "confidence"],
              "rows": [[r["row"], r["text"], r["label"], r["confidence"]] for r in label["sample"]]})
    return t


__all__ = ["ABOUT", "EXPLORE", "LABEL", "SUMMARY", "about_data", "asks", "explore_dataset", "pick", "result", "summary_lines", "understanding", "visuals"]
