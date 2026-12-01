# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Signing the owner in on a local, single-person start, with no token to mint or paste.

``lyst start`` runs the engine on 127.0.0.1 and the interface on loopback alone (LYST_UI_LOCAL=1). In that mode, and
only when no sign-in provider (OIDC) is configured, the engine makes sure the installation has an owner and leaves a
session for them in ``<LYST_HOME>/dev-token`` (readable only by the OS account that runs Lyst). The interface already
borrows that file for a browser on this machine (lyst.ui.client.shared_identity_allowed), so the page opens signed in:
on a first start, after ``lyst init --fresh`` or Settings › Advanced › Start fresh, and every start after.

Who the owner is:

* an installation that already has people: its first installation administrator (for example the account an earlier
  ``lyst token you@company.com --owner-of my_company`` created, or the demo's owner);
* an empty installation: a new account for this computer's user (``<login>@localhost``), with one workspace,
  "My workspace", that they own.

A session already in the file is kept while it is still valid; a stale one (left from data that was moved aside, or
revoked) is replaced. Nothing here runs for ``lyst serve`` on its own, behind a proxy, on a non-loopback address or
with OIDC: there, people sign in."""

from __future__ import annotations

import getpass
import os
from pathlib import Path

from .security import AccessDenied, Principal

TOKEN_FILE = "dev-token"  # noqa: S105 - a file name, not a secret
ENV_FLAG = "LYST_LOCAL_OWNER"  # set by `lyst start` for its engine; nothing else sets it
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}
WORKSPACE_ID = "my_workspace"


def wanted(env: dict[str, str], *, oidc: bool) -> bool:
    """Whether this engine should sign the local owner in: started by `lyst start`, bound to loopback, no OIDC."""
    return env.get(ENV_FLAG) == "1" and not oidc and env.get("LYST_HOST", "127.0.0.1") in LOOPBACK_HOSTS


def _write(path: Path, token: str) -> None:
    path.unlink(missing_ok=True)  # a fresh file, so the 0600 mode below always applies
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(token)


def _this_computer_user() -> tuple[str, str]:
    try:
        raw = getpass.getuser()
    except (KeyError, OSError):  # no login name in the environment or the password database (some containers)
        raw = ""
    login = "".join(c for c in raw.lower() if c.isalnum() or c in "._-") or "owner"
    name = login
    try:
        import pwd  # noqa: PLC0415 - POSIX only

        name = (pwd.getpwnam(raw).pw_gecos or "").split(",")[0].strip() or login
    except (ImportError, KeyError, OSError):
        pass
    return f"{login}@localhost", name


def ensure(lyst) -> Principal:
    """Make sure the installation has an owner with a valid session in ``dev-token``; return that owner."""
    path = Path(lyst.settings.home) / TOKEN_FILE
    if path.exists():
        try:
            return lyst.guard.authenticate(path.read_text().strip())
        except AccessDenied:
            pass  # left from data that was moved aside, or revoked: issue a new one below
    admins = lyst.credentials.installation_admins()
    user = lyst.guard.user_by_id(admins[0]) if admins else None
    if user is None:
        email, name = _this_computer_user()
        user = lyst.guard.user_by_email(email) or lyst.guard.create_user(email, name)
    if not lyst.stores.control.scalar("SELECT count(*) FROM workspaces"):
        lyst.guard.create_workspace(user, WORKSPACE_ID, "My workspace")
    _write(path, lyst.guard.issue_token(user, "dev"))
    lyst.guard.audit(user, None, "auth.local_owner", user.email, "issued", {})
    return user


__all__ = ["ENV_FLAG", "TOKEN_FILE", "WORKSPACE_ID", "ensure", "wanted"]
