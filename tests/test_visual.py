# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Visual answers: a request for slides, a graphical report or an infographic gets a storyboard of governed charts
with takeaway titles and headline tiles, and its slides and PDF are laid out as a presentation.

The case that started it: "Make a slide deck on revenue by region" came back as one sentence and one bar chart, and
its slides download was eleven slides of which one held a chart and the rest the queries and checks."""

from __future__ import annotations

import io
import json
import re

import pytest

from lyst.analyst import visual as V

from .conftest import ask
from .test_web_research import ASKED, FIGURES, REPLY, _completion, on_openrouter  # noqa: F401 - the fixture


@pytest.mark.parametrize("text,want", [
    ("Make a slide deck on revenue by region", "slides"),
    ("Build a presentation about support tickets", "slides"),
    ("Put this in PowerPoint", "slides"),
    ("Create a graphical report of our sales performance", "report"),
    ("Make an infographic of revenue by channel", "report"),
    ("Give me a report with charts on operating margin", "report"),
    ("Visualize revenue by product line", "report"),
    ("What was revenue last quarter?", None),
    ("Build a weekly revenue report", None),
    ("Plot revenue by month", None),
])
def test_visual_requests_are_recognised(text, want):
    assert V.asks(text) == want


def test_a_slide_deck_request_gets_a_storyboard_of_governed_charts(seeded):
    lyst, owner = seeded
    t = ask(lyst, owner, "Make a slide deck on revenue by region")
    r = t["result"]
    assert r["status"] == "complete" and r["answer"].startswith("Revenue was $25.41M in Q3 2026")
    kinds = [c["type"] for c in r["charts"]]
    # the eight quarters, the share, the ranking, then against a year earlier, each member's trend and the forecast
    assert len(r["charts"]) >= 6 and {"line", "donut", "bar", "forecast"} <= set(kinds)
    titles = [c["title"] for c in r["charts"]]
    assert "Revenue up 36.0% over 8 quarters, to $25.41M in Q3 2026" in titles
    assert "North America made up 37% of revenue in Q3 2026" in titles
    paired = next(c for c in r["charts"] if c["type"] == "bar" and c.get("series"))
    assert paired["title"].startswith("APAC grew fastest on a year earlier") and paired["highlight"] == "APAC"
    vis = r["visual"]
    assert vis["format"] == "slides" and vis["title"] == "Revenue by region"
    assert [k["value"] for k in vis["kpis"][:3]] == ["$25.41M", "+1.3%", "+11.8%"]
    assert len(vis["slides"]) == len(r["charts"]) and all(s["notes"] for s in vis["slides"])
    assert r["supporting"]["charts_inline"] == 6
    # every view is a governed query that validation saw, and nothing failed
    caps = [s["capability"] for s in lyst.runtime.trace(owner, t["id"])["steps"]]
    assert caps.count("metric_breakdown") >= 3 and "horizon_series" in caps and "forecast_metric" in caps
    assert all(c["passed"] for c in r["confidence"]["checks"] if c.get("severity") == "error")


def test_the_slides_and_pdf_are_laid_out_as_a_presentation(seeded):
    from openpyxl import load_workbook
    from pptx import Presentation
    from pypdf import PdfReader

    lyst, owner = seeded
    t = ask(lyst, owner, "Make a slide deck on revenue by region")
    r = t["result"]
    _, deck = lyst.artifacts.get(owner, lyst.artifacts.build(owner, t, "pptx")["id"])
    slides = Presentation(io.BytesIO(deck)).slides
    texts = [" ".join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame) for s in slides]
    assert "Revenue by region" in texts[0] and "$25.41M" in texts[0]  # title slide with its tiles
    charts = [sum(1 for sh in s.shapes if sh.has_chart) for s in slides]
    assert charts[1:1 + len(r["charts"])] == [1] * len(r["charts"])  # one chart a slide, straight after the title
    assert any("WHAT TO NOTICE" in x for x in texts) and "What it means" in texts[-3] and "How this was made" in texts[-1]
    assert len(slides) == len(r["charts"]) + 4  # title, charts, what it means, the figures, the method
    donut = next(sh.chart for s in slides for sh in s.shapes if sh.has_chart and sh.chart.chart_type == -4120)
    assert list(donut.plots[0].categories) == ["North America", "EMEA", "APAC", "LATAM"]
    _, pdf = lyst.artifacts.get(owner, lyst.artifacts.build(owner, t, "pdf")["id"])
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert "Revenue by region" in text and "Largest region" in text and "North America made up 37%" in text
    _, xlsx = lyst.artifacts.get(owner, lyst.artifacts.build(owner, t, "xlsx")["id"])
    wb = load_workbook(io.BytesIO(xlsx))
    assert len(wb.sheetnames) >= len(r["charts"]) + 1


def test_a_question_that_asks_for_no_visual_is_unchanged(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "What was revenue by region last quarter?")["result"]
    assert "visual" not in r and len(r["charts"]) == 1


def test_a_graphical_report_is_not_a_dashboard_and_sales_performance_is_not_latency(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "Create a graphical report of our sales performance")["result"]
    assert r["status"] == "complete" and not r.get("open") and r["visual"]["format"] == "report"
    assert not r["answer"].startswith("Not verified") and len(r["charts"]) >= 5


def test_a_measure_where_lower_is_better_is_worded_that_way(seeded):
    lyst, owner = seeded
    r = ask(lyst, owner, "Make an infographic of support tickets")["result"]
    titles = [c["title"] for c in r["charts"]]
    assert any(t.startswith("Email made up") for t in titles)  # the share names the largest part
    assert not any("grew fastest" in t or "improved most" in t for t in titles)
    # the wording is what this checks; the forecast's own figure varies in its last digits between machines
    assert any(re.fullmatch(r"Support tickets are on course for [\d,]+ a month by Mar 2027", t) for t in titles)


def test_web_research_asked_as_slides_charts_its_figures_as_a_story(on_openrouter):  # noqa: F811
    app, owner, bodies, replies = on_openrouter
    replies["research"] = _completion(REPLY + "\n\n```json\n" + json.dumps(FIGURES) + "\n```")
    t = ask(app, owner, "Make a slide deck on " + ASKED[0].lower() + ASKED[1:])
    r = t["result"]
    assert r["mode"] == "research" and r["visual"]["format"] == "slides"
    assert [c["title"] for c in r["charts"]] == [
        "Email has the lowest cost per acquisition ($12); Social has the highest ($58)",
        "Email has the highest 12-month retention (70%); Social has the lowest (30%)"]
    assert r["charts"][0]["x"] == ["Email", "Search", "Social"] and r["charts"][0]["highlight"] == "Email"
    # the research prompt asked for a full figures table, because slides were asked for
    assert "slides or a graphical report" in [b for b in bodies if b.get("tools")][-1]["messages"][0]["content"]
    deck = app.artifacts.build(owner, t, "pptx")
    assert deck["bytes"] > 20000


def test_figures_over_years_are_a_line_and_shares_of_a_whole_a_donut():
    cols = [{"name": "year", "label": "Year", "kind": "text"},
            {"name": "size", "label": "Market size", "kind": "currency", "unit": "USD"}]
    charts, tiles = V.table_charts(cols, [["2022", 10e9], ["2023", 12e9], ["2024", 15e9]])
    assert charts[0]["type"] == "line" and charts[0]["x"] == ["2022", "2023", "2024"]
    assert charts[0]["title"].startswith("Market size reached $15,000,000,000 in 2024, up 50% from 2022")
    cols = [{"name": "brand", "label": "Brand", "kind": "text"},
            {"name": "share", "label": "Market share", "kind": "percent"}]
    charts, _ = V.table_charts(cols, [["A", 0.5], ["B", 0.3], ["C", 0.2]])
    assert [c["type"] for c in charts] == ["bar", "donut"] and charts[1]["x"] == ["A", "B", "C"]


# -- follow-ups that ask for something new (Rohn, 2026-12-23: "Follow-up questions, new requests are resulting in Lyst
# just providing the same visuals ... even when user requests a new visual and more summarized")

ROHNS = ("I want the summarized, new visual focused on the products and service names from the providers. "
         "Create a new visual report")


def test_a_follow_up_is_read_as_the_same_figures_a_new_focus_or_a_new_question():
    from lyst.analyst import web_research as W

    parent = {"question": ASKED, "answer": "Email newsletters cost the least per retained subscriber.",
              "explanation": [], "table": {"title": FIGURES["title"], "columns": FIGURES["columns"],
                                           "rows": [["Search", 42.5, 0.55, "1"], ["Social", 58, 0.3, "1"]]}}
    assert W.relation("Chart this data as slides", parent) == "same"
    assert W.relation("Make it a shorter visual report", parent) == "same"
    assert W.relation(ROHNS, parent) == "focus"
    assert W.relation("Now break it down by the providers' pricing", parent) == "focus"
    assert W.relation("Make a visual report on electric vehicle sales in Europe by brand", parent) == "new"
    assert W.wants_summary(ROHNS) and not W.wants_summary("Create a new visual report")


def test_a_follow_up_with_a_new_focus_collects_new_figures_and_keeps_it_short(on_openrouter):  # noqa: F811
    app, owner, bodies, replies = on_openrouter
    replies["research"] = _completion(REPLY + "\n\n```json\n" + json.dumps(FIGURES) + "\n```")
    ask(app, owner, ASKED)
    calls = sum(1 for b in bodies if b.get("tools"))
    t = ask(app, owner, ROHNS)
    r = t["result"]
    # the earlier table was not shown again: the figures were collected afresh around the new focus
    assert sum(1 for b in bodies if b.get("tools")) == calls + 1
    sent = [b for b in bodies if b.get("tools")][-1]["messages"][0]["content"]
    assert "different focus" in sent and "product" in sent
    assert r["status"] == "complete" and r["visual"]["format"] == "report" and len(r["charts"]) <= 4
    report_call = [b for b in bodies if "Write a short report" in b["messages"][0]["content"]][-1]
    assert "summarized" in report_call["messages"][0]["content"]
    assert len([b for b in r["explanation"] if b.get("heading") not in ("Method and data",)]) <= 6


def test_a_new_question_after_research_is_researched_on_its_own(on_openrouter):  # noqa: F811
    app, owner, _, replies = on_openrouter
    replies["research"] = _completion(REPLY + "\n\n```json\n" + json.dumps(FIGURES) + "\n```")
    ask(app, owner, ASKED)
    t = ask(app, owner, "Make a visual report on electric vehicle market share in Europe by brand")
    caps = [s["capability"] for s in app.runtime.trace(owner, t["id"])["steps"]]
    assert "web_research" in caps and "research_data" not in caps
    assert t["result"]["question"].startswith("Make a visual report on electric vehicle")


# a real research table as it comes back (live, 2026-12-23): ranges as low/high columns, a measure only one
# item reports, ties at zero, a notes column
MESSY_COLS = [{"name": "channel", "label": "Acquisition channel", "kind": "text"},
              {"name": "cps_low", "label": "Cost per subscriber, low", "kind": "currency", "unit": "USD"},
              {"name": "cps_high", "label": "Cost per subscriber, high", "kind": "currency", "unit": "USD"},
              {"name": "open_low", "label": "First-30-day open rate (low)", "kind": "percent"},
              {"name": "open_high", "label": "First-30-day open rate (high)", "kind": "percent"},
              {"name": "retention", "label": "90-day retention", "kind": "percent"},
              {"name": "notes", "label": "Notes", "kind": "text"},
              {"name": "source", "label": "Source", "kind": "text"}]
MESSY_ROWS = [["Organic newsletter swaps", 0, 0, None, None, 0.62, "free", "1"],
              ["Referral program (digital rewards)", 0, 0, None, None, 0.7, "", "2"],
              ["Meta Lead Ads / TikTok Spark Ads", 1, 2.5, None, None, 0.35, "", "3"],
              ["beehiiv Boosts (network offers)", 1.6, 2.4, None, None, 0.4, "", "1"],
              ["SparkLoop / beehiiv Boosts (all-in)", 2, 3.5, 0.35, 0.45, 0.55, "", "2"],
              ["Referral program (physical rewards)", 5, 20, None, None, 0.66, "", "4"],
              ["Sponsored placements / podcast host reads", 6, 15, None, None, 0.5, "", "4"],
              ["LinkedIn lead-gen ads (B2B)", 15, 40, None, None, None, "", "5"],
              ["Direct paid-subscriber acquisition", 20, 80, None, None, 0.8, "", "5"]]


def test_a_messy_research_table_makes_one_range_chart_per_range_and_no_one_bar_charts():
    charts, tiles = V.table_charts(MESSY_COLS, MESSY_ROWS)
    titles = [c["title"] for c in charts]
    # the two ends of the cost range are one range chart, not two near-identical bar charts
    assert len(charts) == 2 and charts[0]["range"] and charts[0]["series"][0]["name"] == "Low end"
    assert titles[0] == ("Organic newsletter swaps and Referral program (digital rewards) tie for the lowest cost per "
                         "subscriber ($0); Direct paid-subscriber acquisition has the highest ($20–$80)")
    assert charts[0]["highlight"] == ["Organic newsletter swaps", "Referral program (digital rewards)"]
    # the open rate only one item reports is a tile, not a one-bar chart
    assert not any("open rate" in t for t in titles)
    # tiles lead with the figure, then what it is, then who holds it; no item repeated as two tiles of one range
    assert tiles[0] == ("Lowest cost per subscriber", "$0", "Organic newsletter swaps and Referral program (digital rewards)")
    assert ("First-30-day open rate", "35%–45%", "Only SparkLoop / beehiiv Boosts has a figure") in tiles
    assert len({t[0] for t in tiles}) == len(tiles) == 3
    # the slide notes read the range as a range
    assert V._notes(charts[0])[0] == "Organic newsletter swaps: $0"


def test_ranges_with_other_names_pair_up_and_unrelated_columns_do_not():
    cols = [{"name": "x", "label": "Tool", "kind": "text"},
            {"name": "a", "label": "Low price", "kind": "currency"}, {"name": "b", "label": "High price", "kind": "currency"},
            {"name": "c", "label": "Seats (min)", "kind": "number"}, {"name": "d", "label": "Seats (max)", "kind": "number"},
            {"name": "e", "label": "Time to value", "kind": "number"}, {"name": "f", "label": "Rating", "kind": "number"}]
    got = [(m["label"], m["lo"], m["hi"]) for m in V.measures(cols)]
    assert got == [("Price", 1, 2), ("Seats", 3, 4), ("Time to value", 5, 5), ("Rating", 6, 6)]


def test_every_chart_drawn_has_points_and_a_figure_that_is_not_zero():
    cols = MESSY_COLS[:3]
    rows = [["A", 0, 0], ["B", 0, 0], ["C", 0, 0]]
    assert V.table_charts(cols, rows)[0] == []


def test_a_recommendation_slide_leads_with_a_recommendation_computed_from_the_figures(on_openrouter):  # noqa: F811
    app, owner, _, replies = on_openrouter
    fig = {"title": "Newsletter growth channels", "columns": MESSY_COLS,
           "rows": [[r[0], *[(v * 100 if c["kind"] == "percent" and isinstance(v, float) else v) for c, v in
                             zip(MESSY_COLS[1:], r[1:], strict=True)]] for r in MESSY_ROWS]}
    replies["research"] = _completion(REPLY + "\n\n```json\n" + json.dumps(fig) + "\n```")
    replies["data"] = _completion("```json\n" + json.dumps(fig) + "\n```", annotations=[])
    ask(app, owner, ASKED)
    t = ask(app, owner, "Produce a new high quality recommendation presentation slide with visuals")
    r = t["result"]
    assert r["visual"]["format"] == "slides"
    assert r["visual"]["recommendation"].startswith("On these figures, go with Referral program (digital rewards)")
    assert [c.get("range") for c in r["charts"]][:1] == [True] and len(r["charts"]) == 2
    assert r["visual"]["kpis"][0]["value"] == "$0"
    from openpyxl import load_workbook
    from pptx import Presentation
    from pypdf import PdfReader

    _, deck = app.artifacts.get(owner, app.artifacts.build(owner, t, "pptx")["id"])
    slides = Presentation(io.BytesIO(deck)).slides
    first = " ".join(sh.text_frame.text for sh in slides[0].shapes if sh.has_text_frame)
    assert "RECOMMENDATION" in first and "Referral program (digital rewards)" in first
    rng = next(sh.chart for s in slides for sh in s.shapes if sh.has_chart)
    assert rng.chart_type == 57 and list(rng.plots[0].categories)[-1] == "Organic newsletter swaps"  # bars, best on top
    _, pdf = app.artifacts.get(owner, app.artifacts.build(owner, t, "pdf")["id"])
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert text.index("RECOMMENDATION") < text.index("Lowest cost per subscriber") < text.index("ANSWER")
    _, xlsx = app.artifacts.get(owner, app.artifacts.build(owner, t, "xlsx")["id"])
    assert load_workbook(io.BytesIO(xlsx)).sheetnames


def test_a_recommendation_never_rests_on_an_item_measured_on_one_figure_of_two():
    # live, 2026-12-23: "Meta Ads (local)" had a cost but no open rate, and its one good rank beat the item that led
    cols = [{"name": "ch", "label": "Channel", "kind": "text"}, {"name": "cpa", "label": "CPA", "kind": "currency"},
            {"name": "open", "label": "Open rate", "kind": "percent"}]
    rows = [["Organic (owned social, SEO)", 0, 0.5], ["Meta Ads (local, IQR)", 0.5, None], ["Podcast reads", 8, 0.6],
            ["Paid boosts", 2, 0.2], ["Sponsorships", 3, 0.65]]
    rec = V.table_recommendation(cols, rows)
    assert rec.startswith("On these figures, go with Organic:") and "CPA" in rec
    charts, tiles = V.table_charts(cols, rows)
    assert charts[0]["title"].startswith("Organic has the lowest CPA ($0)")  # short names, the acronym kept
    assert tiles[0] == ("Lowest CPA", "$0", "Organic")


@pytest.mark.parametrize("text", ["Make a graphical report comparing the top email marketing platforms by price and "
                                  "deliverability", "What are the top email marketing platforms by price?",
                                  "Compare the leading CRM vendors on cost"])
def test_a_comparison_of_outside_products_is_web_research(text):
    from lyst.analyst import web_research as wr

    assert wr.asks(text)


def test_a_visual_of_outside_products_is_researched_not_a_dashboard_of_the_business(on_openrouter):  # noqa: F811
    app, owner, _, replies = on_openrouter
    replies["research"] = _completion(REPLY + "\n\n```json\n" + json.dumps(FIGURES) + "\n```")
    replies["classify"] = {"metrics": [], "phrase": "", "intent": "conversation"}
    assert ask(app, owner, "Build me a visual report of our business")["result"].get("mode") != "research"
    r = ask(app, owner, "Make a graphical report of the most cost-effective newsletter growth options")["result"]
    assert r["mode"] == "research" and r["visual"]["format"] == "report"


def test_researched_answers_think_at_a_low_effort_so_they_are_not_cut_off(monkeypatch):
    # live, 2026-12-23: reasoning at the default effort used up the output budget four times in a row and the task's
    # $1 cap went before any answer was written
    from lyst.llm import catalog, policy

    infos = {"g/thinks": {"reasoningInfo": {"efforts": ["low", "medium", "high"], "defaultOn": True}},
             "s/plain": {}}
    monkeypatch.setattr(catalog, "find", lambda m: infos.get(m))
    assert policy.bounded_reasoning("g/thinks") == {"effort": "low"}
    assert policy.bounded_reasoning("s/plain") is None and policy.bounded_reasoning("unknown/model") is None


def test_rows_named_alike_stay_apart_and_per_unit_figures_get_no_share_donut():
    # live, 2026-12-23 (run 2): "Meta Lead Ads" twice, told apart by a qualifier column, drew two ranges on one row
    cols = [{"name": "ch", "label": "Channel", "kind": "text"}, {"name": "q", "label": "Qualifier", "kind": "text"},
            {"name": "lo", "label": "CPA, low", "kind": "currency"}, {"name": "hi", "label": "CPA, high", "kind": "currency"},
            {"name": "rps", "label": "Revenue per subscriber", "kind": "currency"}]
    rows = [["Meta Lead Ads", "B2C", 1.5, 5, 10], ["Meta Lead Ads", "B2B", 4, 9, 20], ["Organic", None, 0, 0, 48.76],
            ["Podcast reads", None, 8, 15, 5]]
    charts, tiles = V.table_charts(cols, rows)
    assert charts[0]["x"] == ["Organic", "Meta Lead Ads (B2C)", "Meta Lead Ads (B2B)", "Podcast reads"]
    assert not any(c["type"] == "donut" for c in charts)  # a share of a per-subscriber figure means nothing
    assert V.table_recommendation(cols, rows) == "On these figures, go with Organic: it is best on CPA and revenue per subscriber."


def test_a_measure_with_brackets_in_its_name_gets_no_second_pair_of_brackets():
    cols = [{"name": "p", "label": "Platform", "kind": "text"},
            {"name": "price", "label": "Monthly price (2,500 contacts)", "kind": "currency"},
            {"name": "rating", "label": "Deliverability rating (out of 5)", "kind": "number", "unit": "stars"}]
    rows = [["Brevo", 25, 4.5], ["Klaviyo", 45, 5], ["Mailchimp", 60, 3]]
    charts, _ = V.table_charts(cols, rows)
    assert charts[0]["title"] == ("Brevo has the lowest monthly price (2,500 contacts), $25; Mailchimp has the highest, $60")
    assert "((" not in charts[1]["title"] and ") (" not in charts[1]["title"]
