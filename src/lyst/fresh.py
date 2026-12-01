# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Starting Lyst with no data, without deleting any: the data folder (LYST_HOME) is moved aside to
``<home>.before-<date>`` and an empty one takes its place. The master key is never touched, so the moved folder still
opens if it is put back.

Two ways in, one mechanism:

* ``lyst init --fresh`` moves it at once (refused while a Lyst runs on that folder).
* Settings › Advanced › Start fresh (installation administrators, typed confirmation, audited) cannot move files a
  running engine holds open, so it leaves a request in the folder; the next ``lyst start`` (or ``lyst serve``) moves
  the folder before it opens anything. The request can be withdrawn until then.

Which workspaces a folder holds is read from the file names alone: no database is opened, so it works while Lyst runs
and without the key."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

REQUEST = "start-fresh.json"  # the in-app request, read by the next start


def existing_data(home: Path) -> dict[str, Any] | None:
    """The Lyst data a folder already holds: its workspaces and when anything in it last changed, or None."""
    home = Path(home)
    spaces = home / "workspaces"
    files = [p for p in (home / "control.duckdb", home / "control.duckdb.wal") if p.exists()]
    files += list(spaces.glob("*.duckdb*")) if spaces.is_dir() else []
    if not files:
        return None
    return {"workspaces": sorted(p.stem for p in spaces.glob("*.duckdb")) if spaces.is_dir() else [],
            "changed": max(p.stat().st_mtime for p in files)}


def describe(home: Path, found: dict[str, Any]) -> str:
    names = [f"{w} (the demo)" if w == "northwind" else w for w in found["workspaces"]]
    what = f"workspace{'s' if len(names) != 1 else ''} {', '.join(names)}" if names else "accounts and settings"
    return f"{home} already holds Lyst data: {what}, last changed {time.strftime('%-d %b %Y', time.localtime(found['changed']))}."


def move_aside(home: Path) -> Path | None:
    """Move the data folder to ``<home>.before-<stamp>`` and leave an empty one. None when there was no data. The
    caller makes sure no Lyst has the files open."""
    home = Path(home)
    if existing_data(home) is None:
        (home / REQUEST).unlink(missing_ok=True)
        return None
    aside = home.with_name(f"{home.name}.before-{time.strftime('%Y%m%d-%H%M%S')}")
    home.rename(aside)
    home.mkdir(mode=0o700)
    (aside / REQUEST).unlink(missing_ok=True)  # the request is carried out; it must not fire again if moved back
    return aside


# -- the in-app request ---------------------------------------------------------------------------------------------

def requested(home: Path) -> dict[str, Any] | None:
    try:
        return json.loads((Path(home) / REQUEST).read_text())
    except (OSError, ValueError):
        return None


def request(lyst, actor) -> dict[str, Any]:
    """Settings › Advanced › Start fresh: ask the next start to move the data folder aside. Installation
    administrators only (the folder holds every workspace); audited."""
    from .security import AccessDenied  # noqa: PLC0415

    if not lyst.credentials.is_installation_admin(actor):
        raise AccessDenied("starting fresh is for installation administrators")
    home = Path(lyst.settings.home)
    from datetime import UTC, datetime  # noqa: PLC0415

    body = {"requested_by": actor.user_id, "requested_at": datetime.now(UTC).isoformat()}
    path = home / REQUEST
    path.write_text(json.dumps(body))
    path.chmod(0o600)
    lyst.guard.audit(actor, None, "installation.start_fresh", str(home), "requested", {})
    return status(lyst)


def withdraw(lyst, actor) -> dict[str, Any]:
    from .security import AccessDenied  # noqa: PLC0415

    if not lyst.credentials.is_installation_admin(actor):
        raise AccessDenied("starting fresh is for installation administrators")
    path = Path(lyst.settings.home) / REQUEST
    if path.exists():
        path.unlink()
        lyst.guard.audit(actor, None, "installation.start_fresh", str(lyst.settings.home), "withdrawn", {})
    return status(lyst)


def status(lyst) -> dict[str, Any]:
    home = Path(lyst.settings.home)
    req = requested(home)
    return {"home": str(home), "requested": req is not None, "requested_at": (req or {}).get("requested_at"),
            "moves_to": f"{home.name}.before-<date>", "workspaces": (existing_data(home) or {}).get("workspaces", [])}


def apply_requested(home: Path) -> Path | None:
    """At start, before anything opens the files: carry out a request left from the interface."""
    return move_aside(home) if requested(home) is not None else None


__all__ = ["REQUEST", "apply_requested", "describe", "existing_data", "move_aside", "request", "requested", "status",
           "withdraw"]
