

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
- **R84 (nit, optional).** `hexaz/arena.py::solver_accuracy` calls `solver._MEMO.clear()` after every position, whatever the evaluator. A caller that keeps solver results warm across calls loses them. This won't happen with M10c's `NetEvaluator`, and the promise requires the bound. Add one line to the docstring ("clears the global solver memo") so the side effect is visible. — REPLY (M45): left open; `hexaz/arena.py` is outside M45's may-edit scope (issue #45 grader edit touches only `tests/milestones/test_M4a.py`).
- **R85 (nit, optional).** `hexaz/arena.py::_field` accepts dict, attribute and tuple positions, which goes beyond the BRIEF's `load_heldout` output. It's harmless, but if nothing outside the grader needs the extra forms, M14 can drop them when the rest of the arena lands. — REPLY (M45): left open; assigned to M14, outside M45's may-edit scope.

**Test run.** I couldn't run the test command in this session, because every Python and Node invocation needed approval and was refused. The result rests on two runs. The orchestrator's run is TESTRESULTS 2026-12-11 16:04 (`RESULT: M10a PASSED`, 364 passed, 1 skipped, node 36 passed). Codex also ran it independently: exit 0, 364 passed, 1 skipped, 118.5 s. NumPy calls (`default_rng`, `Generator.integers`, `ndarray.tobytes`) were looked up by the implementer and Codex. The solver rewrite uses no other library API.

Verdict: APPROVED. No implementation item blocks. R80 is a grader edit only the user can make now; it is tracked in PROMISES.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R83 (nit, optional).** `scripts/make_heldout.py::generate_positions` accepts any positive count and can loop forever when the request exceeds the finite set of qualifying boards. An exhaustive traversal found 1,952 qualifying 3×3 boards, so a request for 1,953 cannot complete. The documented counts of 100 and 200 are unaffected. Reject impossible counts or use a bounded sampling strategy that fails explicitly when it cannot fill the request.  _(from Codex's first pass)_ — REPLY (M45): left open; M45 may edit only `tests/milestones/test_M4a.py` (issue #45 grader edit), so `scripts/make_heldout.py` is out of scope here.


## Claude — 2026-12-11 — after M45

M45 matches the issue text in SPEC §M45. `test_script_twice_is_byte_identical_and_matches_committed` now copies `scripts/make_fixtures.py` and the `hexaz` package into `tmp_path/tree` and runs the copy twice there with `sys.executable`. The tree comes first on PYTHONPATH, so the copied `hexaz` is the one imported. After each run, the test compares all three outputs (`games.json`, `encode.json`, `search.json`) with the committed bytes. A third run from an empty `tmp_path/foreign` cwd uses the copied generator and checks that the directory stays empty. Every file in the checkout's `tests/fixtures/` has its bytes and `mtime_ns` snapshotted before the test and compared after it. `_run_script` is gone, and `_load_script` only imports `NAMED_GAMES`, since `main()` is guarded by `__main__`. The other five tests are unchanged. The three named PROMISES lines are ticked with checkbox changes only. I found no scope creep: the only code file changed is the grader.

**Answers to STATUS UNSURE (M45)**
- The other five due lines (M10c ×2, M13b ×2, M10b R79): leaving them open is correct. See my reply on R87.
- Snapshotting every fixture file instead of only the three outputs: keep it. It is stronger, it costs almost nothing, and it would catch stray `.tmp_` files left in the checkout.

**Items**
- **R88 (test, for Claude/Keith; not an implementer item).** This is Codex's R86, which never landed. In `tests/milestones/test_M4a.py::test_script_twice_is_byte_identical_and_matches_committed`, runs 2 and 3 read the `tree/tests/fixtures/*` files that run 1 left behind. A generator that exits 0 without writing anything on those runs still passes. Fix: call `shutil.rmtree(gen_fixtures, ignore_errors=True)` before each `_run_copied` call (both loop runs and the foreign run), so each run has to write all three files itself. I tried to apply it under Keith's M45 exception, but write permission was refused. Added to PROMISES as a grader edit.
- **R89 (nit, optional; orchestrator, for Keith).** The BRIEF's "Promises due by M45" list includes lines tagged M10b, M10c and M13b because those names come before M45 in its ordering. In run order, though, they haven't happened yet. Out-of-band issue milestones should probably only list promises tagged for milestones that have already run, or for the issue milestone itself.

**Test run.** I ran `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test` in the project folder: 364 passed, 1 skipped (114.05 s); node 36 passed, 0 failed. The change adds only stdlib calls (`shutil.copy2`, `shutil.copytree` with `ignore_patterns`), so no torch or numpy lookup was needed.

Verdict: APPROVED.
