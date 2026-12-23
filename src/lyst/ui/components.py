# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Reusable pieces: the answer layout, charts, tables, status chips.

The UI is an HTTP client (decision 0003), so the reading of an answer here (trust line, caveats, breakdown
chart, headings) mirrors ``lyst.answer_view``, which the downloads use; test_deliverables holds the two equal."""

from __future__ import annotations

import re
from html import escape
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

STATUS = {
    "queued": ("Queued", "gray", ":material/schedule:"),
    "running": ("Running", "blue", ":material/progress_activity:"),
    "paused": ("Paused", "orange", ":material/pause:"),
    "awaiting_approval": ("Needs approval", "orange", ":material/approval:"),
    "done": ("Done", "green", ":material/check:"),
    "failed": ("Failed", "red", ":material/error:"),
    "cancelled": ("Cancelled", "gray", ":material/block:"),
}


def md(text: object) -> str:
    """Text for st.markdown: Streamlit renders $...$ as LaTeX, so "$25.41M ... $25.10M" became math.
    Every model- or data-derived string shown as markdown goes through this."""
    return str(text).replace("\\", "\\\\").replace("$", "\\$")


def bullets(items: list) -> str:
    return "\n".join(f"- {md(e)}" for e in items)


def explanation_markdown(r: dict[str, Any]) -> str:
    """The text under an answer's lead as Markdown: a paragraph per idea, a bulleted list for parallel findings, a
    numbered list for a ranking, each block apart so it keeps its line breaks on any width. Mirrors
    ``answer_view.explanation_markdown`` (the downloads)."""
    out = []
    for b in r.get("explanation") or []:
        if not isinstance(b, dict):
            continue
        head = f"**{md(b['heading'])}**\n\n" if b.get("heading") else ""
        if b.get("kind") in ("bullets", "numbered") and b.get("items"):
            mark = (lambda i: f"{i}.") if b["kind"] == "numbered" else (lambda i: "-")
            out.append(head + "\n".join(f"{mark(i)} {md(x)}" for i, x in enumerate(b["items"], 1)))
        elif b.get("text"):
            out.append(head + md(b["text"]))
    return "\n\n".join(out)


def lead_and_rest(text: object) -> tuple[str, str]:
    """An answer's first paragraph (the finding, shown large) and anything after it (shown as body text), so a
    wording with line breaks never turns into one long heading."""
    parts = [x.strip() for x in str(text or "").replace("\r", "").split("\n\n") if x.strip()]
    if not parts:
        return "", ""
    return " ".join(parts[0].split("\n")), "\n\n".join(parts[1:])


# The answer box: the lead reads as the finding at every width (smaller on a phone, so a two-sentence lead is not
# ten lines of heading), the text under it keeps paragraph and list spacing, and a chart's title states its takeaway.
CSS = """
[class*="st-key-lyst_answer_"] h4 {font-size: clamp(1.12rem, .98rem + .55vw, 1.38rem); line-height: 1.38;
  font-weight: 650; letter-spacing: -.005em; margin: .15rem 0 .6rem; padding: 0; text-wrap: pretty; max-width: 60ch;}
[class*="st-key-lyst_answer_"] [data-testid="stMarkdownContainer"] p {line-height: 1.55; max-width: 72ch;}
[class*="st-key-lyst_answer_"] [data-testid="stMarkdownContainer"] ol,
[class*="st-key-lyst_answer_"] [data-testid="stMarkdownContainer"] ul {margin: .1rem 0 .6rem; padding-left: 1.4rem;
  max-width: 72ch;}
[class*="st-key-lyst_answer_"] [data-testid="stMarkdownContainer"] li {margin: .12rem 0; line-height: 1.5;
  padding-left: .15rem; font-variant-numeric: tabular-nums;}
.lyst-chart-title {font-weight: 600; font-size: .95rem; line-height: 1.4; color: var(--lyst-text, inherit);
  margin: .5rem 0 0;}
.lyst-usage {display: grid; gap: .3rem; padding: .65rem .85rem; margin: 0 0 1rem; border: 1px solid var(--lyst-border);
  border-radius: var(--lyst-radius-md); background: var(--lyst-surface); max-width: 72ch;}
.lyst-usage-model {font-size: var(--lyst-size-sm); line-height: 1.45; font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;}
.lyst-usage-model b {font-weight: 600;}
@media (max-width: 640px) {
  [class*="st-key-lyst_answer_"] h4 {font-size: 1.08rem;}
  .lyst-chart-title {font-size: .9rem;}
}
"""

OUTCOME = {
    "needs_input": ("Needs your input", "orange", ":material/help:"),
    "unverified": ("Not verified", "red", ":material/gpp_maybe:"),
    "resolved": ("Resolved", "gray", ":material/task_alt:"),  # needed someone; they picked what Lyst should do
}


def task_state(status: str, outcome: str | None = None) -> tuple[str, str, str | None]:
    """One label for a task everywhere: a finished run that needs input or failed verification is not 'Done'."""
    if status == "done" and outcome in OUTCOME:
        return OUTCOME[outcome]
    return STATUS.get(status, (status, "gray", None))


def status_badge(status: str, outcome: str | None = None) -> None:
    label, color, icon = task_state(status, outcome)
    st.badge(label, color=color, icon=icon)


def _mode() -> str:
    try:
        return st.context.theme.type or "light"
    except Exception:  # noqa: BLE001 - outside a browser session
        return "light"


def _alt(c: dict[str, Any]) -> str:
    """A text equivalent of the chart for screen readers: what it shows, its range and its last value."""
    ys = [v for v in (c.get("y") or []) if isinstance(v, int | float)]
    xs = c.get("x") or []
    if not ys:
        return str(c.get("title") or "Chart")
    fmt = c.get("format", "number")
    show = (lambda v: f"{v:.1%}") if fmt == "percent" else (lambda v: f"{v:,.4g}")
    kind = {"forecast": "Forecast", "bar": "Bar chart", "donut": "Donut chart"}.get(c.get("type"), "Line chart")
    text = (f"{kind}: {c.get('title', '')}. {len(ys)} points from {xs[0] if xs else ''} to {xs[-1] if xs else ''}; "
            f"lowest {show(min(ys))}, highest {show(max(ys))}, last {show(ys[-1])}.")
    lines = [x for x in c.get("series") or [] if isinstance(x, dict) and x.get("y")]
    if len(lines) > 1:  # name each line and where it ends
        text += " Lines: " + "; ".join(
            f"{x.get('name') or f'Series {i + 1}'} ending at {show(x['y'][-1])}" for i, x in enumerate(lines)
            if isinstance(x["y"][-1], int | float)) + "."
    return text


def chart(c: dict[str, Any]) -> None:
    """An analytical chart in Lyst's theme: the accent for the measure, a muted line for history, the forecast as a
    dotted line inside a shaded interval, and the latest point marked so the eye lands on what changed."""
    from lyst.ui import tokens  # noqa: PLC0415

    mode = _mode()
    col = tokens.colors(mode)
    accent = tokens.series(mode)[0]
    fig = go.Figure()
    if c["type"] == "forecast":
        fig.add_scatter(x=c.get("history_x", []), y=c.get("history_y", []), mode="lines", name="Actual",
                        line={"color": col["text-muted"], "width": 1.6})
        fig.add_scatter(x=c["x"] + c["x"][::-1], y=c["hi"] + c["lo"][::-1], fill="toself", mode="lines",
                        line={"width": 0}, fillcolor=accent, opacity=0.16, name="Interval", hoverinfo="skip")
        fig.add_scatter(x=c["x"], y=c["y"], mode="lines", line={"dash": "dot", "color": accent, "width": 2},
                        name="Forecast")
    elif c["type"] == "donut":
        # the parts of a whole: the part the title names in the accent, the rest in the categorical colours
        palette = tokens.series(mode)
        colours = [accent if str(x) == str(c.get("highlight")) else palette[(i % (len(palette) - 1)) + 1]
                   for i, x in enumerate(c["x"])]
        fig.add_pie(labels=[str(x) for x in c["x"]], values=c["y"], hole=0.58, sort=False, direction="clockwise",
                    marker={"colors": colours, "line": {"color": col["bg"], "width": 2}}, textinfo="percent", texttemplate="%{percent:.0%}",
                    textfont={"size": 12}, hovertemplate="%{label}: %{value:,.4s} (%{percent})<extra></extra>")
    elif c["type"] == "bar" and c.get("series"):
        # paired bars: each member then (muted) and now (the accent), side by side
        palette = tokens.series(mode)
        for i, sr in enumerate(c["series"]):
            last = i == len(c["series"]) - 1
            fig.add_bar(x=c["x"], y=sr["y"], name=str(sr.get("name") or f"Series {i + 1}"),
                        marker={"color": accent if last else col["text-muted"], "opacity": 1 if last else 0.45})
        fig.update_layout(barmode="group")
    elif c["type"] == "bar":
        ys = c["y"]
        if c.get("delta") and c.get("format") == "percent":  # a change in a rate is in points, not percent
            ys = [None if v is None else v * 100 for v in ys]
        colour: Any = accent
        if c.get("highlight") is not None and str(c["highlight"]) in map(str, c["x"]):
            # the bar the title's takeaway names is in the accent; the rest stay quiet, for comparison
            h = col["text-muted"].lstrip("#")
            quiet = f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},.42)"
            colour = [accent if str(x) == str(c["highlight"]) else quiet for x in c["x"]]
        horizontal = bool(c.get("horizontal"))
        fig.add_bar(x=ys[::-1] if horizontal else c["x"], y=[str(x) for x in c["x"]][::-1] if horizontal else ys,
                    orientation="h" if horizontal else "v", name=c["title"],
                    marker={"color": colour[::-1] if horizontal and isinstance(colour, list) else colour},
                    hovertemplate="%{x}: %{y:+.1f} pts<extra></extra>" if c.get("delta") and c.get("format") == "percent"
                    and not horizontal else None)
    elif lines := [x for x in c.get("series") or [] if isinstance(x, dict) and x.get("y")]:
        # one line per series on the shared x (a trend by region, two metrics indexed to 100), in the categorical
        # colours in order, named in the legend; no latest-point marker, which would mean nothing among several
        palette = tokens.series(mode)
        for i, ln in enumerate(lines):
            fig.add_scatter(x=c["x"], y=ln["y"], mode="lines", name=str(ln.get("name") or f"Series {i + 1}"),
                            line={"color": palette[i % len(palette)], "width": 2})
    else:
        fig.add_scatter(x=c["x"], y=c["y"], mode="lines+markers" if c.get("markers") else "lines",
                        line={"color": accent, "width": 2}, marker={"size": 6, "color": accent}, name=c["title"])
        if c.get("x") and c.get("y"):  # the latest observation, marked
            fig.add_scatter(x=[c["x"][-1]], y=[c["y"][-1]], mode="markers", showlegend=False, hoverinfo="skip",
                            marker={"size": 7, "color": accent, "line": {"color": col["bg"], "width": 2}})
    multi = c["type"] in ("line", "bar") and len(c.get("series") or []) > 1
    points = c["type"] == "bar" and c.get("delta") and c.get("format") == "percent"
    horizontal = c["type"] == "bar" and bool(c.get("horizontal"))
    tall = horizontal and len(c["x"]) > 6
    fig.update_layout(**tokens.plotly_layout(mode, fmt="number" if points else c.get("format", "number")),
                      height=(min(520, 90 + 34 * len(c["x"])) if tall else 300 if multi else 280),
                      showlegend=c["type"] in ("forecast", "donut") or multi,
                      hovermode="closest" if c["type"] in ("bar", "donut") else "x unified")
    if horizontal:  # the value axis runs across, so its format moves to x
        fmt_ = c.get("format", "number")
        fig.update_xaxes(tickformat=".0%" if fmt_ == "percent" else "~s", tickprefix="$" if fmt_ == "currency" else "")
        fig.update_yaxes(tickformat="", tickprefix="", automargin=True, showgrid=False)
        fig.update_xaxes(showgrid=True, gridcolor=col["grid"])
    if c["type"] == "donut":
        fig.update_layout(legend={"orientation": "v", "x": 1.0, "y": 0.5})
    if points:
        fig.update_yaxes(ticksuffix=" pts", tickformat=".1f")
    if c.get("delta"):
        fig.update_yaxes(zeroline=True, zerolinecolor=col["text-muted"], zerolinewidth=1)
    if c.get("y_label"):
        fig.update_yaxes(title={"text": c["y_label"], "font": {"size": 11, "color": col["text-muted"]}})
    # the title states the takeaway, so it reads as a title rather than a caption
    st.html(f'<div class="lyst-chart-title">{escape(str(c["title"]))}</div>')
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False}, alt=_alt(c))


def breakdown_chart(r: dict[str, Any]) -> dict[str, Any] | None:
    """A breakdown answer (a table of one category column and one number) as a bar chart, so the Summary shows
    the split at a glance instead of only naming the largest part. Only when the answer has no chart of its own."""
    if r.get("charts"):
        return None
    for t in r.get("tables") or []:
        cols, rows = t.get("columns") or [], t.get("rows") or []
        if len(cols) == 2 and 2 <= len(rows) <= 24 and all(
                isinstance(row[1], int | float) and not isinstance(row[0], int | float) for row in rows):
            fmt = "percent" if any(k in cols[1] for k in ("rate", "share", "margin", "ratio")) else (
                "currency" if "$" in str(r.get("answer", "")) else "number")
            return {"type": "bar", "title": t.get("title") or f"{heading(cols[1])} by {heading(cols[0]).lower()}",
                    "x": [str(row[0]) for row in rows], "y": [float(row[1]) for row in rows], "format": fmt}
    return None


def heading(col: str) -> str:
    """'prior_rate' -> 'Prior rate', 'region' -> 'Region': column names in words, acronyms kept."""
    text = str(col).replace("_", " ").strip()
    return text[:1].upper() + text[1:]


def table(t: dict[str, Any]) -> None:
    st.caption(t["title"])
    df = pd.DataFrame(t["rows"], columns=t["columns"])
    for col in df.columns:  # -0.0 rendered as "-0%": round tiny values to a plain zero
        if pd.api.types.is_float_dtype(df[col]):
            df[col] = df[col].mask(df[col].abs() < 5e-7, 0.0)
    cfg = {}
    for col in df.columns:
        if t.get("raw"):  # the data as stored: its own column names, its values unformatted
            cfg[col] = st.column_config.Column(str(col), width="small" if col == "#" else None)
        elif any(k in col for k in ("rate", "effect", "contribution", "share")):
            cfg[col] = st.column_config.NumberColumn(heading(col), format="percent")
        elif col in ("prior", "current", "change", "value"):
            cfg[col] = st.column_config.NumberColumn(heading(col), format="compact")
        else:
            cfg[col] = st.column_config.Column(heading(col))
    # Missing values read as an em dash, not "None"; long tables scroll inside a fixed height instead of pushing the
    # answer's actions off screen. Sorting, search, column resizing, copy and CSV export are the grid's own.
    height = "auto" if len(df) <= 12 else 38 + 35 * 12
    st.dataframe(df, hide_index=True, width="stretch", column_config=cfg, placeholder="—", height=height)


_CAVEAT = re.compile(r"\b(did not|does not|disagree|differently|no period was named|assumed|filtered|caution|not verified)\b", re.I)


@st.dialog("Brief", width="large")
def brief(r: dict[str, Any], pdf: Any = None, key: str = "answer") -> None:
    """The two-line version for someone who will read nothing else, with what to do and a file to forward."""
    st.markdown("#### " + md(r.get("brief") or r["answer"]))
    if tl := trust_line(r):
        st.caption(md(tl))
    for c in r.get("charts", [])[:1]:
        chart(c)
    if r.get("actions"):
        st.markdown("**What to do**")
        st.markdown(bullets(r["actions"]))
    if pdf is not None:
        st.download_button("Download the PDF briefing", pdf, file_name=f"lyst-{key}.pdf", mime="application/pdf",
                           icon=":material/download:", type="primary", on_click="ignore", key=f"brief_pdf_{key}")


def trust_line(r: dict[str, Any]) -> str | None:
    """What 'Verified' means for this answer, in one line a business reader can repeat."""
    conf = r.get("confidence") or {}
    checks = conf.get("checks") or []
    passed = sum(1 for c in checks if c.get("passed"))
    if r.get("status") == "needs_input":
        return "Lyst needs one more detail before it can answer; see below."
    if conf.get("level") == "verified" and passed == len(checks):
        return (f"All {len(checks)} checks passed: every figure was recomputed independently from approved data."
                if checks else "Every figure was recomputed independently from approved data.")
    if checks:
        return f"{passed} of {len(checks)} checks passed. Read the notes below before relying on this."
    return None


def _join(*parts: Any) -> str:
    return " · ".join(str(p) for p in parts if p not in (None, ""))


def caveats(r: dict[str, Any]) -> list[str]:
    """What a reader must not miss: wrong premises, defaulted periods, filters, disagreements, failed warnings."""
    sup = r.get("supporting") or {}
    out = [a for a in sup.get("assumptions", []) if _CAVEAT.search(a)]
    out += [f"Check not passed: {c.get('name', 'a check')}" + (f" ({c['detail']})" if c.get("detail") else "")
            for c in (r.get("confidence") or {}).get("checks", []) if not c.get("passed", True)]
    return out


RULE_TONE = {"passed": "good", "enforced": "good", "failed": "bad", "not_automated": "warn", "not_applicable": "neutral"}


def evidence_rail(r: dict[str, Any]) -> None:
    """What stands behind the answer, beside it: the checks, the data it came from, the expertise applied and the
    assumptions made. Everything here is the engine's record for this result; nothing is inferred by the UI."""

    from lyst.ui import visuals  # noqa: PLC0415

    conf = r.get("confidence") or {}
    sup = r.get("supporting") or {}
    checks = conf.get("checks") or []
    parts: list[str] = []

    def section(title: str, body: str) -> None:
        parts.append(f'<div class="lyst-rail-section"><div class="lyst-card-kicker">{escape(title)}</div>{body}</div>')

    if checks:
        ok = sum(1 for c in checks if c.get("passed"))
        tone = "good" if ok == len(checks) else ("warn" if ok else "bad")
        section("Checks", visuals.meter(ok / len(checks), label="Checks passed", tone=tone, text=f"{ok} of {len(checks)} passed"))
    srcs = list({(s.get("dataset"), s.get("version")): s for s in sup.get("sources") or []}.values())
    if srcs:
        rows = "".join(
            f'<div class="lyst-rail-item"><b>{escape(str(s.get("dataset", "")))}</b> '
            + escape(_join(f"v{s['version']}" if s.get("version") else None,
                           f"{s['rows']:,} rows" if isinstance(s.get("rows"), int) else None,
                           f"through {s['data_through']}" if s.get("data_through") else None)) + "</div>"
            for s in srcs[:4])
        section("Data", f'<div class="lyst-card-meta">{rows}</div>')
    ex = sup.get("expertise") or {}
    if ex:
        disc = ex.get("disciplines") or []
        names = ", ".join(str(d.get("name", d.get("id", ""))) if isinstance(d, dict) else str(d) for d in disc[:4])
        rules = ex.get("rules") or []
        counts: dict[str, int] = {}
        for rule in rules:
            counts[rule.get("status", "")] = counts.get(rule.get("status", ""), 0) + 1
        body = f'<div class="lyst-card-meta">{escape(names or str(ex.get("primary") or ""))}</div>'
        if rules:
            body += visuals.stacked([(f"{k.replace('_', ' ')} {v}", v, RULE_TONE.get(k, "neutral"))
                                     for k, v in counts.items() if v],
                                    label="Expertise rules for this answer", height=6)
        if ex.get("note"):
            body += f'<div class="lyst-card-meta">{escape(str(ex["note"]))}</div>'
        section("Expertise applied", body)
    assumptions = sup.get("assumptions") or []
    if assumptions:
        section(f"Assumptions · {len(assumptions)}", '<div class="lyst-card-meta">'
                + "<br>".join(escape(str(a)) for a in assumptions[:3]) + ("<br>…" if len(assumptions) > 3 else "")
                + "</div>")
    q = sup.get("queries") or []
    if q or sup.get("plan"):
        section("Method", f'<div class="lyst-card-meta">{len(sup.get("plan") or [])} steps · {len(q)} governed '
                          f'quer{"y" if len(q) == 1 else "ies"}, each under “Method, checks and queries”.</div>')
    if parts:
        st.html('<div class="lyst-rail">' + "".join(parts) + "</div>")


def made_here(r: dict[str, Any], key: str) -> None:
    """The artifacts this answer produced, as previews that open in the viewer: each chart, on its own."""
    tid = key.removeprefix("av_")
    if not tid.startswith("t_") or not r.get("charts"):
        return
    from lyst.ui import artifacts  # noqa: PLC0415

    items = [{"kind": "chart", "id": f"{tid}:{i}", "task_id": tid, "title": c.get("title") or f"Chart {i + 1}",
              "updated": None} for i, c in enumerate(r["charts"][:4])]
    st.html('<div class="lyst-card-kicker" style="margin-top:.6rem">Made in this answer</div>')
    artifacts.grid(items, key=f"made_{tid}", per_row=4)


def _badge(r: dict[str, Any], where: Any = st) -> None:
    level = (r.get("confidence") or {}).get("level", "")
    if r["status"] == "needs_input":
        where.badge("Needs your input", color="orange", icon=":material/help:")
    elif r.get("mode") == "conversation":  # a reply computed nothing, so it is never shown as verified
        where.badge("Reply", color="blue", icon=":material/chat:")
    elif r.get("mode") == "research" and r["status"] == "complete":  # cited public sources, not checked figures
        where.badge("Web research", color="blue", icon=":material/travel_explore:")
    elif level == "verified":
        where.badge("Verified", color="green", icon=":material/verified:")
    elif level:
        where.badge(level.capitalize(), color="orange", icon=":material/warning:")


def _usage(m: dict[str, Any]) -> str:
    calls, failed = int(m.get("calls") or 0), int(m.get("failed") or 0)
    tokens, tin, tout = int(m.get("tokens") or 0), int(m.get("input_tokens") or 0), int(m.get("output_tokens") or 0)
    cost = float(m.get("cost_usd") or 0)
    return (f"{calls} call{'s' * (calls != 1)}" + (f" ({failed} failed)" if failed else "")
            + f", {tokens:,} tokens ({tin:,} in, {tout:,} out)" + (f", ${cost:.4f}" if cost else ""))


def model_lines(r: dict[str, Any]) -> list[str]:
    """The model(s) that worked on this answer and the tokens they used, from ``supporting.model_usage``. Kept equal
    to ``lyst.answer_view.model_lines`` (the downloads), which tests hold."""
    u = (r.get("supporting") or {}).get("model_usage")
    if not isinstance(u, dict):
        return []
    models = [m for m in u.get("models") or [] if isinstance(m, dict)]
    if not u.get("calls") or not models:
        return ["No model was used. Lyst computed this answer with its own rules and checks, so nothing was sent to "
                "OpenRouter and no tokens were spent."]
    via = u.get("via") or "OpenRouter"
    out = [f"{m.get('model', 'unknown')} via {via}"
           + (f", served by {', '.join(str(p) for p in m['providers'])}" if m.get("providers") else "")
           + ": " + _usage(m) for m in models]
    if len(models) > 1:
        out.append("Total: " + _usage({**u, "failed": sum(int(m.get("failed") or 0) for m in models)}))
    unreported = sum(int(m.get("unreported") or 0) for m in models)
    out.append(f"Measured: these are the token counts {via} reported for each call, not an estimate."
               if not unreported else
               f"{unreported} call{'s' * (unreported != 1)} did not report {'their' if unreported != 1 else 'its'} "
               "tokens, so the token totals are a lower bound.")
    return out


def _model_usage(r: dict[str, Any], key: str) -> dict[str, Any]:
    """The answer as stored, or, for one made before answers carried their model usage, the same record read from
    the task's trace (once per session)."""
    sup = r.get("supporting") or {}
    tid = key.removeprefix("av_")
    if "model_usage" in sup or not tid.startswith("t_"):
        return r
    cache = st.session_state.setdefault("lyst_model_usage", {})
    if tid not in cache:
        try:
            from lyst.ui.client import client  # noqa: PLC0415

            cache[tid] = client().get(f"/v1/tasks/{tid}/trace").get("model_usage")
        except Exception:  # noqa: BLE001 - the section is optional; the rest of the details must still show
            cache[tid] = None
    return {**r, "supporting": {**sup, "model_usage": cache[tid]}} if cache[tid] else r


def model_usage(r: dict[str, Any], key: str) -> None:
    """Near the top of the details: which model worked on this answer through OpenRouter, and the tokens it used as
    the provider measured them (calls, in, out, cost). An answer computed by rules says no model was used."""
    lines = model_lines(_model_usage(r, key))
    if not lines:
        return
    rows = []
    for line in lines:
        name, sep, rest = line.partition(" via ")
        if sep and ": " in rest:  # a model's line: its name stands out, the route and its use follow
            route, _, use = rest.partition(": ")
            rows.append(f'<div class="lyst-usage-model"><b>{escape(name)}</b> <span class="lyst-card-meta">via '
                        f'{escape(route)}</span><br>{escape(use)}</div>')
        elif line.startswith("Total: "):
            rows.append(f'<div class="lyst-usage-model"><b>Total</b> · {escape(line.removeprefix("Total: "))}</div>')
        else:
            rows.append(f'<div class="lyst-card-meta">{escape(line)}</div>')
    st.html('<div class="lyst-usage"><div class="lyst-card-kicker">Model and tokens</div>' + "".join(rows) + "</div>")


def details(r: dict[str, Any], key: str) -> None:
    """Layer 2: why the answer holds. The evidence, what it means, the tables and hypotheses behind it, the
    assumptions, the expertise applied and what this answer made."""
    sup = r.get("supporting", {}) or {}
    wf = sup.get("workflow") or {}
    if wf.get("used"):
        st.caption(f":material/bolt: Reused the checked analysis “{md(wf['used']['title'])}”, verified "
                   f"{wf['used']['verified_runs']}× before, so this took one pass instead of being worked out again.")
    elif (wf.get("compiled") or {}).get("created"):
        st.caption(":material/library_add_check: Saved as a repeatable analysis: rerun it for any period, or have "
                   "it repeat on its own.")
    model_usage(r, key)
    main, rail = st.columns([2.35, 1], gap="large")
    with main:
        if r.get("evidence"):
            st.markdown("**Evidence**")
            st.markdown(bullets(r["evidence"]))
        if len(r.get("implications") or []) > 1 or (r.get("implications") and r.get("audience") == "executive"):
            st.markdown("**What it means**")
            st.markdown(bullets(r["implications"]))
        for t in r.get("tables", []):
            if not t.get("inline"):  # shown under the finding already
                table(t)
        if r.get("hypotheses"):
            st.markdown(f"**Explanations tested** ({len(r['hypotheses'])})")
            icons = {"supported": "✓", "partial": "◐", "refuted": "✕", "untestable": "–"}
            for h in r["hypotheses"]:
                st.markdown(f"{icons.get(h.get('verdict'), '·')} **{str(h.get('id', '')).replace('_', ' ').capitalize()}**"
                            f" · {h.get('verdict', '')} · {md(h.get('detail', ''))}")
        if sup.get("assumptions"):
            st.markdown("**Assumptions**")
            st.markdown(bullets(sup["assumptions"]))
    with rail:
        evidence_rail(r)
    made_here(r, key)


def method(r: dict[str, Any]) -> None:
    """Layer 3: the sources, documents, every check, the plan and every governed query with its SQL."""
    conf = r.get("confidence", {}) or {}
    sup = r.get("supporting", {}) or {}
    if sup.get("sources"):
        st.markdown("**Sources**")
        for src in sup["sources"]:
            st.caption(md(_join(src.get("dataset"), f"v{src['version']}" if src.get("version") else None,
                                f"{src['rows']:,} rows" if isinstance(src.get("rows"), int) else None,
                                f"data through {src['data_through']}" if src.get("data_through") else None,
                                f"sha256 {str(src['sha256'])[:12]}…" if src.get("sha256") else None,
                                f"loaded {str(src['loaded_at'])[:16]}" if src.get("loaded_at") else None)))
    if sup.get("citations"):
        st.markdown("**Documents consulted**")
        for ci in sup["citations"]:
            st.caption(md(_join(ci.get("title"), f"passage {ci['passage']}" if ci.get("passage") is not None else None)))
            if ci.get("quote"):
                st.markdown("> " + md(ci["quote"]))
    if conf.get("checks"):
        st.markdown(f"**Checks** ({conf.get('basis', '')})")
        st.dataframe(pd.DataFrame(conf["checks"]), hide_index=True, width="stretch",
                     column_config={"passed": st.column_config.CheckboxColumn("Passed")})
    if sup.get("plan"):
        st.markdown("**Plan**  " + " → ".join(f"`{p.get('capability', '?')}`" for p in sup["plan"]))
    for q in sup.get("queries", []):  # scenario answers carry queries without rows, timing or an id
        st.markdown("**" + md(q.get("purpose") or "Query") + "**" + md(" · " + _join(
            f"{q['rows']} rows" if q.get("rows") is not None else None,
            f"{q['ms']} ms" if q.get("ms") is not None else None,
            f"query #{q['query_id']}" if q.get("query_id") else None) if any(
            q.get(k) is not None for k in ("rows", "ms", "query_id")) else ""))
        if q.get("sql"):
            st.code(q["sql"], language="sql")
    if sup.get("reproduce"):
        st.caption(sup["reproduce"] + f" Narrative written by: {sup.get('narrative_by')}.")


def code(c: dict[str, Any]) -> None:
    """The Python that reproduces the answer: copy it from here, or take it as a script or notebook from Download."""
    st.caption(md(f"Runs with {' and '.join(c.get('requires') or ['pandas', 'numpy'])}. Each `# %%` line starts a "
                  "notebook cell; as a script it runs top to bottom. Download has it as a .py script and a Jupyter "
                  "notebook."))
    st.code(c["source"], language="python", line_numbers=True, height=420)


def open_inline(r: dict[str, Any], key: str) -> bool:
    """Show the artifact the answer opens (its ``open`` pointer) in place. False when there is none to show."""
    from lyst.ui import artifacts  # noqa: PLC0415

    ref = r.get("open") or quality_ref(r)
    if not ref:
        return False
    return artifacts.show_inline(ref, key=f"ans_{key}")


def quality_ref(r: dict[str, Any]) -> dict[str, Any] | None:
    """An answer made before quality answers carried their ``open`` pointer: one that ran the duplicate and empty-cell
    checks on one dataset, with something flagged, still opens that dataset's review table."""
    checks = {c.get("name"): c for c in (r.get("confidence") or {}).get("checks") or []}
    sources = (r.get("supporting") or {}).get("sources") or []
    if {"duplicates", "nulls"} <= set(checks) and len(sources) == 1 and not all(c.get("passed") for c in checks.values()):
        return {"kind": "quality", "id": sources[0].get("dataset"), "title": "Flagged rows"}
    return None


def visual_result(r: dict[str, Any], key: str) -> None:
    """The answer's visual result: headline tiles (slides or a graphical report), then the artifact it opens in place,
    else its charts (a grid when there are several). Every chart is also an artifact under the details."""
    sup = r.get("supporting", {}) or {}
    vis = r.get("visual") or {}
    if vis.get("kpis"):
        from lyst.ui import visuals  # noqa: PLC0415

        st.html(visuals.stats([(k["label"], k["value"], k.get("note")) for k in vis["kpis"]]))
    if open_inline(r, key):
        return
    inline = sup.get("charts_inline")  # 0: one sentence says it all, the chart waits in the details
    shown = r.get("charts", [])[:min(6 if vis else 4, 1 if inline is None else int(inline))]
    if len(shown) > 1:  # several views: a grid, two to a row
        cols = st.columns(2)
        for i, c in enumerate(shown):
            with cols[i % 2]:
                chart(c)
    elif shown:
        chart(shown[0])
    if not r.get("charts") and inline != 0 and (bc := breakdown_chart(r)):
        chart(bc)


def answer(r: dict[str, Any], key: str = "answer", pdf: Any = None) -> None:
    """One result in three layers, never re-run. Layer 1, always visible: the finding, how far it can be trusted,
    anything a reader must not miss (caveats show at every layer), one chart and what to do. Layer 2 (“Why, and
    the details”) adds the evidence, tables, explanations tested, assumptions and what the answer made. Layer 3
    (“Method, checks and queries”) adds every source, check and governed query. An executive request leads with
    the brief; Brief (in the answer's More menu) opens the two-line version with a PDF to forward."""
    sup = r.get("supporting", {}) or {}
    exec_ = r.get("audience") == "executive" and bool(r.get("brief"))
    with st.container(border=True, key=f"lyst_answer_{key}"):
        with st.container(key=f"lyst_answer_top_{key}"):  # one line on a phone too (the page's CSS keeps it from wrapping)
            top = st.columns([6, 1], vertical_alignment="center")
        with top[0]:
            _badge(r)
        if top[1].button("Brief", icon=":material/summarize:", type="tertiary", key=f"brief_{key}", width="content",
                         help="The two-line version, with what to do and a PDF to forward"):
            brief(r, pdf, key)
        # the visual result first, right under the question: the headline tiles, then the artifact the answer made or
        # points to (opened in place, the thing itself), else its charts; the words that explain them follow
        review = (r.get("open") or quality_ref(r) or {}).get("kind") == "quality"
        if not review:
            visual_result(r, key)
        lead, rest = lead_and_rest(r["brief"] if exec_ else r["answer"])
        st.markdown("#### " + md(lead))  # the finding; the answer box's CSS sizes it for the width
        body = "\n\n".join(x for x in (md(rest) if rest else "", "" if exec_ else explanation_markdown(r)) if x)
        if body:  # the supporting text: short paragraphs, or a list when the findings are parallel or ranked
            st.markdown(body)
        if not exec_ and r.get("implications"):  # why it matters, in one line
            st.markdown(md(r["implications"][0]))
        if tl := trust_line(r):
            st.caption(md(tl))
        cav = caveats(r)
        if (r.get("open") or quality_ref(r) or {}).get("kind") == "quality":  # the review table below shows them row by row
            cav = [c for c in cav if not c.startswith(("Check not passed: duplicates", "Check not passed: nulls"))]
        if cav:
            st.warning(bullets(cav), icon=":material/info:")
        if review:  # a data quality review table is work to do, so it follows the finding it explains
            open_inline(r, key)
        for t in r.get("tables") or []:  # a few of the table's own rows: what the answer describes, as it is stored
            if t.get("inline"):
                table(t)
        if r.get("actions"):
            st.markdown("**What to do**")
            st.markdown(bullets(r["actions"]))
        if (r.get("evidence") or r.get("tables") or r.get("hypotheses") or sup.get("assumptions") or r.get("charts")
                or sup.get("model_usage")):
            with st.expander("Why, and the details", icon=":material/unfold_more:"):
                details(r, key)
        if (sup.get("code") or {}).get("source"):
            with st.expander("Python code", icon=":material/code:"):
                code(sup["code"])
        if sup.get("queries") or sup.get("sources") or (r.get("confidence") or {}).get("checks"):
            with st.expander("Method, checks and queries", icon=":material/fact_check:"):
                method(r)
