# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Settings › Advanced › Start fresh (installation administrators): start Lyst with no data. The data folder is moved
aside at the next start, never deleted; the request can be withdrawn until then (lyst.fresh)."""

from __future__ import annotations

import streamlit as st

from lyst.ui import kit
from lyst.ui.client import APIError, client
from lyst.ui.components import md

WORDS = "start fresh"


@st.dialog("Start fresh?")
def confirm(s: dict) -> None:
    n = len(s.get("workspaces") or [])
    count = f" ({n} workspace{'s' if n != 1 else ''})" if n else ""
    st.markdown(md(f"Lyst will start with **no data** the next time it starts: no workspaces, accounts, answers or "
                   f"history. Everything here{count} moves to `{s['moves_to']}` beside `{s['home']}`. Nothing is "
                   "deleted, and the encryption key stays, so moving that folder back brings everything back."))
    st.markdown("**What happens next**\n\n1. Stop Lyst (Ctrl-C in its terminal, or `lyst stop`).\n"
                "2. Run `lyst start`. It moves the data aside before it opens anything.\n"
                "3. Create your account again with `lyst token you@company.com --owner-of my_company`, set "
                "`LYST_TOKEN` to it and run `lyst start`. You sign in as a new person in an empty Lyst.")
    typed = st.text_input(f"Type “{WORDS}” to confirm", key="fresh_typed", placeholder=WORDS)
    c = st.container(horizontal=True, gap="small", key="fresh_moves")
    if c.button("Start fresh", type="primary", icon=":material/restart_alt:", disabled=typed.strip().lower() != WORDS,
                   key="fresh_go", width="content"):
        if kit.guarded(lambda: client().post("/v1/installation/start-fresh"), "Lyst starts fresh at its next start",
                       icon=":material/restart_alt:"):
            st.rerun()
    if c.button("Keep my data", key="fresh_no", width="content"):
        st.rerun()


def section() -> None:
    api = client()
    try:
        s = api.get("/v1/installation/start-fresh")
    except APIError:
        return  # only installation administrators see this
    with kit.group("Start fresh", "fresh", note="Start Lyst again with no data. What is here is moved aside, never deleted."):
        if s.get("requested"):
            hit = kit.row(":material/schedule: Starts fresh at the next restart",
                          f"Asked {kit.when(s.get('requested_at'))}. Stop Lyst, then run `lyst start`.",
                          actions=[("Keep my data", "undo")], key="fresh_req", divider=False)
            if hit == "undo" and kit.guarded(lambda: api.delete("/v1/installation/start-fresh"),
                                             "Withdrawn. Your data stays", icon=":material/undo:"):
                st.rerun()
        else:
            n = len(s.get("workspaces") or [])
            hit = kit.row("Start with no data", f"Moves {n} workspace{'s' if n != 1 else ''} and everything else in "
                          f"the data folder ({s['home'].rsplit('/', 1)[-1]}) aside at the next start. Asks you to confirm first.",
                          actions=[("Start fresh…", "go")], key="fresh_ask", divider=False)
            if hit == "go":
                confirm(s)
