# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Data › Coverage: what the data covers, period by period, for every dataset on one shared time axis.

The question people bring to Data is "can I answer from this, for the period I care about?". So Data leads with the
pattern that answers it: each dataset as a row of bars, one bar per month (per quarter past five years), its height
the rows that period against the dataset's own busiest period. Where a dataset starts and stops, a missing period, a
month that runs ahead of the others and rows the catalog flags (two rows sharing one key, a required value missing)
are visible before anything is read. Picking a bar opens its evidence under the chart: the period's records, the
flagged ones first, what the approved metrics read from them that period, with units, the time range and every
filter in force; the record count is the bar's count, checked.

Every count comes through the governed query endpoint, so it is the rows this person may read (row policies apply to
the bars and to the records alike). The picked bar is kept in the session and in the URL (?ds=, ?p=), so leaving Data
and coming back, or a re-read after new data lands, finds it where it was; if it has gone, the evidence says so.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import math
import threading
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from lyst.ui import kit
from lyst.ui.client import APIError, client, workspace


def _ctx():
    """This session's engine client and workspace (read on every call: a module outlives a session)."""
    return client(), workspace()
QUARTERS_PAST = 60  # months: a longer span is drawn by quarter, so a bar stays wide enough to see and to pick
RECORDS = 2000  # records shown under a bar at most (the count above them is always the full count)
_COMP = None


def _component():
    global _COMP
    if _COMP is None:
        from streamlit.components.v2 import component  # noqa: PLC0415

        here = Path(__file__).resolve().parent / "data_component"
        _COMP = component("lyst_data_coverage", css=(here / "coverage.css").read_text(encoding="utf-8"),
                          js=(here / "coverage.js").read_text(encoding="utf-8"))
    return _COMP


def q(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def _lit(v: Any) -> str:
    return "'" + str(v).replace("'", "''") + "'"


# -- what each dataset is, for counting: its time column, its key and the columns that must not be empty ------------

def _each(fn, items: list) -> list:
    """``fn`` over ``items`` at once (each is one call to the engine), in order. Each worker runs in this session's
    script context, so the call is made as this person (their token is in the session)."""
    if len(items) <= 1:
        return [fn(x) for x in items]
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx  # noqa: PLC0415

    ctx = get_script_run_ctx()

    def run(x):
        add_script_run_ctx(threading.current_thread(), ctx)
        return fn(x)

    with ThreadPoolExecutor(max_workers=min(8, len(items))) as pool:
        return list(pool.map(run, items))


def _who(api) -> str:
    """Who is asking, as a key (a hash of their credential): shared reads are kept per person, since row policies make
    one person's counts differ from another's."""
    return hashlib.sha256(repr(sorted(api._h().items())).encode()).hexdigest()[:16]


@st.cache_data(ttl=600, show_spinner=False, max_entries=4000)
def _kept(kind: str, who: str, ws: str, name: str, version: Any, grain: str, _read) -> Any:
    """A read of one dataset version, kept across this person's sessions for ten minutes (a new version is a new key);
    a failed read raises, so it is not kept."""
    return _read()


def _insights(api, who: str, ws: str, d: dict) -> dict:
    try:
        return _kept("insights", who, ws, d["name"], d.get("version"), "",
                     lambda: api.get(f"/v1/workspaces/{ws}/datasets/{d['name']}/insights"))
    except APIError:
        return {}


def profiles(every: list[dict]) -> dict[str, dict]:
    """Every dataset's profile (see ``profile``), the ones not yet read in this session read at once."""
    api, ws = _ctx()
    memo = st.session_state.setdefault("_cov_profile", {})
    need = [d for d in every if (ws, d["name"], d.get("version")) not in memo]
    who = _who(api) if need else ""
    for d, ins in zip(need, _each(lambda d: _insights(api, who, ws, d), need), strict=True):
        memo[(ws, d["name"], d.get("version"))] = _profile(d, ins)
    return {d["name"]: memo[(ws, d["name"], d.get("version"))] for d in every}


def profile(d: dict) -> dict:
    """The dataset's time column and grain, the columns that identify a row (its grain, or the key the catalog found
    repeating) and the columns the catalog found missing values in; read once per dataset version."""
    return profiles([d])[d["name"]]


def _profile(d: dict, ins: dict) -> dict:
    cont = ins.get("continuity") or d.get("freshness") or {}
    risks = ins.get("risks") or []
    key = list(ins.get("grain") or next((r.get("columns") for r in risks if r.get("kind") == "duplicates_at_grain"), [])
               or [])
    miss = sorted({c for r in risks if r.get("kind") == "missing_values" for c in r.get("columns") or []})
    out = {"time": cont.get("column"), "grain": cont.get("grain"), "key": key, "missing": miss,
           "start": cont.get("start"), "end": cont.get("end") or (d.get("freshness") or {}).get("latest"),
           "gaps": cont.get("gaps") or [], "by": _groupings(ins.get("columns") or []),
           "columns": len(ins.get("columns") or d.get("columns") or [])}
    return out


GROUPS_MAX = 24  # a column with more values than this is not a grouping a person reads at a glance
NONE = "∅"  # the group of rows with no value in the grouping column (a URL cannot carry "no value" otherwise)


def _numeric(t: Any) -> bool:
    return any(x in str(t).upper() for x in ("INT", "DOUBLE", "DECIMAL", "FLOAT", "REAL", "NUMERIC"))


def _groupings(columns: list[dict]) -> list[str]:
    """The columns a dataset with no time column can be shown by: its categories and flags with 2 to 24 values,
    mostly filled and not personal data; words before number codes (a split or a status reads before a count from 1 to
    4), then in the dataset's own order, whose first columns are its main ones."""
    ok = [(i, c) for i, c in enumerate(columns) if c.get("role") in ("dimension", "flag")
          and 2 <= int(c.get("distinct") or 0) <= GROUPS_MAX and float(c.get("nulls") or 0) < 0.5
          and c.get("semantic_type") != "personal_data"]
    return [c["name"] for _, c in sorted(ok, key=lambda x: (_numeric(x[1].get("type")), x[0]))]


def _bucket(grain: str, t: str) -> str:
    return f"strftime(date_trunc('{grain}', TRY_CAST({q(t)} AS DATE)), '%Y-%m-%d')"


def counts(pairs: list[tuple[dict, dict]], grain: str) -> dict[str, dict[str, list[int]]]:
    """For each (dataset, profile): rows per period, and of them how many share a key with another row and how many
    miss a required value: {"pnl": {"2026-03-01": [13, 2, 0], ...}}; undated rows under "". Read once per dataset
    version and grain, the unread ones at once."""
    api, ws = _ctx()
    memo = st.session_state.setdefault("_cov_counts", {})
    need = [(d, prof) for d, prof in pairs if (ws, d["name"], d.get("version"), grain) not in memo]
    who = _who(api) if need else ""
    for (d, _), out in zip(need, _each(lambda x: _count(api, who, ws, x[0], x[1], grain), need), strict=True):
        memo[(ws, d["name"], d.get("version"), grain)] = out
    return {d["name"]: memo[(ws, d["name"], d.get("version"), grain)] for d, _ in pairs}


def _count(api, who: str, ws: str, d: dict, prof: dict, grain: str) -> dict[str, list[int]]:
    t = prof["time"]
    dup = f"count(*) OVER (PARTITION BY {', '.join(q(c) for c in prof['key'])})" if prof["key"] else "1"
    miss = " OR ".join(f"{q(c)} IS NULL" for c in prof["missing"]) or "false"
    sql = (f"SELECT p, count(*) AS n, count(*) FILTER (WHERE k > 1) AS dup, count(*) FILTER (WHERE miss) AS miss "
           f"FROM (SELECT {_bucket(grain, t)} AS p, {dup} AS k, ({miss}) AS miss FROM {q(d['name'])}) "
           f"GROUP BY 1 ORDER BY 1")
    try:
        r = _kept("counts", who, ws, d["name"], d.get("version"), f"{grain}:{sql}",
                  lambda: api.post(f"/v1/workspaces/{ws}/query", {"sql": sql, "max_rows": 10_000}))
        out = {str(p or ""): [int(n), int(du), int(mi)] for p, n, du, mi in r["rows"]}
    except APIError:
        out = {}
    return out


def group_counts(pairs: list[tuple[dict, dict, str | None]]) -> dict[str, list[list]]:
    """For each (dataset, profile, grouping column): its rows by the column's values, most first, the rows with no
    value last: {"metadata": [["train", 95, 0, 0], ["val", 24, 0, 0]]}; with no grouping column, one group of every
    row (named ""). Counted the way the time chart counts: rows, rows sharing a key, rows missing a required value."""
    api, ws = _ctx()
    memo = st.session_state.setdefault("_cov_groups", {})
    need = [x for x in pairs if (ws, x[0]["name"], x[0].get("version"), x[2]) not in memo]
    who = _who(api) if need else ""
    for (d, _, by), out in zip(need, _each(lambda x: _group(api, who, ws, *x), need), strict=True):
        memo[(ws, d["name"], d.get("version"), by)] = out
    return {d["name"]: memo[(ws, d["name"], d.get("version"), by)] for d, _, by in pairs}


def _group(api, who: str, ws: str, d: dict, prof: dict, by: str | None) -> list[list]:
    dup = f"count(*) OVER (PARTITION BY {', '.join(q(c) for c in prof['key'])})" if prof["key"] else "1"
    miss = " OR ".join(f"{q(c)} IS NULL" for c in prof["missing"]) or "false"
    g = f"coalesce(CAST({q(by)} AS VARCHAR), {_lit(NONE)})" if by else "''"
    sql = (f"SELECT g, count(*) AS n, count(*) FILTER (WHERE k > 1) AS dup, count(*) FILTER (WHERE miss) AS miss "
           f"FROM (SELECT {g} AS g, {dup} AS k, ({miss}) AS miss FROM {q(d['name'])}) "
           f"GROUP BY 1 ORDER BY (g = {_lit(NONE)}), 2 DESC, 1")
    try:
        r = _kept("groups", who, ws, d["name"], d.get("version"), sql,
                  lambda: api.post(f"/v1/workspaces/{ws}/query", {"sql": sql, "max_rows": 1000}))
        return [[str(v), int(n), int(du), int(mi)] for v, n, du, mi in r["rows"]]
    except APIError:
        return []


def grouping(d: dict, prof: dict) -> str | None:
    """The column this dataset is shown by: the person's choice for it in this session, else its first grouping."""
    chosen = (st.session_state.get("data_cov_by") or {}).get(d["name"])
    return chosen if chosen in prof["by"] else (prof["by"][0] if prof["by"] else None)


def glabel(v: str, by: str | None) -> str:
    """A group's name in words: its value, "No split" for the rows with none, "All rows" when nothing groups them."""
    if not by:
        return "All rows"
    return f"No {by.replace('_', ' ')}" if v == NONE else v


# -- periods --------------------------------------------------------------------------------------------------------

def _d(s: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


def step(p: dt.date, grain: str, n: int = 1) -> dt.date:
    months = (3 if grain == "quarter" else 1) * n
    m = p.month - 1 + months
    return dt.date(p.year + m // 12, m % 12 + 1, 1)


def label(p: str, grain: str) -> str:
    d = _d(p)
    if not d:
        return "No date"
    return f"Q{(d.month - 1) // 3 + 1} {d.year}" if grain == "quarter" else d.strftime("%b %Y")


def spell(p: str, grain: str) -> str:
    """The period in full, for the evidence: '1–31 March 2026'."""
    d = _d(p)
    if not d:
        return "rows with no date"
    last = step(d, grain) - dt.timedelta(days=1)
    return f"{d.day}–{last.day} {d.strftime('%B %Y')}" if grain == "month" else \
        f"{d.strftime('%-d %b')} – {last.strftime('%-d %b %Y')}"


def periods(lo: dt.date, hi: dt.date, grain: str) -> list[str]:
    out, p = [], lo
    while p <= hi and len(out) < 400:
        out.append(p.isoformat())
        p = step(p, grain)
    return out


# -- the chart ------------------------------------------------------------------------------------------------------

def build(every: list[dict], *, source_of, source_label, health, feeds: dict[str, list[dict]]) -> dict:
    """Everything the chart draws, and the sentence that says what it shows."""
    profs = profiles(every)
    timed = [d for d in every if profs[d["name"]]["time"]]
    starts = [x for d in timed if (x := _d(profs[d["name"]]["start"]))]
    ends = [x for d in timed if (x := _d(profs[d["name"]]["end"]))]
    grain = "month"
    if starts and ends:
        span = (max(ends).year - min(starts).year) * 12 + max(ends).month - min(starts).month + 1
        grain = "quarter" if span > QUARTERS_PAST else "month"
    rows, alls = [], set()
    got = counts([(d, profs[d["name"]]) for d in timed], grain)
    for d in timed:
        c = got[d["name"]]
        alls |= {p for p in c if p}
        rows.append((d, c))
    axis: list[str] = []
    if alls:
        axis = periods(_d(min(alls)), _d(max(alls)), grain)
    out_rows = []
    for d, c in rows:
        have = [p for p in axis if c.get(p)]
        first, last = (have[0], have[-1]) if have else (None, None)
        h = health(d)
        out_rows.append({
            "name": d["name"], "title": d["title"], "source": source_label(source_of(d)),
            "total": int(d.get("rows") or d.get("row_count") or 0),
            "cells": {p: c[p] for p in axis if p in c}, "undated": (c.get("") or [0])[0],
            "first": first, "last": last,
            "gaps": [p for p in axis if first and last and first <= p <= last and not c.get(p)],
            "feeds": [m.get("title") or m["name"] for m in feeds.get(d["name"]) or []],
            "tone": h[1] if h and h[1] in ("warn", "bad") else "", "status": h[0] if h and h[1] in ("warn", "bad") else "",
            "flagged": sum(v[1] + v[2] > 0 for v in c.values()),
        })
    untimed = [d for d in every if not profs[d["name"]]["time"]]
    bys = {d["name"]: grouping(d, profs[d["name"]]) for d in untimed}
    got_g = group_counts([(d, profs[d["name"]], bys[d["name"]]) for d in untimed])
    groups = []
    for d in untimed:
        prof, by, vals = profs[d["name"]], bys[d["name"]], got_g[d["name"]]
        h = health(d)
        groups.append({
            "name": d["name"], "title": d["title"], "source": source_label(source_of(d)),
            "total": int(d.get("rows") or d.get("row_count") or 0) or sum(v[1] for v in vals),
            "columns": prof.get("columns") or 0, "key": prof["key"], "missing": prof["missing"],
            "by": by, "options": prof["by"], "values": vals, "labels": {v[0]: glabel(v[0], by) for v in vals},
            "feeds": [m.get("title") or m["name"] for m in feeds.get(d["name"]) or []],
            "tone": h[1] if h and h[1] in ("warn", "bad") else "", "status": h[0] if h and h[1] in ("warn", "bad") else "",
            "dup": sum(v[2] for v in vals), "miss": sum(v[3] for v in vals),
        })
    return {"grain": grain, "axis": axis, "labels": {p: label(p, grain) for p in axis}, "rows": out_rows,
            "groups": groups, "read": " ".join(x for x in (read(out_rows, axis, grain), read_groups(groups, bool(out_rows)))
                                               if x)}


def read_groups(groups: list[dict], timed: bool) -> str:
    """What the datasets with no time column hold, in a sentence or two: the split of the first by its grouping, and
    the rows the catalog flags."""
    if not groups:
        return ""
    g = groups[0]
    vals = [v for v in g["values"] if v[1]]
    total = sum(v[1] for v in vals) or g["total"]
    if timed:
        out = [f"{len(groups)} dataset{'s have' if len(groups) != 1 else ' has'} no time column, so "
               f"{'they are' if len(groups) != 1 else 'it is'} shown by {'their' if len(groups) != 1 else 'its'} "
               f"main category below."]
    elif not g["by"] or not vals:
        out = [f"{g['title']} has no time column and no category to split it by: {total:,} rows"
               f"{', one per ' + ' × '.join(g['key']) if g['key'] else ''}."]
    else:
        top = vals[:3]
        parts = [f"{glabel(v[0], g['by'])} {v[1]:,} ({v[1] / total:.0%})" for v in top]
        rest = f", and {len(vals) - 3} more" if len(vals) > 3 else ""
        out = [f"{g['title']} has no time column, so Lyst shows its {total:,} rows by {g['by'].replace('_', ' ')}: "
               f"{', '.join(parts)}{rest}."]
        if len(groups) > 1:
            out.append(f"{len(groups) - 1} more dataset{'s' if len(groups) > 2 else ''} below.")
    if not timed:
        flagged = [x for x in groups if x["dup"] or x["miss"]]
        if not flagged:
            out.append("No rows are flagged.")
        for x in flagged[:1]:
            bits = ([f"{x['dup']:,} row{'s' * (x['dup'] != 1)} share a key"] if x["dup"] else []) + \
                   ([f"{x['miss']:,} row{'s' * (x['miss'] != 1)} miss a required value ({', '.join(x['missing'][:3])})"]
                    if x["miss"] else [])
            said = " and ".join(bits) + "."
            out.append(f"In {x['title']}, {said}" if len(groups) > 1 else said[:1].upper() + said[1:])
    return " ".join(out)


def read(rows: list[dict], axis: list[str], grain: str) -> str:
    """The pattern in one or two sentences: the span the data shares, what runs ahead or stops early, and where the
    catalog flags rows."""
    if not rows or not axis:
        return ""
    lasts = [r["last"] for r in rows if r["last"]]
    firsts = [r["first"] for r in rows if r["first"]]
    if not lasts:
        return ""
    common_end = min(lasts)
    common_start = max(firsts)
    unit = "quarters" if grain == "quarter" else "months"
    n = len([p for p in axis if common_start <= p <= common_end])
    out = [f"{'All ' + str(len(rows)) + ' datasets cover' if len(rows) > 1 else 'It covers'} "
           f"{label(common_start, grain)} to {label(common_end, grain)}, {n} {unit}."]
    ahead = [r for r in rows if r["last"] and r["last"] > common_end]
    if ahead and len(ahead) < len(rows):
        r = max(ahead, key=lambda r: r["last"])
        out.append(f"{r['title']} runs on to {label(r['last'], grain)}"
                   + (f" (and {len(ahead) - 1} more)" if len(ahead) > 1 else "") + ".")
    gaps = [r for r in rows if r["gaps"]]
    if gaps:
        out.append(f"{gaps[0]['title']} is missing {len(gaps[0]['gaps'])} {unit if len(gaps[0]['gaps']) != 1 else unit[:-1]}.")
    flagged = [r for r in rows if r["flagged"]]
    if flagged:
        r = flagged[0]
        out.append(f"{r['title']} has flagged rows in {r['flagged']} {unit if r['flagged'] != 1 else unit[:-1]}.")
    return " ".join(out)


def place() -> dict | None:
    """The picked bar, from the URL first (a link, a reload, Brain's "See what it covers") and then the session
    (coming back to Data from another page, when the URL no longer carries it)."""
    qp = st.query_params
    cur = st.session_state.get("data_cov")
    if qp.get("ds"):
        pick = {"ds": qp.get("ds"), "p": qp.get("p")}
        if _strip(cur) != pick:
            st.session_state["data_cov"] = {**pick, "n": None}
    elif cur:
        keep(cur)
    return st.session_state.get("data_cov")


def _strip(c: dict | None) -> dict | None:
    return {"ds": c.get("ds"), "p": c.get("p")} if c else None


def keep(pick: dict | None) -> None:
    """Remember the pick in the session and the URL."""
    if pick:
        cur = st.session_state.get("data_cov")
        st.session_state["data_cov"] = {**pick, "n": cur.get("n") if _strip(cur) == _strip(pick) else pick.get("n")}
        st.query_params["ds"] = pick["ds"]
        if pick.get("p"):
            st.query_params["p"] = pick["p"]
        else:
            st.query_params.pop("p", None)
    else:
        st.session_state.pop("data_cov", None)
        st.query_params.pop("ds", None)
        st.query_params.pop("p", None)


def chart(cov: dict, pick: dict | None, *, filters: list[str]) -> dict | None:
    """Draw the chart; a pick (a bar, a dataset's name, or putting it down) comes back as an event."""
    unit = "quarter" if cov["grain"] == "quarter" else "month"
    alt = (f"Rows per {unit} for {len(cov['rows'])} datasets. " if cov["rows"] else "") + \
        (f"{len(cov['groups'])} without a time column, by their main category. " if cov.get("groups") else "")
    data = {**cov, "selected": _strip(pick), "unit": unit, "filters": filters, "alt": alt + cov["read"]}
    res = _component()(data=data, key="lyst_data_coverage", on_action_change=lambda: None)
    ev = getattr(res, "action", None)
    if isinstance(ev, dict) and ev.get("nonce") != st.session_state.get("_cov_nonce"):
        st.session_state["_cov_nonce"] = ev.get("nonce")
        return ev
    return None


# -- the evidence under a picked bar --------------------------------------------------------------------------------

def _range(p: str, grain: str, t: str) -> str:
    lo = _d(p)
    if not lo:
        return f"TRY_CAST({q(t)} AS DATE) IS NULL"
    hi = step(lo, grain)
    return f"TRY_CAST({q(t)} AS DATE) >= DATE {_lit(lo)} AND TRY_CAST({q(t)} AS DATE) < DATE {_lit(hi)}"


def _in_group(p: str, by: str | None) -> str:
    if not by:
        return "true"
    return f"{q(by)} IS NULL" if p == NONE else f"CAST({q(by)} AS VARCHAR) = {_lit(p)}"


def records(d: dict, prof: dict, p: str, grain: str, by: str | None = None) -> tuple[pd.DataFrame, int]:
    """The period's records, or with no time column the group's (``by`` = ``p``), flagged first, and how many there
    are in all."""
    api, ws = _ctx()
    t = prof["time"]
    where = _range(p, grain, t) if t else _in_group(p, by)
    order = ", ".join(q(c) for c in prof["key"]) or "1"
    r = api.post(f"/v1/workspaces/{ws}/query", {"sql": f"SELECT * FROM {q(d['name'])} WHERE {where} ORDER BY {order}",
                                                "max_rows": RECORDS})
    df = pd.DataFrame(r["rows"], columns=r["columns"])
    total = len(df)
    if total >= RECORDS:
        total = int(api.post(f"/v1/workspaces/{ws}/query",
                             {"sql": f"SELECT count(*) FROM {q(d['name'])} WHERE {where}"})["rows"][0][0])
    flags = pd.Series([""] * len(df), index=df.index, dtype="object")
    if prof["key"] and all(c in df for c in prof["key"]):
        flags[df.duplicated(prof["key"], keep=False)] = "Shares its key"
    for c in prof["missing"]:
        if c in df:
            flags[df[c].isna() & (flags == "")] = f"No {c.replace('_', ' ')}"
    df.insert(0, "Flag", flags)
    df = pd.concat([df[df["Flag"] != ""], df[df["Flag"] == ""]])
    return df, total


def metric_values(d: dict, prof: dict, p: str, grain: str, metrics: list[dict]) -> list[tuple[str, str, str]]:
    """What each approved metric reading this dataset makes of the period: (title, value with its unit, formula),
    computed with the metric's own definition (its filters included) over exactly this period."""
    api, ws = _ctx()
    from lyst.semantic import MetricSpec, compile_metric  # noqa: PLC0415

    lo = _d(p)
    out = []
    for m in metrics:
        if not lo or m.get("time_column") != prof["time"]:
            continue
        try:
            spec = MetricSpec.model_validate(m)
            sql = compile_metric(spec, start=lo.isoformat(), end=step(lo, grain).isoformat())
            v = api.post(f"/v1/workspaces/{ws}/query", {"sql": sql})["rows"]
        except Exception:  # noqa: BLE001, S112 - a definition the current spec cannot read: leave it out
            continue
        val = v[0][0] if v and v[0] else None
        unit = m.get("unit") or ""
        text = fmt(val, m.get("format") or "number") if val is not None else "no value"
        if unit and m.get("format") not in ("currency", "percent") and val is not None:
            text += f" {unit}"
        out.append((m.get("title") or m["name"], text, _formula(m)))
    return out


def fmt(v: Any, kind: str = "number") -> str:
    """A figure as answers write it (mirrors ``lyst.answer_view.fmt``, which the UI may not import; the coverage
    tests hold the two equal): 32.0%, $1.25M, 1,234."""
    if v is None or isinstance(v, bool) or not isinstance(v, int | float):
        return "" if v is None else str(v)
    if isinstance(v, float) and not math.isfinite(v):
        return "n/a"
    if kind == "percent":
        return f"{v * 100:.1f}%"
    if kind == "currency":
        a, s = abs(v), "-" if v < 0 else ""
        for div, unit in ((1e9, "B"), (1e6, "M")):
            if a >= div:
                return f"{s}${a / div:.2f}{unit}"
        return f"{s}${a / 1e3:.1f}K" if a >= 1e3 else f"{s}${a:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return f"{v:,.4g}" if abs(v) < 1000 else f"{v:,.0f}"


def _formula(m: dict) -> str:
    def part(x: dict | None) -> str:
        if not x:
            return ""
        f = " where " + ", ".join(f"{c['column'].replace('_', ' ')} {c.get('op', '=')} {c.get('value')}"
                                 for c in x.get("filters") or []) if x.get("filters") else ""
        return f"{x.get('agg', 'sum')} of {str(x.get('column', '')).replace('_', ' ')}{f}"

    if m.get("numerator") and m.get("denominator"):
        return f"{part(m['numerator'])} ÷ {part(m['denominator'])}"
    return part(m.get("measure"))


def evidence(d: dict | None, pick: dict, cov: dict, *, filters: list[str], metrics: list[dict],
             open_sheet, to_brain) -> None:
    """Under the chart: the picked period of the picked dataset, down to its records."""
    grain = cov["grain"]
    with st.container(key="cov_ev"):
        if d is None:
            st.html(f'<p class="lyst-ev-kicker">Picked · gone</p><h3 class="lyst-ev-title">{kit._esc(pick["ds"])}</h3>'
                    '<p class="lyst-ev-read">This dataset is no longer in your data: it was removed, renamed, or you can '
                    'no longer read it.</p>')
            if st.button("Put it down", key="cov_clear", icon=":material/close:"):
                keep(None)
                st.rerun()
            return
        prof = profile(d)
        grp = next((g for g in cov.get("groups") or [] if g["name"] == d["name"]), None)
        if not prof["time"] and grp is not None:
            group_evidence(d, prof, pick, grp, filters=filters, open_sheet=open_sheet, to_brain=to_brain)
            return
        row = next((r for r in cov["rows"] if r["name"] == d["name"]), None)
        p = pick.get("p") or (row or {}).get("last") or ""
        cell = ((row or {}).get("cells") or {}).get(p) or [0, 0, 0]
        try:
            df, total = records(d, prof, p, grain) if prof["time"] or not p else (pd.DataFrame(), 0)
        except APIError as e:
            st.error(kit.reason(e), icon=":material/cloud_off:")
            return
        picked_n = pick.get("n")
        if picked_n is None:  # remember what the bar said when it was picked, to tell a later re-read apart
            st.session_state["data_cov"] = {**pick, "p": p, "n": cell[0]}
        unit = "quarter" if grain == "quarter" else "month"
        chips = [("Dataset", d["title"]), ("Time", f"{prof['time'].replace('_', ' ')}: {spell(p, grain)}" if prof["time"]
                                           else "no time column"), ("Unit", f"rows per {unit}")]
        chips += [("Filter", f) for f in filters]
        st.html('<div class="lyst-ev-head">'
                f'<p class="lyst-ev-kicker">{kit._esc(row["source"] if row else "")} · evidence</p>'
                f'<h3 class="lyst-ev-title">{kit._esc(d["title"])} · {kit._esc(label(p, grain))}</h3>'
                '<div class="lyst-ev-chips">'
                + "".join(f'<span><b>{kit._esc(k)}</b> {kit._esc(v)}</span>' for k, v in chips) + "</div></div>")
        same = total == cell[0]
        flagged = int((df["Flag"] != "").sum()) if "Flag" in df else 0
        tally = (f'<b class="lyst-num">{total:,}</b> row{"s" * (total != 1)} '
                 + (f'<span class="lyst-ev-ok">{"match" if total != 1 else "matches"} the bar</span>' if same else
                    f'<span class="lyst-ev-diff">the bar said {cell[0]:,}; the data has changed since it was drawn</span>'))
        if picked_n is not None and picked_n != total:
            tally += f' <span class="lyst-ev-diff">({picked_n:,} when you picked it)</span>'
        if flagged:
            tally += f' · <span class="lyst-ev-flag">{flagged} flagged, shown first</span>'
        if not total:
            tally = ('<b class="lyst-num">0</b> rows in ' + kit._esc(label(p, grain))
                     + (' now: the period has gone from this dataset' if picked_n else '')
                     + ('. ' + kit._esc(d["title"]) + f' runs {label(row["first"], grain)} to {label(row["last"], grain)}.'
                        if row and row.get("first") else ""))
        st.html(f'<p class="lyst-ev-tally">{tally}</p>')
        vals = metric_values(d, prof, p, grain, metrics) if total else []
        if vals:
            st.html('<div class="lyst-ev-vals">' + "".join(
                f'<div><span>{kit._esc(t)}</span><b class="lyst-num">{kit._esc(v)}</b><small>{kit._esc(f)}</small></div>'
                for t, v, f in vals) + f'</div><p class="lyst-ev-note">What the approved metrics read from these '
                f'{total:,} rows, by their own definitions.</p>')
        if total:
            cols = [c for c in df.columns if c != "Flag"]
            config = {"Flag": st.column_config.TextColumn("Flag", width="small", help="Flagged by the catalog")}
            st.dataframe(df if flagged else df[cols], hide_index=True, width="stretch", column_config=config,
                         height=min(36 * (len(df) + 1) + 3, 420), key=f"cov_rec_{d['name']}_{p}")
            if len(df) < total:
                st.caption(f"The first {len(df):,} of {total:,} rows.")
        with st.container(horizontal=True, gap="small", vertical_alignment="center", key="cov_moves"):
            axis = cov["axis"]
            i = axis.index(p) if p in axis else -1
            if i > 0 and st.button(label(axis[i - 1], grain), key="cov_prev", icon=":material/chevron_left:",
                                   help=f"The {unit} before"):
                keep({"ds": d["name"], "p": axis[i - 1]})
                st.rerun()
            if 0 <= i < len(axis) - 1 and st.button(label(axis[i + 1], grain), key="cov_next",
                                                    icon=":material/chevron_right:", help=f"The {unit} after"):
                keep({"ds": d["name"], "p": axis[i + 1]})
                st.rerun()
            if st.button("Open the dataset", key="cov_open", icon=":material/table_chart:"):
                open_sheet(d["name"])
            if st.button("Show in Brain", key="cov_brain", icon=":material/psychology:",
                         help="The same dataset on Brain's map, with what it connects to and what changed"):
                to_brain(d["name"])
            if st.button("Put it down", key="cov_clear", icon=":material/close:", type="tertiary"):
                keep(None)
                st.rerun()


def group_evidence(d: dict, prof: dict, pick: dict, grp: dict, *, filters: list[str], open_sheet, to_brain) -> None:
    """Under the overview of a dataset with no time column: the picked group's records, flagged first, counted
    against its bar; the groups before and after one step away."""
    by, vals = grp["by"], grp["values"]
    order = [v[0] for v in vals]
    p = pick.get("p") if pick.get("p") in order else (order[0] if order else "")
    cell = next(([v[1], v[2], v[3]] for v in vals if v[0] == p), [0, 0, 0])
    try:
        df, total = records(d, prof, p, "month", by)
    except APIError as e:
        st.error(kit.reason(e), icon=":material/cloud_off:")
        return
    picked_n = pick.get("n")
    if picked_n is None or pick.get("p") != p:
        st.session_state["data_cov"] = {**pick, "p": p, "n": cell[0]}
    name = glabel(p, by)
    where = f"{by.replace('_', ' ')} = {name}" if by and p != NONE else (f"no {by.replace('_', ' ')}" if by else "every row")
    chips = [("Dataset", d["title"]), ("Rows", where), ("Time", "no time column")]
    if prof["key"]:
        chips.append(("One row per", " × ".join(prof["key"])))
    chips += [("Filter", f) for f in filters]
    st.html('<div class="lyst-ev-head">'
            f'<p class="lyst-ev-kicker">{kit._esc(grp["source"])} · evidence</p>'
            f'<h3 class="lyst-ev-title">{kit._esc(d["title"])} · {kit._esc(name)}</h3>'
            '<div class="lyst-ev-chips">'
            + "".join(f'<span><b>{kit._esc(k)}</b> {kit._esc(v)}</span>' for k, v in chips) + "</div></div>")
    flagged = int((df["Flag"] != "").sum()) if "Flag" in df else 0
    share = f' · {total / max(grp["total"], 1):.0%} of {grp["total"]:,}' if by and grp["total"] else ""
    tally = (f'<b class="lyst-num">{total:,}</b> row{"s" * (total != 1)}{share} '
             + (f'<span class="lyst-ev-ok">{"match" if total != 1 else "matches"} the bar</span>' if total == cell[0] else
                f'<span class="lyst-ev-diff">the bar said {cell[0]:,}; the data has changed since it was drawn</span>'))
    if flagged:
        tally += f' · <span class="lyst-ev-flag">{flagged} flagged, shown first</span>'
    if not total:
        tally = f'<b class="lyst-num">0</b> rows where {kit._esc(where)} now.'
    st.html(f'<p class="lyst-ev-tally">{tally}</p>')
    if total:
        cols = [c for c in df.columns if c != "Flag"]
        config = {"Flag": st.column_config.TextColumn("Flag", width="small", help="Flagged by the catalog")}
        st.dataframe(df if flagged else df[cols], hide_index=True, width="stretch", column_config=config,
                     height=min(36 * (len(df) + 1) + 3, 420), key=f"cov_rec_{d['name']}_{by}_{p}")
        if len(df) < total:
            st.caption(f"The first {len(df):,} of {total:,} rows.")
    with st.container(horizontal=True, gap="small", vertical_alignment="center", key="cov_moves"):
        i = order.index(p) if p in order else -1
        if i > 0 and st.button(glabel(order[i - 1], by), key="cov_prev", icon=":material/chevron_left:",
                               help="The group before"):
            keep({"ds": d["name"], "p": order[i - 1]})
            st.rerun()
        if 0 <= i < len(order) - 1 and st.button(glabel(order[i + 1], by), key="cov_next",
                                                 icon=":material/chevron_right:", help="The group after"):
            keep({"ds": d["name"], "p": order[i + 1]})
            st.rerun()
        if st.button("Open the dataset", key="cov_open", icon=":material/table_chart:"):
            open_sheet(d["name"])
        if st.button("Show in Brain", key="cov_brain", icon=":material/psychology:",
                     help="The same dataset on Brain's map, with what it connects to and what changed"):
            to_brain(d["name"])
        if st.button("Put it down", key="cov_clear", icon=":material/close:", type="tertiary"):
            keep(None)
            st.rerun()


def choose(ds: str, col: str, pick: dict | None) -> None:
    """Show a dataset with no time column by another of its groupings; a pick in it moves to the new grouping's
    largest group."""
    st.session_state.setdefault("data_cov_by", {})[ds] = col
    if pick and pick.get("ds") == ds:
        keep({"ds": ds, "p": ""})


CSS = """<style>
div.st-key-cov_ev {margin-top: .9rem; padding: 1.2rem 1.3rem 1rem; border-radius: 22px; background: var(--lyst-raised);
  border: 1px solid var(--lyst-edge); box-shadow: var(--lyst-shadow-2); gap: .6rem;
  animation: lyst-sheet var(--lyst-motion-slow) var(--lyst-motion-ease);}
p.lyst-ev-kicker {font-size: var(--lyst-size-xs); color: var(--lyst-text-muted); text-transform: uppercase;
  letter-spacing: var(--lyst-tracking-label); font-weight: 600; margin: 0;}
h3.lyst-ev-title {font-size: 1.35rem; letter-spacing: -.02em; font-weight: 650; margin: .15rem 0 .5rem 0; padding: 0;}
.lyst-ev-chips {display: flex; flex-wrap: wrap; gap: .35rem;}
.lyst-ev-chips span {font-size: var(--lyst-size-xs); padding: .22rem .6rem; border-radius: var(--lyst-radius-pill);
  background: var(--lyst-surface); color: var(--lyst-text);}
.lyst-ev-chips b {font-weight: 600; color: var(--lyst-text-muted); margin-right: .25rem;}
p.lyst-ev-tally {margin: .1rem 0 0 0; font-size: .98rem;}
p.lyst-ev-tally .lyst-num {font-size: 1.25rem; font-weight: 650; margin-right: .1rem;}
.lyst-ev-ok {color: var(--lyst-good); font-size: var(--lyst-size-sm);}
.lyst-ev-ok::before {content: "✓ ";}
.lyst-ev-diff {color: var(--lyst-warn); font-size: var(--lyst-size-sm);}
.lyst-ev-flag {color: var(--lyst-bad); font-size: var(--lyst-size-sm);}
.lyst-ev-vals {display: flex; flex-wrap: wrap; gap: .5rem;}
.lyst-ev-vals div {display: grid; padding: .55rem .8rem; border-radius: 14px; background: var(--lyst-surface); min-width: 9rem;}
.lyst-ev-vals span {font-size: var(--lyst-size-xs); color: var(--lyst-text-muted);}
.lyst-ev-vals b {font-size: 1.05rem; font-weight: 650;}
.lyst-ev-vals small {font-size: .68rem; color: var(--lyst-text-muted);}
p.lyst-ev-note, p.lyst-ev-read {font-size: var(--lyst-size-xs); color: var(--lyst-text-muted); margin: 0;}
p.lyst-ev-read {font-size: var(--lyst-size-sm);}
div.st-key-cov_moves button {border-radius: var(--lyst-radius-pill) !important; min-height: 2.3rem;}
div.st-key-data_mode [role="radiogroup"] {gap: .2rem;}
div.st-key-data_mode button {min-height: 2rem; border-radius: var(--lyst-radius-pill) !important; padding: 0 .8rem;}
p.lyst-cov-read {font-size: 1.08rem; line-height: 1.5; margin: 0; max-width: 60rem; color: var(--lyst-text);
  letter-spacing: -.005em;}
div.st-key-cov_top {margin: .3rem 0 .5rem 0; justify-content: space-between;}
div.st-key-cov_top > div:first-child {flex: 1 1 24rem;}
@media (max-width: 640px) {
  div.st-key-cov_ev {padding: 1rem .9rem; border-radius: 18px;}
  h3.lyst-ev-title {font-size: 1.15rem;}
}
</style>"""
