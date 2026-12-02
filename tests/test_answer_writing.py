# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""How an answer is written for a busy reader: it leads with the finding, a lookup stops at the figure, a "why"
names what moved the metric and separates the largest member from the largest contributor, a comparison answers the
periods asked about, and every figure in the lead, the explanation and the chart comes from the same verified result
(recomputed here from the demo data with pandas)."""

from __future__ import annotations

import pandas as pd
import pytest

from lyst import demo

from .conftest import ask


def _q(df: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    m = pd.to_datetime(df["month"])
    return df[(m >= start) & (m < end)]


def _text(r: dict) -> str:
    from lyst import answer_view as av

    return r["answer"] + " " + " ".join(av.explanation_lines(r))


def test_a_lookup_gives_the_value_unit_and_period_then_stops(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "What was revenue last quarter?")["result"]
    assert r["answer"] == "Revenue was $25.41M in Q3 2026."
    assert not r["explanation"]
    # the comparisons are evidence, with their amounts; the history chart waits in the details
    assert r["evidence"][:2] == ["Against Q2 2026 ($25.10M): up $316.0K (1.3%).",
                                 "Against Q3 2025 ($22.72M): up $2.69M (11.8%)."]
    assert r["supporting"]["charts_inline"] == 0
    assert r["charts"][0]["title"] == "Revenue: Q3 2026 was the highest quarter of the last 8"
    assert r["charts"][0]["highlight"] == "Q3 2026"


def test_an_analytical_value_question_adds_the_comparisons_in_words(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "How did revenue do last quarter?")["result"]
    assert r["answer"] == "Revenue was $25.41M in Q3 2026, up 1.3% from Q2 2026 and up 11.8% from Q3 2025."
    assert "charts_inline" not in r["supporting"]


def test_a_why_leads_with_the_driver_and_says_the_largest_member_is_not_the_mover(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "Why did operating margin decline last quarter?")["result"]
    df = demo.pnl()
    q3, q2 = _q(df, "2026-07-01", "2026-10-01"), _q(df, "2026-04-01", "2026-07-01")
    m = lambda d: d.operating_income.sum() / d.revenue.sum()  # noqa: E731
    emea = lambda d: m(d[d.region == "EMEA"])  # noqa: E731
    assert r["answer"] == (f"Operating margin fell {abs(m(q3) - m(q2)) * 100:.1f} points, from {m(q2):.1%} in Q2 2026 "
                           f"to {m(q3):.1%} in Q3 2026, and "
                           f"EMEA accounts for more than all of the fall. EMEA's own operating margin fell from "
                           f"{emea(q2):.1%} to {emea(q3):.1%}.")
    text = _text(r)
    assert "EMEA is not the largest region (North America is)" in text
    assert "Shifts in the mix between regions played almost no part." in text
    assert "The other regions together moved it up 0.2 points" in text
    chart = r["charts"][0]
    assert chart["title"] == "EMEA drove all of the fall in operating margin, Q2 2026 to Q3 2026"
    assert chart["highlight"] == "EMEA" and chart["delta"] and chart["format"] == "percent"


def test_a_change_question_separates_size_from_growth(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "What drove the change in revenue last quarter?")["result"]
    df = demo.pnl()
    now = _q(df, "2026-07-01", "2026-10-01").groupby("product_line").revenue.sum()
    then = _q(df, "2026-04-01", "2026-07-01").groupby("product_line").revenue.sum()
    share = (now - then)["Hardware"] / (now - then).sum()
    assert r["answer"] == ("Revenue rose $316.0K (1.3%), from $25.10M in Q2 2026 to $25.41M in Q3 2026, and Hardware "
                           f"accounts for {share:.0%} of the rise.")
    growth = (now - then) / then
    assert (f"Hardware is also the largest product line ({now['Hardware'] / now.sum():.0%} of revenue in Q3 2026)"
            in _text(r))
    assert f"it also grew fastest, {growth['Hardware']:.1%}, against {growth['Services']:.1%} for Services" in _text(r)
    # an unusual month outside the two quarters compared says nothing about this change
    assert not any("Feb 2026" in e for e in r["evidence"])


def test_compare_with_the_same_quarter_last_year_compares_each_member(seeded):
    lyst, owner = seeded
    # a split asked first compiles its own workflow; the comparison must not reuse it and lose the comparison
    ask(lyst, owner, "What was revenue last quarter by region?")
    for _ in range(2):
        r = ask(lyst, owner, "Compare revenue by region last quarter with the same quarter last year")["result"]
        df = demo.pnl()
        now = _q(df, "2026-07-01", "2026-10-01").groupby("region").revenue.sum()
        then = _q(df, "2025-07-01", "2025-10-01").groupby("region").revenue.sum()
        change = (now - then).sort_values(ascending=False)
        assert r["answer"].startswith("Revenue rose in every region from Q3 2025 to Q3 2026, up $2.69M (11.8%) in total; "
                                      f"{change.index[0]} added the most")
        fastest = ((now - then) / then).idxmax()
        assert f"{fastest} grew fastest" in _text(r)
        ranked = next(b for b in r["explanation"] if b["kind"] == "numbered")["items"]
        assert [x.split(":")[0] for x in ranked] == list(change.index)
        chart = r["charts"][0]
        assert chart["title"] == f"{change.index[0]} added the most revenue, Q3 2025 to Q3 2026"
        assert chart["y"] == pytest.approx(list(change.values), rel=1e-9)


def test_a_split_leads_with_the_largest_member_and_lists_the_rest_in_order(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "What was revenue last quarter by region?")["result"]
    now = _q(demo.pnl(), "2026-07-01", "2026-10-01").groupby("region").revenue.sum().sort_values(ascending=False)
    assert r["answer"].startswith(f"Revenue was $25.41M in Q3 2026, up 1.3% from Q2 2026; {now.index[0]} had the most")
    items = r["explanation"][0]["items"]
    assert r["explanation"][0]["kind"] == "numbered" and [x.split(":")[0] for x in items] == list(now.index)
    assert r["charts"][0]["title"] == f"{now.index[0]} had the most revenue in Q3 2026"
    assert r["charts"][0]["y"] == pytest.approx(list(now.values), rel=1e-9)


def test_the_page_and_the_downloads_write_the_explanation_the_same_way():
    from lyst import answer_view as av
    from lyst.ui import components as ui

    r = {"answer": "Revenue was $25.41M in Q3 2026; North America had the most, $9.40M (37%).",
         "explanation": [{"kind": "paragraph", "text": "A $1 move."}, {"kind": "numbered", "items": ["a: $1", "b: $2"]},
                         {"kind": "bullets", "items": ["x", "y"], "heading": "Also"}]}
    assert ui.explanation_markdown(r).replace("\\$", "$") == av.explanation_markdown(r)
    assert av.explanation_markdown(r) == "A $1 move.\n\n1. a: $1\n2. b: $2\n\n**Also**\n\n- x\n- y"
    assert av.explanation_lines(r) == ["A $1 move.", "1. a: $1", "2. b: $2", "Also", "• x", "• y"]
    # a model wording with paragraphs keeps its first one as the lead, never one long heading
    assert ui.lead_and_rest("First.\n\nSecond.\n\n- a\n- b") == ("First.", "Second.\n\n- a\n- b")


def test_an_answer_computed_by_rules_says_no_model_was_used(seeded):
    from lyst import answer_view as av

    lyst, owner = seeded
    t = ask(lyst, owner, "What was revenue last quarter?")
    usage = t["result"]["supporting"]["model_usage"]
    assert usage["calls"] == 0 and usage["tokens"] == 0 and usage["models"] == []
    assert av.model_lines(t["result"]) == [
        "No model was used. Lyst computed this answer with its own rules and checks, so nothing was sent to OpenRouter "
        "and no tokens were spent."]
    # the trace reads the same record, so an answer made before results carried it can still show it
    assert lyst.runtime.trace(owner, t["id"])["model_usage"] == usage


def test_the_model_and_its_measured_tokens_come_from_every_call_the_task_made(seeded):
    from lyst import answer_view as av
    from lyst.ui import components as ui

    lyst, owner = seeded
    t = ask(lyst, owner, "What was revenue last quarter?")
    rows = [("anthropic/claude-sonnet-4.5", "Anthropic", "ok", 1200, 180, 0.0063),
            ("anthropic/claude-sonnet-4.5", "Anthropic", "ok", 900, 60, 0.0036),
            ("google/gemini-2.5-flash", "Google", "error", None, None, None),
            ("google/gemini-2.5-flash", "Google", "ok", 400, 40, 0.0002)]
    for model, provider, outcome, tin, tout, cost in rows:
        lyst.stores.control.execute(
            "INSERT INTO llm_calls (id, task_id, model, provider, outcome, input_tokens, output_tokens, cost_usd) "
            "VALUES (nextval('llm_call_seq'), ?, ?, ?, ?, ?, ?, ?)", [t["id"], model, provider, outcome, tin, tout, cost])
    u = lyst.runtime.model_usage(t["id"])
    assert (u["calls"], u["input_tokens"], u["output_tokens"], u["tokens"]) == (4, 2500, 280, 2780)
    assert u["cost_usd"] == pytest.approx(0.0101) and u["measured"]
    r = {"supporting": {"model_usage": {**u, "via": "OpenRouter"}}}
    assert av.model_lines(r) == [
        "anthropic/claude-sonnet-4.5 via OpenRouter, served by Anthropic: 2 calls, 2,340 tokens (2,100 in, 240 out), "
        "$0.0099",
        "google/gemini-2.5-flash via OpenRouter, served by Google: 2 calls (1 failed), 440 tokens (400 in, 40 out), "
        "$0.0002",
        "Total: 4 calls (1 failed), 2,780 tokens (2,500 in, 280 out), $0.0101",
        "Measured: these are the token counts OpenRouter reported for each call, not an estimate."]
    assert ui.model_lines(r) == av.model_lines(r)
    # a call that ran but reported no usage is counted, and the totals say they are a floor, never a full count
    lyst.stores.control.execute(
        "INSERT INTO llm_calls (id, task_id, model, provider, outcome) VALUES (nextval('llm_call_seq'), ?, ?, ?, 'ok')",
        [t["id"], "google/gemini-2.5-flash", "Google"])
    r = {"supporting": {"model_usage": lyst.runtime.model_usage(t["id"])}}
    assert not r["supporting"]["model_usage"]["measured"]
    assert av.model_lines(r)[-1] == "1 call did not report its tokens, so the token totals are a lower bound."
    assert ui.model_lines(r) == av.model_lines(r)
    assert av.model_lines({"supporting": {}}) == ui.model_lines({"supporting": {}}) == []
