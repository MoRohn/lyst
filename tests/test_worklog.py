# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""The live activity log a task shows while it runs: steps, governed queries, model calls and events, in order."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from lyst.api import create_app
from lyst.worklog import _sql_target, build

from .conftest import ask


def _h(lyst, user):
    return {"Authorization": f"Bearer {lyst.guard.issue_token(user)}"}


def test_the_log_reads_as_steps_with_their_queries_and_events_in_order(seeded):
    lyst, owner = seeded
    t = ask(lyst, owner, "Why did operating margin decline last quarter?")
    with TestClient(create_app(lyst, start_workers=False)) as c:
        r = c.get(f"/v1/tasks/{t['id']}/activity", headers=_h(lyst, owner))
    assert r.status_code == 200
    lines = r.json()["lines"]
    assert [x["at"] for x in lines] == sorted(x["at"] for x in lines)
    assert lines[0]["text"] == "Request received" and lines[-1]["text"] == "Finished"
    kinds = {x["kind"] for x in lines}
    assert {"step", "query", "event"} <= kinds
    # each step starts with the role and what it does, and what it works on
    starts = [x for x in lines if x["kind"] == "step" and x["tone"] == "run"]
    assert len(starts) == len(t["steps"])
    assert any(x["text"].startswith("Analytics engineer: Compute one governed metric") and "operating margin" in x["detail"]
               for x in starts)
    assert sum(1 for x in lines if x["kind"] == "step" and x["tone"] == "ok") == len(t["steps"])
    # a query names its table and keeps its SQL; no result rows travel
    q = next(x for x in lines if x["kind"] == "query")
    assert q["text"].startswith("Queried ") and q["code"].upper().startswith("SELECT") and "row" in q["detail"]
    assert not any(k in x for x in lines for k in ("rows_data", "dataset", "output"))
    # step events are drawn from the steps themselves, and worker housekeeping is left out
    assert not any("Worker" in x["text"] or x["text"].endswith(" done") for x in lines)


def test_the_log_obeys_workspace_access(seeded):
    lyst, owner = seeded
    t = ask(lyst, owner, "What was revenue last quarter?")
    stranger = lyst.guard.create_user("x@elsewhere.test", "X")
    lyst.guard.create_workspace(stranger, "elsewhere", "Elsewhere")
    with TestClient(create_app(lyst, start_workers=False)) as c:
        r = c.get(f"/v1/tasks/{t['id']}/activity", headers=_h(lyst, stranger))
        assert r.status_code in (403, 404) and "SELECT" not in r.text
        assert c.get("/v1/tasks/t_missing/activity", headers=_h(lyst, owner)).status_code == 404


def test_failures_model_calls_and_mixed_time_forms_sort_and_read_plainly():
    t0 = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
    task = {"events": [{"occurred_at": t0, "kind": "queued", "message": "Task received"},
                       {"occurred_at": t0 + timedelta(seconds=1), "kind": "claimed", "message": "Worker w_1 started"},
                       {"occurred_at": t0 + timedelta(seconds=9), "kind": "failed", "message": "boom"}],
            "steps": [{"seq": 0, "args": {"metric": "net_revenue", "dimension": "region"}}]}
    trace = {"steps": [{"seq": 0, "capability": "metric_breakdown", "agent": "analytics_engineer", "status": "failed",
                        "error": "input: no such dimension", "started_at": t0 + timedelta(seconds=2),
                        "finished_at": t0 + timedelta(seconds=8), "ms": 6000, "queries": 0, "model_calls": 0}],
             # naive time from the workspace store (UTC), and a refused query
             "queries": [{"occurred_at": (t0 + timedelta(seconds=3)).replace(tzinfo=None), "sql": 'SELECT 1 FROM "sales"',
                          "rows": None, "ms": 1, "outcome": "rejected", "error": "not approved", "step": 0}],
             "model_calls": [{"occurred_at": (t0 + timedelta(seconds=4)).isoformat(), "purpose": "deliver", "model": "m",
                              "latency_ms": 1500, "input_tokens": 100, "output_tokens": 20, "outcome": "ok", "step": 0}]}
    lines = build(task, trace)
    assert [x["text"] for x in lines] == [
        "Request received", "Analytics engineer: Metric breakdown", "Query refused on sales", "Asked the model to deliver",
        "Failed: metric breakdown", "boom"]
    assert lines[1]["detail"] == "net revenue, by region"
    assert lines[3]["detail"] == "m · 1.5 s · 120 tokens"
    assert lines[4]["tone"] == "bad" and "no such dimension" in lines[4]["detail"]
    assert lines[-1]["tone"] == "bad"


def test_sql_target_names_the_table_even_through_a_subquery():
    assert _sql_target('SELECT a FROM "pnl" WHERE x') == "pnl"
    assert _sql_target('SELECT count(*) FROM (SELECT DISTINCT * FROM "pnl" WHERE m) t') == "pnl"
    assert _sql_target("SELECT 1") == ""
