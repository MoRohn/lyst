# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""A task's activity log: what Lyst is doing and has done, line by line, while it runs.

Built only from the records the engine already keeps (task_events, task_steps, llm_calls, query_history, through
Runtime.get and Runtime.trace), so it costs no extra writes and says nothing the trace could not show. Each line is
{at, kind, tone, text, detail, code, step}: kind is step, query, model or event; tone is run, ok, warn, bad or off."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

# the agents a step belongs to, as a person would name the role
AGENTS = {"lead_analyst": "Lead analyst", "business_analyst": "Business analyst", "data_discovery": "Data discovery",
          "analytics_engineer": "Analytics engineer", "statistical_analyst": "Statistical analyst",
          "data_scientist": "Data scientist", "quality": "Quality", "communications": "Writer",
          "knowledge_curator": "Knowledge", "software_engineer": "Engineer", "operations": "Operations",
          "forecaster": "Forecaster"}
# step events are drawn from task_steps (with their times and outcome) instead; worker housekeeping is left out
_SKIP_EVENTS = {"step_started", "step_done", "step_skipped", "claimed"}
_EVENT_TONE = {"failed": "bad", "cancelled": "off", "stopped": "off", "paused": "off", "awaiting_approval": "warn",
               "approval_rejected": "bad", "retry": "warn", "recovered": "warn", "schedule_skipped": "off",
               "done": "ok", "approval_approved": "ok"}
_EVENT_TEXT = {"queued": "Request received", "done": "Finished", "cancelled": "Stopped by you",
               "paused": "Paused", "resumed": "Resumed", "retry": "Running it again"}
LIMIT = 400  # newest lines kept: a long task's log stays readable and its payload small


def _ms(ms: int | float | None) -> str:
    if ms is None:
        return ""
    return f"{int(ms)} ms" if ms < 1000 else f"{ms / 1000:.1f} s"


def _words(name: Any) -> str:
    return str(name).replace("_", " ").strip()


def _first_sentence(text: str) -> str:
    text = (text or "").strip()
    cut = text.find(". ")
    out = text[:cut + 1] if 0 < cut < 140 else text
    return out if len(out) <= 160 else out[:157].rstrip() + "…"


def _args_detail(args: dict[str, Any] | None) -> str:
    """The few arguments that say what a step works on: a metric, its period or split, a dataset, a question."""
    a = args or {}
    bits: list[str] = []
    for k in ("metric", "metric_a", "metric_b", "dataset", "table"):
        if isinstance(a.get(k), str):
            bits.append(_words(a[k]))
    for k in ("period", "current"):
        if isinstance(a.get(k), dict) and a[k].get("label"):
            bits.append(str(a[k]["label"]))
    if isinstance(a.get("prior"), dict) and a["prior"].get("label"):
        bits.append(f"vs {a['prior']['label']}")
    for k in ("dimension", "by", "split"):
        if isinstance(a.get(k), str):
            bits.append(f"by {_words(a[k])}")
    if isinstance(a.get("grain"), str):
        bits.append(f"by {a['grain']}")
    if not bits and isinstance(a.get("question"), str):
        q = a["question"].strip()
        bits.append(f"“{q if len(q) <= 90 else q[:87].rstrip() + '…'}”")
    return ", ".join(bits)


def _sql_target(sql: str) -> str:
    """The table a query reads, for the one-line summary; the full SQL travels as the line's code."""
    low = sql.lower()
    i = low.find(" from ")
    if i < 0:
        return ""
    rest = sql[i + 6:].lstrip().lstrip("(")
    if rest.lower().startswith("select"):  # a subquery: name the first real table further on
        return _sql_target(rest)
    name = rest.split()[0] if rest.split() else ""
    return name.strip('"`;),')


def _at(v: Any) -> str | None:
    """One form for every record's time (UTC, ISO), so lines from different tables sort together."""
    if v is None:
        return None
    if not isinstance(v, datetime):
        try:
            v = datetime.fromisoformat(str(v))
        except ValueError:
            return str(v)
    if v.tzinfo is None:  # the stores write UTC
        v = v.replace(tzinfo=UTC)
    return v.astimezone(UTC).isoformat(timespec="milliseconds")


def build(task: dict[str, Any], trace: dict[str, Any], registry=None) -> list[dict[str, Any]]:
    """The log lines for one task, oldest first. `task` is Runtime.get's record, `trace` Runtime.trace's."""
    lines: list[dict[str, Any]] = []

    def add(at, kind: str, tone: str, text: str, detail: str = "", code: str = "", step: int | None = None,
            order: int = 1) -> None:
        if at is None:
            return
        lines.append({"at": _at(at), "kind": kind, "tone": tone, "text": text, "detail": detail, "code": code,
                      "step": step, "_o": order})

    for e in task.get("events") or []:
        k = e.get("kind") or ""
        if k in _SKIP_EVENTS:
            continue
        msg = (e.get("message") or "").strip()
        text = _EVENT_TEXT.get(k) or msg or _words(k).capitalize()
        detail = "" if text == msg or k in ("done", "queued") else msg
        add(e.get("occurred_at"), "event", _EVENT_TONE.get(k, "run"), text, detail, order=0 if k == "queued" else 3)

    for s in trace.get("steps") or []:
        cap = registry.get(s["capability"]) if registry is not None and _has(registry, s["capability"]) else None
        what = _first_sentence(cap.description) if cap else _words(s["capability"]).capitalize()
        who = AGENTS.get(s.get("agent") or "", _words(s.get("agent") or "").capitalize())
        args = next((x.get("args") for x in task.get("steps") or [] if x.get("seq") == s["seq"]), None)
        detail = _args_detail(args)
        add(s.get("started_at"), "step", "run", f"{who}: {what}" if who else what, detail, step=s["seq"], order=0)
        st = s.get("status")
        if st == "done":
            bits = [_ms(s.get("ms"))]
            if s.get("queries"):
                bits.append(f"{s['queries']} quer{'ies' if s['queries'] != 1 else 'y'}")
            if s.get("model_calls"):
                bits.append(f"{s['model_calls']} model call{'s' * (s['model_calls'] != 1)}")
            add(s.get("finished_at"), "step", "ok", f"Done: {_words(s['capability'])}", " · ".join(b for b in bits if b),
                step=s["seq"], order=2)
        elif st in ("failed", "skipped"):
            add(s.get("finished_at"), "step", "bad" if st == "failed" else "warn",
                f"{'Failed' if st == 'failed' else 'Skipped'}: {_words(s['capability'])}", (s.get("error") or "")[:240],
                step=s["seq"], order=2)

    for q in trace.get("queries") or []:
        sql = (q.get("sql") or "").strip()
        target = _sql_target(sql)
        ok = q.get("outcome") == "ok"
        rows = q.get("rows")
        text = (f"Queried {target}" if target else "Ran a query") if ok else (
            f"Query refused{' on ' + target if target else ''}")
        bits = ([f"{rows:,} row{'s' * (rows != 1)}"] if ok and rows is not None else []) + [_ms(q.get("ms"))]
        if not ok and q.get("error"):
            bits.append(str(q["error"])[:200])
        add(q.get("occurred_at"), "query", "run" if ok else "bad", text, " · ".join(b for b in bits if b), sql[:2000],
            step=q.get("step"))

    for c in trace.get("model_calls") or []:
        ok = c.get("outcome") == "ok"
        purpose = _words(c.get("purpose") or "a step")
        tok = (c.get("input_tokens") or 0) + (c.get("output_tokens") or 0)
        bits = [c.get("model") or "", _ms(c.get("latency_ms"))] + ([f"{tok:,} tokens"] if tok else [])
        if not ok:
            bits.append(_words(c.get("outcome") or "failed"))
        # a call records when it ended; place it there so it reads after the step that made it began
        add(c.get("occurred_at"), "model", "run" if ok else "warn",
            f"Asked the model to {purpose}" if ok else f"Model call for {purpose} did not succeed",
            " · ".join(b for b in bits if b), step=c.get("step"))

    lines.sort(key=lambda x: (x["at"], x["_o"]))
    for x in lines:
        x.pop("_o")
    return lines[-LIMIT:]


def _has(registry, name: str) -> bool:
    try:
        registry.get(name)
        return True
    except Exception:  # noqa: BLE001 - a step from a capability no longer registered still gets a plain line
        return False
