# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Home's composition: what the agent bar shows when it *is* Home (nothing open, ``?task=`` absent).

Home is one focal point: Lyst's mark, one line, one composer, at most three starters, the single thing that most
wants the person, and a quiet dock (work in flight, what waits, recent work). Everything here is chosen by Lyst from
the workspace's own records, never a fixed list, and everything else (activity, artifacts, older answers) is one
gesture away in the dock, the bar's panel or Brain › Work.
"""

from __future__ import annotations

import base64
import binascii
import time
import uuid
from typing import Any

import streamlit as st

from lyst.ui import kit, model_key
from lyst.ui.client import APIError, client, workspace

TTL = 20  # seconds: the starters and recent work are re-read at most this often per workspace
TITLE = "What should Lyst work on?"
PLACEHOLDER = "Ask anything: why something changed, a forecast, a what-if"
STARTERS = 3
RECENT = 6
FILES = "_home_files"  # the files attached in Home's composer, waiting for the question that goes with them
MAX_MB = 50  # larger files go through Data › Add data, which takes up to 200 MB
ART_KIND = {"dashboard": "dashboard", "briefing": "briefing", "report": "report", "presentation": "presentation",
            "workbook": "workbook", "workflow": "workflow"}


def suggestions(metrics: list[dict]) -> list[str]:
    """Questions this workspace can answer well, from its own approved metrics, not a hard-coded list."""
    out: list[str] = []
    # ratios first: "why did it change" is the question a measure of performance invites
    metrics = sorted(metrics, key=lambda m: not (m.get("kind") == "ratio" or m.get("format") == "percent"))
    for m in metrics[:4]:
        t = kit.lower(m["title"])
        if m.get("kind") == "ratio" or m.get("format") == "percent":
            out.append(f"Why did {t} change last quarter?")
        elif m.get("dimensions"):
            out.append(f"What was {t} last quarter by {m['dimensions'][0].replace('_', ' ')}?")
        else:
            out.append(f"Forecast {t}")
    if metrics:
        out.append(f"Forecast {kit.lower(metrics[0]['title'])}")
    return list(dict.fromkeys(out))[:5]


def about(metrics: list[dict]) -> str:
    names = ", ".join(m["title"] for m in metrics[:3]) + (f" and {len(metrics) - 3} more" if len(metrics) > 3 else "")
    return (f"Lyst can answer about {len(metrics)} approved measure{'s' * (len(metrics) != 1)} here ({names}): why "
            "they changed, what drove them, a breakdown, a trend or a forecast.") if metrics else ""


def is_home(page: str) -> bool:
    """Home with nothing open: the bar becomes the page."""
    return page == "home" and not st.query_params.get("task")  # the URL says what Home has open (analyst.py)


def _read(ws: str) -> dict[str, Any]:
    hit = st.session_state.get("_home")
    if hit and hit[0] == ws and time.monotonic() - hit[1] < TTL:
        return hit[2]
    api = client()
    out: dict[str, Any] = {"metrics": [], "datasets": None, "pins": [], "onboarding": None, "blocked": [],
                          "settings": None}
    try:
        out["metrics"] = api.get(f"/v1/workspaces/{ws}/metrics") or []
        out["datasets"] = api.get(f"/v1/workspaces/{ws}/datasets") or []
    except APIError:
        pass
    try:
        out["pins"] = (api.get(f"/v1/workspaces/{ws}/pins") or [])[:3]
    except APIError:
        pass
    try:  # whether a model key is connected, and whether this person may connect one
        out["settings"] = api.get(f"/v1/workspaces/{ws}/settings")
    except APIError:
        pass
    try:
        out["onboarding"] = api.get(f"/v1/workspaces/{ws}/onboarding")
    except APIError:
        pass
    try:
        out["blocked"] = [a for a in api.get(f"/v1/workspaces/{ws}/anticipations", status="open") or []
                          if a.get("verdict") == "blocked" and a.get("kind") != "next_best_action"]
    except APIError:
        pass
    st.session_state["_home"] = (ws, time.monotonic(), out)
    return out


def drop() -> None:
    st.session_state.pop("_home", None)


def _setup(ob: dict | None) -> dict | None:
    """Get started, as one dock item while anything required is left (the guide opens in a sheet)."""
    if not ob or ob.get("state") == "complete" or st.session_state.get("hide_get_started"):
        return None
    steps = ob.get("steps") or []
    need = sum(not s["optional"] for s in steps)
    done = sum(s["done"] for s in steps if not s["optional"])
    return {"done": done, "need": need} if need and done < need else None


def needs_key(settings: dict | None) -> bool:
    """No OpenRouter key yet, this person can connect one, and they have not said "Not now" this session."""
    return model_key.missing(settings) and model_key.scope(settings) is not None \
        and not st.session_state.get(model_key.LATER)


def _focus(tasks: list[dict], blocked: list[dict], has_data: bool, *, key: bool = False) -> dict | None:
    """The one thing Lyst most wants the person to see, or nothing. Never a list. On a fresh install the model key
    comes first (it opens the key sheet), then data; "Not now" on the sheet hands the line back to data. Once there is
    work, anything waiting on the person outranks the key."""
    line = {"kicker": "First", "title": "Connect AI models with an OpenRouter key", "tone": "", "key": True}
    if key and not has_data:
        return line
    if not has_data:  # the file is attached right here, in the composer, like Add data; a database is set up in Data
        return {"kicker": "First", "title": "Add a spreadsheet to ask about", "tone": "", "attach": True,
                "go": {"page": "app_pages/data.py", "params": {"add": "1"}},
                "alt": {"label": "or connect a database",
                        "go": {"page": "app_pages/data.py", "params": {"add": "1", "how": "connect"}}}}
    for t in tasks[:30]:
        if t.get("outcome") == "needs_input":
            return {"kicker": "Needs you", "title": t.get("title") or "A question", "task": t["id"], "tone": "warn"}
    for t in tasks[:30]:
        if t.get("outcome") == "unverified":
            return {"kicker": "Did not verify", "title": t.get("title") or "An answer", "task": t["id"], "tone": "warn"}
    if blocked:
        a = blocked[0]
        return {"kicker": "Blocked", "title": a.get("objective") or "An upcoming run", "tone": "warn",
                "go": {"page": "app_pages/brain.py", "params": {"view": "work", "work": "needs you"}}}
    return dict(line, kicker="Next") if key else None  # work that waits on the person comes before the key


def _recent(tasks: list[dict], pins: list[dict]) -> list[dict]:
    out: list[dict] = []
    for p in pins:
        kind = p.get("kind")
        go = ({"page": "app_pages/data.py", "params": {"dataset": p["id"]}} if kind == "dataset" else
              {"page": "app_pages/brain.py", "params": {"metric": p["id"]}} if kind == "metric" else
              {"page": "app_pages/artifact.py", "params": {"kind": kind, "id": p["id"]}})
        out.append({"title": p.get("title") or p["id"], "kind": "pin", "go": go, "label": "Pinned"})
    for t in tasks:
        if len(out) >= RECENT:
            break
        if t.get("kind", "analysis") != "analysis" or t["status"] not in ("done", "failed"):
            continue
        out.append({"title": t.get("title") or "Untitled", "kind": "answer", "task": t["id"],
                    "when": kit.when(t.get("updated_at") or t.get("created_at"))})
    return out


# ------------------------------------------------------------------------------------- files attached on Home

def can_add() -> bool:
    """Whether this person may add data (the ingest door is for editors and up)."""
    return st.session_state.get("role") in ("editor", "admin", "owner")


def _accept() -> list[str]:
    hit = st.session_state.get("_home_accept")
    if hit is None:
        try:
            hit = [f".{x}" for x in (client().get("/v1/ingest/formats") or {}).get("extensions") or []]
        except APIError:
            hit = []
        st.session_state["_home_accept"] = hit
    return hit


def files() -> list[dict[str, Any]]:
    return st.session_state.setdefault(FILES, [])


def ready() -> list[str]:
    """The datasets of every file attached and loaded, for the question that goes with them."""
    return list(dict.fromkeys(n for f in files() if f["state"] == "ready" for n in f["datasets"]))


def attach(ref: str, name: str, b64: str) -> dict[str, Any]:
    """One file from the composer, through the same ingest door as Data › Add data, loaded with the plan's own choices
    (the Data page keeps it, its versions and its quality review as for any upload). Home never navigates for it."""
    rec: dict[str, Any] = {"ref": str(ref)[:40] or uuid.uuid4().hex[:8], "name": str(name)[:160] or "file",
                           "state": "error", "datasets": [], "detail": ""}
    if not can_add():
        rec["detail"] = "Your role can't add data in this workspace."
    else:
        try:
            content = base64.b64decode(b64.split(",", 1)[-1], validate=True)
        except (binascii.Error, ValueError):
            content = b""
        if not content:
            rec["detail"] = "The file arrived empty."
        elif len(content) > MAX_MB * 1024 * 1024:
            rec["detail"] = f"Larger than {MAX_MB} MB: add it from Data."
        else:
            try:
                out = client().post(f"/v1/workspaces/{workspace()}/ingest", None,
                                    files={"file": (rec["name"], content)}, data={"commit": "true"})
            except APIError as exc:
                rec["detail"] = str(exc)[:200]
            else:
                made = out.get("datasets") or []
                rec["datasets"] = [m["dataset"] for m in made]
                rows = sum(int(m.get("rows") or 0) for m in made)
                bits = [f"{rows:,} rows" if made else "", "text searchable" if out.get("document") else ""]
                rec["detail"] = " · ".join(b for b in bits if b)
                rec["state"] = "ready" if made or out.get("document") else "error"
                drop()  # Home re-reads the workspace: it has data now
    files().append(rec)
    del files()[:-4]  # a handful at most
    return rec


def detach(ref: str) -> None:
    """Take a file off the question. It stays in Data, like any upload."""
    st.session_state[FILES] = [f for f in files() if f["ref"] != ref]


def clear_files() -> None:
    st.session_state[FILES] = []


def payload(tasks: list[dict]) -> dict[str, Any]:
    """What the bar draws as Home."""
    d = _read(workspace())
    metrics = d["metrics"]
    has_data = bool(d["datasets"]) if d["datasets"] is not None else True
    starters = [{"text": q} for q in suggestions(metrics)[:STARTERS]] if has_data else []
    return {"title": TITLE, "placeholder": PLACEHOLDER, "starters": starters, "about": about(metrics),
            "focus": _focus(tasks, d["blocked"], has_data, key=needs_key(d.get("settings"))), "recent": _recent(tasks, d["pins"]),
            "setup": _setup(d["onboarding"]),
            "attach": can_add(), "accept": _accept() if can_add() else [], "maxMb": MAX_MB,
            "files": [{k: f[k] for k in ("ref", "name", "state", "detail")} for f in files()]}


def settings() -> dict | None:
    """This workspace's settings as Home last read them (model, provider, who may connect a key)."""
    return _read(workspace()).get("settings")


__all__ = ["TITLE", "about", "attach", "can_add", "clear_files", "detach", "drop", "files", "is_home", "needs_key",
           "payload", "ready", "settings", "suggestions"]
