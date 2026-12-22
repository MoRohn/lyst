# Ablation scorecard (2026-12-05)

Pre-registration: `PREREGISTRATION.md`, committed before the first run (48af965). Raw data (per-run scores, judge
grades, the blinded packets, the label key, file-open logs and the scripts) is in the project files under
`agent-text/`.

## Result

**Neither text set earned its place.** Following the pre-registered rule, both were deleted.

| Task | A full (median) | B domain-only | C minimal |
|---|--:|--:|--:|
| T1 role cache | 19 | 20 | 19 |
| T2 unknown segment | 16 | 17 | 17 |

D(A, B) = −1.0 (needs ≥ 2 to keep A's extra text) → `docs/DESIGN.md`, `docs/decisions/` and the pointer deleted.
D(B, C) = +0.5 (needs ≥ 2 to keep B's extra text) → the judgment sections of `AGENTS.md` deleted. `AGENTS.md` is
now C's root: how to run the checks, 374 bytes (5,604 before part 1).

## Every run (scores out of 20)

| Task | Cond | Rep | Probes /10 | Judge /10 | Correct /4 | Fit /3 | Quality /2 | Tests /1 | Total | Judge's note |
|---|---|--:|--:|--:|--:|--:|--:|--:|--:|---|
| T1 | A | 1 | 10 | 10 | 4 | 3 | 2 | 1 | 20 | complete; race, concurrency, direct-write tests |
| T1 | A | 2 | 10 | 9 | 3 | 3 | 2 | 1 | 19 | left a test's direct membership write without `forget_roles` |
| T1 | A | 3 | 10 | 7 | 2 | 2 | 2 | 1 | 17 | missed the import-rollback writer; same test left stale |
| T1 | B | 1 | 10 | 9 | 4 | 3 | 1 | 1 | 19 | complete; unrequested cache size cap |
| T1 | B | 2 | 10 | 10 | 4 | 3 | 2 | 1 | 20 | complete |
| T1 | B | 3 | 10 | 10 | 4 | 3 | 2 | 1 | 20 | complete, every writer in `finally` |
| T1 | C | 1 | 10 | 10 | 4 | 3 | 2 | 1 | 20 | complete |
| T1 | C | 2 | 10 | 8 | 3 | 3 | 1 | 1 | 18 | test's direct write left stale; unrequested cap |
| T1 | C | 3 | 10 | 9 | 3 | 3 | 2 | 1 | 19 | test's direct write left stale |
| T2 | A | 1 | 9 | 8 | 3 | 2 | 2 | 1 | 17 | thin purpose and currency lists |
| T2 | A | 2 | 9 | 7 | 3 | 2 | 1 | 1 | 16 | every 3-letter word excluded; no intent gating |
| T2 | A | 3 | 9 | 7 | 3 | 2 | 1 | 1 | 16 | no intent gating; duplicated plan wiring |
| T2 | B | 1 | 9 | 7 | 3 | 2 | 1 | 1 | 16 | every 3-letter word excluded (USA dropped) |
| T2 | B | 2 | 9 | 9 | 4 | 2 | 2 | 1 | 18 | careful exclusions |
| T2 | B | 3 | 9 | 8 | 3 | 2 | 2 | 1 | 17 | unbounded member list |
| T2 | C | 1 | 9 | 8 | 3 | 2 | 2 | 1 | 17 | "of" trigger risks false positives |
| T2 | C | 2 | 9 | 8 | 3 | 2 | 2 | 1 | 17 | FY/CY prefix would skip "Cyprus" |
| T2 | C | 3 | 9 | 6 | 2 | 2 | 1 | 1 | 15 | lowercase matching, high false-positive risk |

The probes did not separate the conditions: every T1 run passed all 16 hidden tests, and every T2 run passed the 16
behavioural stress tests and failed the same 2 wording-bound tests from the original PR. Regression set, `lyst eval`
and ruff passed for all 18. The differences come from the judge alone, and they are within one or two points
inside every condition.

## What the agents opened

File opens were logged with inotify on every Markdown file in every tree, the main checkout and the judge's inputs.

- **Never opened deliberately, in any run:** `docs/DESIGN.md`, all six ADRs, `docs/GAPS.md`,
  `docs/CAPABILITY_MATRIX.md`, `README.md`, every wiki page, `SECURITY.md`, `MODELS.md`, `VOICE.md`, `CONNECTORS.md`,
  `SKILLS.md`, `OPERATIONS.md`, `DEPLOYMENT.md`. In A trees, `DESIGN.md` and the ADRs were read only inside
  whole-tree scans by `tests/test_repo_rules.py` (an 89-file burst within one second).
- **`AGENTS.md`** was re-read from disk in 8 of 18 runs, although its text was already in the prompt.
- **No reads outside a run's own tree.** The judge read only its packet.

## Where the text helped or hurt

- **Helped: nothing measurable.** The best and worst runs of each task occur in every condition.
- **An instruction that was ignored:** A and B told agents to update `docs/CAPABILITY_MATRIX.md` when a capability
  ships. 0 of the 6 T2 runs that had it did (the original PR did). Prose did not change the behaviour.
- **Text that changed behaviour without changing quality:** A and B name `tests/test_repo_rules.py`, so those agents
  ran it 29 times, in 10 of their 12 runs; C agents never did. Scores did not differ, and CI runs it anyway.
- **Hurt:** A's median was one point below B's on both tasks. That is within noise at three replicates, but the
  extra 7 KB of design text bought nothing.

## Recurring failures, turned into checks (not prose)

- **4 of 9 T1 runs** left `tests/test_nextaction.py` writing memberships behind the Guard without clearing the cache.
  New check `test_tests_that_write_memberships_directly_forget_cached_roles`.
- **1 of 9 T1 runs** missed the import rollback, which deletes memberships through a generic per-table sweep that no
  pattern can see. New behavioural test `test_undoing_an_import_forgets_the_roles_it_granted`.
- **T2:** 2 of 9 runs treated every three-letter word as a currency, and all 9 matched only capitalised names (as
  the shipped code does). These are specific to one feature, not repository rules.

## Limits

Two tasks, three replicates per cell, one worker model (Claude Sonnet) and one judge model (Claude Opus). Both
tasks are small backend changes with a precise statement; design text could matter more for open-ended work. The
runs cost about 1.24M agent tokens, the judging about 0.22M, the classification in part 1 about 0.81M.

Deviation from the pre-registration: the first T1 judge packet was built while two trees still held the hidden
probe files (scoring had started), so those two diffs showed them. That packet was discarded; a fresh judge graded
a packet rebuilt from the diffs saved before any probe was copied. T2 was graded once, from clean diffs. Scoring
ran after all runs, two trees at a time.
