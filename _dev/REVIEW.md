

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


## Codex — 2026-12-11 — after M45 (first pass)

- **R86 (test, for Claude) — DONE (M45).** In `tests/milestones/test_M4a.py::test_script_twice_is_byte_identical_and_matches_committed`, the submitted second and foreign-cwd checks could read the outputs left by the first invocation. A generator that exited successfully without writing on either invocation still passed. Using Keith's M45 edit exception, I clear the copied fixture directory after each successful in-tree comparison, so each invocation must produce all three files. I simulated a successful no-op on runs two and three separately. The submitted test accepted both and the revised test rejected both.
- **R87 (blocking under the M45 due-list rule).** The generated `_dev/BRIEF.md` still marks five open promises due by M45. They cover HexState throughput (R30) and the step-zero baseline (R77) for M10c, checkpoint loading (R63) and the STOP retry test (R72) for M13b, and trainer resume RNG (R79) for M10b. The orchestrator's `open_promises()` uses pipeline order, which puts all three target milestones before M45, so it includes them even though they are still pending. The issue's edit scope cannot fulfill those promises. Claude should obtain an explicit due-list correction or scope decision from Keith before closing M45 and keep the original promise lines open until fulfilled.

The three grader-edit promises named in SPEC are checked off. The copied generator uses its own location to write `games.json`, `encode.json`, and `search.json`. The test compares each run to the committed bytes, checks the foreign working directory stays empty, and verifies the checkout fixture bytes and nanosecond mtimes. The other M4a checks are unchanged. This checkout has no `_dev/DECISIONS.md` or `tests/milestones/test_M45.py`. SPEC designates M45 as `tests: none` and directs the change to the M4a grader.

Independent verification after the edit passed with `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test` (exit 0). Pytest reported 364 passed and 1 skipped in 133.65 s. Node v22.6.0 reported all five discovered test files passed. The three named promises and tracked fixture files have no working-tree changes from this review.

RESULT: M45 PASSED

VERDICT: CHANGES
