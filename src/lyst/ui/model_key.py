# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Connecting the OpenRouter key: who may, how it is stored, and the sheet Home opens on a fresh install.

One path for Settings › Models & Voice and for Home's first-run sheet: the key goes to ``POST /v1/credentials``,
where the engine checks it with OpenRouter, seals it in the credential vault and never returns it. The UI never
logs, stores or echoes it: the field is a password field cleared on submit, and only the engine's label for the
key (never the key) is shown back.
"""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from lyst.ui import kit
from lyst.ui.client import APIError, client, workspace

KEYS_URL = "https://openrouter.ai/settings/keys"
SHOWN = "_model_key_prompted"  # Home's sheet opens by itself at most once per browser session
LATER = "_model_key_later"  # "Not now": no more prompting this session
OPEN = "_model_key_open"  # the sheet is up: drawn on every full rerun until it is closed, so a click in it is never lost


def missing(s: dict | None) -> bool:
    """True when this install talks to models through OpenRouter and no key is connected for this workspace."""
    return bool(s) and not s.get("model") and s.get("provider") == "openrouter"


def scope(s: dict | None) -> tuple[str, str | None] | None:
    """Where this person may connect a key: the whole installation (its administrators), this workspace (its owner,
    when the policy allows workspace keys), or nowhere (``None``)."""
    if not s:
        return None
    cred = s.get("credentials") or {}
    if cred.get("installation_admin"):
        return ("installation", None)
    if s.get("role") == "owner" and (cred.get("policy") or {}).get("workspace_override"):
        return ("workspace", (s.get("workspace") or {}).get("id") or workspace())
    return None


def connect(s: dict, key: str, where: tuple[str, str | None]) -> dict[str, Any]:
    """Send the key to the engine (checked with OpenRouter, then sealed), and let the workspace that connected it use
    it at once. Returns the engine's reply, which never carries the key."""
    api, ws = client(), workspace()
    out = api.post("/v1/credentials", {"provider": "openrouter", "name": "OpenRouter", "secret": key,
                                       "scope_kind": where[0], "scope_id": where[1]})
    if s.get("role") in ("admin", "owner") and not (s.get("workspace") or {}).get("allow_external_llm", True):
        api.patch(f"/v1/workspaces/{ws}/settings", {"allow_external_llm": True})
    return out


def should_prompt(s: dict | None) -> bool:
    """Home opens the sheet by itself when a key is missing, this person can connect one, and they have not already
    seen it (or said "Not now") in this session."""
    return missing(s) and scope(s) is not None and not st.session_state.get(SHOWN) and not st.session_state.get(LATER)


def usd(v: float | None, *, per: int = 1) -> str:
    """Dollar amounts too small for cents keep two significant digits, never scientific notation:
    $0.000096, $0.0014, $0.40, $1.40, $1,204."""
    if v is None:
        return "n/a"
    v *= per
    if v >= 100:
        return f"${v:,.0f}"
    if v >= 1:
        return f"${v:,.2f}"
    if v <= 0:
        return "$0"
    return f"${v:.{max(2, 1 - math.floor(math.log10(v)))}f}"


def levels(s: dict | None) -> dict[str, Any] | None:
    """The model levels this person may choose for the workspace (the four of Settings › Models & Voice: Open Source,
    Economy, Balanced, Frontier, in Settings' order), priced from the catalog Lyst ships with until the key brings
    OpenRouter's live one, with the level in use now. ``None`` when they may not choose or the engine can't say."""
    if not s or s.get("role") not in ("admin", "owner"):
        return None
    try:
        opts = client().get(f"/v1/workspaces/{workspace()}/model-options")
    except APIError:
        return None
    tiers = [t for t in opts.get("tiers") or [] if t.get("allowed")]
    if not tiers:
        return None
    now = (opts.get("selection") or {}).get("tier")
    return {"tiers": tiers, "now": now if any(t["id"] == now for t in tiers) else tiers[0]["id"]}


def level_label(t: dict) -> str:
    return f"**{t['label']}** · about {usd(t.get('per_call_usd'))} per call"


def level_caption(t: dict) -> str:
    first = (t.get("primary") or {}).get("modelLabel")
    return (t.get("purpose") or "") + (f" {first} first, with fallbacks." if first else "")


def failed(e: APIError) -> None:
    if e.status == 401:
        st.warning("Sign in again to connect a key (recent sign-in is required for this).", icon=":material/lock:")
        st.link_button("Sign in again", f"{client().base}/auth/login", icon=":material/login:")
    else:
        st.error(kit.reason(e), icon=":material/error:")


INTRO = ("Lyst reaches AI models through **OpenRouter**: one key gives it Claude, GPT, Gemini and leading open-source "
         "models, and Lyst picks the right one for each step within the cost level you choose.")
WITHOUT = ("Without a key Lyst still works: every number comes from your data through SQL, but plans follow rules and "
           "answers are written from templates.")


def _closed() -> None:
    """Closed with × or Escape: the sheet goes, and Home's first line still points at the key."""
    st.session_state.pop(OPEN, None)


def wanted(s: dict | None) -> bool:
    """Draw the sheet on this run: it is up already, or Home opens it by itself for the first time."""
    if st.session_state.get(OPEN) and missing(s):
        return True
    st.session_state.pop(OPEN, None)
    return should_prompt(s)


def open_sheet(s: dict) -> None:
    st.session_state[SHOWN] = st.session_state[OPEN] = True
    sheet(s)


@st.dialog("Connect Lyst to AI models", width="medium", on_dismiss=_closed)
def sheet(s: dict) -> None:
    """The first-run sheet: why the key, where to get one, and one field to paste it."""
    where = scope(s)
    st.markdown(INTRO)
    st.html(f"<style>{CSS}</style>" '<ol class="lyst-key-steps">'
            f'<li><span>Create a key at <a href="{KEYS_URL}" target="_blank" rel="noopener noreferrer">'
            "openrouter.ai/settings/keys&nbsp;↗</a></span></li>"
            "<li><span>Choose a model level and paste the key below. Lyst checks it with OpenRouter, then seals it."
            "</span></li></ol>")
    if where is None:  # opened by someone who cannot connect one: say who can
        st.info("An installation administrator connects the OpenRouter key.", icon=":material/key:")
        return
    lv = levels(s)
    level = None
    if lv:  # outside the form: the form clears the key on submit, and a level inside it would snap back to the default
        by_id = {t["id"]: t for t in lv["tiers"]}  # while Connect runs, before the sheet closes
        ids = list(by_id)
        level = st.radio("Model level", ids, index=ids.index(lv["now"]), key="home_key_level",
                         format_func=lambda i: level_label(by_id[i]),
                         captions=[level_caption(by_id[i]) for i in ids],
                         help="The same four levels as Settings › Models & Voice. Costs are estimates for a typical "
                              "call of 800 tokens in and 400 out, at OpenRouter's published prices. Change the level "
                              "or pin one model any time in Settings.")
    with st.form("home-connect-openrouter", clear_on_submit=True, border=False):
        key = st.text_input("OpenRouter API key", type="password", autocomplete="off", placeholder="sk-or-v1-…",
                            help="Checked with OpenRouter before it is saved, sealed in Lyst's credential vault, "
                                 "and never shown again.")
        b = st.container(horizontal=True, vertical_alignment="center", gap="medium")  # side by side on a phone too
        go = b.form_submit_button("Connect", type="primary", icon=":material/key:")
        later = b.form_submit_button("Not now", type="tertiary")
    if later:
        st.session_state[LATER] = True
        st.session_state.pop(OPEN, None)
        st.session_state.pop("_home", None)  # Home's first line goes back to data at once
        st.rerun()
    if go:
        if not key.strip():
            st.warning("Paste the key first.", icon=":material/key:")
            return
        try:
            out = connect(s, key.strip(), where)
        except APIError as e:
            failed(e)
            return
        if level:
            try:  # the level is the workspace's choice, as Settings' "Choose a model" saves it
                client().patch(f"/v1/workspaces/{workspace()}/settings", {"llm_tier": level, "llm_model": "auto"})
            except APIError as e:
                st.session_state.pop(OPEN, None)
                st.warning(f"The key is connected, but the level wasn't saved: {kit.reason(e)} Choose it in "
                           "Settings › Models & Voice.", icon=":material/warning:")
                return
        st.session_state.pop(OPEN, None)
        st.session_state.pop("_home", None)  # Home re-reads the workspace: the key is set, the prompt is gone
        named = (lv or {}).get("tiers") and next((x["label"] for x in lv["tiers"] if x["id"] == level), None)
        st.toast(f"Connected. OpenRouter reports {(out.get('test') or {}).get('label') or 'the key'} is valid"
                 + (f"; Lyst uses the {named} level." if named else "."), icon=":material/check:")
        st.rerun()
    st.caption(("Shared by every workspace in this installation. " if where[0] == "installation" else
                "Used by this workspace only. ") + "Change or remove it any time in Settings › Models & Voice.")
    st.caption(WITHOUT)


CSS = """
.lyst-key-steps {margin: .1rem 0 .2rem !important; padding: 0 !important; list-style: none; counter-reset: k;
  display: grid; gap: .5rem;}
.lyst-key-steps li {counter-increment: k; display: grid; grid-template-columns: 1.35rem 1fr; align-items: start;
  gap: .65rem; margin: 0 !important; padding: 0 !important; font-size: .92rem; line-height: 1.45;}
.lyst-key-steps li::before {content: counter(k); width: 1.35rem; height: 1.35rem; border-radius: 50%; margin-top: .05rem;
  display: grid; place-items: center; font-size: .72rem; font-weight: 600;
  color: var(--lyst-accent); background: color-mix(in srgb, var(--lyst-accent) 14%, transparent);}
.lyst-key-steps a {color: var(--lyst-accent); text-decoration: none; font-weight: 500;}
.lyst-key-steps a:hover {text-decoration: underline;}
"""

__all__ = ["KEYS_URL", "connect", "level_caption", "level_label", "levels", "missing", "open_sheet", "scope", "sheet", "should_prompt", "usd", "wanted"]
