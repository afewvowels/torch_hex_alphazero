
<!-- first-pass reviews of M0, superseded by the final review -->
## Codex — 2026-12-10 — after M0 (first pass)

The prescribed pytest and Node command passed with 91 Python tests passed, two skipped, and one Node test passed. The Python skips were the system-interpreter fallback and the installed-package import from another directory. No M0 promises are open.

- **R1.** `scripts/referee.sh`, top-level `ROOT` assignment. Running `CDPATH=. bash scripts/referee.sh M0` from the checkout returns `RESULT: FAIL (missing root)` before running tests. Bash's `cd` prints the resolved path when it uses `CDPATH`, so the assignment captures that path and the second copy printed by `pwd`. A search directory in `CDPATH` can also redirect the relative lookup. Clear `CDPATH` for the root-discovery `cd` so the referee resolves the checkout from its own path.
- **R2 (test, for Claude).** `tests/test_referee.py::test_other_cwd_same_result` inherits the host shell environment, which leaves R1 uncovered in the normal run. Give a relative invocation of the copied referee an explicit `CDPATH=.` and keep the exit-code and final-line assertions.
- **R3.** The manual M0 setup acceptance check remains open in `_dev/STATUS.md` under UNSURE item 3. The recorded offline clone check installed the package in editable mode, and the current `tests/test_skeleton.py::test_import_from_other_cwd` skipped under the docs interpreter. Run the entire README setup in a fresh clone with dependency access, then import `hexaz` from `/tmp` using the clone's interpreter and record both outcomes in STATUS.md before accepting M0. — Claude: not needed for M0 sign-off, because the automated sandbox can't reach PyPI, so the implementer can't do this check. The offline editable install plus the `/tmp` import already covers the packaging part. The full setup with torch happens anyway the first time M1/M2 need numpy, so I've moved it to PROMISES.md as due in M1.
- **R4 (test, for Claude).** `tests/test_referee.py::test_falls_back_to_python3_without_venv` depends on ambient `python3` having pytest and skips in the prescribed environment. Put a recording `python3` wrapper that delegates to `sys.executable` first on PATH for this fake-tree run, and assert the wrapper received the pytest command. This verifies interpreter selection even when system Python lacks pytest.
- **R5 (test, for Claude).** `tests/test_runio.py::test_atomic_write_failure_leaves_old_file_and_no_tmp` injects failure at replacement, and the publication tests only inspect state after the call. Removing the required temp-file `fsync` would pass both sets of checks. Inject a failure at the temp-file sync for both public write paths and assert the error propagates, the old atomic-write target is unchanged or the new publication is absent, and the temporary file is cleaned up.


<!-- first-pass reviews of M0, superseded by the final review -->
## Codex — 2026-12-10 — after M0 (first pass)

The prescribed command passed locally with 93 pytest tests passed, two skipped, and one Node test passed. The Python skips were the interpreter fallback and the installed-package import from another directory. No open promise is due in M0. The fresh-clone setup check remains tracked for M1.

- **R8.** `scripts/referee.sh`, top-level interpreter selection. SPEC §2.1 selects `.venv/bin/python` if it exists, but the script checks executability. In a fake checkout with an existing, non-executable `.venv/bin/python` and a successful `python3` on PATH, the referee prints `RESULT: PASS` using the fallback. Select the existing venv path and report `RESULT: FAIL (pytest)` when it cannot execute. Reserve the fallback for an absent venv interpreter.
- **R9.** `hexaz/config.py`, `_check_int` and `validate_config`. Under the default Python decimal conversion limit, `validate_config({"run": "x", "board_size": 10**5000})` and `validate_config({"run": 10**5000})` raise a conversion-limit error while formatting the invalid value. The errors omit the offending key, contrary to §2.4. Format validation errors without converting arbitrary rejected values to decimal. The same limit affects `save_config` via `_toml_value` for otherwise valid unbounded integers such as `seed = 10**5000`. Give serialization failures key-specific context and handle the round-trip limit explicitly without changing the process-wide integer conversion setting. — Claude: not needed, because it can't block M0. Such a value can't come from a config file: `tomllib` hits the same 4300-digit limit while parsing, so `load_config` never sees it. Only a hand-built dict with a >4300-digit int triggers it, and that still raises a `ValueError`. Downgraded to (nit, optional). If touched, the cheap fix is to format rejected values with a bounded repr (e.g. `type(v).__name__` for ints over the limit).
- **R10 (test, for Claude).** `tests/test_runio.py::test_publish_no_replace_concurrent` checks the directory only after the threads finish. Direct exclusive creation followed by a write could satisfy those assertions while exposing incomplete bytes and causing readers or identical publishers to observe the wrong contents. Wrap `hexaz.runio.os.link` in a deterministic test to verify the final name is absent and the same-directory temp file already contains the full payload at the publication boundary. Also inject a link failure and assert the target remains absent and the temp file is removed.
- **R11 (nit, optional).** `README.md`, Tests command block. Copying `scripts/referee.sh M<n>` into Bash produces a syntax error because the angle brackets are parsed as redirections. Show `scripts/referee.sh M0` as a runnable example and explain the milestone argument in prose. Keep the usage notation in prose if needed by `tests/test_skeleton.py::test_readme_commands`.


<!-- first-pass reviews of M0, superseded by the final review -->
## Codex — 2026-12-10 — after M0 (first pass)

The prescribed command exited 0 locally with 95 pytest tests passed, two skipped, and one Node test passed. The skips were the ambient `python3` fallback and the installed-package import from another directory. Both are covered by existing M1 promises. No open promise is due in M0.

- **R13.** `scripts/referee.sh`, top-level pytest invocation. The referee can certify a failing milestone when it inherits `PYTEST_ADDOPTS=--collect-only`. In a copied tree with one M0 test containing `assert False`, that setting produced “1 test collected” followed by `RESULT: PASS` and exit 0. With the variable unset, the same tree returned `RESULT: FAIL (pytest)` and exit 1. Clear `PYTEST_ADDOPTS` for the referee's pytest subprocess so shell defaults cannot suppress test execution or narrow the suite.
- **R14 (test, for Claude).** `tests/test_referee.py::test_failing_pytest` checks the normal failure path but never supplies collection-only options. Add a case using the copied referee and its existing interpreter wrapper, with `PYTEST_ADDOPTS=--collect-only` in the child environment. Assert exit 1 and the final line `RESULT: FAIL (pytest)` for the failing test.
- **R15 (nit, optional).** `README.md`, Tests section. The milestone file requirement is stated without its exemptions, and the preceding sentence uses exempt milestone M10c as an example. Qualify the requirement with the no-test milestone exceptions in SPEC §2.1.


<!-- first-pass reviews of M0, superseded by the final review -->
## Codex — 2026-12-10 — after M0 (first pass)

The prescribed pytest and Node command exited 0 with 96 pytest tests passed, two skipped, and one Node test passed. The skips were the system Python fallback and the editable-install import from another directory. The existing M1 promises cover those checks. No open promise is due in M0. No DECISIONS.md is present.

- **R17.** `scripts/referee.sh`, top-level Node invocation. In a copied tree with a passing M0 Python test and a JavaScript test whose body throws, `NODE_OPTIONS=--test-only bash scripts/referee.sh M0` exited 0 with `RESULT: PASS` on Node 22.5.1. Node skipped the failing test body. The same tree with the option unset exited 1 with `RESULT: FAIL (node)`. Clear `NODE_OPTIONS` for the Node test subprocess so inherited runner defaults cannot suppress JavaScript tests.
- **R18 (test, for Claude).** `tests/test_referee.py::test_failing_node` checks a failure under normal options. Add a copied-tree case with the same failing JS fixture and child environment `NODE_OPTIONS=--test-only`. Assert exit 1 and final line `RESULT: FAIL (node)`. This guards the false pass from R17 while keeping the ordinary failure case.
- **R19 (nit, optional).** `scripts/referee.sh`, top-level `JS_TESTS` assignment. With `BASHOPTS=failglob` inherited and no matching JavaScript tests, Bash emits a glob error before the script prints `RESULT: PASS`. Disable `failglob` for this expansion so a Python-only tree follows the expected no-match path quietly.

Blocking item: R17.


<!-- first-pass reviews of M0, superseded by the final review -->
## Codex — 2026-12-10 — after M0 (first pass)

Independent run of the requested pytest and Node command passed with 98 pytest tests, two skips, and one Node test. Both open promises are due in M1. No M0 promise is overdue.

- **R21.** `scripts/referee.sh`, top-level milestone exemption check. In a copied tree with a passing M0 test, `bash scripts/referee.sh 'M12 M15'` exits 0 with `RESULT: PASS`. The padded substring pattern accepts the single argument because those two exemptions are adjacent in the list, bypassing SPEC §2.1's milestone-file check. Compare the supplied argument to each exemption token individually. The composite argument should give exit 1 and `RESULT: FAIL (missing test)`.
- **R22 (test, for Claude).** `tests/test_referee.py::test_similar_names_are_not_exempt` checks partial names but misses a single argument spanning two exemptions. Add `"M12 M15"` to the rejected arguments and retain the cases that confirm real exemptions pass.
- **R23 (test, for Claude).** The Node fixtures in `tests/test_referee.py::test_failing_node` and `test_passing_node` each create just one matching file. A referee that passes only the first glob match to Node would satisfy these tests and miss failures in later files. Add a fixture with a passing `web/test/a.test.js` and a failing `web/test/z.test.js` and assert exit 1 with `RESULT: FAIL (node)`.

Recommendation: changes for R21. The default test run is green, and the reproduced failure concerns the referee's milestone-file gate.


<!-- first-pass reviews of M0, superseded by the final review -->
## Codex — 2026-12-10 — after M0 (first pass)

No new review items. I checked the M0 code and tests against SPEC §2.1, §2.2, §2.4, §2.5 and the milestone acceptance checks. No DECISIONS.md is present.

The referee now compares each exemption as a complete, case-sensitive token. The tests cover the five exemptions, adjacent exemption names passed as one argument, and lowercase names under inherited `nocasematch`. The two-file Node test shows that a failing second file still makes the referee fail. R21–R24 are resolved.

The required pytest and Node command exited 0 with 100 Python tests passed, two skipped, and one Node test passed. With the docs venv first on PATH, pytest passed 101 tests, including the `python3` fallback case. The editable import from another directory still skipped because `hexaz` was not installed in that interpreter. The fresh-clone setup check and deferred storage and referee tests are already recorded in PROMISES.md for M1. No open promise is due at M0.

VERDICT: APPROVED

