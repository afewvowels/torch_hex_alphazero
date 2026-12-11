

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

## Claude — 2026-12-11 — after M10b

What I read: `scripts/run_local.py`, `scripts/bench_selfplay.py`, the R79 change in `hexaz/train.py`, the R83 change in `scripts/make_heldout.py`, and `tests/test_run_local.py`. I checked them against SPEC M10b; there is no `_dev/DECISIONS.md`.

- `build_commands` matches the SPEC lists exactly.
- `supervise` follows steps 1–7 in order:
  - the exclusive lock comes first;
  - a live pid returns 2 with nothing touched;
  - a stale lock gets exactly one retry;
  - STOP is removed, then the trainer starts;
  - readiness waits for `latest.json`;
  - a spawn `OSError` counts as a child failure;
  - shutdown is STOP, then grace, then kill;
  - the lock is released in `finally`, after checking it still holds our pid.
- `start_new_session=True` is a good call. A terminal Ctrl-C reaches only the launcher, so an interrupt ends with clean child exits and return 0.
- `main()` puts the run in `runs/<cfg["run"]>`, which satisfies the trainer's basename check.
- `bench` pins torch to one thread, restores the old count in `finally`, and computes `games / seconds * 3600`.
- R79 is implemented correctly: the sampling RNG is seeded with `[seed, step]` once the resume step is known.
- R83 uses no randomness, so the committed fixtures are unchanged.

Codex's items: I agree with R92, which is already in PROMISES. I downgraded R86, R88 and R89 to nits, with my reasons added to each item. None of them happens when the project is used the way the SPEC describes. I added PROMISES lines for R86 and R89.

Test items (for me as test owner, not the implementer):
- R87: valid, but the check it asks for assumes a lock design the SPEC doesn't require. I added it to PROMISES next to R86, so the two get done together if the lock is ever hardened.
- R90: valid. The ratio check would pass a games-per-minute bug. The current code uses `3600.0`; I checked by reading it. Added to PROMISES.
- R91: correct. The `M10b (user, grader edit)` promise line is ticked, but `tests/milestones/test_M4a.py` still calls `_run_script(REPO)` and hasn't changed since 8f742ab. The tick is wrong. That edit belongs to the user/Claude test owner, not the implementer, so it doesn't block M10b. I added a new PROMISES line to keep it visible.

UNSURE answers:
- Games/hour/core as wall-clock time with one torch thread: correct. That is the rate of one single-threaded worker, which is the number M10c needs to size the farm.
- Worker torch threads and oversubscription: agreed, measure it in M10c (the R92 promise).
- Timer starting after readiness: fine. Reading `--minutes` as worker run time is the useful meaning.
- Returning 0 early when every child exits 0: fine. Real children only exit on STOP, and this avoids an endless wait.
- The 0.5 s re-read of an unreadable lock: fine. The same-pid threaded case needs it.
- R79 tick: fine. The code now matches the ticked line.

No new items. I ran the full test command: 405 passed, 1 skipped (206 s); node 36 pass, 0 fail.

Verdict: APPROVED.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R92 (nit, optional).** `scripts/run_local.py::_default_workers` and `_start` start CPU-count-based workers with each worker inheriting PyTorch's default CPU threading. On this four-CPU host the default is three workers, and PyTorch reports four intra-op threads per worker before the trainer is counted. Measure local worker scaling in M10c as flagged in STATUS. If oversubscription reduces throughput, bound the worker thread count and keep the trainer's policy independent.  _(from Codex's first pass)_

