# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""`lyst init` on a data folder that already holds Lyst data says so plainly and changes nothing; `lyst init --fresh`
moves that folder aside (nothing is deleted) so Lyst starts with no data, and refuses while a Lyst runs on it."""

from __future__ import annotations

import pytest

from lyst import cli, fresh


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "var"
    monkeypatch.setenv("LYST_HOME", str(h))
    monkeypatch.setenv("LYST_MASTER_KEY", "66" * 32)
    monkeypatch.setenv("LYST_KEYRING", "0")
    monkeypatch.setenv("LYST_SECRETS_DIR", str(tmp_path / "none"))
    return h


def _old_demo(h):
    (h / "workspaces").mkdir(parents=True)
    (h / "control.duckdb").write_bytes(b"x")
    (h / "workspaces" / "northwind.duckdb").write_bytes(b"x")


def test_a_new_folder_has_no_data_and_init_says_nothing_about_it(home, capsys):
    cli.init_cmd(False, True)
    assert fresh.existing_data(home) is None
    assert "already holds" not in capsys.readouterr().err


def test_init_names_old_data_and_leaves_it_alone(home, capsys):
    _old_demo(home)
    cli.init_cmd(False, True)
    err = capsys.readouterr().err
    assert "already holds Lyst data: workspace northwind (the demo)" in err and "init --fresh" in err
    assert (home / "workspaces" / "northwind.duckdb").exists()


def test_fresh_moves_the_old_data_aside_and_starts_empty(home, capsys):
    _old_demo(home)
    cli.init_cmd(False, True, fresh=True)
    assert fresh.existing_data(home) is None and home.is_dir() and not any(home.iterdir())
    aside = [p for p in home.parent.iterdir() if p.name.startswith("var.before-")]
    assert len(aside) == 1 and (aside[0] / "workspaces" / "northwind.duckdb").exists()  # nothing deleted
    assert "Moved the old data" in capsys.readouterr().err


def test_fresh_with_nothing_to_move_moves_nothing(home, capsys):
    cli.init_cmd(False, True, fresh=True)
    assert "Nothing to move" in capsys.readouterr().err
    assert not [p for p in home.parent.iterdir() if p.name.startswith("var.before-")]


def test_fresh_is_refused_while_lyst_runs_on_the_folder(home, monkeypatch):
    from lyst import launch

    _old_demo(home)
    monkeypatch.setattr(launch, "inspect", lambda h: launch.State("running", None, detail="running"))
    with pytest.raises(SystemExit, match="Nothing was moved"):
        cli.fresh_start(home)
    assert (home / "workspaces" / "northwind.duckdb").exists()


def test_the_settings_request_moves_the_folder_at_the_next_start_and_can_be_withdrawn(seeded):
    from fastapi.testclient import TestClient

    from lyst.api import create_app

    lyst, owner = seeded
    home = lyst.settings.home
    admin_t = lyst.guard.issue_token(owner)
    viewer = lyst.guard.create_user("vic@northwind.test", "Vic")
    with TestClient(create_app(lyst, start_workers=False)) as http:
        h = {"Authorization": f"Bearer {admin_t}"}
        hv = {"Authorization": f"Bearer {lyst.guard.issue_token(viewer)}"}
        if not lyst.credentials.is_installation_admin(owner):
            pytest.skip("the seeded owner is not an installation administrator here")
        assert http.post("/v1/installation/start-fresh", headers=hv).status_code == 403
        assert not http.get("/v1/installation/start-fresh", headers=h).json()["requested"]
        s = http.post("/v1/installation/start-fresh", headers=h).json()
        assert s["requested"] and "northwind" in s["workspaces"]
        assert not http.delete("/v1/installation/start-fresh", headers=h).json()["requested"]
        assert http.post("/v1/installation/start-fresh", headers=h).json()["requested"]
    outcomes = [r["outcome"] for r in lyst.stores.control.query(
        "SELECT outcome FROM audit_log WHERE action = 'installation.start_fresh' ORDER BY id")]
    assert outcomes == ["requested", "withdrawn", "requested"]
    assert (home / fresh.REQUEST).exists()  # nothing moves while the engine has the files open


def test_a_request_is_carried_out_once_before_anything_opens(tmp_path):
    home = tmp_path / "var"
    _old_demo(home)
    assert fresh.apply_requested(home) is None  # no request, nothing moves
    (home / fresh.REQUEST).write_text("{}")
    aside = fresh.apply_requested(home)
    assert aside and (aside / "workspaces" / "northwind.duckdb").exists() and not (aside / fresh.REQUEST).exists()
    assert fresh.existing_data(home) is None and fresh.apply_requested(home) is None
