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
| M10a Held-out solver positions and solver accuracy | attempt 2: complete, awaiting orchestrator run | Attempt 1 built everything but its full-suite run timed out (the slow 4x4 solver tests cost ~30+ min with the M3 numpy-based solver). Attempt 2 rewrote `hexaz/solver.py` internals over bitmasks + connection tables — public contract untouched, verified behaviour-identical — cutting the full suite to ~112 s. Test command run by me: 364 passed, 1 skipped (pre-existing env skip), node 36/36, exit 0; `scripts/referee.sh M10a` → RESULT: PASS. See "M10a attempt 2". |
| M10b Local launcher and benchmark script | attempt 1: complete, awaiting orchestrator run | `scripts/run_local.py`, `scripts/bench_selfplay.py`, R79 fix in `hexaz/train.py`, R83 fix in `scripts/make_heldout.py`, `tests/test_run_local.py`. Test command run by me: 405 passed, 1 skipped (pre-existing env skip), node 36/36; grader `test_M10b.py` 32/32. See "M10b attempt 1". |
| M10c Learning proof and throughput numbers | done by keith (742fe5b) | `docs/BENCH.md` |
| M11 ONNX export and parity | attempt 2: complete, awaiting orchestrator run | Attempt 1 failed only because the docs venv has no `onnx`/`onnxruntime`. Attempt 2: `tests/conftest.py` links those packages in from the project's own `.venv` when the interpreter lacks them. `hexaz/export.py` is unchanged and passed on its first real run. Pins added to `requirements.txt`. See "M11 attempt 2". |
| M12 | not started | |
| M13a Farm hub and HTTP client | review fixes complete, awaiting orchestrator run | R99–R105 closed. Required run had 476 passed, 5 skipped and 4 failures at IPv4 socket creation. Node passed separately. |
| M13b Remote worker over the hub | attempt 1 implemented, awaiting orchestrator run | 488 pytest passed, 5 skipped, 13 loopback failures in the sandbox. Node passed separately. |
| M13c … M22 | not started | |

## Changes per milestone

### M13b attempt 1

- `hexaz/selfplay.py` validates the hub's run and config before creating worker state. The remote CLI uses the per-worker outbox and checkpoint cache, the per-run STOP path, and the shared CPU thread limit. It publishes `worker.pid` atomically and removes it on normal exit or an exception from the worker loop. The existing worker loop handles retries and pins the checkpoint for each game.
- Verified the M13b carry-overs against the code and grader. R63, R86/R87 and R89 were already ticked in PROMISES.md but their fixes were absent. `hexaz/model.py` now uses `weights_only=True`. `scripts/run_local.py` serializes lock acquisition with an advisory lock on the run directory and defers the main thread's SIGINT handler until the new child is tracked. The R65/R72 STOP-aware retry tests and R70 checkpoint refresh were already present.
- Added in-memory HTTP tests in `tests/test_farm_http.py` for remote config validation, successful shard publication, first-line logging, checkpoint cache placement, PID cleanup, and a fatal upload rejection that preserves the pending shard. The milestone grader was not edited.
- The M12 user-owned ONNX install remains open. Direct imports fail in the shared docs venv, and its site-packages directory is outside the writable workspace. Pytest still uses the existing dependency bridge.
- The required command exited 1 after pytest reported 488 passed, 5 skipped, 13 failed and 12 warnings in 266 seconds. The failures were at IPv4 socket creation (`PermissionError: [Errno 1] Operation not permitted`) in four M13a and nine M13b grader cases. All eight M13b cases that did not require IPv4 passed. The focused regression run reported 85 passed and 1 skipped. The standalone `node --test` passed all five test files. **RESULT: M13b FAILED.**

### M13a review round

- Closed R99–R105 in REVIEW.md. The hub checks authentication first and drains well-framed rejected POST bodies in chunks of at most 64 KiB before replying. It skips archive parsing and publication for those requests. The archive read is capped at 64 MiB per upload.
- New hub tokens are published atomically with mode 0600 via `runio.publish_no_replace(..., mode=0o600)`. On the default wildcard bind, the startup URL uses the machine hostname. The existing M13c promise remains open for the launcher and remote token files.
- Added regression coverage for drained error replies, a delayed 4 MiB wrong-token upload over loopback, a body read timeout, and nonzero status counts. The M13a grader is unchanged. Focused farm HTTP and run storage tests passed 24 with one skip because this sandbox denies IPv4 sockets.
- The user-owned ONNX installation remains open, as the reviewer confirmed in R98. Direct import still fails in the docs venv, which is outside the writable workspace. The existing test bridge still supplies the packages during pytest.
- Required command exited 1 after pytest reported 476 passed, 5 skipped, 4 failed, and 12 warnings in 215 seconds. All four failures were `PermissionError: [Errno 1] Operation not permitted` at IPv4 socket creation in the unchanged M13a grader. The standalone `node --test` passed all five test files. **RESULT: M13a FAILED.**

### M13a attempt 1

- `hexaz/farm.py` serves authenticated status, config, latest, checkpoint and shard endpoints. The client maps transport and HTTP failures, verifies downloads before publishing them to the cache, and supports idempotent shard retries. The CLI creates or reuses `token.txt`. The private helpers are `_classify`, `_shard_meta`, and `_hub_handler`.
- `tests/test_farm_http.py` covers the client and handler using in-memory HTTP messages, including concurrent uploads, partial requests, lost responses, conflicts, checkpoint integrity and CLI token reuse. The existing local transport tests and milestone grader were preserved.
- `hexaz/export.py` stages both export paths in a temporary sibling via `_export_verified`, checks parity before replacing the destination, and treats non-finite parity differences as failures. Closed R94 and R96 and ticked the export promise.
- The M12 user-owned ONNX install remains open. Direct imports in the docs venv still fail and its site-packages directory is outside the writable workspace. The existing test bridge continues to supply the packages.
- The targeted farm unit run passed all 10 tests. The required command finished with 473 passed, 4 skipped and 4 failed in 224 seconds. All four failures were `PermissionError: [Errno 1] Operation not permitted` when the unchanged M13a grader attempted to create an IPv4 socket. Three dependent grader tests skipped after the happy path failed. The standalone Node command passed all 5 test files. **RESULT: M13a FAILED.**

## UNSURE

- M13b: The spec gives retry rules for the worker loop but does not specify an initial config-fetch retry. The CLI reports a startup error and exits if it cannot fetch a valid config. Once configured, the existing retry loop handles transient hub failures.
- M13a: No new protocol questions. The reviewer confirmed the `/status` sources from attempt 1.

