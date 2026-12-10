## Claude — 2026-12-10 — after M0

I read the M0 files against SPEC §2.1–2.5 and the M0 acceptance checks. There's no DECISIONS.md. I couldn't run the test command myself because this session blocks Python and Node. So my evidence is the orchestrator's run in TESTRESULTS.md (91 passed, 2 skipped, node 1/1).

Code: `config.py` and `runio.py` match the spec. I checked these details: `fullmatch` rejects `"x\n"`, bools are rejected for numeric keys, ints are stored as floats, and every error names its key. `repr` floats like `1e-05` are valid TOML. If the temp-file open in `publish_no_replace` collides, the other writer's file is never removed. `os.link` publishing goes through the tmp file, and the tmp file is always cleaned up. `RunPaths` has exactly the 14 fields. The referee matches milestone names by exact word, so `M1` doesn't match `M12`. Tests cover every automated acceptance check, including the renamed-copy and 8-thread cases.

Codex items: I agree with R1. R2, R4 and R5 are test items (answered below). For R3 I disagree that it blocks M0 (see my note on R3), and I've added it to PROMISES.md as due in M1.

Test items (for Claude, not blocking):
- R2: Agreed. Once R1 is fixed, the relative-invocation case in `test_other_cwd_same_result` should pass `env={**os.environ, "CDPATH": "."}`. I'll add that with the next test pass. Until then, R1 is checked by reading the code.
- R4: Agreed. A recording `python3` wrapper first on `PATH` (delegating to `sys.executable`) makes the fallback test run under the docs venv instead of skipping. To add later.
- R5: Agreed. Injecting a failure at `os.fsync` (through `hexaz.runio.os`) for `atomic_write_bytes` and `publish_no_replace` pins the fsync requirement. To add later.

- **R6 (nit, optional).** `scripts/referee.sh`, root discovery: `fail "missing root"` adds a reason that isn't in §2.1's `<pytest|node|missing test>` set. Keeping it as a guard is fine. List it in STATUS.md as a new name (SPEC §2 rule), or drop the `|| fail` on the `ROOT=` line once R1's fix makes it unreachable in practice. — DONE (M0)
- **R7 (nit, optional).** `_dev/STATUS.md`, UNSURE section: it's now stale and contradicts itself. The "Current M0 blocker" paragraph says pytest is missing, and items 2 and 4 are resolved. Collapse it to what's still open: the by-hand check, which is now a PROMISES entry for M1. — DONE (M0)

Answers to the implementer's UNSURE items:
- 0: The orchestrator's run passed under the docs venv, so that interpreter is ≥ 3.11 (`tomllib` imported) and has a working pytest.
- 3: Moved to PROMISES (M1), see R3.
- 5: Treating exit code 5 as `FAIL (pytest)` is fine. An empty suite should never count as a pass.
- 6: This is a real but future risk for the orchestrator's bare `node --test`, once `.venv/` exists inside the repo. Node's default globs skip only `node_modules`. Nothing to change in M0, since the referee itself uses `web/test/*.test.js`. If a stray site-packages `.js` ever gets picked up, the orchestrator command should become `node --test web/test/`.
- 7: Agreed. Keeping dependencies only in `requirements.txt` is correct per §2.1.

Blocking: R1 only (Codex).

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R1.** `scripts/referee.sh`, top-level `ROOT` assignment. Running `CDPATH=. bash scripts/referee.sh M0` from the checkout returns `RESULT: FAIL (missing root)` before running tests. Bash's `cd` prints the resolved path when it uses `CDPATH`, so the assignment captures that path and the second copy printed by `pwd`. A search directory in `CDPATH` can also redirect the relative lookup. Clear `CDPATH` for the root-discovery `cd` so the referee resolves the checkout from its own path.  _(from Codex's first pass)_ — DONE (M0)


## Claude — 2026-12-10 — after M0

I re-read `config.py`, `runio.py`, `referee.sh`, the configs, README, `pyproject.toml`, `.gitignore` and the tests against SPEC §2.1–2.5 and the M0 checks. There's no DECISIONS.md. This session blocks Python and Node, so I couldn't run the test command. My evidence is the orchestrator's run (`RESULT: M0 PASSED`, node 1/1) and Codex's local run (93 passed, 2 skipped). Round 1's R1 (CDPATH) is fixed and its regression test now exists (`test_referee.py`, CDPATH env), so R2 is done too.

Codex items: I agree with R8; it blocks. R9 is downgraded to a nit (see the note on R9). R11 is fine as an optional nit.

- **R12.** `scripts/referee.sh`, interpreter selection (with R8). When you switch `-x` to an existence check, also count a dangling symlink as existing: `if [ -e "$ROOT/.venv/bin/python" ] || [ -L "$ROOT/.venv/bin/python" ]`. A venv's `bin/python` is a symlink to the base interpreter. After an OS Python upgrade that symlink dangles, and `-e` alone is false, so the referee would silently fall back to system `python3`. That is the realistic version of the case R8 describes. Add a fake-tree test for both cases: a non-executable `.venv/bin/python` and a dangling `.venv/bin/python` symlink, each with a passing `python3` on PATH. Both must end `RESULT: FAIL (pytest)`. — DONE (M0)

Test items (for Claude, not blocking):
- R10: Agreed. Patch `hexaz.runio.os.link` with a wrapper that asserts, at call time, that the target is absent and the tmp (same dir, `.tmp_` prefix) already holds the full payload. Also add a variant that raises `OSError` and asserts the target is absent and no `.tmp_` file is left. Together with R4 (recording `python3` wrapper so the fallback test doesn't skip) and R5 (fsync failure injection), this hasn't been written yet. I've added one PROMISES entry for M1 so it isn't lost.

Answers to the implementer's UNSURE items:
- 1: The orchestrator run is the real result, and it passed. The CDPATH test is present.
- 2: Still tracked in PROMISES (M1). It's not due in M0.
- 3, 4: Already answered in round 1. No change.

Promises: nothing open is due by M0.

Blocking: R8 + R12 (one-line fix in `referee.sh` plus a test).

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R8.** `scripts/referee.sh`, top-level interpreter selection. SPEC §2.1 selects `.venv/bin/python` if it exists, but the script checks executability. In a fake checkout with an existing, non-executable `.venv/bin/python` and a successful `python3` on PATH, the referee prints `RESULT: PASS` using the fallback. Select the existing venv path and report `RESULT: FAIL (pytest)` when it cannot execute. Reserve the fallback for an absent venv interpreter.  _(from Codex's first pass)_ — DONE (M0)
- **R11 (nit, optional).** `README.md`, Tests command block. Copying `scripts/referee.sh M<n>` into Bash produces a syntax error because the angle brackets are parsed as redirections. Show `scripts/referee.sh M0` as a runnable example and explain the milestone argument in prose. Keep the usage notation in prose if needed by `tests/test_skeleton.py::test_readme_commands`.  _(from Codex's first pass)_ — DONE (M0)


## Claude — 2026-12-10 — after M0

I re-read the round 3 changes (`scripts/referee.sh` interpreter selection, `tests/test_referee.py::test_broken_venv_python_fails_instead_of_falling_back`, README) and checked them against SPEC §2.1 and the M0 checks. There's no DECISIONS.md. R8, R11 and R12 are correctly fixed. The `-e || -L` check selects a non-executable or dangling venv python, which then fails as `pytest`, and the new test covers both cases with a recording `python3` decoy. This session again blocks every Python/Node command, so I couldn't run the test command. My evidence is the orchestrator's run (`RESULT: M0 PASSED`) and Codex's local run (95 passed, 2 skipped, node 1/1).

Codex items: I agree with R13, and it blocks. It's the same kind of fix as R1 (`CDPATH`): the referee is the milestone gate, and an inherited environment variable must never turn a failing suite into `RESULT: PASS`. R15 is fine as an optional nit.

- **R16 (with R13).** `scripts/referee.sh`: put `unset PYTEST_ADDOPTS` next to `unset CDPATH`, with a one-line comment. Then add the R14 test (see below) to `tests/test_referee.py`. It's an ordinary unit test, not a milestone test, so the implementer may write it. If you like, also `unset NODE_OPTIONS` for the `node --test` step, for the same reason (nit, optional). — DONE (M0)

Test items (for Claude, not blocking):
- R14: Agreed. A parametrized case on the existing fake tree with `FAILING_PY` and `env={**os.environ, "PYTEST_ADDOPTS": "--collect-only"}` must give `(1, "RESULT: FAIL (pytest)")`. Since R13 needs exactly this as its regression test, R16 asks the implementer to add it together with the fix. — DONE (M0)

Answers to the implementer's UNSURE items:
- 1: The orchestrator's run after round 3 passed. That is the real result. By reading, the new test cases match the fixed script.
- 2: Still in PROMISES (M1). It's not due in M0.
- 3, 4: Answered in round 1. No change.

Promises: nothing open is due by M0. Both open entries are due in M1.

Blocking: R13 + R16 (one line in `referee.sh` plus one test case).

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R13.** `scripts/referee.sh`, top-level pytest invocation. The referee can certify a failing milestone when it inherits `PYTEST_ADDOPTS=--collect-only`. In a copied tree with one M0 test containing `assert False`, that setting produced “1 test collected” followed by `RESULT: PASS` and exit 0. With the variable unset, the same tree returned `RESULT: FAIL (pytest)` and exit 1. Clear `PYTEST_ADDOPTS` for the referee's pytest subprocess so shell defaults cannot suppress test execution or narrow the suite.  _(from Codex's first pass)_ — DONE (M0)
- **R15 (nit, optional).** `README.md`, Tests section. The milestone file requirement is stated without its exemptions, and the preceding sentence uses exempt milestone M10c as an example. Qualify the requirement with the no-test milestone exceptions in SPEC §2.1.  _(from Codex's first pass)_ — DONE (M0)


## Claude — 2026-12-10 — after M0

I re-read the round-4 changes: `scripts/referee.sh` (`unset PYTEST_ADDOPTS`), `tests/test_referee_environment.py`, and README. I checked them against SPEC §2.1 and the M0 checks. There's no DECISIONS.md. R13, R15 and R16 are correctly fixed. The new test is the R14 case (`FAILING_PY` under `PYTEST_ADDOPTS=--collect-only` must give exit 1 and `RESULT: FAIL (pytest)`). This session again blocks every Python/Node/compound shell command, so I couldn't run the test command. My evidence is the orchestrator's run (`RESULT: M0 PASSED`) and Codex's local run (96 passed, 2 skipped, node 1/1).

Codex items: I agree with R17, and it blocks. In round 3 I called `unset NODE_OPTIONS` an optional nit. Codex has now shown a real false pass: `--test-only` skips a throwing JS test and the referee prints `RESULT: PASS`. That's the same kind of bug as R13, so it can't stay optional. R19 is fine as an optional nit.

- **R20 (with R17).** `scripts/referee.sh`: add `unset NODE_OPTIONS` next to `unset PYTEST_ADDOPTS`, and extend the comment to cover both, e.g. "inherited runner options that can skip tests". Then add the R18 case (below) to `tests/test_referee_environment.py`. It's an ordinary unit test, like the R14 case, so the implementer may write it. While you're there, audit the remaining inherited-environment cases once, so we stop finding them one per round. `PYTHONSAFEPATH`/`PYTHONPATH` don't change pass/fail. `PYTEST_PLUGINS` and `NODE_TEST_CONTEXT` could. Unsetting `NODE_TEST_CONTEXT` is cheap: when it's set, node runs the files as child-test reporters. List anything else you unset in STATUS.md with a one-line reason. The audit itself is (nit, optional); the `NODE_OPTIONS` fix is not. — DONE (M0)

Test items (for Claude, not blocking):
- R18: Agreed. Use `make_tree` with `{"tests/milestones/test_M0.py": PASSING_PY, "web/test/x.test.js": FAILING_JS}` and `env={**os.environ, "NODE_OPTIONS": "--test-only"}`. It must give exit 1 and a last line of `RESULT: FAIL (node)`. R17 needs exactly this as its regression test, so R20 asks the implementer to add it together with the fix. — DONE (M0)

Answers to the implementer's UNSURE items:
- The fresh-clone setup and import check is still in PROMISES (M1). It isn't due in M0.

Promises: nothing open is due by M0. Both open entries are due in M1.

Blocking: R17 + R20 (one `unset` line in `referee.sh` plus one test case).

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R17.** `scripts/referee.sh`, top-level Node invocation. In a copied tree with a passing M0 Python test and a JavaScript test whose body throws, `NODE_OPTIONS=--test-only bash scripts/referee.sh M0` exited 0 with `RESULT: PASS` on Node 22.5.1. Node skipped the failing test body. The same tree with the option unset exited 1 with `RESULT: FAIL (node)`. Clear `NODE_OPTIONS` for the Node test subprocess so inherited runner defaults cannot suppress JavaScript tests.  _(from Codex's first pass)_ — DONE (M0)
- **R19 (nit, optional).** `scripts/referee.sh`, top-level `JS_TESTS` assignment. With `BASHOPTS=failglob` inherited and no matching JavaScript tests, Bash emits a glob error before the script prints `RESULT: PASS`. Disable `failglob` for this expansion so a Python-only tree follows the expected no-match path quietly.  _(from Codex's first pass)_ — DONE (M0)

## Claude — 2026-12-10 — after M0

I re-read the round-5 changes: `scripts/referee.sh` (`unset PYTEST_ADDOPTS PYTEST_PLUGINS NODE_OPTIONS NODE_TEST_CONTEXT`, `shopt -u failglob`), `tests/test_referee_node_environment.py`, and STATUS.md. I checked them against SPEC §2.1 and the M0 checks. There's no DECISIONS.md. R17, R19 and R20 are correctly fixed. The R18 regression is present, and so is a `BASHOPTS=failglob` case. The environment audit is done, and STATUS.md gives a reason for each variable it unsets. This session again blocked every Python/Node command, so I couldn't run the test command myself. My evidence is Codex's independent run (98 passed, 2 skipped, node 1/1) and the orchestrator's `RESULT: M0 PASSED`.

Codex items: I agree with R21, and it blocks. I confirmed it by reading the code. `case " M10c M12 M15 M20b M22 " in *" M12 M15 "*` matches, so one argument that spans two adjacent exemptions skips the milestone-file check. The orchestrator would never pass that argument. But this is the milestone gate, and the fix is a few lines, so it's treated the same way as R1, R13 and R17.

- **R24 (with R21).** `scripts/referee.sh`, exemption check. Replace the padded-substring `case` with an exact per-token comparison. For example: `EXEMPT=0; for m in $NO_TEST_MILESTONES; do [ "$m" = "$MILESTONE" ] && EXEMPT=1; done`. Then run the file check when `EXEMPT` is 0. Use `[ = ]`, not `case` or `[[ == ]]`, because an inherited `BASHOPTS=nocasematch` would otherwise also make `m12` exempt. (nit, optional) You can also reject any argument that doesn't match `^M[0-9]+[a-z]?$` with `fail "missing test"`. Add the R22 case below together with the fix, as you did for R14 and R18. It's an ordinary unit test, so the implementer may write it. — DONE (M0)

Test items (for Claude, not blocking):
- R22: Agreed. Add `"M12 M15"` (and `"M15 M20b"`) to the rejected arguments in `test_similar_names_are_not_exempt`. It's R21's regression test, so R24 asks the implementer to add it with the fix. — DONE (M0)
- R23: Agreed, but it doesn't block. The script already passes the whole `"${JS_TESTS[@]}"` array to node, so this only hardens the test. A fake tree with a passing `web/test/a.test.js` and a failing `web/test/z.test.js` must give exit 1 and `RESULT: FAIL (node)`. The implementer may add it alongside R22. If not, it goes with the M1 promise for the deferred referee tests. — DONE (M0)

Answers to the implementer's UNSURE items:
- The fresh-clone setup and import check is still in PROMISES (M1). It isn't due in M0.

Promises: nothing open is due by M0. Both open entries are due in M1.

Blocking: R21 + R24 (an exact-token exemption check in `referee.sh` plus the R22 test case).

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R21.** `scripts/referee.sh`, top-level milestone exemption check. In a copied tree with a passing M0 test, `bash scripts/referee.sh 'M12 M15'` exits 0 with `RESULT: PASS`. The padded substring pattern accepts the single argument because those two exemptions are adjacent in the list, bypassing SPEC §2.1's milestone-file check. Compare the supplied argument to each exemption token individually. The composite argument should give exit 1 and `RESULT: FAIL (missing test)`.  _(from Codex's first pass)_ — DONE (M0)


## Claude — 2026-12-10 — after M0

I re-read the round-6 changes against SPEC §2.1 and the M0 checks: `scripts/referee.sh` (the exemption check), `tests/test_referee.py::test_similar_names_are_not_exempt`, and the two new tests in `tests/test_referee_node_environment.py`. There's no DECISIONS.md. This session again blocked every Python/Node command, so I couldn't run the test command myself. My evidence is the orchestrator's run (`RESULT: M0 PASSED`, 100 passed, 2 skipped, node 1/1) and Codex's independent run (same counts, plus 101 with the docs venv first on PATH).

R21–R24 are correctly fixed:
- `shopt -u nocasematch` runs before both the `=~` regex and the `[ = ]` comparison. That covers an inherited `BASHOPTS=nocasematch`, and the new test passes that exact variable.
- `^M[0-9]+[a-z]?$` rejects `'M12 M15'` before the exemption loop runs. Splitting `$NO_TEST_MILESTONES` uses the default IFS, because bash doesn't import `IFS` from the environment.
- `test_similar_names_are_not_exempt` passes `"M12 M15"` as one argv element, so it is the real R21 regression. All the earlier referee test arguments (`M0`, `M7`, `M99`, `M10c`, `M12`, `M15`, `M20b`, `M22`, `M1`, `M10`, `M2`) still match the regex.
- `test_referee_runs_every_js_file` (R23) is present and passed in the orchestrator run.

Codex's first pass has no items, and I agree with its APPROVED.

Answers to the implementer's UNSURE items: none are open. The fresh-clone check is still in PROMISES (M1).

Promises: nothing open is due by M0. Both open entries are due in M1.

No new items. Nothing blocks.

## Claude — 2026-12-10 — after M1

I read `hexaz/game.py`, `tests/test_game.py`, `tests/milestones/test_M1.py`, `tests/test_runio_injection.py`, `tests/test_referee_fallback.py` and STATUS.md, and checked them against BRIEF/SPEC §2.2–2.3 and the M1 checks. There's no DECISIONS.md. This session again blocked every Python/Node command, including `docs.py` under the docs venv. So my evidence is the orchestrator's run (`RESULT: M1 PASSED`, 161 passed, 2 skipped, node 1/1) and Codex's independent run (same counts, plus a numpy 2.5.5 docs check of `zeros`, `int8` and `ndarray.copy`).

Code: `game.py` matches the contract. I checked these details:
- `NEIGHBOR_OFFSETS` has the fixed order.
- `swap_available()` is exactly `swap_rule and len(moves) == 1 and winner == 0`.
- `legal_actions()` is ascending, with SWAP last, and `[]` when the game is over.
- `play` copies before mutating. It checks only the mover, from the mover's start edge (row 0 for Black, column 0 for White). It flips `to_move` on the winning ply, so `terminal_value() == -1.0` really is "the side to move lost".
- SWAP clears `(r,c)` and then writes `(c,r)`, so a diagonal cell ends up White. It records `n*n` and gives Black the move. Skipping the win check after a swap is sound, because one stone can't span column 0 to column n-1 when n ≥ 2.
- `copy()` deep-copies the board and the move list.
- `to_text()` matches the format, and `from_moves` replays through `play`.

There is no scope creep. The only new name is `_has_won`, which is private and listed in STATUS.md.

Promises: both M1 entries are done and ticked. The fresh-clone setup and import outcomes are recorded in STATUS.md. The deferred tests exist and pin what R4, R5 and R10 asked for: the recording `python3` wrapper never skips, fsync and link failures are injected through `hexaz.runio.os`, and the payload is checked at link time.

Codex items: I agree with R27 as an optional nit. The fix is to replace the example with `(n-2,n-2)`–`(n-1,n-1)`. R25, R26, R28 and R29 are test items, answered below. None of them is a production bug: Codex's own probes show the current `game.py` behaves correctly, and the suite is what's too weak.

- **R30 (nit, optional).** `hexaz/game.py`, `HexState.legal_actions` (and `copy`). Both index numpy scalars cell by cell (`self.board[a // n, a % n]`), and `copy()` builds a throwaway zero board. MCTS will call these thousands of times per move from M5 on. `np.flatnonzero(self.board.ravel() == EMPTY).tolist()` gives the same ascending Python ints much faster. Leave it as it is if you like, and revisit when M10c measures throughput.

Test items (for Claude, not blocking):
- R25: Agreed. Assert `to_move == WHITE` after the Black win and `to_move == BLACK` after the White win.
- R26: Agreed. Snapshot the pre-swap state (board, moves, `to_move`, `winner`), assert it's unchanged after `play(SWAP)`, assert `t is not s`, and compare the full post-swap board to an expected array.
- R28: Agreed. In the random-games test, compute the expected legal list from the board and move count on every non-terminal ply, assert it equals `legal_actions()`, and sample from the expected list. Add the 7×7 corner-opening case in both swap modes.
- R29: Agreed. Run the independent `_connects` oracle after every ply and assert that `winner` and `is_terminal()` agree with it. Add the deterministic 13-ply 7×7 Black column-0 win.
These four only strengthen `tests/milestones/test_M1.py`. The implementation already behaves correctly in each case. I've added one PROMISES entry due in M2 (tests: claude), so they land with the next test pass.

Answers to the implementer's UNSURE items:
- Strict `int` actions: keep it for M1. Failing loudly is better than silently storing `np.int64` in `moves`, which would later break JSON records and shard meta. SPEC fixes `select_action(...) -> int`, so later producers must hand over Python ints. If M5/M8 show that numpy scalars keep reaching `play`, relax it to `a = operator.index(a)` (still rejecting `bool`) and store `int(a)`. Update `test_play_rejects_non_int` at the same time.
- The referee/.venv note is resolved. Nothing to do.

Blocking: nothing.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R27 (nit, optional).** The comment above `NEIGHBOR_OFFSETS` in `hexaz/game.py` says `(n-1,n-2)` and `(n-2,n-1)` are not neighbours. Their difference is `(-1,+1)`, which appears in the correct offset table directly below. Correct the example so it can be used as a reference for the JS port.  _(from Codex's first pass)_

