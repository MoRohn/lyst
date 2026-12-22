# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Rules that used to live only as prose in AGENTS.md and docs/, now checks that fail CI instead of relying on memory.

Each test names the rule it holds. When one fails, fix the code (or, for an allowlist, add the new entry on purpose
and say why in the PR): do not add prose to explain the exception.
"""

import ast
import hashlib
import re
import shutil
import subprocess
from pathlib import Path

from lyst.store import schema

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "lyst"


def _tracked(*patterns: str) -> list[Path]:
    out = subprocess.run([shutil.which("git") or "git", "ls-files", *patterns], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / p for p in out.split()]


def _py(path: Path) -> ast.Module:
    return ast.parse(path.read_text(), str(path))


def _rel(path: Path) -> str:
    return str(path.relative_to(SRC))


def _is_audit_record(f: Path) -> bool:
    """docs/agent-text/ records what was deleted and why, so it names removed files and banned words on purpose."""
    return f.relative_to(ROOT).parts[:2] == ("docs", "agent-text")


# -- docs stay true -------------------------------------------------------------------------------------------------

_DOC_PATH = re.compile(r"`((?:src|docs|tests|scripts|deploy|sdk|ui-src)/[\w./-]+?)(?:::(\w+))?[`:]")
_DOC_LINK = re.compile(r"\]\(([^)\s]+)\)")
_GITHUB_MAIN = re.compile(r"github\.com/MoRohn/lyst/(?:blob|tree|raw)/main/([^)#\s\"'?]+)", re.I)


def test_docs_name_only_files_tests_and_links_that_exist():
    """Every repo path, `tests/x.py::name` and relative link in a tracked Markdown file resolves. A doc that names a
    file that moved is the first sign it no longer describes the code."""
    bad = []
    for f in _tracked("*.md"):
        if f.relative_to(ROOT).parts[0] == "site" or _is_audit_record(f):  # the site has its own link checks
            continue
        text, where = f.read_text(), str(f.relative_to(ROOT))
        for m in _DOC_PATH.finditer(text):
            path, name = m.group(1).rstrip("/."), m.group(2)
            if any(ch in path for ch in "*<{") or "-N." in path:
                continue
            if not (ROOT / path).exists():
                bad.append(f"{where}: {path}")
            elif name and path.endswith(".py") and not re.search(rf"(def|class) {name}\b", (ROOT / path).read_text()):
                bad.append(f"{where}: {path}::{name}")
        for m in _DOC_LINK.finditer(text):
            url = m.group(1)
            if re.match(r"^[a-z]+:", url):
                gh = _GITHUB_MAIN.search(url)
                if gh and not (ROOT / gh.group(1)).exists():
                    bad.append(f"{where}: {url}")
                continue
            target = url.split("#")[0]
            if not target:
                continue
            path = f.parent / target
            if f.parent.name == "wiki" and "/" not in target and "." not in target:
                path = f.parent / f"{target}.md"  # a wiki link names a page, not a file
            if not path.exists():
                bad.append(f"{where}: {url}")
    assert bad == []


def test_code_comments_name_only_docs_that_exist():
    """A docstring or comment that points at a doc keeps pointing at one that exists."""
    bad = [f"{f.relative_to(ROOT)}: {m}" for f in _tracked("src/*.py", "tests/*.py", "scripts/*", ".github/*")
           if f.is_file() for m in re.findall(r"\b(?:docs/[\w/.-]+\.md|AGENTS\.md)", f.read_text(errors="ignore"))
           if not (ROOT / m).exists()]
    assert bad == []


def test_root_instructions_stay_short():
    """AGENTS.md holds only how to run the checks. In a blinded ablation (docs/agent-text/SCORECARD.md) longer root
    instructions and design docs did not improve agents' work and were never opened; a new rule becomes a test."""
    text = (ROOT / "AGENTS.md").read_text()
    assert len(text.encode()) <= 1000, "AGENTS.md grew: turn the new rule into a test instead"


_BANNED_CLAIMS = re.compile(r"super-?\s?intelligen|\bASI\b|\bAGI\b", re.I)


def test_lyst_is_never_described_as_super_intelligence():
    """Product copy, docs and UI never call Lyst super-intelligence, ASI or AGI. The one allowed mention is the
    model instruction that forbids it."""
    allowed = {"src/lyst/analyst/engine.py"}
    files = _tracked("*.md", "src/**.py", "site/src/**", "docs/**.html")
    bad = [str(f.relative_to(ROOT)) for f in files
           if f.suffix in {".md", ".py", ".astro", ".ts", ".tsx", ".html", ".mdx", ".json"}
           and str(f.relative_to(ROOT)) not in allowed and not _is_audit_record(f) and _BANNED_CLAIMS.search(f.read_text(errors="ignore"))]
    assert bad == []
    engine = (SRC / "analyst" / "engine.py").read_text()
    assert len(_BANNED_CLAIMS.findall(engine)) <= 3, "engine.py may name the words only to forbid them"


# -- the task runtime -----------------------------------------------------------------------------------------------

# Outside the runtime, only these places may change a task's status, and only to cancel or expire a task that no worker
# holds. A new writer bypasses the lease fence that _fail/_finish enforce.
_STATUS_WRITERS = {
    "runtime/__init__.py": 5,
    "operations.py": 1,      # a queued task that missed its deadline before any worker leased it
    "graphs.py": 1,          # cancelling a graph run's queued attempts
    "anticipate/service.py": 1,  # withdrawing a queued anticipation
}


def test_task_status_is_written_only_by_the_runtime_and_listed_cancellers():
    found = {}
    for f in SRC.rglob("*.py"):
        n = sum(1 for node in ast.walk(_py(f)) if isinstance(node, ast.Constant) and isinstance(node.value, str)
                and re.search(r"UPDATE\s+tasks\s+SET\s+status", node.value, re.I))
        if n:
            found[_rel(f)] = n
    assert found == _STATUS_WRITERS


# -- storage --------------------------------------------------------------------------------------------------------

# Every database file is opened by the single writer in store/db.py (decision 0001). The others open an in-memory
# connection only, to probe or migrate an extension.
_DUCKDB_CONNECT = {"store/db.py", "cli.py", "continuity.py", "launch.py"}


def test_only_the_store_opens_database_files():
    users = {_rel(f) for f in SRC.rglob("*.py") if "duckdb.connect(" in f.read_text()}
    assert users == _DUCKDB_CONNECT
    for rel in _DUCKDB_CONNECT - {"store/db.py"}:
        for call in re.findall(r"duckdb\.connect\(([^)]*)\)", (SRC / rel).read_text()):
            assert call.strip() in {"", '":memory:"', "':memory:'"}, f"{rel} opens a database file: {call}"


# Each lane appends migrations in its own range, so parallel work never collides on a version.
LANES = {
    "platform": (1, 19), "ops": (20, 29), "adapt": (30, 39), "tenth": (40, 49), "anticipate": (50, 59),
    "voice": (60, 69), "specializations": (70, 79), "ui": (80, 89), "graph": (90, 99), "harness": (100, 109),
    "events": (110, 119), "learning": (120, 129), "ai_sdk": (130, 139), "visual_pages": (140, 149),
    "data_quality": (150, 159), "needs_you": (160, 169), "analyst_autonomy": (170, 179),
}
# Tables whose first migration pins its lane.
_TABLE_LANE = {
    "harness_rules": "harness", "task_receipts": "harness", "event_outbox": "events", "event_inbox": "events",
    "answer_feedback": "learning", "app_versions": "ai_sdk", "voice_sessions": "voice", "graph_runs": "graph",
    "anticipations": "anticipate", "ui_pins": "ui", "quality_reviews": "data_quality", "task_resolutions": "needs_you",
    "domain_profiles": "adapt", "ingest_jobs": "tenth", "scenarios": "ops",
}
_LOCK = ROOT / "tests" / "migrations.lock"


def _lane(version: int) -> str | None:
    return next((name for name, (lo, hi) in LANES.items() if lo <= version <= hi), None)


def test_migrations_are_unique_and_each_falls_in_a_lane():
    for name, migs in (("control", schema.CONTROL), ("workspace", schema.WORKSPACE)):
        versions = [v for v, _ in migs]
        assert len(versions) == len(set(versions)), f"{name} reuses a migration version"
        assert [v for v in versions if _lane(v) is None] == [], f"{name} has a version outside every lane: add the lane"
    for v, sql in schema.CONTROL + schema.WORKSPACE:
        for table, lane in _TABLE_LANE.items():
            if re.search(rf"CREATE TABLE(?: IF NOT EXISTS)?\s+{table}\b", sql):
                assert _lane(v) == lane, f"{table} is created in {v}, outside the {lane} lane"


def _digest(sql: str) -> str:
    return hashlib.sha256(" ".join(sql.split()).encode()).hexdigest()[:16]


def test_applied_migrations_are_never_edited():
    """A migration that has shipped is applied on every install; editing it forks the schema. Append a new one.
    A new migration adds its line to tests/migrations.lock (the failure prints it)."""
    current = {f"{db} {v}": _digest(sql) for db, migs in (("control", schema.CONTROL), ("workspace", schema.WORKSPACE))
               for v, sql in migs}
    locked = dict(line.rsplit(" ", 1) for line in _LOCK.read_text().splitlines() if line and not line.startswith("#"))
    edited = sorted(k for k in locked if k in current and current[k] != locked[k])
    removed = sorted(k for k in locked if k not in current)
    assert edited == [], f"applied migrations were edited: {edited}"
    assert removed == [], f"applied migrations were removed: {removed}"
    new = [f"{k} {current[k]}" for k in current if k not in locked]
    assert new == [], "new migrations: append these lines to tests/migrations.lock\n" + "\n".join(new)


# -- boundaries -----------------------------------------------------------------------------------------------------

def _imports(path: Path) -> list[str]:
    rel = path.relative_to(SRC.parent).with_suffix("")
    pkg = list(rel.parts[:-1])
    out = []
    for node in ast.walk(_py(path)):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                out.append(".".join(pkg[: len(pkg) - node.level + 1] + ([node.module] if node.module else [])))
            elif node.module:
                out.append(node.module)
    return out


# Credentials are reached through the broker that the composition root builds (decision 0006). Only these modules
# import lyst.secrets directly; a service that wants a credential takes the broker as a dependency.
_SECRETS_IMPORTERS = {"app.py", "api/__init__.py", "cli.py", "config.py", "launch.py", "store/__init__.py"}


def test_only_the_composition_root_and_entry_points_import_secrets():
    users = {_rel(f) for f in SRC.rglob("*.py") if f.relative_to(SRC).parts[0] != "secrets"
             and any(m == "lyst.secrets" or m.startswith("lyst.secrets.") for m in _imports(f))}
    assert users == _SECRETS_IMPORTERS


# "rows" alone is a count (dataset.schema_changed carries one); these names only ever mean content
_EVENT_DATA_NEVER = {"answer", "text", "content", "body", "prompt", "data_rows", "sample", "sample_rows", "records"}


def test_event_payloads_never_carry_answer_text_or_rows():
    """Events say what changed (ids, versions, counts, outcomes); a reader fetches the content with its own
    permissions. No call to stage/emit passes a payload key that names content."""
    bad = []
    for f in SRC.rglob("*.py"):
        for node in ast.walk(_py(f)):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in {"stage", "emit"}):
                continue
            for kw in node.keywords:
                if kw.arg == "data" and isinstance(kw.value, ast.Dict):
                    keys = {k.value for k in kw.value.keys if isinstance(k, ast.Constant)}
                    if keys & _EVENT_DATA_NEVER:
                        bad.append(f"{_rel(f)}:{node.lineno} {sorted(keys & _EVENT_DATA_NEVER)}")
    assert bad == []


def test_ui_styles_never_target_streamlit_generated_classes():
    """Streamlit's st-emotion-cache-* class names change between releases; style through data-testid or our own
    classes."""
    bad = [_rel(f) for f in (SRC / "ui").rglob("*") if f.suffix in {".py", ".css", ".js"}
           and "emotion-cache" in f.read_text(errors="ignore")]
    assert bad == []


def test_tests_that_write_memberships_directly_forget_cached_roles():
    """The Guard caches roles and forgets them on every membership write it makes. A test that writes the memberships
    table behind the Guard's back must call forget_roles() too, or it checks a stale role. 4 of 9 agents in the
    ablation missed this; a check catches it where prose did not."""
    writes = re.compile(r"(INSERT[^\"']*INTO|DELETE FROM|UPDATE)\s+memberships", re.I)
    bad = [str(f.relative_to(ROOT)) for f in (ROOT / "tests").glob("test_*.py")
           if f.name != "test_repo_rules.py" and writes.search(f.read_text()) and "forget_roles()" not in f.read_text()]
    assert bad == []
