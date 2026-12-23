# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Exploring and starting the annotation of a fresh, messy, unlabeled dataset, with the Python that reproduces it.

"Explore the support tickets dataset" reads every column as a person would and lists what to clean; "Suggest labels
for the support tickets" groups the text into topics, writes keyword labeling functions and their weak labels, and
names the rows to label by hand first. Each answer carries a pandas/NumPy script (also a .py and an .ipynb download)
that, run on the same data, gives the same numbers."""

from __future__ import annotations

import io
import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from lyst.analyst import eda_kit as K
from lyst.analyst import explore as E
from lyst.analyst import pycode

from .conftest import ask
from .test_annotations import labeled

WS = "support"
TOPICS = {
    "billing": ["charged twice on my card", "refund for the duplicate charge", "invoice amount is wrong",
                "billing cycle charged early", "card payment declined refund"],
    "login": ["cannot log in password reset email never arrives", "locked out of account after password change",
              "two factor code not working login", "reset password link expired"],
    "shipping": ["package has not arrived tracking number shows nothing", "delivery late order still in transit",
                 "parcel delivered to wrong address", "courier lost my order shipment"],
}


def tickets(n: int = 360, seed: int = 3) -> pd.DataFrame:
    """Support tickets as they arrive from a helpdesk export: amounts with currency signs and "N/A", dates in two
    formats, tiers in three casings, yes/no/Y/N flags, a constant and an empty column, and seven exported twice."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        topic = list(TOPICS)[int(rng.integers(0, len(TOPICS)))]
        a, b = rng.choice(TOPICS[topic], 2, replace=False)
        tier = ["Gold", "Silver", "Bronze"][int(rng.integers(0, 3))]
        r = rng.random()
        tier = tier.lower() if r < 0.08 else tier.upper() if r < 0.12 else tier
        amount = float(np.round(rng.lognormal(4, 0.5), 2))
        shown = f"${amount:,.2f}" if rng.random() < 0.5 else str(amount)
        shown = "N/A" if i % 25 == 3 else "9000000" if i in (11, 222) else shown
        day = pd.Timestamp("2026-01-01") + pd.Timedelta(days=int(rng.integers(0, 300)))
        rows.append({"ticket_id": f"TK{i:05d}", "created": day.strftime("%Y-%m-%d" if rng.random() < 0.7 else "%m/%d/%Y"),
                     "tier": tier, "amount": shown, "refunded": ["yes", "no", "Y", "N"][int(rng.integers(0, 4))],
                     "message": f"{a}. also {b}" if rng.random() < 0.5 else str(a), "source": "web", "notes": "",
                     "topic_truth": topic})
    df = pd.DataFrame(rows)
    return pd.concat([df, df.iloc[:7]], ignore_index=True)


def _csv(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode()


def _open(lyst, *extra):
    owner = lyst.guard.create_user("sam@support.test", "Sam")
    lyst.guard.create_workspace(owner, WS, "Support")
    lyst.data.ingest(owner, WS, "support_tickets", _csv(tickets().drop(columns=["topic_truth"])),
                     filename="tickets.csv", title="Support tickets")
    for name, df in extra:
        lyst.data.ingest(owner, WS, name, _csv(df), filename=f"{name}.csv", title=name.replace("_", " ").capitalize())
    return owner


def _understood(lyst, t):
    return json.loads(lyst.runtime.db.query("SELECT output FROM task_steps WHERE task_id = ? AND capability = 'understand'",
                                            [t["id"]])[0]["output"])


def _held(lyst, owner, name: str, path) -> None:
    """The dataset as Lyst holds it, written to a CSV the way a person would export it."""
    r = lyst.data.query(owner, WS, f'SELECT * FROM "{name}"', max_rows=100_000)
    pd.DataFrame(r.rows, columns=r.columns).to_csv(path, index=False)


def _run(source: str, cwd) -> str:
    script = cwd / "analysis.py"
    script.write_text(source)
    done = subprocess.run([sys.executable, "-I", str(script)], cwd=cwd, capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-3000:]
    return done.stdout


# ------------------------------------------------------------------------------------------------- the kit

def test_values_are_read_the_way_a_person_reads_them():
    assert K.to_number("$1,200.50") == 1200.5 and K.to_number("(300)") == -300 and K.to_number("12%") == 0.12
    assert K.to_number("1.5k") == 1500 and K.to_number("N/A") is None and K.to_number("abc") is None
    assert K.is_missing("  n/a ") and K.is_missing("") and K.is_missing(None) and not K.is_missing("0")
    assert K.read_column(pd.Series(["yes", "no", "Y", "N", None]))["kind"] == "boolean"
    assert K.read_column(pd.Series(["$5", "1,200", "N/A", "7"] * 5))["kind"] == "number"
    d = K.read_column(pd.Series(["2026-01-03", "01/04/2026", "2026-02-11"] * 4))
    assert d["kind"] == "date" and len(d["formats"]) == 2 and d["ambiguous"] == 4
    assert K.read_column(pd.Series(["Gold", "gold ", "Silver"] * 5))["kind"] == "category"
    assert K.read_column(pd.Series(["the parcel never arrived and nobody answers"] * 3))["kind"] == "text"


def test_profile_finds_every_planted_problem_and_clean_fixes_them():
    df = tickets().drop(columns=["topic_truth"])
    p = K.profile(df)
    found = {(i["column"], i["issue"]) for i in p["issues"]}
    assert {("amount", "numbers stored as text"), ("amount", "missing written as text"), ("amount", "extreme values"),
            ("tier", "same value spelled differently"), ("created", "dates in several formats"),
            ("refunded", "booleans stored as text"), ("source", "one value only"), ("notes", "empty column"),
            ("(all)", "duplicate rows")} <= found
    assert p["duplicates"] == 7
    assert p["plan"]["spellings"]["tier"]["GOLD"] == "Gold"
    c = K.clean(df, p["plan"])
    assert len(c) == len(df) - 7 and "source" not in c and "notes" not in c
    assert c["amount"].dtype == float and c["amount"].isna().sum() == int((df.drop_duplicates()["amount"] == "N/A").sum())
    assert set(c["tier"]) == {"Gold", "Silver", "Bronze"} and str(c["refunded"].dtype) == "boolean"
    assert pd.api.types.is_datetime64_any_dtype(c["created"]) and c["created"].notna().all()
    assert c["amount"].max() == 9_000_000  # outliers are flagged, never dropped


def test_text_labels_recover_the_planted_topics_and_are_deterministic():
    df = tickets()
    a, b = K.label_text(df["message"]), K.label_text(df["message"])
    assert a["k"] == b["k"] and (a["rows"]["label"] == b["rows"]["label"]).all()
    # the suggested groups follow the planted topics: most rows sit in a group dominated by their own topic
    purity = pd.crosstab(a["rows"]["cluster"], df["topic_truth"]).max(axis=1).sum() / len(df)
    assert purity >= 0.85, purity
    s = a["lf_summary"]
    assert set(s.columns) == {"function", "coverage", "overlap", "conflict"} and (s["coverage"] > 0).all()
    assert set(a["rows"]["confidence"]) <= {"high", "medium", "review"}
    assert a["review"] and all(a["rows"].loc[i, "confidence"] == "review" for i in a["review"])


# -------------------------------------------------------------------------------------------- end to end

def test_explore_reports_columns_and_problems_with_a_script_that_reproduces_them(lyst, tmp_path):
    owner = _open(lyst)
    t = ask(lyst, owner, "Explore the support tickets dataset", ws=WS)
    u, r = _understood(lyst, t), t["result"]
    assert u["intent"] == "explore" and u["mode"] == "explore" and u["dataset"] == "support_tickets"
    assert r["status"] == "complete" and r["mode"] == "explore"
    assert r["answer"].startswith("Support tickets: 367 rows and 8 columns")
    issues = next(tb for tb in r["tables"] if tb["title"] == "What to clean or check")
    found = {(row[0], row[1]) for row in issues["rows"]}
    assert ("tier", "same value spelled differently") in found and ("(all)", "duplicate rows") in found
    assert ("amount", "missing written as text") in found and ("notes", "empty column") in found
    assert any(a.startswith("Apply the cleaning plan") for a in r["actions"])
    code = r["supporting"]["code"]
    assert code["filename"] == "lyst_explore_support_tickets.py" and code["requires"] == pycode.REQUIRES
    compile(code["source"], code["filename"], "exec")
    assert "def profile(" in code["source"] and "PLAN = {" in code["source"]
    # the script, run on the data as Lyst holds it, finds the same problems
    _held(lyst, owner, "support_tickets", tmp_path / "support_tickets.csv")
    script = code["source"] + "\nimport json as _j\nprint('LYST:' + _j.dumps({'issues': report['issues'], 'rows': len(clean_df)}))\n"
    out = json.loads(_run(script, tmp_path).split("LYST:")[-1])
    assert {(i["column"], i["issue"]) for i in out["issues"]} >= found - {("created", "dates in several formats")}
    assert out["rows"] == 360


def test_labels_are_suggested_and_the_script_gives_the_same_labels(lyst, tmp_path):
    owner = _open(lyst)
    t = ask(lyst, owner, "Suggest labels for the support tickets", ws=WS)
    u, r = _understood(lyst, t), t["result"]
    assert u["intent"] == "explore" and u["mode"] == "label"
    assert r["status"] == "complete" and r["answer"].startswith("Lyst suggests ")
    assert "grouped on the message text" in r["answer"] and "Keyword labeling functions label" in r["answer"]
    titles = [tb["title"] for tb in r["tables"]]
    assert titles[:2] == ["Suggested labels", "Keyword labeling functions"]
    assert any(x.startswith("Label these first") for x in titles) and "Seed set to hand-label" in titles
    review = next(tb for tb in r["tables"] if tb["title"].startswith("Label these first"))
    assert review["rows"] and review["rows"][0][0].startswith("TK")  # rows named by their id
    checks = {c["name"]: c for c in r["confidence"]["checks"]}
    assert {"groups_separate", "labels_balanced", "rules_agree"} <= set(checks)
    code = r["supporting"]["code"]
    assert code["filename"] == "lyst_label_support_tickets.py" and "LFS = {" in code["source"]
    _held(lyst, owner, "support_tickets", tmp_path / "support_tickets.csv")
    _run(code["source"], tmp_path)
    got = pd.read_csv(tmp_path / "suggested_labels.csv")["label"].value_counts().to_dict()
    suggested = next(tb for tb in r["tables"] if tb["title"] == "Suggested labels")
    assert len(got) <= len(suggested["rows"]) + 0 and sum(got.values()) == 360
    groups = {row[0]: row[1] for row in suggested["rows"]}
    script_groups = pd.read_csv(tmp_path / "suggested_labels.csv")["topic"].value_counts().to_dict()
    assert script_groups == groups  # same topics, same sizes
    assert len(pd.read_csv(tmp_path / "label_first.csv")) == int(review["title"].split("(")[1].split()[0].replace(",", ""))


def test_python_downloads_as_a_script_and_a_notebook(lyst):
    owner = _open(lyst)
    t = ask(lyst, owner, "Do an EDA of support_tickets", ws=WS)
    src = t["result"]["supporting"]["code"]["source"]
    py = lyst.artifacts.build(owner, t, "py")
    meta, data = lyst.artifacts.get(owner, py["id"])
    assert py["name"] == "lyst_explore_support_tickets.py" and data.decode() == src
    nb = lyst.artifacts.build(owner, t, "ipynb")
    _, raw = lyst.artifacts.get(owner, nb["id"])
    book = json.loads(raw)
    assert nb["name"] == "lyst_explore_support_tickets.ipynb" and book["nbformat"] == 4
    kinds = [c["cell_type"] for c in book["cells"]]
    assert kinds[0] == "markdown" and kinds.count("code") >= 6
    joined = "\n".join("".join(c["source"]) for c in book["cells"] if c["cell_type"] == "code")
    compile(joined, "notebook", "exec")
    # the Markdown briefing carries the code too; an answer without code has no Python download
    md = lyst.artifacts.build(owner, t, "md")
    assert "```python" in lyst.artifacts.get(owner, md["id"])[1].decode()
    plain = ask(lyst, owner, "Hello", ws=WS)
    if plain.get("result"):
        with pytest.raises(ValueError, match="no Python code"):
            lyst.artifacts.build(owner, plain, "py")


def test_a_table_without_text_is_segmented_with_unusual_rows_flagged(lyst):
    rng = np.random.default_rng(5)
    n = 300
    seg = rng.integers(0, 3, n)
    customers = pd.DataFrame({"customer_id": [f"C{i:04d}" for i in range(n)],
                              "spend": np.where(seg == 0, 50, np.where(seg == 1, 400, 1500)) + rng.normal(0, 20, n),
                              "visits": np.where(seg == 0, 2, np.where(seg == 1, 8, 20)) + rng.integers(0, 2, n),
                              "plan": np.where(seg == 2, "pro", "basic")})
    customers.loc[7, "spend"] = 90_000
    owner = _open(lyst, ("customers", customers))
    t = ask(lyst, owner, "Cluster the customers dataset into groups we can label", ws=WS)
    u, r = _understood(lyst, t), t["result"]
    assert u["mode"] == "label" and u["dataset"] == "customers"
    assert "grouped on its numbers and categories" in r["answer"] and "unusual" in r["answer"]
    review = next(tb for tb in r["tables"] if tb["title"].startswith("Label these first"))
    assert any(row[0] == "C0007" and row[3].startswith("unusual spend") for row in review["rows"])
    assert "label_rows(" in r["supporting"]["code"]["source"]


def test_routing_leaves_other_questions_where_they_were(lyst):
    assert E.asks("Explore the support tickets dataset") == "explore"
    assert E.asks("Give me python code to clean the tickets data") == "explore"
    assert E.asks("Suggest labels for the tickets") == "label"
    assert E.asks("Write labeling functions for the messages") == "label"
    assert E.asks("Is our data clean?") is None  # the workspace quality review
    assert E.asks("Check the label quality") is None and E.asks("How consistent are the annotators?") is None
    assert E.asks("What was revenue last quarter?") is None
    assert E.asks("Why did Kubernetes cluster CPU cost by namespace increase last month?") is None
    assert E.asks("Find the topics in the support messages") == "label"
    assert E.asks("Group the reviews into themes") == "label"
    owner = _open(lyst, ("other", pd.DataFrame({"a": [1, 2, 3]})))
    t = ask(lyst, owner, "Explore the data", ws=WS)
    assert t["result"]["status"] == "needs_input" and "support_tickets" in t["result"]["answer"]


def test_label_audit_answers_carry_a_script_that_gives_the_same_alpha(lyst, tmp_path):
    owner = lyst.guard.create_user("ana@labs.test", "Ana")
    lyst.guard.create_workspace(owner, "labs", "Labeling team")
    lyst.data.ingest(owner, "labs", "annotations", _csv(labeled()), filename="annotations.csv", title="Sentiment annotations")
    t = ask(lyst, owner, "How consistent are the annotators?", ws="labs")
    r = t["result"]
    code = r["supporting"]["code"]
    assert code["filename"] == "lyst_label_audit_annotations.py" and "def krippendorff_alpha(" in code["source"]
    rows = lyst.data.query(owner, "labs", 'SELECT * FROM "annotations"', max_rows=100_000)
    pd.DataFrame(rows.rows, columns=rows.columns).to_csv(tmp_path / "annotations.csv", index=False)
    out = _run(code["source"], tmp_path)
    alpha = float(out.split("Krippendorff's alpha:")[1].split()[0])
    assert f"agreement (Krippendorff's alpha) is {alpha:.2f}" in r["answer"]


def test_a_text_column_of_mixed_date_formats_no_longer_breaks_the_catalog(lyst):
    owner = _open(lyst)
    ins = lyst.catalog.insights(owner, WS, "support_tickets")
    assert ins["rows"] == 367
    t = ask(lyst, owner, "Explore support_tickets", ws=WS)
    assert t["status"] == "done" and t["result"]["status"] == "complete"


def test_column_audit_matches_the_pandas_one_liner_and_caps_top_n():
    df = tickets().drop(columns=["topic_truth"])
    table, line = K.audit(df)
    assert line == f"Shape: {df.shape} | Exact Dupes: 7"
    assert list(table.columns) == ["dtype", "nulls", "null_pct", "unique", "sample", "top_10"]  # ids would make it 360
    assert table.loc["tier", "unique"] == df["tier"].nunique() and table.loc["ticket_id", "sample"] == "TK00000"
    assert table.loc["tier", "top_10"] == df["tier"].value_counts().head(10).index.tolist()
    small, _ = K.audit(pd.DataFrame({"a": [1, 1, None], "b": ["x", "y", "x"]}))
    assert "top_2" in small and small.loc["a", "nulls"] == 1 and small.loc["a", "null_pct"] == 33.3


def test_exploration_leads_with_the_column_audit_and_the_script_prints_it(lyst, tmp_path):
    owner = _open(lyst)
    r = ask(lyst, owner, "Explore the support tickets dataset", ws=WS)["result"]
    first = r["tables"][0]
    assert first["title"] == "Column audit · Shape: (367, 8) | Exact Dupes: 7"
    assert first["columns"] == ["column", "dtype", "nulls", "null_pct", "unique", "sample", "top_10"]
    assert r["evidence"][0] == "Shape: (367, 8) | Exact Dupes: 7."
    src = r["supporting"]["code"]["source"]
    assert 'audit = pd.DataFrame({' in src and 'print(f"Shape: {df.shape} | Exact Dupes: {df.duplicated().sum()}")' in src
    _held(lyst, owner, "support_tickets", tmp_path / "support_tickets.csv")
    out = _run(src, tmp_path)
    assert "Shape: (367, 8) | Exact Dupes: 7" in out and "top_10" in out



def test_a_summary_of_the_data_is_computed_with_charts_never_a_reply_that_cannot_chart(lyst):
    """"Give me an executive summary of the data, with any highlights or graphical info" once got "I cannot generate
    graphical info directly" and nothing computed; "What is the data about?" got "I can't yet say what the data
    represents". Both read the dataset now: what it holds, its highlights, and charts."""
    for q in ("Give me an executive summary of the data, with any highlights or graphical info",
              "What is the data about?", "What does this dataset contain?", "Chart the tickets data",
              "Tell me about our data"):
        assert E.asks(q) == "summary" or q == "Tell me about our data", q
    assert E.about_data("Tell me about our data", []) and E.about_data("How is support tickets looking?", ["support_tickets"])
    assert not E.about_data("What can you do?", ["support_tickets"])
    owner = _open(lyst)
    for q in ("Give me an executive summary of the data, with any highlights or graphical info",
              "What is the data about?", "Tell me about our data"):
        t = ask(lyst, owner, q, ws=WS)
        u, r = _understood(lyst, t), t["result"]
        assert u["intent"] == "explore" and u["mode"] == "summary" and u["dataset"] == "support_tickets", q
        assert r["status"] == "complete" and r.get("mode") == "explore", q
        assert r["answer"].startswith("Support tickets holds 367 rows"), r["answer"]
        assert "tier" in r["answer"] and "amount" in r["answer"]
        assert not any(w in r["answer"].lower() for w in ("cannot", "can't", "unable"))
        titles = [c["title"] for c in r["charts"]]
        # asked "with graphical info", every chart shows (visual.py); otherwise the first four
        assert r["supporting"]["charts_inline"] == (min(6, len(titles)) if "graphical" in q else 4), q
        assert any(x.startswith("Rows of Support tickets per") for x in titles), titles
        assert "Most common tier in Support tickets" in titles and "How amount is spread across Support tickets" in titles
        sample = r["tables"][0]  # a few of the table's own rows, under the finding (the screens show them inline)
        assert sample["title"] == "A sample of Support tickets · 10 of 367 rows, spread evenly", sample["title"]
        assert sample["inline"] and sample["columns"][0] == "#" and "ticket_id" in sample["columns"]
        assert [row[0] for row in sample["rows"]][:2] == [1, 42] and sample["rows"][-1][0] == 367 and len(sample["rows"]) == 10
        spread = next(c for c in r["charts"] if c["title"] == "How amount is spread across Support tickets")
        assert sum(spread["y"]) == 367 - 16  # every amount read as a number; the 16 "N/A" cells are missing


def test_a_summary_of_the_data_with_several_datasets_reads_the_latest_and_says_so(lyst):
    owner = _open(lyst, ("other", pd.DataFrame({"a": [1, 2, 3, 4], "kind": ["x", "y", "x", "x"]})))
    r = ask(lyst, owner, "Give me an executive summary of the data", ws=WS)["result"]
    assert r["status"] == "complete" and r["answer"].startswith("Other holds 4 rows")
    assert any("assumed Other" in a and "support_tickets" in a for a in r["supporting"]["assumptions"])
    named = ask(lyst, owner, "Give me an executive summary of the support tickets data", ws=WS)["result"]
    assert named["answer"].startswith("Support tickets holds") and not any("most recently" in a for a in named["supporting"]["assumptions"])


def test_a_data_quality_profile_is_not_a_summary():
    assert E.asks("Profile pnl_ledger for data quality issues") is None  # the quality profile, as before


def test_a_question_about_a_number_by_a_category_is_answered_directly():
    df = pd.DataFrame({"region": ["North", "South", "North", "East"], "revenue": [10.0, 50.0, 30.0, 5.0], "units": [1, 2, 3, 4]})
    prof = K.profile(df)
    top = E.ranked(df, prof, "Which region brought in the most revenue?")
    assert top["rows"][0][:2] == ["South", 50.0] and top["rows"][1][:2] == ["North", 40.0] and not top["low"]
    assert E.ranked_line(top).startswith("South has the most revenue: 50 (53% of 95), ahead of North at 40")
    low = E.ranked(df, prof, "which region had the fewest units")
    assert low["low"] and low["rows"][0][:2] == ["South", 2.0]
    assert E.ranked(df, prof, "revenue by region")["rows"][0][:2] == ["South", 50.0]
    assert E.ranked(df, prof, "What is in this file?") is None  # names nothing to rank: the summary answers


def test_an_attached_dataset_answers_a_question_that_names_none(lyst):
    """Home's composer attaches a file to a question: the answer reads that file, never the latest or a reply."""
    sales = pd.DataFrame({"region": ["North", "South", "North", "East"], "revenue": [10.0, 50.0, 30.0, 5.0]})
    owner = _open(lyst, ("regional_sales", sales))
    meta = [{"name": "support_tickets", "refreshed_at": "2"}, {"name": "regional_sales", "refreshed_at": "1"}]
    assert E.pick(meta, "what is in it?", "summary", ["regional_sales"])["name"] == "regional_sales"
    assert not E.picked_latest(meta, "what is in it?", "summary", meta[1], ["regional_sales"])
    assert E.pick(meta, "summarize the support tickets", "summary", ["regional_sales"])["name"] == "support_tickets"  # named wins
    for q in ("Which region brought in the most revenue?", "Anything stand out?"):
        tid = lyst.runtime.submit(owner, WS, q, extra={"attached": ["regional_sales"]})
        lyst.runtime.drain()
        t = lyst.runtime.get(owner, tid)
        u, r = _understood(lyst, t), t["result"]
        assert u["mode"] == "summary" and u["dataset"] == "regional_sales", (q, u)
        assert r["status"] == "complete", (q, r["answer"])
        assert not any("assumed" in a for a in r["supporting"]["assumptions"])
    assert r["answer"].startswith("Regional sales holds 4 rows"), r["answer"]
    t = ask(lyst, owner, "Which region brought in the most revenue?", ws=WS)  # without the file: as before
    assert _understood(lyst, t).get("dataset") != "regional_sales" or "assumed" in " ".join(t["result"]["supporting"]["assumptions"])
