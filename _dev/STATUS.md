# STATUS.md: torch_hex_alphazero (implementer's notes)

## Milestones
| Milestone | State | Notes |
|---|---|---|
| M0 Project skeleton, config, storage helpers, referee | complete, awaiting orchestrator run | Closed R21–R24. I couldn't run the tests in this session (see below). The last run that passed was round 5 (98 passed, 2 skipped, node 1/1). |
| M1 Hex rules | complete, awaiting orchestrator run | `hexaz/game.py` + tests. Full test command: 161 passed, 2 skipped (both pre-existing env skips), node 1/1, exit 0. Both M1 promises done and ticked. |
| M2 Canonical encoding and augmentation | attempt 2: test fixed, **not run by me**, awaiting orchestrator run | Attempt 1 failed 1 of 190, in `test_terminal_winner_connects_top_bottom_in_canonical_view`. The test was wrong, not `game.py` (see attempt 2 below). Again, every Python/Node command needed approval in this session. The M2 promise is done and ticked. |
| M3 Exact solver (≤ 4x4) | complete, awaiting orchestrator run | `hexaz/solver.py` + tests. Test command run by me: 203 passed, 2 skipped, node 1/1, exit 0 (59.5 s incl. the slow test). `scripts/referee.sh M3` → RESULT: PASS. See "M3 attempt 1" below. |
| M4a Rules fixtures (games, encode) | complete, round 3 (verified + re-run), awaiting orchestrator run | Round 1: `scripts/make_fixtures.py` + committed `tests/fixtures/{games,encode}.json` + `tests/milestones/test_M4a.py`. Claude's review: CHANGES on R40 (blocking) only. Round 2 fixed R40 + R42 (nit) but its run stopped; the work was saved by hand (3d6070b). Round 3 (this session) verified that saved state and re-ran the full suite: 213 passed, 2 skipped, node 1/1, exit 0. No open review items. See "M4a round 3", "M4a round 2" and "M4a attempt 1" below. |
| M4b JS rules port | complete, awaiting orchestrator run | `web/hex.js` + `web/test/hex.test.js`. Test command run by me: 213 passed, 2 skipped, node 18/18, exit 0; `scripts/referee.sh M4b` → RESULT: PASS. See "M4b attempt 1" below. |
| M5 Python MCTS and the search fixture | attempt 2: import fix via `tests/conftest.py`, **not run by me**, awaiting orchestrator run | Attempt 1: 236 passed, 1 failed (`test_search_fixture_regenerates_byte_identical`: `No module named 'hexaz'` in the subprocess). See "M5 attempt 2". |
| M6 JS MCTS | attempt 1: complete, awaiting orchestrator run | `web/mcts.js` + the search fixture expansion (both M6 promises ticked). Test command run by me: 248 passed, 1 skipped, node 36/36, exit 0; `scripts/referee.sh M6` → RESULT: PASS. See "M6 attempt 1" below. |
| M7 Network · impl: junior · tests: junior | attempt 1: complete, awaiting orchestrator run | `hexaz/model.py` + `tests/test_model.py`. Test command run by me: 272 passed, 1 skipped, node 36/36, exit 0; `scripts/referee.sh M7` → RESULT: PASS. The grader's 9 tests (5 acceptance + promises R55–R58) all pass. See "M7 attempt 1" below. |
| M8 Self-play and shards (single box) | round 1: review fixes R65/R70/R71, complete, awaiting orchestrator run | Claude's after-M8 review: CHANGES (R65 blocking). Fixed R65 (STOP-aware retry waits + checkpoint poll), R70 (retried fetch re-reads latest()), R71 (push_shard creates games/); all three marked DONE (M8). Test command run by me: 316 passed, 1 skipped, node 36/36, exit 0; `scripts/referee.sh M8` → RESULT: PASS. See "M8 round 1" below. |
| M9 Trainer with exactly-once ingest and resume | attempt 1 complete, awaiting orchestrator run | 336 pytest passed, 1 skipped, and 5 Node test files passed. Both due promises ticked. |
| M10a … M22 | not started | |

## M9 attempt 1
- Added `hexaz/train.py` with `ReplayBuffer`, `policy_value_loss`, `Trainer` and the module CLI. Replay samples uniformly by position, rotates half of samples in expectation, and evicts whole shards by game count. Training uses Adam, the configured game-based step cap and minimum replay size, and one CSV row per step. The CLI defaults to CUDA/ROCm when available and CPU otherwise.
- Checkpoints publish before `latest.json`, the commit point. Resume verifies the digest and restores model, Adam, step and the checkpoint ledger, deletes orphans, truncates uncommitted log rows, rewrites the mirror and rebuilds replay in ingest order. It checks all committed shards for existence and reads only the newest shards needed to rebuild the window. A save at the committed step does no writes.
- Added `tests/test_train.py` for checksum failure, missing committed shards outside the replay window, and exact raw on-disk shard metadata. This metadata test resolves the carried-over Codex “Later” point from the M8 test review. For R69, updated the original M4a test so all generator runs use fresh copies and check fixture bytes, checkout mtimes and an empty foreign cwd. Both M9 promises are ticked. The M9 grader is untouched.
- No `DECISIONS.md` was present. The latest M8 review approved R65/R70/R71. R72 already has an M13b promise.
- API lookups used `docs.py` with the specified test venv's Python (PyTorch 2.15.0+cpu, NumPy 2.5.5). Bare `python3` resolves to the same executable target and initially skipped the venv, so the tool could not import either package.
- Full required command: **336 pytest passed, 1 skipped, 5 Node test files passed, exit 0** (pytest 88.62 s). It ran on the CPU build.
- Fresh networks use Xavier uniform initialization for the final cell-policy convolution. With the default PyTorch initialization, the grader's fixed-buffer loss fell from 2.977 to 1.696 (first and last ten-step means), short of the half-loss threshold. With Xavier, the same 200-step probe fell from 1.867 to 0.126. The model architecture, loss and Adam hyperparameters follow the brief.

## Changes per milestone

## UNSURE
- M9: The brief does not prescribe parameter initialization beyond seeding. Applied Xavier to the narrow cell-policy output for fresh trainers.
- M9: The resume protocol calls for rewriting the mirror and never reading it. On a CLI restart at an already reached step limit, resume can replace the mirror with identical bytes, preserving the file listing and hashes.

