

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-11 — after M10a

I checked `scripts/make_heldout.py`, `hexaz/arena.py` (first part), the rewritten `hexaz/solver.py` and `tests/test_heldout.py` against BRIEF M10a. No DECISIONS.md exists. The implementation is correct.
- **Generator:** it plays random games with the swap rule off, drawing each move once from `default_rng(seed)`. It checks positions from 2 to n*n-3 stones and skips terminal ones. A position is kept only when `winning_moves` is non-empty and shorter than `legal_actions()`, so the side to move has at least one winning and one losing move. Boards are deduplicated by `board.tobytes()`. The output schema is `{"n", "positions": [{"moves", "winning_moves"}]}`, all plain ints, written atomically with the `make_fixtures.py` serialization. `_MEMO` is cleared between games.
- **`load_heldout` / `solver_accuracy`:**
  - replay uses `from_moves(n, False, moves)`;
  - search is `MCTS(evaluator, leaf_batch=1)` with no noise;
  - the move is `select_action(visits, 0, None)` and is checked against the stored `winning_moves`;
  - `_MEMO` is cleared per position;
  - an empty list raises `ValueError`.
- **Solver rewrite (M3 file, changed for speed):** I traced it against `game.py`:
  - the int8 bytes are 0x01 for Black and 0xFF for White;
  - bit i is cell r*n+c in row-major `tobytes`;
  - Black connects row 0 to row n-1, and White column 0 to column n-1;
  - the six neighbour offsets match §2.3;
  - in a child position, swap is available iff `swap_rule and ply+1 == 1`;
  - SWAP clears (r,c) and puts White on (c,r), Black is to move, and swap is spent; this is correct on the diagonal too;
  - the memo key is the exact spec tuple with bool values;
  - `_tables(n)` always runs before `_FULL[n]` is read.

  The move order (ascending cells, then SWAP, breaking at the first win) is preserved. The rewrite is justified: attempt 1 timed out on solver-bound grader tests that can't be edited. I accept it as a flagged, behaviour-preserving change, not scope creep.

**Answers to the implementer's UNSURE items (M10a)**
1. Sampling order (every ply along full random games, first-seen board kept): accepted. The BRIEF doesn't fix the order, and every qualifying board is reachable.
2. `--n` limited to 3..4: accepted. For n = 2, the range 2 ≤ stones ≤ 1 is empty, and the solver stops at 4.
3. The two due R73 lines: correct, they can't be fixed by the implementer. See R80 below.
4. Using the stored `winning_moves`: accepted. The BRIEF says "is in winning_moves", the fixture carries that field, and the grader rechecks the stored labels against the solver.
5. Rewriting `solver.py`: accepted (see above). Keep it.
6. Timeout headroom: accepted. The orchestrator's attempt-2 run passed (TESTRESULTS 16:04).

**Codex's first pass**
- **R80:** I disagree that it blocks; my reply is on the item. **User action:** the grader edit to `tests/milestones/test_M4a.py::test_script_twice_is_byte_identical_and_matches_committed` is still open. Neither the implementer nor this review session may make it. It needs to run only on fresh temp trees (no `_run_script(REPO)`, and the foreign-cwd run should use a copied generator), keep the committed-bytes comparison, and assert that the checkout fixture bytes and `mtime_ns` don't change. Once that's done, tick the `M9:` R73 and `M10a (user/Claude, grader edit)` lines. I carried it forward as an `M10b (user, grader edit)` line so it stays visible.
- **R81 (test, for Claude):** I agree the test gap is real, but it doesn't block; the code is correct (see the reply on the item). I added a PROMISES line.
- **R82 (test, for Claude):** I agree the test gap is real, but it doesn't block; the code is correct. I added a PROMISES line.
- **R83:** I agree, as a nit.
- The earlier test idea ("a generator that ignores `--seed` would pass") is now covered for 3x3 by `tests/test_heldout.py::test_generator_seed_changes_output`. The test owner can tick that `M10b (tests)` line when they confirm it.

**New items**
- **R84 (nit, optional).** `hexaz/arena.py::solver_accuracy` calls `solver._MEMO.clear()` after every position, whatever the evaluator. A caller that keeps solver results warm across calls loses them. This won't happen with M10c's `NetEvaluator`, and the promise requires the bound. Add one line to the docstring ("clears the global solver memo") so the side effect is visible.
- **R85 (nit, optional).** `hexaz/arena.py::_field` accepts dict, attribute and tuple positions, which goes beyond the BRIEF's `load_heldout` output. It's harmless, but if nothing outside the grader needs the extra forms, M14 can drop them when the rest of the arena lands.

**Test run.** I couldn't run the test command in this session, because every Python and Node invocation needed approval and was refused. The result rests on two runs. The orchestrator's run is TESTRESULTS 2026-12-11 16:04 (`RESULT: M10a PASSED`, 364 passed, 1 skipped, node 36 passed). Codex also ran it independently: exit 0, 364 passed, 1 skipped, 118.5 s. NumPy calls (`default_rng`, `Generator.integers`, `ndarray.tobytes`) were looked up by the implementer and Codex. The solver rewrite uses no other library API.

Verdict: APPROVED. No implementation item blocks. R80 is a grader edit only the user can make now; it is tracked in PROMISES.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R83 (nit, optional).** `scripts/make_heldout.py::generate_positions` accepts any positive count and can loop forever when the request exceeds the finite set of qualifying boards. An exhaustive traversal found 1,952 qualifying 3×3 boards, so a request for 1,953 cannot complete. The documented counts of 100 and 200 are unaffected. Reject impossible counts or use a bounded sampling strategy that fails explicitly when it cannot fill the request.  _(from Codex's first pass)_ — DONE (M10b): `generate_positions` raises `RuntimeError` after 2,000 games in a row add no new position (the counter uses no randomness, so the committed fixtures are unchanged); covered by `tests/test_heldout.py::test_impossible_count_fails_instead_of_looping`.


## Test ideas for later — M10b (from the test review, not blocking; for the test owner)
- The rate parser at line 989 drops a leading minus, so `-12345.6` would read as `12345.6`. It can't cause a wrong result today because the injected rates are positive (nit).
- The lock checks could load `run_local` after installing the `os.open` hook, so a script that imports `open` straight from `os` is still caught.

## Codex — 2026-12-11 — after M10b (first pass)

- **R86.** `scripts/run_local.py::_acquire_lock` can give two launchers ownership of the same run during stale-lock recovery. I started with a real dead PID and used a barrier so both callers classified it as dead. The first caller unlinked it and successfully created its own lock. The second caller then unlinked that replacement and successfully created another lock. Both calls returned true. Serialize the stale check, unlink and exclusive retry across processes, including the initial create and PID write, so that a stale observation cannot authorize deleting a replacement. Preserve the live-lock return code and the one exclusive retry.
- **R87 (test, for Claude).** In `tests/milestones/test_M10b.py`, `test_simultaneous_supervise_exactly_one_runs` starts with no lock, `test_stale_lock_is_replaced` runs a single launcher, and `test_stale_lock_retry_that_loses_returns_2` inserts a competitor only after the stale unlink. Add an orchestrated stale-lock race covering R86. Hold one caller after its stale observation while the other attempts recovery, then assert exactly one trainer start, a return code of 2 from the other launcher, and ownership throughout the winning run. The check should allow an implementation that serializes the observations.
- **R88.** `scripts/run_local.py::_supervise_locked` treats an existing `latest.json` as readiness for the new trainer invocation. I created a step-zero checkpoint with the real trainer and retried with a different `sims_selfplay` in the same source config. The trainer correctly rejected the config and the launcher returned 1, but the worker had already started. Real workers can re-push their outboxes during this window. Require readiness from the current trainer on resume and check for trainer exit before starting workers. Preserve the committed `latest.json` on resume and test both a rejected restart and a successful restart from an existing checkpoint.
- **R89.** `scripts/run_local.py::_supervise_locked` leaves the trainer spawn outside its interrupt handling, and both spawn paths can receive SIGINT between child creation and recording the child handle. I injected SIGINT immediately after a fake trainer process was spawned inside `_start`. `supervise` raised `KeyboardInterrupt`, removed the lock, and left the child alive with no STOP. Defer handling SIGINT until each started child is tracked, then run STOP, grace and reap before releasing ownership. Exercise an interrupt during startup. The existing `test_keyboard_interrupt_stops_children_and_returns_0` sends it after all workers have started.
- **R90 (test, for Claude).** `tests/milestones/test_M10b.py::test_bench_returns_one_measured_result_per_leaf_batch` checks relative rates, so every ratio survives an incorrect conversion to games per minute. I changed `3600.0` to `60.0` in a temporary copy and the check passed. The broad forward-call bounds at a single config also leave room for the wrong simulation budget. Keep the real-game check and add a controlled-clock check for the absolute rate, observing the thread count during play and the simulation budget passed to search for two distinct configured values.
- **R91 (test, for Claude).** The R73/R80 grader promise due by M10b is marked complete in `_dev/PROMISES.md`, but `tests/milestones/test_M4a.py::test_script_twice_is_byte_identical_and_matches_committed` still calls `_run_script(REPO)` and executes the checkout generator for the foreign-cwd pass. The byte checks allow fixture rewrites in the checkout and there is no mtime assertion. Run the copied generator in fresh temp trees, including from an empty foreign cwd, compare outputs with the committed bytes, and assert the checkout bytes and `mtime_ns` stay unchanged. This is the original promised test-owner edit.
- **R92 (nit, optional).** `scripts/run_local.py::_default_workers` and `_start` start CPU-count-based workers with each worker inheriting PyTorch's default CPU threading. On this four-CPU host the default is three workers, and PyTorch reports four intra-op threads per worker before the trainer is counted. Measure local worker scaling in M10c as flagged in STATUS. If oversubscription reduces throughput, bound the worker thread count and keep the trainer's policy independent.

`_dev/DECISIONS.md` is absent. I verified the PyTorch and NumPy calls with the offline lookup script under the project virtualenv. The documented editable-install environment resolves both script entry points.

Independent run of the requested pytest and Node command exited 0. Pytest reported 405 passed and 1 skipped in 212.37 s. Node reported 5 passing test files. Recommendation is CHANGES on R86–R91.
