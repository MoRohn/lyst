# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Settings, as a native settings window: seven sections in a quiet list (Account, Workspaces, Connections, Models &
Voice, Privacy & Security, Preferences, Advanced), Lyst's own check of the setup above them, and every technical control
(catalogs, model pins, installation policy, the full audit trail) one step further, in a sheet."""


import pandas as pd
import streamlit as st

from lyst.ui import (
    advanced,
    anticipate,
    foot,
    governance,
    integrations,
    kit,
    model_key,
    onboarding,
    packs,
    voice,
    zone,
)
from lyst.ui.client import APIError, client, workspace
from lyst.ui.components import md

api, ws = client(), workspace()
s = api.get(f"/v1/workspaces/{ws}/settings")
admin = s["role"] in ("admin", "owner")
owner = s["role"] == "owner"
cred = s.get("credentials") or {}


def _reauth(e: APIError) -> None:
    if e.status == 401:
        st.warning("Sign in again to manage credentials (recent authentication is required for this action).", icon=":material/lock:")
        st.link_button("Sign in again", f"{api.base}/auth/login", icon=":material/login:")
    else:
        st.error(kit.reason(e))


@st.cache_data(ttl=300)
def _providers():
    return {p["id"]: p for p in api.get("/v1/credentials/providers")}


def credential_panel(scope_kind: str, scope_id: str | None, *, title: str, intro: str, key: str) -> None:
    """One scope's credentials: connect (masked, tested before it is saved), test, replace, revoke, history."""
    providers = _providers()
    st.markdown(f"**{title}**", help=intro)  # who uses these, a hover away
    try:
        data = api.get("/v1/credentials", scope_kind=scope_kind, **({"scope_id": scope_id} if scope_id else {}))
    except APIError as e:
        _reauth(e)
        return
    rows = [r for r in data["credentials"] if not r["provider"].startswith("connector:")] if scope_kind != "workspace" else data["credentials"]
    if rows:
        for r in rows:
            label = providers.get(r["provider"], {}).get("label") or r["provider"].replace("connector:", "connection: ")
            status = {"active": "🟢", "revoked": "⚪", "replaced": "⚪"}.get(r["status"], "🟡")
            last = r.get("last_test") or {}
            with st.expander(f"{status} {label} · {r['name']} · v{r['version']} · {r['status']}"
                             + (f" · last test: {last.get('outcome')}" if last else ""), expanded=False):
                meta = {k: v for k, v in r["fields"].items()}
                meta.update({"owner": r.get("owner"), "backend": r["backend"], "created": str(r["created_at"])[:19],
                             "replaced": str(r["replaced_at"])[:19] if r.get("replaced_at") else None})
                st.caption(" · ".join(f"{k}: {v}" for k, v in meta.items() if v))
                if r["status"] == "active":
                    b = st.columns([1, 1, 1, 1, 4])
                    if b[0].button("Test", key=f"{key}-test-{r['id']}", icon=":material/network_check:"):
                        try:
                            out = api.post(f"/v1/credentials/{r['id']}/test")
                            (st.success if out["ok"] else st.error)(f"{out['outcome']}" + (f" · {out.get('label')}" if out.get("label") else ""))
                        except APIError as e:
                            _reauth(e)
                    with b[1].popover("Replace", icon=":material/autorenew:"):
                        with st.form(f"{key}-replace-{r['id']}", clear_on_submit=True, border=False):
                            new = st.text_input("New value", type="password", autocomplete="off",
                                                help="Validated before it replaces the current one; the old value is deleted.")
                            if st.form_submit_button("Replace") and new:
                                try:
                                    api.post(f"/v1/credentials/{r['id']}/replace", {"secret": new})
                                    st.rerun()
                                except APIError as e:
                                    _reauth(e)
                    with b[2].popover("Revoke", icon=":material/block:"):
                        st.caption(providers.get(r["provider"], {}).get("revocation_note") or "Revoking here stops Lyst using it.")
                        if st.button("Revoke now", key=f"{key}-revoke-{r['id']}", type="primary"):
                            try:
                                out = api.delete(f"/v1/credentials/{r['id']}")
                                st.info(out["provider_side"])
                                st.rerun()
                            except APIError as e:
                                _reauth(e)
                    if b[3].button("History", key=f"{key}-hist-{r['id']}", icon=":material/history:"):
                        try:
                            hist = api.get(f"/v1/credentials/{r['id']}/history")
                            st.dataframe(pd.DataFrame(hist)[["occurred_at", "actor", "action", "outcome", "detail"]], hide_index=True,
                                         width="stretch")
                        except APIError as e:
                            _reauth(e)
    else:
        st.caption("Nothing connected at this level yet.")

    choices = [p for p in providers.values() if scope_kind in p["scopes"]]
    with st.expander("Connect a new credential", icon=":material/add_link:"):
        pid = st.selectbox("Provider", [p["id"] for p in choices], format_func=lambda i: providers[i]["label"], key=f"{key}-prov")
        p = providers[pid]
        if p.get("notes"):
            st.caption(p["notes"])
        with st.form(f"{key}-connect-{pid}", clear_on_submit=True):
            name = st.text_input("Name", value=p["label"] if scope_kind == "installation" else "")
            fields = {}
            cols = st.columns(2) if p["fields"] else []
            for i, f in enumerate(p["fields"]):
                fields[f["name"]] = cols[i % 2].text_input(f["label"] + ("" if f["required"] else " (optional)"), autocomplete="off")
            secret = st.text_input(p["secret_label"], type="password", autocomplete="off",
                                   help="Entered once, tested, then sealed. Lyst never shows it again.")
            if st.form_submit_button("Connect and test", type="primary"):
                try:
                    out = api.post("/v1/credentials", {"provider": pid, "name": name or p["label"], "secret": secret, "fields": fields,
                                                       "scope_kind": scope_kind, "scope_id": scope_id})
                    st.success(f"Connected {out['name']}: {out['test']['outcome']}.")
                    st.rerun()
                except APIError as e:
                    _reauth(e)


usd = model_key.usd  # one money format for Settings and Home's key sheet


def price(v: float) -> str:
    """A per-1M-token price as Acumane prints it: $15, $2.50, $0.10, $0.0825."""
    if v >= 1:
        return f"${v:.2f}".removesuffix(".00")
    frac = f"{v:.4f}".split(".")[1].rstrip("0")
    return f"$0.{frac.ljust(2, '0')}"


def per_m(row: dict) -> str:
    return f"{price(row['input_per_m'])} in · {price(row['output_per_m'])} out per 1M tokens"



@st.dialog("Choose a model", width="large")
def model_sheet(opts: dict) -> None:
    """The level and model for this workspace: auto (the level's best-priced model, with fallbacks) or one pinned."""
    with st.form("model-level", border=False):
        ws_row = s["workspace"]
        labels = {"": "Follow the installation default"} | {t["id"]: f"{t['label']} · about {usd(t['per_call_usd'])} per call"
                                                            for t in opts["tiers"] if t["allowed"]}
        cur_tier = ws_row.get("llm_tier") or ""
        f = st.columns(2)
        tier = f[0].selectbox("Level for this workspace", list(labels), format_func=labels.get,
                              index=list(labels).index(cur_tier) if cur_tier in labels else 0)
        allowed = [r for r in opts["models"] if r["allowed"]]
        by_id = {r["modelId"]: r for r in allowed}
        choices = ["auto"] + [r["modelId"] for r in allowed]
        cur_model = ws_row.get("llm_model") or "auto"
        if cur_model not in choices:
            choices.append(cur_model)

        def model_label(mid: str) -> str:
            if mid == "auto":
                return "Auto: the level's first model, with fallbacks (recommended)"
            r = by_id.get(mid)
            if not r:
                return mid
            tier_tag = f" · {r['tier'].replace('_', ' ')}" if r.get("tier") else ""
            return f"{r['vendorLabel']} · {r['modelLabel']}{tier_tag} · {price(r['input_per_m'])}/{price(r['output_per_m'])} per 1M · ≈{usd(r['per_call_usd'])}/call"

        model = f[1].selectbox("Model", choices, index=choices.index(cur_model), format_func=model_label,
                               help="Auto walks the level's models in order (best first; Open Source best value first) "
                                    "and falls back on errors, as in Acumane. "
                                    "A specific model is used alone. Models above this installation's highest allowed "
                                    "level are not listed.")
        if st.form_submit_button("Save model choice", icon=":material/save:"):
            try:
                api.patch(f"/v1/workspaces/{ws}/settings", {"llm_tier": tier, "llm_model": model})
                st.toast("Model choice saved; the next call uses it.", icon=":material/check:")
                st.rerun()
            except APIError as e:
                st.error(kit.reason(e))


@st.dialog("Every model and price", width="large")
def catalog_sheet(opts: dict) -> None:
    """Each level's models in the order Lyst tries them, and every OpenRouter model Lyst can use, with prices."""
    cat = opts["catalog"]
    kit.label("Every model in each level")
    rows = [{"Level": t["label"], "Order": i + 1, "Provider": r["vendorLabel"], "Model": r["modelLabel"], "Id": r["modelId"],
             "Input $/1M": r["input_per_m"], "Output $/1M": r["output_per_m"], "Cached $/1M": r["cached_per_m"],
             "Per call": r["per_call_usd"], "Per 1,000 calls": r["per_call_usd"] * 1000, "Context": r["context"]}
            for t in opts["tiers"] for i, r in enumerate(t["models"])]
    money = {k: st.column_config.NumberColumn(k, format="$%.4f") for k in ("Input $/1M", "Output $/1M", "Cached $/1M", "Per 1,000 calls")}
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                 column_config=money | {"Per call": st.column_config.NumberColumn("Per call", format="$%.6f"),
                                        "Context": st.column_config.NumberColumn("Context", format="%d")})
    kit.label(f"All {cat.get('selectable') or len(opts['models'])} OpenRouter models Lyst can use")
    st.caption("Text models that support tool calls, with a published price and at least 8,000 tokens of context. "
               "Newest first within each provider.")
    allm = pd.DataFrame([{"Provider": r["vendorLabel"], "Model": r["modelLabel"], "Id": r["modelId"], "Level": r["tier"] or "",
                          "Input $/1M": r["input_per_m"], "Output $/1M": r["output_per_m"], "Per 1,000 calls": r["per_call_usd"] * 1000,
                          "Context": r["context"], "Reasoning": bool(r["reasoning"]), "Open weights": bool(r.get("openWeights")), "Allowed here": r["allowed"]}
                         for r in opts["models"]])
    st.dataframe(allm, hide_index=True, width="stretch",
                 column_config={k: st.column_config.NumberColumn(k, format="$%.4f") for k in ("Input $/1M", "Output $/1M", "Per 1,000 calls")})


def models() -> None:
    """Which model Lyst may use, at what level and cost, and what it has spent."""
    m = s["model"]
    if m:
        where = "OpenRouter" if m["provider"] == "openrouter" else f"local endpoint {m['base_url']}"
        tier = f", {m['tier'].replace('_', ' ')} tier" if m.get("tier") else ", pinned model"
        via = cred.get("model_credential")
        more = len(m["attempts"]) - 1
        st.markdown(f"{where}{tier}" + (f", then {more} fallback{'s' * (more != 1)} if a call fails." if more > 0 else "."),
                    help="Calls go in this order: " + " → ".join(m["attempts"])
                    + (f". Credential: {via['name']} ({via['scope']} scope)." if via else ".")
                    + " Every call goes through Lyst's gateway: pooled admission, adaptive limits, retries with fallback "
                      "to the next model, and per-workload routing. Models see definitions and computed findings, never "
                      "dataset rows, and text is redacted before it leaves.")
        if not s.get("model_ready") and admin:
            st.info("This workspace is not allowed to use an external provider yet. Turn it on below.", icon=":material/toggle_off:")
    elif s.get("provider") == "openrouter":
        st.markdown("No model connected yet.", help="Without one, Lyst plans with rules and writes answers from "
                    "templates. Every number comes from SQL either way.")
        quick_scope = model_key.scope(s)
        if quick_scope:
            # the common case needs one field: paste the key, Lyst tests it with OpenRouter and seals it
            with st.form("connect-openrouter", clear_on_submit=True, border=True):
                st.markdown("**Connect OpenRouter**")
                q = st.columns([4, 1], vertical_alignment="bottom")
                key = q[0].text_input("API key", type="password", autocomplete="off", placeholder="sk-or-…",
                                      help="Checked with OpenRouter before it is saved, sealed, and never shown again.")
                if q[1].form_submit_button("Connect", type="primary", icon=":material/key:") and key:
                    try:
                        out = model_key.connect(s, key, quick_scope)  # checked, sealed, usable here at once
                        st.session_state.pop("_home", None)
                        st.success(f"Connected. OpenRouter reports {out['test'].get('label') or 'the key'} is valid; the model is available now.")
                        st.rerun()
                    except APIError as e:
                        _reauth(e)
                st.caption("Shared by every workspace." if quick_scope[0] == "installation" else "Used by this workspace only.")
        elif owner:
            st.info("An installation administrator connects the OpenRouter key in Settings; workspace-level keys are not allowed by "
                    "the installation policy.", icon=":material/key:")
    else:
        st.write("No model configured. Set LYST_LLM_BASE_URL and LYST_LLM_MODEL for a local OpenAI-compatible model, or use OpenRouter.")
    opts = None
    if m and m.get("provider") == "openrouter":
        try:
            opts = api.get(f"/v1/workspaces/{ws}/model-options")
        except APIError as e:
            st.caption(kit.reason(e))
    if opts and opts.get("selection"):
        sel, b, cat = opts["selection"], opts["basis"], opts["catalog"]
        st.markdown("**Model level**")
        fetched = kit.when(cat.get("lastRefreshedAt"))
        src = (f"OpenRouter's live catalog, updated {fetched}" if cat.get("source") == "openrouter"
               else f"the snapshot shipped with Lyst ({fetched}); it is replaced by OpenRouter's live catalog on the next refresh")
        basis_txt = (f"this workspace's average call over 30 days ({b['input_tokens']:,} tokens in, {b['output_tokens']:,} out)"
                     if b["observed"] else "a typical call of 800 tokens in and 400 out")
        st.caption("Estimated cost per call at each level.", help=f"Per call = input tokens × the model's input price + output "
                   f"tokens × its output price (+ any per-request fee). Estimates use {basis_txt}. Prices are OpenRouter's "
                   f"published per-token prices, from {src}.\n\nEach card shows the model Lyst calls first at that level; the "
                   "others are fallbacks, used only when a call fails. Economy, Balanced and Frontier call their chosen lineup "
                   "in order, best first. Open Source calls its best-value model first: the highest quality score per dollar among the six best "
                   "scored open-weight labs. "
                   "What OpenRouter actually charges for each call is what Model usage records.")
        # four cards of one height: the name and purpose on top (room for three lines, so the prices line up), the
        # cost in the middle, the first model and its token prices held to the bottom edge
        cols = st.container(key="set_levels").columns(len(opts["tiers"]))
        for col, t in zip(cols, opts["tiers"], strict=True):
            with col.container(border=True, key=f"set_level_{t['id']}"):
                with st.container(key=f"set_level_top_{t['id']}", gap="small"):
                    head = st.columns([3, 2], vertical_alignment="center")
                    head[0].markdown(f"**{t['label']}**")
                    if sel["mode"] == "auto" and sel["tier"] == t["id"]:
                        kit.chip("In use", "ok", head[1])
                    elif not t["allowed"]:
                        kit.chip("Not allowed", "off", head[1])
                    st.caption(t["purpose"])
                if t["primary"]:
                    first = "best-value" if t["id"] == "open_source" else "first-choice"
                    st.metric("Per call", usd(t["per_call_usd"]),
                              help=f"What one call costs on {t['primary']['modelLabel']}, the {first} model at this level and "
                              "the one Lyst calls first. Fallbacks are used only when a call fails.")
                    lo, hi = t["range_usd"]
                    st.caption(md(f"{usd(t['per_call_usd'], per=1000)} per 1,000 calls · {usd(lo)} to {usd(hi)} across its "
                                  f"{len(t['models'])} models"
                                  + (f" · about {usd(t['primary']['per_question_usd'])} per question" if t["primary"].get("per_question_usd") else "")))
                    with st.container(key=f"set_level_foot_{t['id']}", gap="small"):
                        st.markdown(md(f"{t['primary']['modelLabel']} first, then {len(t['models']) - 1} fallbacks"))
                        st.caption(md(per_m(t["primary"])))
        if sel["mode"] == "pinned":
            st.info(md(f"Pinned to **{sel['model_label'] or sel['model']}** (used alone, about {usd(sel['per_call_usd'])} per call)."),
                    icon=":material/push_pin:")
        where = {"workspace": "chosen for this workspace", "installation": "the installation default",
                 "default": "Lyst's default"}[sel["source"]]
        st.caption(f"Now: {where}" + (f", up to the {sel['ceiling']} level this installation allows." if sel["ceiling"] != "frontier" else "."),
                   help="Calls go in this order: " + " → ".join(sel["attempts"][:6]) + (" …" if len(sel["attempts"]) > 6 else ""))
        with st.container(horizontal=True, gap="small", key="set_model_moves"):
            if admin and st.button("Choose a model", icon=":material/tune:", key="set_model_pick"):
                model_sheet(opts)
            if st.button("Every model and price", icon=":material/table_rows:", type="tertiary", key="set_model_catalog"):
                catalog_sheet(opts)
    if not admin:
        return
    usage = api.get(f"/v1/workspaces/{ws}/model-usage")
    if usage:
        kit.label("Model usage")
        if opts and opts.get("spend"):
            sp = opts["spend"]
            u = st.columns(4)
            u[0].metric("Spend, last 30 days", usd(sp["cost_usd"]) if sp["cost_usd"] else "$0")
            u[1].metric("Calls, last 30 days", f"{sp['calls']:,}")
            u[2].metric("Average per call", usd(sp["cost_usd"] / sp["calls"]) if sp["calls"] and sp["cost_usd"] else "n/a")
            top = next((r for r in sp["by_tier"] if r["tier"] != "unrecorded"), None)
            u[3].metric("Most spend on", top["tier"].replace("_", " ").capitalize() if top else "n/a")
        st.dataframe(pd.DataFrame(usage), hide_index=True, width="stretch",
                     column_config={"tier": st.column_config.TextColumn("Level", help="The level the call ran under; custom is a pinned model outside the levels"),
                                    "cost_usd": st.column_config.NumberColumn("Cost", format="$%.4f", help="As reported by OpenRouter for each call, else priced from the catalog"),
                                    "input_tokens": st.column_config.NumberColumn("Input tokens", format="%d"),
                                    "output_tokens": st.column_config.NumberColumn("Output tokens", format="%d"),
                                    "p95_ms": st.column_config.NumberColumn("p95 latency (ms)", format="%d")})
    if s.get("gateway") and s["gateway"].get("configured"):
        g = s["gateway"]
        waiting = g.get("waiting") or {}
        queued = sum(waiting.values()) if isinstance(waiting, dict) else int(waiting or 0)
        st.caption(f"Right now: {g['inflight']} model call{'s' * (g['inflight'] != 1)} in flight, {queued} waiting"
                   + (f" ({', '.join(f'{v} {k}' for k, v in waiting.items() if v)})" if isinstance(waiting, dict) and queued else "")
                   + (f"; refused: {g['refusals']}" if g.get("refusals") else "") + ".")


@st.dialog("Installation policy and models", width="large")
def installation_sheet(inst: dict) -> None:
    """Installation administrators: where keys may be overridden, the default and highest model level, a pinned or
    embedding model, the catalog refresh, and the trust anchors."""
    pol = inst["policy"].get("openrouter", {})
    p1 = st.columns(2)
    wo = p1[0].toggle("Workspaces may connect their own OpenRouter key", value=bool(pol.get("workspace_override")))
    uc = p1[1].toggle("People may connect a personal OpenRouter key", value=bool(pol.get("user_credentials")))
    st_ = inst["settings"]
    levels, ladder = ["economy", "balanced", "frontier", "open_source"], ["economy", "balanced", "frontier"]
    level_label = {"economy": "Economy", "balanced": "Balanced", "frontier": "Frontier", "open_source": "Open Source"}.get
    p2 = st.columns(2)
    cur_default = st_.get("LYST_LLM_TIER") or "balanced"
    tier = p2[0].selectbox("Default level", levels, format_func=level_label,
                           index=levels.index(cur_default) if cur_default in levels else 1,
                           help="What every workspace uses unless it chooses its own. Open Source walks the "
                                "best-performing open-weight models.")
    cur_ceiling = st_.get("LYST_LLM_MAX_TIER") or "frontier"
    ceiling = p2[1].selectbox("Highest level a workspace may choose", ladder, format_func=level_label,
                              index=ladder.index(cur_ceiling) if cur_ceiling in ladder else 2,
                              help="Also caps a workspace's specific model at the dearest model of this level, and "
                                   "allows Open Source only while its dearest model fits under it. "
                                   "A workspace above a lowered ceiling falls back to the default.")
    p3 = st.columns(2)
    pinned = p3[0].text_input("Pinned model for every workspace (optional)", value=st_.get("LYST_LLM_MODEL") or "",
                              help="An OpenRouter slug used alone, e.g. anthropic/claude-opus-5.5. Administrators may "
                                   "pin a model outside the catalog.")
    embed = p3[1].text_input("Embedding model (optional)", value=st_.get("LYST_EMBED_MODEL") or "",
                             help="e.g. openai/text-embedding-3-small; turns on semantic search")
    b1, b2 = st.columns([1, 1])
    if b1.button("Save installation settings", icon=":material/save:"):
        try:
            api.patch("/v1/installation", {"policy": {"provider": "openrouter", "workspace_override": wo, "user_credentials": uc},
                                           "settings": {"LYST_LLM_TIER": tier, "LYST_LLM_MAX_TIER": ceiling,
                                                        "LYST_LLM_MODEL": pinned or None, "LYST_EMBED_MODEL": embed or None}})
            st.rerun()
        except APIError as e:
            _reauth(e)
    if inst.get("provider") == "openrouter" and b2.button("Refresh models and prices from OpenRouter",
                                                          icon=":material/sync:"):
        try:
            out = api.post("/v1/models/catalog/refresh", {})
            st.success(md(f"Catalog updated: {out['selectable']} usable models of {out['modelCount']}. "
                          + ("; ".join(out["changes"][:8]) or "No tier changes.")))
        except APIError as e:
            _reauth(e)
    kit.label("Trust anchors and administrators")
    st.caption(f"Administrators: {', '.join(inst['admins'])}. Data directory: {inst['home']}.")
    st.dataframe(pd.DataFrame(inst["anchors"]), hide_index=True, width="stretch")
    if inst["events"]:
        st.dataframe(pd.DataFrame(inst["events"])[["occurred_at", "actor", "action", "credential_id", "outcome", "detail"]],
                     hide_index=True, width="stretch")


def connections() -> None:
    """Users manage connections; Lyst manages the secrets."""
    st.caption(":material/lock: Tested, sealed and never shown again.", help="Entered once, tested, sealed with AES-256-GCM "
               "under a master key kept outside the database, and never shown again. Every connect, test, replace, revoke "
               "and use is on a tamper-evident record.")
    personal = bool((cred.get("policy") or {}).get("user_credentials"))
    names = ["This workspace"] + (["Installation"] if cred.get("installation_admin") else []) + (["Personal"] if personal else [])
    tabs = st.tabs(names)
    with tabs[0]:
        credential_panel("workspace", ws, key="ws", title=f"Credentials of {s['workspace']['name']}",
                         intro="Database passwords, API tokens and OAuth clients used by this workspace's connections. "
                               "Connections made on the Data page store their secrets here automatically.")
    if cred.get("installation_admin"):
        with tabs[1]:
            try:
                inst = api.get("/v1/installation")
            except APIError as e:
                inst = None
                _reauth(e)
            if inst:
                healthy = inst["backend"]["ok"] and inst["audit"]["ok"]
                (st.caption if healthy else st.warning)(
                    f"Secrets in the {inst['backend']['backend']} backend ({'healthy' if inst['backend']['ok'] else 'down'}) · "
                    f"master key from {inst['master_key_source'] or 'nowhere'} · {inst['active_credentials']} active "
                    f"credential{'s' * (inst['active_credentials'] != 1)} · audit chain "
                    + ("intact" if inst["audit"]["ok"] else f"broken at {inst['audit'].get('broken_at')}"))
                credential_panel("installation", None, key="inst", title="Installation credentials",
                                 intro="Shared by every workspace: the OpenRouter key (Acumane's rails) and the sign-in provider. "
                                       "An installation credential is authoritative; the policy below says where it may be overridden.")
                if st.button("Installation policy and models", icon=":material/admin_panel_settings:",
                             key="set_inst_open"):
                    installation_sheet(inst)
    if personal:
        with tabs[-1]:
            credential_panel("user", None, key="me", title="Your personal credentials",
                             intro="Used only for your own work, never for anyone else's.")

AUTONOMY = {"assist": "Lyst proposes; you run each step.", "delegate": "Lyst runs analyses and asks before it changes anything.",
            "autonomous": "Lyst runs and acts within this workspace's policies.", "governed": "Every action waits for an approval."}


QUOTA = {"max_running": ("Tasks running at once", 1, None), "max_queued": ("Tasks waiting at once", 1, None),
         "monthly_spend_usd": ("Model spend a month (USD)", 0.0, None), "monthly_tokens": ("Model tokens a month", 0, None),
         "task_budget_seconds": ("Longest a task may run (seconds)", 30, None)}


def usage_and_limits() -> None:
    """What this workspace uses this month against its limits, whether anything is blocked or stuck, and (for an
    installation administrator) the limits themselves."""
    try:
        op = api.get(f"/v1/workspaces/{ws}/operations")
    except APIError as e:
        st.caption(kit.reason(e))
        return
    kit.label("Usage & limits")
    me = next((u for u in op.get("usage") or [] if u["workspace_id"] == ws), {})
    q, mm = me.get("quotas") or {}, me.get("model_month") or {}
    if me.get("blocked"):
        st.warning(md(me["blocked"]), icon=":material/block:")
    spend, cap = mm.get("cost_usd") or 0.0, q.get("monthly_spend_usd")
    toks, tcap = mm.get("tokens") or 0, q.get("monthly_tokens")
    mine = next((w for w in op.get("workspaces") or [] if w["workspace_id"] == ws), {})
    rows = [("Model spend this month", f"${spend:,.2f}" + (f" of ${cap:,.0f}" if cap else " · no limit"),
             (spend / cap) if cap else None),
            ("Model tokens this month", f"{toks:,}" + (f" of {tcap:,}" if tcap else " · no limit"),
             (toks / tcap) if tcap else None),
            ("Tasks now", f"{mine.get('running', 0)} running, {mine.get('queued', 0)} waiting"
             + (f" · at most {q['max_running']} at once" if q.get("max_running") else ""), None)]
    for i, (label, text, share) in enumerate(rows):
        tone = None if share is None else (("Near the limit", "warn") if share >= 0.8 else ("Within limit", "ok"))
        kit.row(label, text, status=tone, key=f"use{i}", divider=i < len(rows) - 1)
    sup = op.get("supervisor") or {}
    stuck = [x for x in sup.get("stalled") or [] if x.get("workspace_id") == ws]
    late = [x for x in sup.get("stale_approvals") or [] if x.get("workspace_id") == ws]
    overdue = [x for x in sup.get("overdue_schedules") or [] if x.get("workspace_id") == ws]
    fails = sum((op.get("failures_24h") or {}).values())
    notes = ([f"{len(stuck)} task{'s' * (len(stuck) != 1)} running past its time budget"] if stuck else []) + \
            ([f"{len(late)} approval{'s' * (len(late) != 1)} waiting more than a day: "
              + "; ".join(f"{x['summary']} ({x['waiting_hours']:.0f} h)" for x in late[:3])] if late else []) + \
            ([f"{len(overdue)} schedule{'s' * (len(overdue) != 1)} late: "
              + "; ".join(f"{x['title']} ({x['late_minutes']:.0f} min)" for x in overdue[:3])] if overdue else [])
    if notes:
        st.warning("\n".join(f"- {md(n)}" for n in notes), icon=":material/schedule:")
    st.caption(f"Installation: {op.get('workers', '?')} workers · {fails} failed task{'s' * (fails != 1)} in the last "
               f"24 h · checked {kit.when(op.get('generated_at'))}.")
    try:
        api.get("/v1/operations")  # only an installation administrator may read (and change) the limits
        install_admin = True
    except APIError:
        install_admin = False
    if not install_admin:
        st.caption("Limits are set by the installation's administrators.")
        return
    with st.expander("Change the limits", icon=":material/tune:"):
        st.caption("Empty means no limit. A full queue or an exhausted monthly budget stops new work with a clear "
                   "message, and running work finishes.")
        new = {}
        for k, (label, lo, _) in QUOTA.items():
            cur = q.get(k)
            v = st.number_input(label, min_value=lo, value=cur, key=f"q_{k}", placeholder="No limit")
            new[k] = None if v is None else (float(v) if isinstance(lo, float) else int(v))
        if new != {k: q.get(k) for k in QUOTA} and st.button("Save limits", type="primary", key="q_save"):
            kit.guarded(lambda: api.put(f"/v1/workspaces/{ws}/quotas", new), "Limits saved")


def members() -> None:
    """Who is in this workspace, at what role; admins add and remove people."""
    try:
        people = api.get(f"/v1/workspaces/{ws}/members")
    except APIError as e:
        st.caption(kit.reason(e))
        return
    with kit.group(f"Members · {len(people)}", "members"):
        for i, p in enumerate(people):
            acts = [("Remove", "rm")] if admin and p["role"] != "owner" else []
            if kit.row(p.get("name") or p["email"], p["email"] if p.get("name") else "",
                       status=(p["role"].capitalize(), "ok" if p["role"] in ("owner", "admin") else "info"), actions=acts,
                       key=f"mem{i}", divider=i < len(people) - 1) == "rm":
                kit.guarded(lambda u=p["user_id"]: api.delete(f"/v1/workspaces/{ws}/members/{u}"), f"Removed {p['email']}")
                st.rerun()
        if admin:
            with st.form("member", clear_on_submit=True, border=False):
                c2 = st.columns([3.2, 1.8, 1.1], vertical_alignment="bottom")
                email = c2[0].text_input("Add someone", placeholder="name@company.com",
                                         help="The person must have signed in to Lyst once.")
                role = c2[1].selectbox("Role", ["viewer", "editor", "admin", "owner"], format_func=str.capitalize)
                if c2[2].form_submit_button("Add", width="stretch") and email.strip():
                    done = kit.guarded(lambda: api.post(f"/v1/workspaces/{ws}/members",
                                                        {"email": email.strip().lower(), "role": role}),
                                       f"Added {email.strip()}")
                    if done is not None:
                        st.rerun()


def _audit_rows(log: list[dict]) -> pd.DataFrame:
    try:
        names = {p["user_id"]: p["email"] for p in api.get(f"/v1/workspaces/{ws}/members")}
    except APIError:
        names = {}
    return pd.DataFrame([{"When": kit.when(r["occurred_at"]), "Who": names.get(r["actor"], r["actor"]),
                          "Action": audit_title(r["action"]), "On": r["target"] or "", "Outcome": outcome_word(r["outcome"]),
                          "Detail": "" if r["detail"] in (None, "{}", {}) else str(r["detail"])} for r in log])


@st.dialog("Audit trail", width="large")
def audit_sheet(log: list[dict]) -> None:
    st.caption("Every change, query and decision, newest first.", help="The trail is hash-chained, so an edit to a past "
               "entry is detected.")
    st.dataframe(_audit_rows(log), hide_index=True, width="stretch", height=520)


OUTCOMES = {"ok": "done", "pending_approval": "waiting for approval", "denied": "not allowed", "error": "failed",
            "failed": "failed", "rejected": "turned down", "approved": "approved", "partial": "partly done",
            "requested": "asked for", "withdrawn": "withdrawn"}


def outcome_word(outcome: object) -> str:
    """An audit outcome in words: "pending_approval" reads "waiting for approval", never the code."""
    o = str(outcome or "")
    return OUTCOMES.get(o, o.replace("_", " "))


PAST = {"write": "saved", "create": "created", "version": "versioned", "compile": "compiled", "delete": "deleted",
        "update": "updated", "approve": "approved", "reject": "rejected", "revoke": "revoked", "test": "tested",
        "run": "ran", "publish": "published", "connect": "connected", "replace": "replaced", "use": "used",
        "login": "signed in", "invite": "invited", "decide": "decided", "cancel": "stopped", "retry": "retried",
        "define": "defined", "ingest": "loaded", "set": "changed", "save": "saved", "retire": "retired",
        "pause": "paused", "resume": "resumed", "resolve": "resolved", "remove": "removed", "share": "shared",
        "repair": "repaired", "promote": "promoted", "deprecate": "deprecated", "activate": "turned on",
        "disable": "turned off", "export": "exported", "import": "imported", "refresh": "refreshed",
        "build": "built", "sync": "synced", "add": "added", "dismiss": "dismissed", "accept": "accepted",
        "review": "reviewed", "submit": "submitted", "complete": "completed", "request": "requested",
        "propose": "proposed", "register": "registered", "generate": "generated", "classify": "classified",
        "commit": "loaded", "discard": "discarded", "inspect": "read", "transfer": "transferred", "undo": "undone",
        "reproduce": "reproduced", "redeliver": "sent again", "discover": "discovered", "check": "checked",
        "edit": "edited", "revise": "revised", "link": "linked", "query": "queried", "backup": "backed up"}
NOUN = {"task": "A question", "memory": "A memory", "asset": "An asset", "workflow": "A repeatable analysis",
        "metric": "A metric", "dataset": "A dataset", "credential": "A credential", "policy": "The data policy",
        "artifact": "An artifact", "data": "Data", "member": "A member", "glossary": "A term",
        "scenario": "A scenario", "workspace": "The workspace", "monitor": "A monitor", "schedule": "A schedule",
        "dashboard": "A dashboard", "connection": "A connection", "contract": "A data contract",
        "transform": "A transform", "experiment": "An experiment", "rule": "A rule", "webhook": "A webhook",
        "skill": "A skill", "app": "A Lyst App", "spec": "A living spec", "decision": "A decision",
        "approval": "An approval", "review": "A review", "quality": "A data quality check", "document": "A document",
        "publication": "A publication", "settings": "Settings", "quota": "A limit", "installation": "The installation",
        "connector": "A connector", "assignment": "An assignment", "comment": "A comment", "ingest": "An upload",
        "source": "A source", "ownership": "Ownership", "onboarding": "Get started", "voice": "Voice"}


WHOLE = {"action.refused": "An action refused", "task.reopen": "A cleared question put back in Needs you",
         "installation.start_fresh": "Start fresh (data moved aside at the next start)", "answer.feedback": "Feedback on an answer",
         "answer.feedback_withdraw": "Feedback withdrawn", "answer.reconcile": "An answer reconciled",
         "anticipation.attention": "Something flagged for attention", "anticipation.settings": "Anticipation changed",
         "auth.oidc": "Signed in with single sign-on", "auth.local_owner": "Signed in on this computer", "connector.draft": "A connector drafted",
         "connector.draft_test": "A drafted connector tested", "data.column_policy": "A column's access changed",
         "data.policy": "The data policy changed", "monitor.tick": "A monitor checked", "onboarding.profile":
         "Workspace profile saved", "policy.read": "Data read under policy", "policy.rows": "Row access changed",
         "rule.deactivate": "A rule turned off", "source.authority": "A source's precedence changed",
         "spec.mark": "A living spec marked", "voice.action_refused": "A spoken action refused",
         "voice.assent_refused": "A spoken yes refused", "voice.duplex": "Voice conversation changed",
         "voice.end": "Voice ended", "voice.session": "Voice session", "voice.settings": "Voice settings changed",
         "voice.start": "Voice started", "voice.turn": "Spoken turn", "workbench.python": "Workbench code ran",
         "workflow.stale": "A repeatable analysis went stale", "workspace.export_download": "Workspace export downloaded"}


def audit_title(action: str) -> str:
    """'memory.write' reads 'A memory saved', 'artifact.create' 'An artifact created'; a noun Lyst has no word for
    still gets its verb in words ('Thing ran'), and anything else reads 'Thing · act', as before."""
    if action in WHOLE:
        return WHOLE[action]
    noun, _, verb = str(action).partition(".")
    if verb in PAST:
        return f"{NOUN.get(noun) or noun.replace('_', ' ').capitalize()} {PAST[verb]}"
    return str(action).replace("_", " ").replace(".", " · ").capitalize()


def audit() -> None:
    """The latest few entries of the hash-chained trail; the whole trail opens in a sheet."""
    kit.label("Audit trail")
    try:
        log = api.get(f"/v1/workspaces/{ws}/audit")
    except APIError as e:
        st.caption(kit.reason(e))
        return
    if not log:
        st.caption("Nothing recorded yet.")
        return
    try:
        names = {p["user_id"]: p.get("name") or p["email"].split("@")[0] for p in api.get(f"/v1/workspaces/{ws}/members")}
    except APIError:
        names = {}
    with kit.card("grp_audit"):
        for i, r in enumerate(log[:4]):  # in words; the ids stay in the full trail
            kit.row(audit_title(r["action"]),
                    " · ".join(x for x in (names.get(r.get("actor"), "Lyst" if not r.get("actor") else "Someone"),
                                           kit.when(r["occurred_at"]),
                                           None if r.get("outcome") in (None, "ok") else outcome_word(r["outcome"])) if x),
                    key=f"aud_{i}", divider=i < min(len(log), 4) - 1)
    if st.button(f"All {len(log):,} entries", type="tertiary", icon=":material/history:", key="set_audit_all"):
        audit_sheet(log)


# -- the sections ---------------------------------------------------------------------------------------------------

def account() -> None:
    """Who you are here, where you can work, and your own keys."""
    me = api.get("/v1/me")
    spaces = me.get("workspaces") or []
    who = me.get("name") or me["email"]
    email = kit._esc(me["email"]) + "<br>" if who != me["email"] else ""
    st.html(f'<div class="lyst-set-me"><span class="lyst-set-avatar" aria-hidden="true">{kit._esc(foot.initials(who))}'
            f'</span><span><b>{kit._esc(who)}</b><br>{email}'
            f'{kit._esc(s["role"].capitalize())} of {kit._esc(s["workspace"]["name"])}</span></div>')
    with kit.group(f"Your workspaces · {len(spaces)}", "spaces"):
        for i, w in enumerate(spaces):
            kit.row(w.get("name") or w["id"], f"Lyst {w.get('autonomy', '')}s here" if w.get("autonomy") else "",
                    status=(str(w.get("role", "")).capitalize(), "ok" if w["id"] == ws else "info"), key=f"ws{i}",
                    divider=i < len(spaces) - 1)
        st.caption("Switch workspace from the account button at the foot of the rail.")
    if (cred.get("policy") or {}).get("user_credentials"):
        credential_panel("user", None, key="me", title="Your personal credentials",
                         intro="Used only for your own work, never for anyone else's.")
    if st.button("Sign out", icon=":material/logout:", key="set_signout"):
        try:
            api.post("/auth/logout")
        except APIError:
            pass
        st.session_state.pop("token", None)
        st.rerun()


def workspaces() -> None:
    """This workspace: its people, what kind of business it is, what it uses against its limits, and moving it."""
    members()
    with kit.card("grp_profile"):
        onboarding.profile_section()
    if admin:
        with kit.card("grp_usage"):
            usage_and_limits()
        with kit.group("Move or copy this workspace", "packs"):
            packs.section()


def connections_section() -> None:
    """Keys (owners), and where Lyst sends what happens (admins)."""
    if owner:
        connections()
    if admin:
        with kit.group("Notifications", "notify"):
            with st.form("webhook", border=False):
                w = st.columns([5, 1.2], vertical_alignment="bottom")
                hook = w[0].text_input("Webhook for monitor findings", value=s["workspace"].get("webhook_url") or "",
                                       placeholder="https://… (empty turns it off)",
                                       help="Lyst sends each new monitor finding as a JSON POST to this https address.")
                if w[1].form_submit_button("Save", width="stretch") and hook != (s["workspace"].get("webhook_url") or ""):
                    kit.guarded(lambda: api.patch(f"/v1/workspaces/{ws}/settings", {"webhook_url": hook}), "Webhook saved")
                    st.rerun()
        with kit.card("grp_webhooks"):
            integrations.webhooks_section()


def models_and_voice() -> None:
    models()
    st.html('<hr class="lyst-set-rule"><h3 class="lyst-set-h3">Voice</h3>')
    voice.settings_section()


def privacy() -> None:
    """What may leave this workspace, who may read what, how secrets are kept, and the record of everything."""
    with kit.group("What leaves this workspace", "leave"):
        if admin:
            allow = st.toggle("Allow this workspace to use external model providers",
                              value=bool(s["workspace"]["allow_external_llm"]), key="set_allow_llm")
            if allow != bool(s["workspace"]["allow_external_llm"]):
                kit.guarded(lambda: api.patch(f"/v1/workspaces/{ws}/settings", {"allow_external_llm": allow}), "Saved")
                st.rerun()
        st.caption("Models see definitions and computed findings, never dataset rows, and text is redacted before it "
                   "leaves. " + ("Data and secrets are encrypted at rest." if s["encrypted"] else
                                 "Data is not encrypted at rest on this installation."))
    with kit.group("Who reads what", "policy"):
        st.caption(governance.policy_summary())
        if st.button("Change who reads what", icon=":material/lock_person:", key="set_policy_open"):
            policy_sheet()
    audit()


@st.dialog("Who reads what", width="large")
def policy_sheet() -> None:
    governance.policy_section()


def preferences() -> None:
    """How much Lyst does on its own, how far ahead it prepares, and what it does when something happens."""
    if admin:
        with kit.group("Autonomy", "autonomy"):
            cur = s["workspace"]["autonomy"]
            mode = st.segmented_control("Autonomy", list(AUTONOMY), default=cur, format_func=str.capitalize,
                                        label_visibility="collapsed", key="autonomy")
            st.caption(AUTONOMY.get(mode or cur, ""))
            if mode and mode != cur:
                kit.guarded(lambda: api.patch(f"/v1/workspaces/{ws}/settings", {"autonomy": mode}), "Autonomy saved")
                st.rerun()
            anticipate.level_control()
        with kit.group("Event rules", "rules"):
            from lyst.ui import activity  # noqa: PLC0415

            activity.rules(admin=admin)
    with kit.group("On Home", "home_prefs"):
        hide = st.toggle("Show the Get started guide while setup is unfinished",
                         value=not st.session_state.get("hide_get_started"), key="set_get_started")
        if hide == bool(st.session_state.get("hide_get_started")):
            st.session_state["hide_get_started"] = not hide
            st.session_state.pop("_home", None)
            st.rerun()
    if not admin:
        st.caption("Autonomy and event rules are set by this workspace's administrators.")


# Seven sections in a native list. Each short name is its ?view= (palette links and older links land on it; the
# aliases keep the old Workspace and Voice links working).
SECTIONS = {
    "Account": ("Account", ":material/account_circle:", "Who you are here, and your own keys."),
    "Workspaces": ("Workspaces", ":material/apartment:", "This workspace: its people, its profile and its limits."),
    "Connections": ("Connections", ":material/key:", "You manage connections; Lyst manages the secrets."),
    "Models": ("Models & Voice", ":material/neurology:", "Which model Lyst thinks with, what it costs, and how you talk to it."),
    "Privacy": ("Privacy & Security", ":material/shield_lock:", "What may leave, who may read what, and every change on record."),
    "Preferences": ("Preferences", ":material/tune:", "How much Lyst does on its own, and what it does when something happens."),
    "Advanced": ("Advanced", ":material/code:", "Skills, capabilities, evaluations, working ahead, backups and health."),
}
ALIASES = {"workspace": "Workspaces", "voice": "Models", "security": "Privacy"}
DRAW = {"Account": account, "Workspaces": workspaces, "Connections": connections_section, "Models": models_and_voice,
        "Privacy": privacy, "Preferences": preferences, "Advanced": advanced.skills}


def diagnose() -> list[dict]:
    """Lyst's own check of the setup: each problem in a sentence, why it matters, and the section that fixes it."""
    out: list[dict] = []
    if not s.get("model") and s.get("provider") == "openrouter":
        out.append({"tone": "warn", "text": "No model is connected", "why": "Lyst plans with rules and writes answers "
                    "from templates until one is. Every number still comes from SQL.", "go": "Models"})
    elif s.get("model") and not s.get("model_ready"):
        out.append({"tone": "warn", "text": "This workspace may not use its model", "why": "External model providers are "
                    "turned off for it.", "go": "Privacy"})
    try:
        d = api.get("/v1/diagnostics")  # installation administrators: Lyst's checks of itself, with what to do
    except APIError:
        d = {}
    fails = [c for c in d.get("checks") or [] if c.get("status") == "fail"]
    if not s.get("encrypted") and not any("encrypt" in c["id"] for c in fails):
        out.append({"tone": "info", "text": "Data is not encrypted at rest", "why": "Turn on encryption for the "
                    "installation before real data arrives.", "go": "Privacy"})
    for c in fails[:3]:
        out.append({"tone": "bad", "text": c["id"].replace("_", " ").capitalize(),
                    "why": c.get("fix") or c.get("detail") or "", "go": "Advanced"})
    return out


def header(pick: str) -> None:
    issues = diagnose()
    top = st.columns([3, 2.4], vertical_alignment="center")
    top[0].html('<div class="lyst-set"></div><h1 class="lyst-title lyst-set-title">Settings</h1>'
                f'<p class="lyst-set-line">{kit._esc(s["role"].capitalize())} of {kit._esc(s["workspace"]["name"])}</p>')
    with top[1].container(horizontal=True, horizontal_alignment="right", key="set_check"):
        if not issues:
            st.html('<p class="lyst-set-ok" role="status"><i></i>Lyst checked the setup: nothing needs you</p>')
        else:
            worst = "bad" if any(i["tone"] == "bad" for i in issues) else "warn" if any(i["tone"] == "warn" for i in issues) else "info"
            with st.popover(f"{len(issues)} thing{'s' * (len(issues) != 1)} to look at", icon=":material/fiber_manual_record:",
                            key=f"set_diag_{worst}", help="Lyst checked this setup"):
                for k, i in enumerate(issues):
                    st.markdown(f"**{md(i['text'])}**")
                    st.caption(md(i["why"]))
                    if i["go"] != pick and st.button(f"Open {SECTIONS[i['go']][0]}", key=f"set_fix_{k}", type="tertiary",
                                                     icon=":material/arrow_forward:"):
                        go(i["go"])


def go(name: str) -> None:
    st.query_params["view"] = name.lower()
    st.rerun()


def nav(pick: str) -> None:
    """The section list: an icon tile and a name for each, the open one raised."""
    for name, (title, icon, _line) in SECTIONS.items():
        if name == "Connections" and not admin:
            continue
        on = name == pick
        if st.button(title, key=f"set_nav_{'on_' if on else ''}{name.lower()}", icon=icon, type="tertiary",
                     width="stretch") and not on:
            go(name)


_CSS = """<style>
.block-container:has(.lyst-set) {max-width: var(--lyst-canvas-max); padding-top: 3.2rem;}
h1.lyst-set-title {font-size: 2.6rem; letter-spacing: -.035em; font-weight: 640; margin-bottom: 0;}
p.lyst-set-line {color: var(--lyst-text-muted); margin: .2rem 0 1.2rem 0; font-size: .95rem;}
p.lyst-set-ok {display: flex; align-items: center; gap: .5rem; color: var(--lyst-text-muted); font-size: var(--lyst-size-sm); margin: 0;}
p.lyst-set-ok i {width: .5rem; height: .5rem; border-radius: 50%; background: var(--lyst-good);}
div[class*="st-key-set_diag_"] button {border-radius: var(--lyst-radius-pill) !important; min-height: 2.3rem;}
/* a solid dot in the worst tone, not the font's ring */
div[class*="st-key-set_diag_"] button > div > div:first-child [data-testid="stIconMaterial"] {font-size: 0; width: .5rem; height: .5rem;
  min-width: .5rem; border-radius: 50%; margin: 0 .15rem;}
div.st-key-set_diag_warn button > div > div:first-child [data-testid="stIconMaterial"] {background: var(--lyst-warn);}
div.st-key-set_diag_bad button > div > div:first-child [data-testid="stIconMaterial"] {background: var(--lyst-bad);}
div.st-key-set_diag_info button > div > div:first-child [data-testid="stIconMaterial"] {background: var(--lyst-info);}
/* adding someone sits apart from the list of members, under a hairline */
div.st-key-lyst_card_grp_members [data-testid="stForm"] {margin-top: .4rem; padding: .9rem 0 0 0 !important;
  border: 0 !important; border-top: 1px solid var(--lyst-border) !important; border-radius: 0 !important;
  background: transparent !important;}
/* the list: icon tiles in a raised inset group */
div.st-key-set_nav {background: var(--lyst-raised); border: 1px solid var(--lyst-edge); border-radius: 20px;
  box-shadow: var(--lyst-shadow-1); padding: .45rem; gap: .1rem; position: sticky; top: 1rem;}
div[class*="st-key-set_nav_"] button {justify-content: flex-start; min-height: 2.6rem; padding: .3rem .55rem;
  border-radius: 13px; color: var(--lyst-text); font-weight: 450;}
div[class*="st-key-set_nav_"] button > div {justify-content: flex-start; gap: .65rem;}
div[class*="st-key-set_nav_"] button span:has(> [data-testid="stIconMaterial"]) {width: 1.75rem; min-width: 1.75rem;
  margin-right: .3rem;}
div[class*="st-key-set_nav_"] button [data-testid="stIconMaterial"] {width: 1.75rem; min-width: 1.75rem; height: 1.75rem;
  flex: none; border-radius: 8px; line-height: 1.75rem; text-align: center;
  display: grid; place-items: center; font-size: 1.05rem; color: var(--lyst-accent);
  background: color-mix(in srgb, var(--lyst-accent) 12%, var(--lyst-raised));}
div[class*="st-key-set_nav_"] button:hover {background: var(--lyst-surface);}
div[class*="st-key-set_nav_on_"] button {background: color-mix(in srgb, var(--lyst-accent) 10%, var(--lyst-raised));
  font-weight: var(--lyst-weight-medium);}
div[class*="st-key-set_nav_on_"] button [data-testid="stIconMaterial"] {background: var(--lyst-accent); color: var(--lyst-raised);}
/* the open section: its name, one line, then its groups */
h2.lyst-set-h {font-size: 1.6rem; letter-spacing: -.02em; font-weight: 650; margin: .2rem 0 0 0; padding: 0;}
p.lyst-set-sub {color: var(--lyst-text-muted); margin: .15rem 0 1rem 0;}
h3.lyst-set-h3 {font-size: 1.15rem; font-weight: 650; margin: 0 0 .2rem 0; padding: 0;}
hr.lyst-set-rule {border: 0; border-top: 1px solid var(--lyst-border); margin: 1.8rem 0 1rem 0 !important;}
.lyst-set-me {display: flex; align-items: center; gap: .9rem; margin: .2rem 0 1rem 0; line-height: 1.35;}
.lyst-set-me span:last-child {color: var(--lyst-text-muted); font-size: var(--lyst-size-sm);}
.lyst-set-me b {color: var(--lyst-text); font-size: 1.05rem;}
.lyst-set-avatar {width: 3rem; height: 3rem; border-radius: 50%; display: grid; place-items: center; font-weight: 650;
  font-size: 1.25rem; color: var(--lyst-raised); background: linear-gradient(135deg, var(--lyst-mark-floor-a), var(--lyst-mark-stem-a));}
div.st-key-set_model_moves button {border-radius: var(--lyst-radius-pill) !important;}
/* Models & Voice: the level cards share one height; prices line up and the first model sits on the bottom edge */
div.st-key-set_levels div[data-testid="stHorizontalBlock"] {align-items: stretch;}
div.st-key-set_levels div[data-testid="stColumn"] {align-self: stretch;}
div.st-key-set_levels div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {height: 100%;}
div.st-key-set_levels div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div[data-testid="stLayoutWrapper"] {flex: 1 1 auto;}
div[class*="st-key-set_level_"]:not([class*="st-key-set_level_top_"]):not([class*="st-key-set_level_foot_"]) {height: 100%;}
div[class*="st-key-set_level_top_"] {min-height: 7.6rem;}
div[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-set_level_foot_"]) {margin-top: auto;}
/* a hairline drawn as a shadow: a 1px border would make kit mark the footer as a card of its own */
div[class*="st-key-set_level_foot_"] {min-height: 7.8rem; padding-top: .7rem; box-shadow: inset 0 1px 0 var(--lyst-border);}
@media (max-width: 640px) {
  .block-container:has(.lyst-set) {padding-top: 4rem;}
  h1.lyst-set-title {font-size: 2rem;}
  div.st-key-set_check {justify-content: flex-start;}
  div[class*="st-key-set_level_top_"], div[class*="st-key-set_level_foot_"] {min-height: 0;}
  /* the level's name and its chip stay on one line */
  div[class*="st-key-set_level_top_"] div[data-testid="stHorizontalBlock"] {flex-wrap: nowrap;}
  div[class*="st-key-set_level_top_"] div[data-testid="stColumn"] {min-width: 0 !important; width: auto !important;}
  div.st-key-set_nav {position: static; border-radius: 16px;}
  div[data-testid="stHorizontalBlock"]:has(div.st-key-set_nav) {flex-wrap: wrap; gap: 1rem;}
  div[data-testid="stHorizontalBlock"]:has(div.st-key-set_nav) > div[data-testid="stColumn"] {flex: 1 1 100% !important;
    width: 100% !important; min-width: 100% !important;}
}
</style>"""

st.html(_CSS)
asked = (st.query_params.get("view") or "").lower()
pick = ALIASES.get(asked) or next((n for n in SECTIONS if n.lower() == asked), "Account")
if pick == "Connections" and not admin:
    pick = "Models"
if st.query_params.get("view") != pick.lower():
    st.query_params["view"] = pick.lower()
header(pick)
zone.board("settings")
_nav, _body = st.columns([1, 3.2], gap="large")
with _nav, st.container(key="set_nav"):
    nav(pick)
with _body:
    title, _icon, line = SECTIONS[pick]
    st.html(f'<h2 class="lyst-set-h">{kit._esc(title)}</h2><p class="lyst-set-sub">{kit._esc(line)}</p>')
    DRAW[pick]()
zone.board("settings", place="bottom")
