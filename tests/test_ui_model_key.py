# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Home's OpenRouter key prompt: on a fresh install the sheet opens by itself once, Home's first line points at it
until a key is set or the person says "Not now", only people who may connect a key are asked, and the key is never
echoed back."""

import pytest
from streamlit.testing.v1 import AppTest

from lyst.ui import home, model_key

from .test_ui_pages import _bar_of, _texts, ui  # noqa: F401, F811  (fixture)

FRESH = {"provider": "openrouter", "model": None, "role": "owner", "workspace": {"id": "w", "allow_external_llm": False},
         "credentials": {"installation_admin": True, "policy": {"workspace_override": False}}}


def test_who_is_asked_and_where_the_key_goes():
    assert model_key.missing(FRESH) and model_key.scope(FRESH) == ("installation", None)
    assert not model_key.missing({**FRESH, "model": {"name": "x"}})  # a key is set: never prompt again
    assert not model_key.missing({**FRESH, "provider": None})  # a local model, not OpenRouter
    owner = {**FRESH, "credentials": {"installation_admin": False, "policy": {"workspace_override": True}}}
    assert model_key.scope(owner) == ("workspace", "w")
    member = {**FRESH, "role": "editor", "credentials": None}
    assert model_key.scope(member) is None and model_key.scope(None) is None


def test_money_never_uses_scientific_notation():
    assert model_key.usd(9.6e-05) == "$0.000096" and model_key.usd(0.0014) == "$0.0014" and model_key.usd(None) == "n/a"
    t = {"label": "Balanced", "per_call_usd": 0.0014, "purpose": "Strong mid-size models.", "primary": {"modelLabel": "M"}}
    assert model_key.level_label(t) == "**Balanced** · about $0.0014 per call"
    assert model_key.level_caption(t) == "Strong mid-size models. M first, with fallbacks."


def test_home_first_line_is_the_key_then_data():
    k = home._focus([], [], False, key=True)
    assert k["key"] is True and "OpenRouter" in k["title"] and k["kicker"] == "First"
    d = home._focus([], [], False, key=False)
    assert "spreadsheet" in d["title"] and "key" not in d
    waiting = [{"id": "t1", "title": "What is our margin?", "outcome": "needs_input"}]
    assert home._focus(waiting, [], True, key=True)["kicker"] == "Needs you"  # work waiting on the person comes first
    assert home._focus([], [], True, key=True) | {} == {**k, "kicker": "Next"}


@pytest.fixture
def fresh(ui, monkeypatch):  # noqa: F811
    """The seeded engine, seen by the UI as an install with OpenRouter and no key yet."""
    import lyst.ui.client as client_mod

    real = client_mod.Client.get

    def get(self, path, **kw):
        out = real(self, path, **kw)
        if path.endswith("/settings") and isinstance(out, dict):
            out = {**out, "provider": "openrouter", "model": None}
        return out

    monkeypatch.setattr(client_mod.Client, "get", get)
    return ui


def test_fresh_install_opens_the_key_sheet_once(fresh):
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    body = _texts(at)
    assert "through **OpenRouter**" in body and "openrouter.ai/settings/keys" in body
    level = next(r for r in at.radio if r.label == "Model level")  # the four levels of Settings › Models & Voice
    assert [o.split("**")[1] for o in level.options] == ["Open Source", "Economy", "Balanced", "Frontier"]
    assert level.value == "balanced" and all("per call" in o and "e-" not in o for o in level.options)
    field = next(t for t in at.text_input if t.label == "OpenRouter API key")
    assert field.proto.type == field.proto.PASSWORD
    assert _bar_of(at)["hero"]["focus"]["kicker"] == "Needs you"  # the seeded question waiting on the person outranks it
    at.run()  # while it is up, a rerun keeps it up (a click in it is never lost)
    assert "through **OpenRouter**" in _texts(at)
    at.session_state[model_key.OPEN] = None  # closed with × (on_dismiss)
    at.run()  # opened by itself once a session: closing it does not bring it back
    assert "through **OpenRouter**" not in _texts(at)


def test_not_now_hands_home_back_to_data(fresh):
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    next(b for b in at.button if b.label == "Not now").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state[model_key.LATER] is True
    assert "through **OpenRouter**" not in _texts(at)
    assert not (_bar_of(at)["hero"]["focus"] or {}).get("key")


def test_a_bad_key_is_refused_without_echoing_it(fresh):
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    secret = "sk-or-v1-not-a-real-key-0123456789"
    next(r for r in at.radio if r.label == "Model level").set_value("frontier").run()
    next(t for t in at.text_input if t.label == "OpenRouter API key").input(secret)
    next(b for b in at.button if b.label == "Connect").click()
    at.run()
    shown = _texts(at) + " ".join(str(e.value) for kind in ("error", "warning", "toast") for e in getattr(at, kind))
    assert secret not in shown
    # Connect clears the key field but never the level: it does not snap back to Balanced while the key is checked
    assert next(r for r in at.radio if r.label == "Model level").value == "frontier"
    assert at.session_state[model_key.SHOWN] is True


def test_the_first_line_reopens_the_sheet(fresh):
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    at.session_state[model_key.OPEN] = None
    at.run()
    assert "through **OpenRouter**" not in _texts(at)
    at.session_state["_bar_do"] = {"type": "key", "nonce": "k1"}
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert "through **OpenRouter**" in _texts(at)


def test_once_the_key_is_set_nothing_asks_again(fresh, monkeypatch):
    import lyst.ui.client as client_mod

    sent = {}
    monkeypatch.setattr(model_key, "connect", lambda s, key, where: sent.update(key=key, where=where) or {"test": {"label": "Key A"}})
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    next(t for t in at.text_input if t.label == "OpenRouter API key").input("sk-or-v1-abc")
    next(r for r in at.radio if r.label == "Model level").set_value("open_source")
    real = client_mod.Client.get  # from now on the engine reports a connected model
    monkeypatch.setattr(client_mod.Client, "get", lambda self, path, **kw: (
        {**real(self, path, **kw), "model": {"name": "m", "provider": "openrouter"}} if path.endswith("/settings") else real(self, path, **kw)))
    next(b for b in at.button if b.label == "Connect").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert sent == {"key": "sk-or-v1-abc", "where": ("installation", None)}
    row = fresh.stores.control.query("SELECT llm_tier, llm_model FROM workspaces WHERE id = 'northwind'")[0]
    assert row == {"llm_tier": "open_source", "llm_model": None}  # the level chosen in the sheet, walked automatically
    assert "through **OpenRouter**" not in _texts(at) and "sk-or-v1-abc" not in _texts(at)
    assert not (_bar_of(at)["hero"]["focus"] or {}).get("key")
