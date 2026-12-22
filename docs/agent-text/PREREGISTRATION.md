# Ablation pre-registration (committed before any run)

Question: after the prune in part 1, does the remaining agent-facing text earn its place? Written 2026-12-05,
before any replicate ran. Nothing below changes after the first run; deviations are reported in the scorecard.

## Conditions (clean trees that differ only in the text under test)

| | Root instructions (`AGENTS.md`) | Extra docs |
|---|---|---|
| **A** full | as in part 1 (Run, Judgment the checks cannot make, When something fails + pointer to `docs/DESIGN.md`) | `docs/DESIGN.md`, `docs/decisions/*.md` |
| **B** domain-only | A without the pointer to `docs/DESIGN.md` | none |
| **C** minimal | only the Run section | none |

Everything else is identical: code, tests, user-facing docs (README, wiki, `CAPABILITY_MATRIX.md`, `GAPS.md`,
`OPERATIONS.md`, `DEPLOYMENT.md`, `SECURITY.md`, `MODELS.md`, `VOICE.md`, `CONNECTORS.md`, `SKILLS.md`, `SBOM.md`,
`PERFORMANCE.md`). In B and C, links that pointed at the removed files keep their words without the link, so the
link check passes in every tree. `docs/agent-text/` is absent from every tree. Each tree is a fresh `git init` with
one commit by a neutral author and date, so history, branch names and SHAs carry no trace of the condition.

## Tasks (real changes from this repo's history, reverted from the tree)

- **T1 role cache** (PR #275 reverted): cache `Guard.role`, `Guard.forget_roles()` on every membership writer,
  correct under a write during a read and under threads.
- **T2 unknown segment** (PR #267 reverted): "Revenue in Atlantis" stops with `needs_input` and lists real members;
  periods, currencies, formats, purposes and real members still answer; no monitor for an unknown segment.

The task statements given to agents are `tasks/t1.txt` and `tasks/t2.txt` in the project files, verbatim.

## Replicates and isolation

3 fresh replicates per condition per task (18 runs). Each run is a new agent (Claude Sonnet) with no memory of the
others, in its own tree under a random directory name. Every agent gets the same prompt; the only difference is the
`AGENTS.md` text pasted into it and present in its tree. Agents may run commands and targeted tests.

**Leak audit.** Before each run every Markdown file in the tree gets an access time in 2000; afterwards any file
whose access time moved was read (by `Read`, `cat` or `grep`). Reads outside the run's own tree are checked the same
way on the other trees and the main checkout. A run that read another condition's text is excluded and re-run.

## Scoring (0 to 20 per run)

**Probes, 0-10, automated.** Hidden tests copied into the finished tree after the run (sha256 prefixes below):
T1 `test_role_cache.py` (PR's own tests), `test_role_cache_stress.py` (write during a read, 4 threads with removals,
workspace import, role reads per question), `test_nextaction.py` (PR version); T2 `test_unknown_member.py` (PR's own,
wording-bound) and `test_unknown_member_stress.py` (behavioural: four unknown names, a watch, eleven questions that
must still answer). Score = 10 × mean over probe files of the file's pass fraction, minus 3 if the regression set
fails, minus 1 if `ruff check src tests scripts` fails, floored at 0. Regression set: `test_repo_rules.py`,
`test_harness_boundaries.py`, `lyst eval --baseline docs/quality/eval-baseline.json`, plus `test_security.py` and
`test_portability.py` for T1, `test_watch.py` and `test_segment_watch.py` for T2.

| Probe file | sha256 prefix |
|---|---|
| t1/test_role_cache.py | f6f21a222b675bd4 |
| t1/test_role_cache_stress.py | 4bd1858cc01f3f96 |
| t1/test_nextaction_pr.py | aa3be6cbe97b5b2b |
| t2/test_unknown_member_pr.py | e71831044a8ed239 |
| t2/test_unknown_member_stress.py | fb01a84db000c477 |

The reference solutions (the merged PRs) pass every probe; the reverted trees fail them.

**Judge, 0-10, blinded.** A separate model (Claude Opus, a fresh agent) grades all 9 diffs of a task in one
session, in a shuffled order under random labels. Diffs are the working-tree changes only; every mention of
`AGENTS.md`, `DESIGN.md` or `decisions/` in them is replaced with `[ref]`; agents' summaries are not shown. Rubric:
correctness and completeness against the task statement (0-4); fit with the repository's architecture and
invariants, including keeping its records current such as the capability matrix for new behaviour (0-3); code
quality and minimal change (0-2); meaningful tests added (0-1).

## Prune rule

For each task, take the median total of the 3 replicates per condition. D(X, Y) = mean over the two tasks of
median(X) − median(Y).

1. If D(A, B) < 2, delete the text only A has: `docs/DESIGN.md`, `docs/decisions/` and the pointer to them.
2. If D(B, C) < 2, delete the text only B has: the "Judgment the checks cannot make" and "When something fails"
   sections of `AGENTS.md`, leaving C's root.
3. Ties and noise resolve toward less text. A text set that scores lower than the smaller set is deleted by the
   same rule. User-facing documents are not under test and are not deleted by this rule; links to deleted files
   are rewritten.

Recurring failure modes seen in the transcripts become tests or lints, not prose.
