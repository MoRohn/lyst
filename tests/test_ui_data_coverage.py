# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Data › Coverage: every dataset's rows per month on one time axis, the catalog's flagged rows marked where they
fall, and under a picked bar the records that make it, counted against the bar, with what the approved metrics read
from them; the pick kept in the URL and the session."""

from __future__ import annotations

import json

from streamlit.testing.v1 import AppTest

from .test_ui_pages import _texts, ui  # noqa: F401  (fixture)


def chart_of(at) -> dict:
    found = []

    def walk(node):
        for ch in (getattr(node, "children", None) or {}).values():
            if getattr(ch, "type", None) == "bidi_component" and ch.proto.component_name.endswith("lyst_data_coverage"):
                found.append(json.loads(ch.proto.json))
            walk(ch)

    walk(at._tree)
    assert len(found) == 1, f"{len(found)} charts"
    return found[0]


def _open(**state) -> AppTest:
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    at.switch_page("app_pages/data.py")
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_data_opens_on_what_every_dataset_covers(ui):  # noqa: F811
    at = _open()
    c = chart_of(at)
    assert c["grain"] == "month" and c["axis"][0] == "2024-01-01" and len(c["axis"]) == 33
    rows = {r["name"]: r for r in c["rows"]}
    assert set(rows) == {"demand", "pnl", "pnl_ledger", "staffing"}
    assert rows["pnl"]["cells"]["2026-03-01"] == [12, 0, 0] and sum(v[0] for v in rows["pnl"]["cells"].values()) == 396
    # the ledger's repeated key falls in March 2026: two rows share it; a missing revenue in another month
    assert rows["pnl_ledger"]["cells"]["2026-03-01"] == [13, 2, 0]
    assert sum(v[2] for v in rows["pnl_ledger"]["cells"].values()) >= 1 and rows["pnl_ledger"]["flagged"] == 2
    assert rows["pnl"]["feeds"] and rows["pnl"]["last"] == "2026-09-01" and not rows["pnl"]["gaps"]
    assert c["read"].startswith("All 4 datasets cover Jan 2024 to Sep 2026, 33 months.")
    assert "P&L from the ledger has flagged rows in 2 months" in c["read"]
    assert c["selected"] is None and not any(b.key == "cov_clear" for b in at.button)


def test_a_picked_bar_opens_its_records_counted_against_the_bar(ui):  # noqa: F811
    at = _open(data_cov={"ds": "pnl_ledger", "p": "2026-03-01", "n": None})
    assert chart_of(at)["selected"] == {"ds": "pnl_ledger", "p": "2026-03-01"}
    text = _texts(at)
    assert "from the ledger · Mar 2026" in text and "match the bar" in text and "2 flagged, shown first" in text
    assert "month: 1–31 March 2026" in text and "rows per month" in text  # time range and unit, in view
    df = at.dataframe[0].value
    assert len(df) == 13 and list(df["Flag"][:2]) == ["Shares its key", "Shares its key"]
    assert at.query_params["ds"] == "pnl_ledger" and at.query_params["p"] == "2026-03-01"  # kept in the URL


def test_the_metrics_read_from_a_month_reconcile_to_its_records(ui):  # noqa: F811
    from lyst.answer_view import fmt

    at = _open(data_cov={"ds": "pnl", "p": "2026-03-01", "n": None})
    df = at.dataframe[0].value
    assert len(df) == 12
    text = _texts(at)
    assert fmt(float(df["revenue"].sum()), "currency") in text  # Revenue for March 2026 is the sum of these rows
    margin = df["operating_income"].sum() / df["revenue"].sum()
    assert fmt(float(margin), "percent") in text
    hw = df[df["product_line"] == "Hardware"]["revenue"].sum()
    assert fmt(float(hw), "currency") in text  # a metric's own filter applies


def test_the_charts_figures_are_written_as_answers_write_them():
    from lyst.answer_view import fmt
    from lyst.ui.data_coverage import fmt as cov_fmt

    for v in (None, True, "x", 0, 7, 1234, -0.5, 0.1234, 999.5, 1234.5, 2_500.0, -3_400_000.0, 7e9, float("nan")):
        for kind in ("number", "percent", "currency"):
            assert cov_fmt(v, kind) == fmt(v, kind), (v, kind)


def test_next_and_previous_move_the_pick_and_coming_back_keeps_it(ui):  # noqa: F811
    at = _open(data_cov={"ds": "pnl", "p": "2026-03-01", "n": None})
    next(b for b in at.button if b.key == "cov_next").click()
    at.run()
    assert at.session_state["data_cov"]["p"] == "2026-04-01" and chart_of(at)["selected"]["p"] == "2026-04-01"
    at.switch_page("app_pages/brain.py")
    at.run()
    at.switch_page("app_pages/data.py")
    at.run()
    assert chart_of(at)["selected"] == {"ds": "pnl", "p": "2026-04-01"}


def test_a_pick_that_has_gone_says_so(ui):  # noqa: F811
    at = _open(data_cov={"ds": "retired_table", "p": "2026-03-01", "n": 12})
    assert "This dataset is no longer in your data" in _texts(at)
    next(b for b in at.button if b.key == "cov_clear").click()
    at.run()
    assert "data_cov" not in at.session_state and chart_of(at)["selected"] is None
    at = _open(data_cov={"ds": "pnl", "p": "2027-06-01", "n": 12})  # a period with no rows: count says 0, and why
    text = _texts(at)
    assert "0</b> rows in Jun 2027" in text and "the period has gone" in text and "runs Jan 2024 to Sep 2026" in text


def test_search_narrows_the_chart_and_is_named_as_a_filter(ui):  # noqa: F811
    at = _open(ds_find="ledger", data_cov={"ds": "pnl", "p": "2026-03-01", "n": None})
    assert [r["name"] for r in chart_of(at)["rows"]] == ["pnl_ledger"]
    text = _texts(at)
    assert "search “ledger”" in text and "hidden from the chart by the search" in text


def test_brain_links_here_with_the_dataset_picked(ui):  # noqa: F811
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    at.switch_page("app_pages/data.py")
    at.query_params["ds"] = "pnl"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert chart_of(at)["selected"]["ds"] == "pnl" and "Monthly P&amp;L · Sep 2026" in _texts(at)  # its latest month


def test_the_chart_uses_only_tokens_and_no_network():
    import re
    from pathlib import Path

    here = Path(__file__).resolve().parents[1] / "src" / "lyst" / "ui" / "data_component"
    css, js = (here / "coverage.css").read_text(), (here / "coverage.js").read_text()
    body = re.sub(r"var\(--lyst-[a-z0-9-]+,\s*[^()]*(?:\([^()]*\)[^()]*)*\)", "", css)
    assert not re.findall(r"#[0-9a-fA-F]{3,8}\b", body) and not re.findall(r"rgba?\(", body)
    assert "prefers-reduced-motion" in css and "forced-colors" in css
    assert not re.search(r"\b(fetch|XMLHttpRequest|import\s*\(|https?://)", js)
