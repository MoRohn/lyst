# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Visual answers: slides, graphical reports and infographics built from the data an answer reads.

"Make a slide deck on revenue by region" used to come back as one sentence and one bar chart, and its slides download
was the audit trail (queries, checks) around that one chart. A request that asks for a visual (slides, a deck, a
presentation, a graphical or visual report, an infographic, charts) now gets a storyboard:

* **More views of the same governed figures.** For an approved metric the plan adds the views a presentation needs,
  each one a governed query that validation sees like any other: the last eight quarters, the split by every approved
  dimension, each member against a year earlier, each member's trend, and a forecast (``metric_steps``).
* **Charts that say something.** Every chart carries a takeaway title ("North America brought in 37% of revenue"),
  the bar the title names highlighted, long labels laid out horizontally, a share as a donut where the parts add up,
  and a year-on-year comparison as paired bars (``apply``).
* **Headline tiles and slides.** The answer carries ``visual``: the format asked for, headline figures (KPI tiles) and
  one slide per chart with its notes. The answer page shows the tiles and the charts as a grid; the slides and PDF
  downloads lay out the storyboard (a title slide with the tiles, one chart a slide, what it means, then the method in
  one appendix slide) instead of the audit trail.

Web research answers get the same treatment from their figures table, and the research prompt asks for a fuller
table when the asker wants a visual (``research_addendum``). Nothing here invents a figure: every number on a tile or a
chart is one a governed query or a cited source produced.
"""

from __future__ import annotations

import re
from typing import Any

from ..answer_view import fmt as fmt_kind

# what the asker wants made: slides, a report or a page of charts. A plain "report" is not enough (a "weekly report"
# is a dashboard or a brief); it has to be a visual one, or be slides, a deck or an infographic.
_SLIDES = re.compile(r"\b(slides?|slide ?deck|deck|presentation|pptx|power ?point|keynote|pitch)\b", re.I)
_VISUAL_REPORT = re.compile(
    r"\b(graphical|visual|illustrated|illustrative|chart[- ]?(?:filled|rich|heavy)|graph[- ]?(?:filled|rich)|"
    r"infographic\w*|one[- ]pager|visual(?:ise|ize|isation|ization)s?|visually|chart pack|data story|storyboard)\b"
    r"|\b(?:reports?|briefing|summary|overview|analysis|breakdown)\b[^.?!]{0,40}\b(?:with|full of|using|in) "
    r"(?:\w+ ){0,2}(?:charts?|graphs?|visuals?|visualizations?|plots?)\b"
    r"|\b(?:charts?|graphs?|plots?|visuals?)\b[^.?!]{0,30}\b(?:report|briefing|summary|overview)\b",
    re.I)
_SHORT = re.compile(r"\b(?:summar\w*|short(?:er)?|brief|concise|one[- ]pag\w*|at a glance|key points|high[- ]level)\b", re.I)
_DASHBOARD = re.compile(r"\b(dashboards?|scorecards?)\b", re.I)


def asks(text: str) -> str | None:
    """What visual the request asks for: "slides", "report" (a graphical report, an infographic, charts), or None."""
    t = text or ""
    if _SLIDES.search(t) and not re.search(r"\bpitch(?:ed|ing)? (?:in|price)\b", t, re.I):
        return "slides"
    if _VISUAL_REPORT.search(t):
        return "report"
    return None


def instead_of_dashboard(text: str) -> bool:
    """A visual request that is not for a dashboard: "Create a graphical report of sales" is slides-style output, not
    a live dashboard to build ("build a sales dashboard" still is one)."""
    return bool(asks(text)) and not _DASHBOARD.search(text or "")


# --------------------------------------------------------------------------------------------------- the plan

def metric_steps(u: dict[str, Any], spec: Any, period: dict[str, Any] | None, add, have: set[str]) -> None:
    """The extra governed views a visual answer about one metric needs, added to the plan (``add`` is the planner's)."""
    m = spec.name
    if period and period.get("grain") in ("quarter", "month", "year", "ytd"):
        until = period if period.get("grain") in ("quarter", "month") else None
        add("horizon_series", "vis_quarters", metric=m, grain="quarter", periods=8, **({"until": until} if until else {}))
    dims = list(spec.dimensions)[:3]
    primary = u.get("by") or (dims[0] if dims else None)
    ordered = ([primary] if primary else []) + [d for d in dims if d != primary]
    if period:
        for d in ordered[:3]:
            if d == u.get("by") and "breakdown" in have:
                continue  # the answer's own split is the same query
            add("metric_breakdown", f"vis_by_{d}", metric=m, period=period, by=d)
        if primary and period.get("grain") != "ytd":
            from .engine import _year_ago  # noqa: PLC0415

            ya = _year_ago(period)
            if ya:
                add("metric_breakdown", "vis_by_year_ago", metric=m, period=ya, by=primary)
    if primary:
        add("metric_series", "vis_members", metric=m, grain="quarter", by=primary)
    if "forecast" not in have and "forecast_period" not in have:
        if "series" not in have:
            add("metric_series", "vis_series", metric=m, grain="month")
        add("forecast_metric", "vis_forecast", series_key="series" if "series" in have else "vis_series",
            horizon=6, after=["series" if "series" in have else "vis_series"])


# --------------------------------------------------------------------------------------------------- the charts

def _long(labels: list[Any]) -> bool:
    return len(labels) > 6 or max((len(str(x)) for x in labels), default=0) > 12


def ranked_bar(title: str, items: list[tuple[str, float]], kind: str, *, low_wins: bool = False,
               unit: str | None = None) -> dict[str, Any] | None:
    """Items best first, the best one highlighted, horizontal when the labels are long or many."""
    pts = [(str(k), float(v)) for k, v in items if isinstance(v, int | float)]
    if len(pts) < 2:
        return None
    pts.sort(key=lambda p: p[1] if low_wins else -p[1])
    c = {"type": "bar", "title": title, "x": [p[0] for p in pts], "y": [p[1] for p in pts], "format": kind,
         "highlight": pts[0][0]}
    if unit:
        c["y_label"] = unit
    if _long(c["x"]):
        c["horizontal"] = True
    return c


def share_chart(title: str, items: list[tuple[str, float]], kind: str) -> dict[str, Any] | None:
    """A donut of the parts of a whole: only when every part is positive and they are amounts or counts."""
    pts = [(str(k), float(v)) for k, v in items if isinstance(v, int | float)]
    if not 2 <= len(pts) <= 8 or kind == "percent" or any(v <= 0 for _, v in pts):
        return None
    pts.sort(key=lambda p: -p[1])
    return {"type": "donut", "title": title, "x": [p[0] for p in pts], "y": [p[1] for p in pts], "format": kind,
            "highlight": pts[0][0]}


def _pct(a: float, b: float) -> float | None:
    return (a - b) / abs(b) if b else None


def _signed(p: float | None) -> str:
    return "n/a" if p is None else f"{'+' if p > 0 else ''}{p * 100:.1f}%"


def _rows(out: dict[str, Any] | None, dim: str) -> list[tuple[str, float]]:
    return [(str(r.get(dim)), r.get("value")) for r in (out or {}).get("table") or []
            if r.get("value") is not None and r.get(dim) is not None]


def _lower(title: str) -> str:
    return title if title[:2].isupper() else title[:1].lower() + title[1:]


def metric_charts(ctx, spec: Any, filters: list[dict[str, Any]] | None) -> tuple[list[dict[str, Any]], list[tuple[str, str, str | None]]]:
    """The storyboard's charts and headline tiles from the visual steps' outputs (and the answer's own steps)."""
    from .engine import _named  # noqa: PLC0415

    o = ctx.outputs
    kind = spec.format
    name = _named(spec, filters)
    low_wins = not spec.higher_is_better
    charts: list[dict[str, Any]] = []
    tiles: list[tuple[str, str, str | None]] = []
    period_label = ((o.get("contextualize") or {}).get("period") or {}).get("label") or ""

    # headline tiles: the figure, against the period before and a year earlier
    cur, prior, ya = (o.get(k) or {} for k in ("current", "prior", "year_ago"))
    quarters = [p for p in (o.get("vis_quarters") or {}).get("points") or [] if p.get("value") is not None]
    if cur.get("value") is None and quarters:
        cur = {"value": quarters[-1]["value"], "period": {"label": quarters[-1]["label"]}}
        if len(quarters) >= 2:
            prior = {"value": quarters[-2]["value"], "period": {"label": quarters[-2]["label"]}}
        if len(quarters) >= 5:
            ya = {"value": quarters[-5]["value"], "period": {"label": quarters[-5]["label"]}}
    if cur.get("value") is not None:
        tiles.append((f"{name}, {(cur.get('period') or {}).get('label') or period_label}", fmt_kind(cur["value"], kind), None))
        for other, word in ((prior, "on the period before"), (ya, "on a year earlier")):
            if other.get("value") is not None:
                if kind == "percent":
                    d = cur["value"] - other["value"]
                    tiles.append((f"Change {word}", f"{'+' if d > 0 else ''}{d * 100:.1f} pts",
                                  f"from {fmt_kind(other['value'], kind)} in {(other.get('period') or {}).get('label', '')}"))
                else:
                    tiles.append((f"Change {word}", _signed(_pct(cur["value"], other["value"])),
                                  f"from {fmt_kind(other['value'], kind)} in {(other.get('period') or {}).get('label', '')}"))

    # the last eight quarters
    if len(quarters) >= 3:
        first, last = quarters[0], quarters[-1]
        best = max(quarters, key=lambda p: p["value"] if not low_wins else -p["value"])
        if kind == "percent":
            move = f"{'up' if last['value'] >= first['value'] else 'down'} {abs(last['value'] - first['value']) * 100:.1f} pts"
        else:
            ch = _pct(last["value"], first["value"])
            move = f"{'up' if (ch or 0) >= 0 else 'down'} {abs(ch or 0) * 100:.1f}%"
        title = f"{name} {move} over {len(quarters)} quarters, to {fmt_kind(last['value'], kind)} in {last['label']}"
        if best is not last:
            title += f" (best: {best['label']})"
        charts.append({"type": "line", "title": title, "x": [p["label"] for p in quarters],
                       "y": [p["value"] for p in quarters], "format": kind, "markers": True})

    # the split by each approved dimension: a ranking, and a share of the whole where the parts add up
    own = o.get("breakdown") or {}
    split = {k[len("vis_by_"):]: v for k, v in o.items() if k.startswith("vis_by_") and k != "vis_by_year_ago"}
    if own.get("by") and own.get("table"):
        split[own["by"]] = own
    dims = sorted(split, key=lambda d: (d != own.get("by"), d != (o.get("vis_by_year_ago") or {}).get("by"),
                                        list(spec.dimensions).index(d) if d in spec.dimensions else 99))
    for i, d in enumerate(dims):
        items = _rows(split.get(d), d)
        if len(items) < 2:
            continue
        word = d.replace("_", " ")
        top = max(items, key=lambda p: p[1] if not low_wins else -p[1])
        total = sum(v for _, v in items)
        big = max(items, key=lambda p: p[1])
        share = share_chart(_cap(f"{big[0]} made up {big[1] / total:.0%} of {_lower(name)} in {period_label}"), items, kind) \
            if kind != "percent" and total > 0 else None
        if share and i == 0:
            charts.append(share)
        lead = _cap(f"{top[0]} had the {'lowest' if low_wins else 'highest'} {_lower(name)} in {period_label}, "
                f"{fmt_kind(top[1], kind)}")
        bar = ranked_bar(lead, items, kind, low_wins=low_wins)
        if bar:
            bar["title"] = lead if len(lead) <= 90 else f"{_lower(name).capitalize()} by {word}: {top[0]} leads"
            charts.append(bar)
        if i == 0 and o.get("vis_by_year_ago"):
            then = dict(_rows(o["vis_by_year_ago"], d))
            pairs = [(k, v, then.get(k)) for k, v in items if then.get(k) is not None]
            if len(pairs) >= 2:
                pairs.sort(key=lambda p: -p[1] if not low_wins else p[1])
                if kind == "percent":
                    moves = [(k, v - t) for k, v, t in pairs]
                    said = lambda d: f"{'+' if d > 0 else ''}{d * 100:.1f} pts"  # noqa: E731
                else:
                    moves = [(k, _pct(v, t) or 0.0) for k, v, t in pairs if t]
                    said = _signed
                fastest = max(moves, key=lambda p: p[1] if not low_wins else -p[1])
                # the move in words that match its sign and whether up is good for this measure
                verb = ("grew fastest" if fastest[1] > 0 else "fell least") if not low_wins else \
                    ("fell most" if fastest[1] < 0 else "rose least")
                head = _cap(f"{fastest[0]} {verb} on a year earlier ({said(fastest[1])})")
                ya_label = ((o["vis_by_year_ago"].get("period") or {}).get("label")) or "a year earlier"
                charts.append({"type": "bar", "title": head, "x": [k for k, _, _ in pairs], "format": kind,
                               "y": [v for _, v, _ in pairs], "highlight": fastest[0],
                               "series": [{"name": ya_label, "y": [t for _, _, t in pairs]},
                                          {"name": period_label or "Now", "y": [v for _, v, _ in pairs]}]})
                tiles.append((f"Best move by {word}", _cap(fastest[0]), f"{said(fastest[1])} on a year earlier"))
        if i == 0:
            tiles.append((f"{'Lowest' if low_wins else 'Largest'} {word}", _cap(top[0]), f"{fmt_kind(top[1], kind)}"
                          + (f", {top[1] / total:.0%} of the total" if kind != "percent" and total > 0 else "")))

    # each member's trend
    mem = o.get("vis_members") or {}
    if mem.get("members") and len(mem["members"]) >= 2:
        series_by = {k: {str(p["period"])[:10]: p.get("value") for p in v} for k, v in mem["members"].items()}
        xs = sorted({x for s in series_by.values() for x in s})[-8:]
        if len(xs) >= 3:
            # complete quarters only: the latest one the data covers fully is the last on the chart
            end = quarters[-1] if quarters else None
            if end:
                from ..answer_view import as_date  # noqa: PLC0415

                last_q = next((x for x in reversed(xs) if as_date(x) and _qlabel(as_date(x)) == end["label"]), None)
                if last_q:
                    xs = [x for x in xs if x <= last_q][-8:]
            lines = sorted(({"name": k, "y": [s.get(x) for x in xs]} for k, s in series_by.items()),
                           key=lambda ln: -(ln["y"][-1] or 0))[:6]
            word = str(mem.get("by") or "").replace("_", " ")
            lead = lines[0]["name"]
            charts.append({"type": "line", "title": f"{_lower(name).capitalize()} by {word}, quarter by quarter: "
                           f"{lead} leads", "x": [_qlabel(as_date_(x)) for x in xs], "series": lines, "format": kind})

    # where it is heading
    f = o.get("vis_forecast") or {}
    hist = [p for p in ((o.get("vis_series") or o.get("series") or {}).get("points") or []) if p.get("value") is not None]
    if f.get("table") and hist and not any(c.get("type") == "forecast" for c in charts):
        last = f["table"][-1]
        from .engine import _month_label  # noqa: PLC0415

        verb = "are" if name.endswith("s") and not name.endswith(("ss", "us", "is")) else "is"
        a_month = "" if kind == "percent" else " a month"
        charts.append({"type": "forecast", "title": f"{name} {verb} on course for {fmt_kind(last['yhat'], kind)}{a_month} by "
                       f"{_month_label(last['period'])}", "x": [r["period"] for r in f["table"]],
                       "y": [r["yhat"] for r in f["table"]], "lo": [r["lo"] for r in f["table"]],
                       "hi": [r["hi"] for r in f["table"]], "format": kind,
                       "history_x": [p["period"] for p in hist[-18:]], "history_y": [p["value"] for p in hist[-18:]]})
        tiles.append((f"Forecast{' for the month' if a_month else ''}, {_month_label(last['period'])}", fmt_kind(last["yhat"], kind),
                      f"{int(f.get('level', 0.8) * 100)}% interval {fmt_kind(last['lo'], kind)} to {fmt_kind(last['hi'], kind)}"))
    return charts, tiles[:5]


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def as_date_(x: Any):
    from ..answer_view import as_date  # noqa: PLC0415

    return as_date(x)


def _qlabel(d) -> str:
    return f"Q{(d.month - 1) // 3 + 1} {d.year}" if d else ""


_YEARISH = re.compile(r"^(?:19|20)\d{2}$")


_RANGE_END = re.compile(
    r"^(?P<a>.*?)[\s,;:(\[–—-]*\b(?P<end>low|high|min(?:imum)?|max(?:imum)?|lower|upper|from|to|start|end)\b"
    r"(?:\s*(?:end|bound|estimate|range))?[\s)\]]*(?P<b>.*)$", re.I)
_LOW_END = {"low", "min", "minimum", "lower", "from", "start"}


def _range_key(label: str) -> tuple[str, str] | None:
    """('cost per subscriber', 'low') from "Cost per subscriber, low", "Low cost per subscriber" or "Cost per
    subscriber (max)"; None when the label names no end of a range."""
    m = _RANGE_END.match(label.strip())
    if not m:
        return None
    base = " ".join(f"{m['a']} {m['b']}".replace(",", " ").split()).strip(" -–—:;()[]")
    if not base:
        return None
    return base, "low" if m["end"].lower() in _LOW_END else "high"


def measures(cols: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The table's measures: one per figure column, except that the two ends of a range ("…, low" and "…, high")
    make one measure with both columns, so a range is drawn once, as a range, not as two near-identical charts."""
    keys = {i: _range_key(str(c.get("label") or "")) for i, c in enumerate(cols)}
    out: list[dict[str, Any]] = []
    used: set[int] = set()
    for i, c in enumerate(cols):
        if i == 0 or i in used or c.get("kind") == "text" or c.get("name") in ("source", "sources"):
            continue
        k = keys[i]
        pair = next((j for j, kj in keys.items() if j != i and j not in used and k and kj and kj[0].lower() == k[0].lower()
                     and kj[1] != k[1] and cols[j].get("kind") == c.get("kind")), None) if k else None
        if pair is not None:
            lo, hi = (i, pair) if k[1] == "low" else (pair, i)
            used |= {i, pair}
            name = k[0][:1].upper() + k[0][1:]  # its case as written ("CPA" stays CPA)
            out.append({"label": name, "col": c, "lo": lo, "hi": hi})
        else:
            used.add(i)
            out.append({"label": str(c.get("label") or c.get("name")), "col": c, "lo": i, "hi": i})
    return out


def short_names(items: list[str]) -> dict[str, str]:
    """Each item's name for a title or a tile: without its bracketed qualifier ("Organic (owned social, SEO)" reads
    "Organic"), unless that would make two items read the same."""
    cut = {x: (re.sub(r"\s*[(\[][^)\]]*[)\]]", "", x).strip() or x) for x in items}
    counts: dict[str, int] = {}
    for v in cut.values():
        counts[v.lower()] = counts.get(v.lower(), 0) + 1
    return {x: (v if counts[v.lower()] == 1 else x) for x, v in cut.items()}


def _names(items: list[str]) -> str:
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return f"{len(items)} options"


def distinct_rows(cols: list[dict[str, Any]], rows: list[list[Any]]) -> list[list[Any]]:
    """The rows with each item's name made unique: two rows named alike ("Meta Lead Ads" for B2C and for B2B) take
    the first text column that tells them apart ("Meta Lead Ads (B2B)"), else a number, so no two items are drawn on
    one row of a chart or named twice in a title."""
    names = [str(r[0]) for r in rows]
    if len(set(n.lower() for n in names)) == len(names):
        return rows
    texts = [i for i, c in enumerate(cols) if i and c.get("kind") == "text" and c.get("name") not in ("source", "sources")]
    out = [list(r) for r in rows]
    groups: dict[str, list[int]] = {}
    for k, n in enumerate(names):
        groups.setdefault(n.lower(), []).append(k)
    for idx in groups.values():
        if len(idx) < 2:
            continue
        col = next((i for i in texts if len({str(rows[k][i] or "").strip().lower() for k in idx}) == len(idx)
                    and all(str(rows[k][i] or "").strip() for k in idx)), None)
        for n, k in enumerate(idx, 1):
            extra = " ".join(str(rows[k][col]).split())[:40] if col is not None else str(n)
            out[k][0] = f"{names[k]} ({extra})"
    return out


def _measure_points(m: dict[str, Any], rows: list[list[Any]]) -> list[tuple[str, float, float]]:
    """(item, low, high) for each row with a figure; a row with only one end uses it for both."""
    pts = []
    for r in rows:
        a, b = r[m["lo"]], r[m["hi"]]
        a = a if isinstance(a, int | float) else None
        b = b if isinstance(b, int | float) else None
        if a is None and b is None or r[0] is None:
            continue
        a, b = (a if a is not None else b), (b if b is not None else a)
        pts.append((str(r[0]), float(min(a, b)), float(max(a, b))))
    return pts


def table_charts(cols: list[dict[str, Any]], rows: list[list[Any]]) -> tuple[list[dict[str, Any]], list[tuple[str, str, str | None]]]:
    """Charts and tiles from a figures table (web research), built to hold up on messy tables: the two ends of a range
    make one range chart; a measure only a few items report becomes a tile, not a one-bar chart; ties are named
    together; every bar carries its value. Each chart's title states the takeaway, best against worst; each tile
    leads with the figure, then what it is and who holds it."""
    from .web_research import _fmt, lower_is_better  # noqa: PLC0415

    charts: list[dict[str, Any]] = []
    tiles: list[tuple[str, str, str | None]] = []
    if not cols or not rows:
        return charts, tiles
    rows = distinct_rows(cols, rows)
    label = cols[0]["label"]
    n_items = len({str(r[0]) for r in rows if r and r[0] is not None})
    years = all(_YEARISH.match(str(r[0]).strip()) for r in rows if r and r[0] is not None) and len(rows) >= 3
    ranked: list[tuple[int, dict[str, Any], tuple[str, str, str | None]]] = []
    for m in measures(cols):
        c = m["col"]
        kind = {"percent": "percent", "currency": "currency"}.get(c.get("kind"), "number")
        unit = c.get("unit") if c.get("unit") and kind == "number" else None
        f = lambda v, c=c: _fmt(v, c["kind"], c.get("unit"))  # noqa: E731
        is_range = m["lo"] != m["hi"]
        pts = _measure_points(m, rows)

        def show(lo: float, hi: float, f=f) -> str:
            return f(lo) if abs(hi - lo) <= 1e-9 * max(1.0, abs(hi)) else f"{f(lo)}–{f(hi)}"

        if not pts:
            continue
        mid = {p[0]: (p[1] + p[2]) / 2 for p in pts}
        word = _lower(m["label"])
        if years and len(pts) >= 3:
            pts.sort(key=lambda p: p[0])
            ys = [mid[p[0]] for p in pts]
            ch = _pct(ys[-1], ys[0]) if kind != "percent" else None
            move = (f"{'up' if (ch or 0) >= 0 else 'down'} {abs(ch or 0):.0%} from {pts[0][0]}" if ch is not None else
                    f"from {show(pts[0][1], pts[0][2])} in {pts[0][0]}")
            line: dict[str, Any] = {"type": "line", "title": f"{m['label']} reached {show(pts[-1][1], pts[-1][2])} in "
                                    f"{pts[-1][0]}, {move}", "x": [p[0] for p in pts], "format": kind, "markers": True,
                                    **({"y_label": unit} if unit else {})}
            if is_range:
                line["series"] = [{"name": "Low", "y": [p[1] for p in pts]}, {"name": "High", "y": [p[2] for p in pts]}]
                line["y"] = ys
            else:
                line["y"] = ys
            charts.append(line)
            tiles.append((f"{m['label']}, {pts[-1][0]}", show(pts[-1][1], pts[-1][2]), move))
            continue
        low = lower_is_better({**c, "label": m["label"]})
        pts.sort(key=lambda p: mid[p[0]] if low else -mid[p[0]])
        nick = short_names([p[0] for p in pts])
        best_v = mid[pts[0][0]]
        tied = [p[0] for p in pts if abs(mid[p[0]] - best_v) <= 1e-9 * max(1.0, abs(best_v))]
        best, worst = pts[0], pts[-1]
        most = "lowest" if low else "highest"
        named = [nick[x] for x in tied]
        tile = (f"{_cap(most)} {word}", show(best[1], best[2]), _names(named) if len(named) <= 2 else ", ".join(named[:3]))
        # a figure only one or two of many items report is a headline number, not a comparison
        if len(pts) < 2 or (len(pts) < 3 and n_items > 3):
            if len(pts) == 1:  # one item's own figure, not the best of many
                tile = (m["label"], show(best[1], best[2]), f"Only {nick[best[0]]} has a figure")
            ranked.append((len(pts), {}, tile))
            continue
        lead = (f"{named[0]} has the {most} {word}" if len(tied) == 1 else
                f"{_names(named)} tie for the {most} {word}")
        bracketed = word.rstrip().endswith(")")  # "monthly price (2,500 contacts)": the figure follows a comma instead
        title = f"{lead}, {show(best[1], best[2])}" if bracketed else f"{lead} ({show(best[1], best[2])})"
        if len(tied) < len(pts):
            title += (f"; {nick[worst[0]]} has the {'highest' if low else 'lowest'}"
                      + (f", {show(worst[1], worst[2])}" if bracketed else f" ({show(worst[1], worst[2])})"))
        xs = [p[0] for p in pts]
        if is_range:
            chart = {"type": "bar", "title": title, "x": xs, "format": kind, "range": True,
                     "y": [mid[x] for x in xs], "highlight": tied if len(tied) > 1 else tied[0],
                     "series": [{"name": "Low end", "y": [p[1] for p in pts]}, {"name": "High end", "y": [p[2] for p in pts]}]}
            if _long(xs):
                chart["horizontal"] = True
        else:
            chart = ranked_bar(title, [(p[0], p[1]) for p in pts], kind, low_wins=low, unit=unit) or {}
            if chart and len(tied) > 1:
                chart["highlight"] = tied
        if unit and chart and not chart.get("horizontal"):  # a horizontal chart's y axis holds the names, not the unit
            chart["y_label"] = unit
        elif chart:
            chart.pop("y_label", None)
        if chart:
            charts.append(chart)
        ranked.append((len(pts) + 100, chart, tile))
        values = [p[2] for p in pts]
        total = sum(values)
        if not is_range and kind == "percent" and 0.9 <= total <= 1.1 and all(v > 0 for v in values) and len(pts) <= 8:
            order = sorted(pts, key=lambda p: -p[2])
            charts.append({"type": "donut", "title": f"Share of {word} by {label.lower()}", "x": [p[0] for p in order],
                           "y": [p[2] for p in order], "format": "percent", "highlight": order[0][0],
                           "parts_of_whole": True})
        elif not is_range and kind in ("currency", "number") and all(v > 0 for v in values) and 3 <= len(pts) <= 8 \
                and not _PER_UNIT.search(f"{c.get('label', '')} {c.get('unit') or ''}") and re.search(r"\b(revenue|sales|spend|size|market|volume|units|shipments|users|subscribers|count)\b",
                              str(c.get("label", "")), re.I):
            share = share_chart(f"{best[0]} holds {best[2] / total:.0%} of the {word} listed",
                                [(p[0], p[2]) for p in pts], kind)
            if share:
                charts.append(share)
    # the tiles: measures most items report first, one tile per measure, at most five
    for _, _, t in sorted(ranked, key=lambda x: -x[0]):
        if t not in tiles:
            tiles.append(t)
    return [ch for ch in charts if _drawable(ch)], tiles[:5]


# a figure per something (revenue per subscriber, price per seat, an average): its parts make no whole to share out
_PER_UNIT = re.compile(r"\b(?:per|each|average|avg|mean|median|rate|ratio|price|cost|arpu|cpa|cpc|cpm)\b|/", re.I)


def _drawable(c: dict[str, Any]) -> bool:
    """A chart worth showing: two or more points, and not every one of them zero."""
    ys = [v for v in (c.get("y") or []) if isinstance(v, int | float)]
    ys += [v for s in c.get("series") or [] for v in s.get("y") or [] if isinstance(v, int | float)]
    return len(c.get("x") or []) >= 2 and any(v != 0 for v in ys)


_RECOMMEND = re.compile(r"\b(?:recommend\w*|should (?:we|i|they)|best (?:option|choice|bet|approach|channel|way)|"
                        r"which (?:one|option|channel|provider)s? (?:to|should)|advi[cs]e|what to (?:choose|pick|use|do))\b",
                        re.I)


def wants_recommendation(text: str) -> bool:
    return bool(_RECOMMEND.search(text or ""))


def table_recommendation(cols: list[dict[str, Any]], rows: list[list[Any]]) -> str | None:
    """The option the figures favour, computed from the table: the item ranked best on average across the measures
    (lower is better for a cost), with the measures it leads. None when fewer than two measures compare three or more
    items, or no item stands out."""
    from .web_research import lower_is_better  # noqa: PLC0415

    rows = distinct_rows(cols, rows)
    ranks: dict[str, list[float]] = {}
    leads: dict[str, list[str]] = {}
    names: list[str] = []
    used = 0
    for m in measures(cols):
        pts = _measure_points(m, rows)
        if len(pts) < 3:
            continue
        low = lower_is_better({**m["col"], "label": m["label"]})
        key = lambda p, low=low: (p[1] + p[2]) / 2 if low else -(p[1] + p[2]) / 2  # noqa: E731
        order = sorted(pts, key=key)
        used += 1
        names.append(_lower(m["label"]))
        for p in order:  # tied items share the better rank
            k = next(j for j, q in enumerate(order) if key(q) == key(p))
            ranks.setdefault(p[0], []).append(k / max(1, len(order) - 1))
            if k == 0:
                leads.setdefault(p[0], []).append(_lower(m["label"]))
    if used == 0:
        return None
    # an item is judged on every measure (two or fewer), or all but one: one good figure where the others have none
    # must not outrank an item measured on everything
    need = used if used <= 2 else used - 1
    scored = sorted(((sum(v) / len(v), item) for item, v in ranks.items() if len(v) >= need))
    if not scored:
        return None
    item = scored[0][1]
    led = leads.get(item) or []
    item = short_names(list(ranks))[item]
    def join(xs: list[str]) -> str:
        return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]

    if used == 1:
        return f"On these figures, go with {item}: it has the best {led[0]}." if led else None
    if led:
        why = f"it is best on {join(led)}" + (f" ({len(led)} of the {used} measures)" if len(led) < used else "")
    else:
        why = f"it ranks best overall across {join(names)}"
    return f"On these figures, go with {item}: {why}."


# --------------------------------------------------------------------------------------------------- the result

def _same(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Two charts of the same figures (the answer's own quarter bars and the storyboard's quarter line)."""
    if a.get("series") or b.get("series") or a.get("type") == "forecast" or b.get("type") == "forecast":
        return a.get("type") == b.get("type") == "forecast"
    xa, xb = [str(x) for x in a.get("x") or []], [str(x) for x in b.get("x") or []]
    if a.get("type") == "donut" or b.get("type") == "donut":
        return a.get("type") == b.get("type") and set(xa) == set(xb)
    if set(xa) != set(xb):
        return False
    ya = dict(zip(xa, a.get("y") or [], strict=False))
    yb = dict(zip(xb, b.get("y") or [], strict=False))
    return all(isinstance(ya[k], int | float) and isinstance(yb.get(k), int | float) and abs(ya[k] - yb[k]) <= 1e-6 * max(1.0, abs(ya[k]))
               for k in ya)


def _notes(c: dict[str, Any]) -> list[str]:
    """Two or three lines under a slide's chart: the extremes and the spread, from the chart's own data."""
    kind = c.get("format", "number")
    xs, ys = c.get("x") or [], c.get("y") or []
    pts = [(str(x), y) for x, y in zip(xs, ys, strict=False) if isinstance(y, int | float)]
    if c.get("type") == "forecast" and c.get("lo") and c.get("hi"):
        from ..answer_view import period_label  # noqa: PLC0415

        return [f"Forecast for {period_label(xs[-1])}: {fmt_kind(ys[-1], kind)}.",
                f"Likely range: {fmt_kind(c['lo'][-1], kind)} to {fmt_kind(c['hi'][-1], kind)}.",
                "Dotted line: the forecast; shaded: the interval; grey: what happened."]
    if c.get("series") and c.get("type") == "line":
        lines = [s for s in c["series"] if s.get("y") and isinstance(s["y"][-1], int | float)]
        return [f"{s['name']}: {fmt_kind(s['y'][-1], kind)} in {xs[-1]}" for s in lines[:4]]
    if c.get("range"):
        out = []
        for x, a, b in list(zip(xs, c["series"][0]["y"], c["series"][-1]["y"], strict=False))[:4]:
            if isinstance(a, int | float) and isinstance(b, int | float):
                fa, fb = (fmt_kind(v, kind).replace(".00", "").replace(".0%", "%") for v in (a, b))
                out.append(f"{x}: {fa}" if a == b else f"{x}: {fa} to {fb}")
        return out + [f"{len(xs)} compared; bars run from the low to the high end of each range."]
    if c.get("series") and c.get("type") == "bar":
        then, now = c["series"][0], c["series"][-1]
        out = []
        for x, a, b in list(zip(xs, then["y"], now["y"], strict=False))[:4]:
            if isinstance(a, int | float) and isinstance(b, int | float):
                out.append(f"{x}: {fmt_kind(a, kind)} → {fmt_kind(b, kind)}")
        return out
    if len(pts) < 2:
        return []
    if c.get("type") == "donut":
        total = sum(y for _, y in pts)
        if c.get("parts_of_whole"):
            return [f"{x}: {fmt_kind(y, kind)}" for x, y in pts[:4]]
        return [f"{x}: {y / total:.0%} ({fmt_kind(y, kind)})" for x, y in pts[:4]] if total else []
    if c.get("type") == "line":
        hi = max(pts, key=lambda p: p[1])
        lo = min(pts, key=lambda p: p[1])
        return [f"Latest: {fmt_kind(pts[-1][1], kind)} ({pts[-1][0]}).", f"High: {fmt_kind(hi[1], kind)} ({hi[0]}).",
                f"Low: {fmt_kind(lo[1], kind)} ({lo[0]})."]
    first, last = pts[0], pts[-1]
    out = [f"{first[0]}: {fmt_kind(first[1], kind)}.", f"{last[0]}: {fmt_kind(last[1], kind)}."]
    if kind != "percent" and last[1] and last[1] > 0 and first[1] / last[1] >= 1.1:
        out.append(f"{first[0]} is {first[1] / last[1]:.1f}× {last[0]}.")
    out.append(f"{len(pts)} compared.")
    return out


def research_addendum(text: str) -> str:
    """Extra instructions for web research when the asker wants slides or a graphical report: always the figures
    table, as full as the sources allow, and years in the first column when the figures run over time."""
    if not asks(text):
        return ""
    return ("\nThe asker wants this as slides or a graphical report, so the figures matter most: always end with the "
            "```json figures block when any source states figures, with up to twelve items and as many comparable measures "
            "(two to five columns of figures) as the sources support, items named plainly and briefly. When the figures run over time, put one row per "
            "year and the year in the first column.")


def apply(ctx, out: dict[str, Any]) -> dict[str, Any]:
    """When the request asks for a visual, turn the answer into a storyboard: more charts with takeaway titles, the
    headline tiles, and one slide per chart (``out["visual"]``). Any other answer is returned as it was."""
    o = ctx.outputs
    u = o.get("understand") or {}
    want = asks(str(u.get("question") or out.get("question") or ""))
    if not want or not isinstance(out, dict) or out.get("status") not in ("complete",):
        return out
    extra: list[dict[str, Any]] = []
    tiles: list[tuple[str, str, str | None]] = []
    c = o.get("contextualize") or {}
    if c.get("metrics") and u.get("metrics"):
        from ..semantic import MetricSpec  # noqa: PLC0415

        spec = MetricSpec.model_validate(c["metrics"][0]["spec"])
        try:
            extra, tiles = metric_charts(ctx, spec, u.get("filters"))
        except Exception as exc:  # noqa: BLE001 - the answer stands without its extra views; said in its assumptions
            out.setdefault("supporting", {}).setdefault("assumptions", []).append(
                f"Some of the extra views for the slides could not be drawn: {type(exc).__name__}.")
    table = (out.get("supporting") or {}).get("web_table") or ((out.get("supporting") or {}).get("research_data") or {}).get("table")
    recommendation = None
    if table and table.get("columns"):
        extra, tiles = table_charts(table["columns"], table["rows"])
        if wants_recommendation(str(u.get("question") or out.get("question") or "")):
            recommendation = table_recommendation(table["columns"], table["rows"]) or _stated_recommendation(out)
    own = [ch for ch in out.get("charts") or [] if ch.get("x")]
    if table:  # the research answer's own sorted bars are replaced by the ranked, titled ones
        own = []
    charts: list[dict[str, Any]] = []
    for ch in extra + own:
        if not any(_same(ch, k) for k in charts):
            charts.append(ch)
    # "summarized": the few charts that carry the answer, not every view
    charts = charts[:4 if u.get("summarized") or _SHORT.search(str(u.get("question") or "")) else 8]
    out["charts"] = charts
    title = str(u.get("question") or out.get("question") or "")
    if table and table.get("title") and (u.get("parent") or not _title(title).strip() or _title(title) == title):
        title = str(table["title"])  # a follow-up ("make it a slide") is about the figures, not the request
    slides = [{"title": ch["title"], "chart": i, "notes": _notes(ch)} for i, ch in enumerate(charts)]
    out["visual"] = {"format": want, "title": _title(title), "kpis": [{"label": a, "value": b, "note": n} for a, b, n in tiles],
                     "slides": slides, **({"recommendation": recommendation} if recommendation else {})}
    sup = out.setdefault("supporting", {})
    sup["charts_inline"] = min(6, len(charts))
    if not charts:
        out.setdefault("explanation", []).append(
            {"kind": "paragraph", "text": "There is nothing to chart in this answer: it rests on no figures that can "
             "be compared. Name a metric, or ask for the figures behind it, and Lyst will chart them."})
    else:
        word = {"slides": "slide deck", "report": "graphical report"}[want]
        sup.setdefault("assumptions", []).append(
            f"You asked for a {word}: Lyst drew {len(charts)} chart{'s' if len(charts) != 1 else ''} from the "
            "same governed data and sources as the answer. Download them as slides or a PDF report from Download.")
    return out


def _stated_recommendation(out: dict[str, Any]) -> str | None:
    """The answer's own first recommendation (a research report's), when it has one."""
    for b in out.get("explanation") or []:
        if "recommend" in str(b.get("heading") or "").lower() and b.get("items"):
            return str(b["items"][0]).strip() or None
    return None


def _title(question: str) -> str:
    t = re.sub(r"^\s*(?:please\s+)?(?:can you\s+|could you\s+)?(?:make|create|build|give|generate|prepare|produce|"
               r"put together|draft|design|show)\s+(?:me\s+|us\s+)?(?:a\s+|an\s+|the\s+|some\s+)?", "", question, flags=re.I)
    t = re.sub(r"^(?:(?:visual|graphical|illustrated|chart[- ]filled|short|quick|one[- ]page|executive)\s+)*"
               r"(?:slide ?deck|slides?|deck|presentation|report|infographic|one[- ]pager|overview|summary|charts?)\s+"
               r"(?:on|about|of|for|showing|covering|that shows)\s+", "", t, flags=re.I)
    t = t.strip().rstrip("?.!")
    return (t[:1].upper() + t[1:]) if t else question


__all__ = ["apply", "asks", "instead_of_dashboard", "metric_charts", "metric_steps", "ranked_bar", "research_addendum",
           "share_chart", "table_charts", "table_recommendation", "wants_recommendation"]
