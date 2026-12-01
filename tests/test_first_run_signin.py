# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""First run without --demo or LYST_TOKEN: pasting a token on the sign-in page signs in, and issuing a token for a
workspace that already exists gives a clear answer instead of a database traceback."""

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from lyst import cli
from lyst.api import create_app


@pytest.fixture
def no_token_ui(seeded, tmp_path, monkeypatch):
    lyst, owner = seeded
    monkeypatch.delenv("LYST_TOKEN", raising=False)
    monkeypatch.delenv("LYST_UI_LOCAL", raising=False)
    monkeypatch.setenv("LYST_HOME", str(tmp_path / "no-dev-token"))
    with TestClient(create_app(lyst, start_workers=False), base_url="http://127.0.0.1:8770") as http:
        import lyst.ui.client as client_mod

        monkeypatch.setattr(client_mod, "_http", lambda base: http)
        yield lyst, owner


def test_pasting_a_token_signs_in(no_token_ui):
    lyst, owner = no_token_ui
    at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Paste an API token" in str(i.value) for i in at.info)
    at.text_input[0].input(lyst.guard.issue_token(owner, "pasted"))
    at.button[0].click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]  # was StreamlitWidgetAlreadyInstantiatedError
    assert at.session_state["token"]
    assert not any("Paste an API token" in str(i.value) for i in at.info)


@pytest.fixture
def cli_lyst(lyst, monkeypatch):
    from lyst import app as app_mod

    monkeypatch.setattr(app_mod.Lyst, "build", classmethod(lambda cls, *a, **k: lyst))
    monkeypatch.setattr(lyst, "close", lambda: None)
    return lyst


def test_token_owner_of_twice_is_safe(cli_lyst, capsys):
    cli.issue_token("rohn@example.test", None, None, "acme")
    first = capsys.readouterr().out.strip()
    cli.issue_token("rohn@example.test", None, None, "acme")  # was a DuckDB duplicate-key traceback
    out = capsys.readouterr()
    second = out.out.strip()
    assert first and second and first != second
    assert "already exists" in out.err
    user = cli_lyst.guard.user_by_email("rohn@example.test")
    assert cli_lyst.guard.role(user, "acme") == "owner"
    assert cli_lyst.guard.authenticate(second).user_id == user.user_id


def test_token_owner_of_someone_elses_workspace_refuses(cli_lyst, capsys):
    cli.issue_token("owner@example.test", None, None, "acme")
    capsys.readouterr()
    with pytest.raises(SystemExit, match="not its owner"):
        cli.issue_token("other@example.test", None, None, "acme")
    assert capsys.readouterr().out == ""  # no token printed
    other = cli_lyst.guard.user_by_email("other@example.test")
    assert cli_lyst.guard.role(other, "acme") is None
