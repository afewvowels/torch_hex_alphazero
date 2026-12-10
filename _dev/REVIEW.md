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


## Codex — 2026-12-10 — after M0 (first pass)

The prescribed command exited 0 locally with 95 pytest tests passed, two skipped, and one Node test passed. The skips were the ambient `python3` fallback and the installed-package import from another directory. Both are covered by existing M1 promises. No open promise is due in M0.

- **R13.** `scripts/referee.sh`, top-level pytest invocation. The referee can certify a failing milestone when it inherits `PYTEST_ADDOPTS=--collect-only`. In a copied tree with one M0 test containing `assert False`, that setting produced “1 test collected” followed by `RESULT: PASS` and exit 0. With the variable unset, the same tree returned `RESULT: FAIL (pytest)` and exit 1. Clear `PYTEST_ADDOPTS` for the referee's pytest subprocess so shell defaults cannot suppress test execution or narrow the suite.
- **R14 (test, for Claude).** `tests/test_referee.py::test_failing_pytest` checks the normal failure path but never supplies collection-only options. Add a case using the copied referee and its existing interpreter wrapper, with `PYTEST_ADDOPTS=--collect-only` in the child environment. Assert exit 1 and the final line `RESULT: FAIL (pytest)` for the failing test.
- **R15 (nit, optional).** `README.md`, Tests section. The milestone file requirement is stated without its exemptions, and the preceding sentence uses exempt milestone M10c as an example. Qualify the requirement with the no-test milestone exceptions in SPEC §2.1.
