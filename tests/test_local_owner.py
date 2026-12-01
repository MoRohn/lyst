# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""`lyst start` on this computer opens signed in as the owner: no token to mint, export or paste, also after Start
fresh. Never with OIDC, a non-loopback engine, or an engine `lyst start` did not launch."""

import stat

import pytest
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from lyst import cli, local_owner
from lyst.api import create_app


def _token(lyst) -> str:
    return (lyst.settings.home / local_owner.TOKEN_FILE).read_text().strip()


def test_empty_installation_gets_an_owner_and_a_workspace(lyst):
    owner = local_owner.ensure(lyst)
    path = lyst.settings.home / local_owner.TOKEN_FILE
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert lyst.guard.authenticate(_token(lyst)).user_id == owner.user_id
    assert owner.email.endswith("@localhost")
    assert lyst.guard.role(owner, local_owner.WORKSPACE_ID) == "owner"
    assert lyst.credentials.is_installation_admin(owner)


def test_a_valid_session_is_kept(lyst):
    local_owner.ensure(lyst)
    first = _token(lyst)
    local_owner.ensure(lyst)
    assert _token(lyst) == first
    assert lyst.stores.control.scalar("SELECT count(*) FROM users") == 1


def test_a_stale_session_is_replaced(lyst):
    (lyst.settings.home / local_owner.TOKEN_FILE).write_text("lyst_from_data_that_was_moved_aside")
    owner = local_owner.ensure(lyst)
    assert lyst.guard.authenticate(_token(lyst)).user_id == owner.user_id


def test_existing_installation_signs_in_its_first_administrator(seeded):
    lyst, avery = seeded
    owner = local_owner.ensure(lyst)
    assert owner.user_id == avery.user_id
    assert not lyst.stores.control.scalar("SELECT count(*) FROM workspaces WHERE id = ?", [local_owner.WORKSPACE_ID])


def test_account_made_with_lyst_token_is_the_one_signed_in(lyst, monkeypatch):
    from lyst import app as app_mod

    monkeypatch.setattr(app_mod.Lyst, "build", classmethod(lambda cls, *a, **k: lyst))
    monkeypatch.setattr(lyst, "close", lambda: None)
    cli.issue_token("rohn@example.test", None, None, "my_company")
    owner = local_owner.ensure(lyst)
    assert owner.email == "rohn@example.test"
    assert lyst.stores.control.scalar("SELECT count(*) FROM workspaces") == 1


@pytest.mark.parametrize(("env", "oidc", "expected"), [
    ({"LYST_LOCAL_OWNER": "1"}, False, True),
    ({"LYST_LOCAL_OWNER": "1", "LYST_HOST": "127.0.0.1"}, False, True),
    ({"LYST_LOCAL_OWNER": "1"}, True, False),                          # a sign-in provider: people sign in
    ({"LYST_LOCAL_OWNER": "1", "LYST_HOST": "0.0.0.0"}, False, False),  # noqa: S104 - reachable from the network
    ({}, False, False),                                                # `lyst serve` on its own
])
def test_only_a_local_start_without_oidc(env, oidc, expected):
    assert local_owner.wanted(env, oidc=oidc) is expected


def test_engine_started_by_lyst_start_signs_the_owner_in(lyst, monkeypatch):
    monkeypatch.setenv("LYST_LOCAL_OWNER", "1")
    monkeypatch.delenv("LYST_HOST", raising=False)
    with TestClient(create_app(lyst, start_workers=False), base_url="http://127.0.0.1:8770") as http:
        me = http.get("/v1/me", headers={"Authorization": f"Bearer {_token(lyst)}"})
        assert me.status_code == 200
        assert [w["id"] for w in me.json()["workspaces"]] == [local_owner.WORKSPACE_ID]


def test_engine_without_the_flag_leaves_sign_in_alone(lyst, monkeypatch):
    monkeypatch.delenv("LYST_LOCAL_OWNER", raising=False)
    with TestClient(create_app(lyst, start_workers=False), base_url="http://127.0.0.1:8770"):
        assert not (lyst.settings.home / local_owner.TOKEN_FILE).exists()
        assert not lyst.stores.control.scalar("SELECT count(*) FROM users")


def test_page_opens_signed_in_after_a_fresh_start(lyst, monkeypatch):
    """The reported case: data moved aside, `lyst start`, and the page asked for a token (GET /v1/me 403)."""
    monkeypatch.setenv("LYST_LOCAL_OWNER", "1")
    monkeypatch.setenv("LYST_UI_LOCAL", "1")
    monkeypatch.setenv("LYST_HOME", str(lyst.settings.home))
    monkeypatch.delenv("LYST_TOKEN", raising=False)
    with TestClient(create_app(lyst, start_workers=False), base_url="http://127.0.0.1:8770") as http:
        import lyst.ui.client as client_mod

        monkeypatch.setattr(client_mod, "_http", lambda base: http)
        at = AppTest.from_file("../src/lyst/ui/app.py", default_timeout=30)
        at.run()
        assert not at.exception, [e.value for e in at.exception]
        assert not any("token" in str(i.value).lower() for i in at.info)
        assert at.session_state["workspace"] == local_owner.WORKSPACE_ID


def test_stale_lyst_token_in_the_terminal_is_left_out(lyst, monkeypatch):
    with TestClient(create_app(lyst, start_workers=False), base_url="http://127.0.0.1:8770") as http:
        import httpx

        monkeypatch.setattr(httpx, "get", lambda url, headers, timeout: http.get(url, headers=headers))
        owner = lyst.guard.create_user("rohn@example.test", "Rohn")
        assert cli._stale_env_token("http://127.0.0.1:8770", lyst.guard.issue_token(owner)) is None
        assert cli._stale_env_token("http://127.0.0.1:8770", None) is None
        assert "unset LYST_TOKEN" in cli._stale_env_token("http://127.0.0.1:8770", "lyst_old")
