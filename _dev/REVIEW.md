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

