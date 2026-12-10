# STATUS.md: torch_hex_alphazero (implementer's notes)

## Milestones
| Milestone | State | Notes |
|---|---|---|
| M0 Project skeleton, config, storage helpers, referee | complete, awaiting orchestrator run | Closed R21–R24. I couldn't run the tests in this session (see below). The last run that passed was round 5 (98 passed, 2 skipped, node 1/1). |
| M1 … M22 | not started | |

## M0 round 6, attempt 1 (2026-12-10): review items R21, R22, R23, R24
- **R21 + R24** `scripts/referee.sh`: the exemption check no longer uses a padded-substring `case`. It now
  (1) runs `shopt -u nocasematch`, (2) rejects any argument that doesn't match `^M[0-9]+[a-z]?$` with
  `fail "missing test"` (the optional part of R24), and (3) sets `EXEMPT=1` only when an exemption token is exactly equal
  to the argument under `[ "$m" = "$MILESTONE" ]`. The file check runs when `EXEMPT` is 0. With this change,
  `'M12 M15'`, `'M15 M20b'` and `m12` all end with `RESULT: FAIL (missing test)`.
- **R22** `tests/test_referee.py::test_similar_names_are_not_exempt`: added `"M12 M15"`, `"M15 M20b"` and `"m12"`.
- **R23** `tests/test_referee_node_environment.py::test_referee_runs_every_js_file`: a passing `a.test.js` plus a failing
  `z.test.js` must give exit 1 and `RESULT: FAIL (node)`.
- New `test_exemption_ignores_inherited_nocasematch` (same file): with `BASHOPTS=nocasematch`, `m12` and `M12 M15` must
  give `RESULT: FAIL (missing test)`.
- **I couldn't run anything in this session.** The test command, `pytest` alone, `node --test` and even `bash -n` all
  returned "This command requires approval". I checked by reading: every existing referee test argument (`M0`, `M7`,
  `M99`, `M10c`, `M12`, `M15`, `M20b`, `M22`, `M1`, `M10`, `M2`) matches the new regex, so the earlier cases behave as before.
  Bash doesn't import `IFS` from the environment, so the `for m in $NO_TEST_MILESTONES` split is safe.
- No promises are due for M0 (BRIEF.md lists none). Both open entries are due in M1. I deferred nothing new.

## M0 round 3, fix 1 (2026-12-10): review items R8, R11, R12
- **R8 + R12** `scripts/referee.sh`: the interpreter check is now
  `[ -e "$ROOT/.venv/bin/python" ] || [ -L "$ROOT/.venv/bin/python" ]`, not `-x`. An existing but non-executable
  venv python, or a dangling venv symlink, is now selected. Running it fails (exit 126/127), so the result is
  `RESULT: FAIL (pytest)`. The referee falls back to `python3` only when there's no venv python at all.
- New test `tests/test_referee.py::test_broken_venv_python_fails_instead_of_falling_back`, with cases `not_executable`
  and `dangling_symlink`. Each fake tree puts a working, recording `python3` wrapper (it execs `sys.executable`) first on
  `PATH`. The test asserts `(1, "RESULT: FAIL (pytest)")` and that the wrapper was never used. By reading, the old `-x`
  script used the fallback in both cases and printed `RESULT: PASS`.
- **R11** `README.md`: the code block is now the runnable `scripts/referee.sh M0`. The usage `scripts/referee.sh M<n>`
  moved into a prose sentence as inline code, so `test_skeleton.py::test_readme_commands` still finds it.
- I couldn't run anything again: the test command, `pytest` on one file, and even a `python3` heredoc all
  "require approval" in this session. Only file reads and edits worked.
- No promises are due for M0, and I deferred nothing new.

## M0 round 2, fix 1 (2026-12-10): review items R1, R6, R7
- **R1** `scripts/referee.sh`: `unset CDPATH` before root discovery (plus `cd --` / `dirname --`). With `CDPATH` set, bash's
  `cd` printed the path (so `ROOT` held two lines → `missing root`) or jumped to a `CDPATH` dir that also has `scripts/`.
  Unsetting it affects only the referee's own shell.
- New test `tests/test_referee.py::test_cdpath_does_not_break_root_discovery` (what R2 suggested): runs
  `bash scripts/referee.sh M0` inside the fake tree with `CDPATH=.` and with `CDPATH=<decoy dir>` (the decoy has `scripts/`
  and a failing test); both must end `RESULT: PASS`. By reading, the old script fails both (`missing root` / `missing test`).
- **R6**: kept the `missing root` guard and listed it as a new name (below).
- **R7**: collapsed the UNSURE section to what's still open.
- I couldn't run anything: the test command, `pytest` alone and even a plain `bash -c` all "require approval" here.
- No promises due for M0 (the only open one is due in M1); nothing new deferred.

## M0 round 2, attempt 1 (2026-12-10): no code changes, tests not run by me
- The orchestrator's test command changed to `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test`.
  That should fix the earlier `/usr/bin/python3: No module named pytest` failure.
- This session still blocked every command that runs Python or Node: the exact test command, `pytest -q` alone, and even
  `<docs venv>/bin/python --version` all returned "This command requires approval". Only `docs.py` and git ran.
  So **I have no test result of my own**. The orchestrator's re-run is the first real one.
- I re-read every M0 file against SPEC §2.1–2.5 and the M0 acceptance checks, with the docs-venv interpreter in mind:
  - `python -m pytest` from the repo root puts the root on `sys.path`, so `import hexaz` works without an editable install.
    `test_import_from_other_cwd` skips when hexaz isn't installed for that interpreter, and that is expected for the docs venv.
  - In `test_referee.py`, the fake trees' `.venv/bin/python` wrapper execs `sys.executable` (the docs venv, which has pytest).
    The `python3` fallback test skips because the system `python3` has no pytest.
  - Run from the repo root, `node --test` finds only `web/test/package.test.js`, the only JS file in the repo.
    It's ESM through `web/package.json`.
  - `scripts/referee.sh` is committed as mode 100755, so old UNSURE item 2 is resolved.
  - I found nothing to change, so the code is unchanged.
- No DECISIONS.md or REVIEW.md exists, and no promises are due. I deferred nothing.

## Changes per milestone

### M0 (escalation)

- Cleared inherited `NODE_OPTIONS` so `--test-only` cannot skip a failing JavaScript test (R17, R20).
- Cleared `NODE_TEST_CONTEXT` to keep Node in its normal top-level test-runner mode and `PYTEST_PLUGINS` to prevent inherited plugin imports from altering pytest collection or execution.
- Disabled `failglob` before expanding the JavaScript test paths so Python-only trees pass without a Bash glob diagnostic (R19).
- Added `tests/test_referee_node_environment.py` with the R18 regression and a Python-only case with inherited `failglob`. Both reproduced their respective issues before the fix.
- Ran `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test`. Pytest passed 98 tests and skipped 2 (the system Python fallback and editable-install checks). Node passed 1 test.
- No promises were due for M0 and no new work was deferred.

### M0 (escalation)

- Cleared inherited `PYTEST_ADDOPTS` in `scripts/referee.sh` so collection-only options cannot turn a failing suite into a pass (R13, R16).
- Added `tests/test_referee_environment.py` for R14. It reproduced exit 0 and `RESULT: PASS` before the fix and now verifies exit 1 and `RESULT: FAIL (pytest)`.
- Documented the referee's milestone test-file exemptions in `README.md` (R15).
- Ran `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test`. Pytest passed 96 tests and skipped 2 (the system Python fallback and editable-install checks). Node passed 1 test.
- No promises were due for M0. The existing M1 promises remain open.

### M0 (escalation, takeover)

- Fixed `hexaz/runio.py` so a failed exclusive temp-file open cannot delete another writer's file. Cleanup still removes a temp file this call opened if writing or syncing fails.
- Added `tests/test_runio_temp_collision.py` and ran the regression directly. `node --test` also passed (one test).
- Found no decision or review files and no promises due.

### M0 (escalation)

- Made `scripts/referee.sh` executable so the documented invocation works.
- Fixed float-key validation in `hexaz/config.py` to raise a key-naming `ValueError` for integers too large to convert to float. Added `tests/milestones/test_M0.py` to cover this case and satisfy the referee's M0 test-file check.
- Ran the new regression test directly and `node --test` separately. Both passed. In a fresh local clone, installed the project in editable mode using the cached setuptools wheel and imported `hexaz` from `/tmp`.
- No review or decision files were present, and no promises were due.

## M0 attempt 3 (2026-12-10): still blocked by the environment, no code changes
- TESTRESULTS.md shows the same failure for attempts 1 and 2: `/usr/bin/python3: No module named pytest`. No test ran,
  so there's no evidence of a code bug.
- This session had the same permission blocks. `python3 -m pytest -q`, `node --test`, `python3 -m pip install --user pytest`
  and even `python3 -m py_compile ...` all returned "This command requires approval". So I couldn't install pytest,
  run the tests, or syntax-check the code.
- I re-read `scripts/referee.sh` and `hexaz/config.py` against SPEC §2.1/§2.4 and found nothing to change.
  I still won't put a fake `pytest` module in the repo to get past the orchestrator's check.
- **The M0 result can't change until someone outside the repo acts.** Same options as attempt 2: install pytest for
  `/usr/bin/python3` (`sudo apt install python3-pytest`), or do the §2.1 venv setup and run the tests with
  `.venv/bin/python -m pytest -q && node --test`. The second option is needed from M1 on anyway, for numpy and torch.
  Then re-run M0. If tests fail at that point, those are real failures to fix in a new attempt.
- No promises were due (BRIEF.md lists none for M0), and I deferred nothing new.

## M0 attempt 2 (2026-12-10): blocked by the environment, not by the code
- The attempt 1 failure, `/usr/bin/python3: No module named pytest`, comes from the machine. The orchestrator runs
  `python3 -m pytest -q` with the system interpreter, and pytest isn't installed there. numpy isn't installed either:
  `docs.py py numpy` reports `NOT FOUND: numpy`. No change inside the repo can fix this. The only "fix" would be
  vendoring or faking a `pytest` module in the repo root, and I won't do that: it would game the referee.
- In this session I still can't run `python3 -m pytest -q`, `node --test`, `python3 -m pip ...`, or a venv setup.
  They all "require approval", and nobody is here to approve them. So I couldn't install pytest either.
- I re-read `hexaz/config.py`, `hexaz/runio.py`, `scripts/referee.sh` and `tests/test_*.py` against SPEC §2.1–2.5 and
  the M0 acceptance checks. I found nothing to change, so there are **no code changes in attempt 2**.
- **Needed from the user / orchestrator (one of these):**
  1. Install pytest for the system interpreter: `sudo apt install python3-pytest` or `python3 -m pip install --user pytest`.
     That's enough for M0, since M0 code and tests are stdlib-only.
  2. Better: do the SPEC §2.1 setup (`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e .`)
     and change the orchestrator's test command to `.venv/bin/python -m pytest -q && node --test`, or to `scripts/referee.sh M0`.
     From M1/M2 on, numpy and torch are needed anyway, and the system python3 has neither.
  3. Allow `python3 -m pytest`, `node --test` and `pip` in this automated session's permissions, so the implementer can run
     the tests and set up the environment.

## M0: what changed (attempt 1)
New files:
- `requirements.txt` (torch, numpy, onnx, onnxruntime, pytest), `pyproject.toml` (setuptools build, `[project] name = "hexaz"`, `version = "0.1.0"`, `requires-python = ">=3.11"`, `packages = ["hexaz"]`, pytest `markers` + `testpaths`), `.gitignore` (kept the existing orchestrator lines; added the §2.1 entries plus `*.egg-info/`, `.pytest_cache/`), `README.md` (exact §2.1 setup command and `scripts/referee.sh M<n>`).
- `hexaz/__init__.py` (`__version__ = "0.1.0"`).
- `hexaz/config.py`: `DEFAULTS` (§2.4, no `run`), `RUN_NAME_RE`, `validate_config` (the only home of the rules; returns a new dict with `run` first then the DEFAULTS order; bool is rejected for ints and floats; ints accepted for float keys and stored as float; `run` checked with `re.fullmatch` so `"x\n"` is rejected), `load_config` (tomllib; `run` = stem only if absent), `save_config` (validates first, then `key = value` lines through `runio.atomic_write_bytes`; strings written as JSON strings, which are valid TOML basic strings; floats with `repr`; bools `true`/`false`).
- `hexaz/runio.py`: `atomic_write_bytes` (`.tmp_<basename>.<uuid4hex>` in the same dir, opened `xb`, fsync, `os.replace`, best-effort dir fsync, tmp removed on failure), `atomic_write_json` (indent 2, UTF-8, trailing newline), `publish_no_replace` (tmp + `os.link`; on `FileExistsError` compares sha256 → `"same"`/`"conflict"`; tmp always removed), `read_json(path, default=None)` (only a missing file returns the default; bad JSON raises), `sha256_file` (1 MiB chunks), `ckpt_name` (rejects negative/non-int/bool with `ValueError`), `is_tmp` (basename starts with `.tmp_`), frozen dataclass `RunPaths` with exactly the 14 fields from the spec plus `ensure()`, and `run_paths()` (creates nothing).
- `configs/hex4_tiny.toml`, `configs/hex5_smoke.toml`, `configs/hex7_short.toml` (no `run` key, so the stem is used; hex7_short only has a comment, so every value is a default).
- `scripts/referee.sh`: `set -u`, root = `$(dirname "$0")/..`, `.venv/bin/python` else `python3`, optional `M<n>` argument, `NO_TEST_MILESTONES="M10c M12 M15 M20b M22"` (exact word match, so `M1` doesn't match `M12`), checks for the missing test first, then `pytest -q -m "not slow" tests/`, then `node --test web/test/*.test.js` if any exist. The last line is `RESULT: PASS` / `RESULT: FAIL (missing test|pytest|node)`.
- Empty `tests/fixtures/`, `tests/milestones/`, `web/test/` (each with `.gitkeep`), `web/package.json`.
- Tests: `tests/test_config.py`, `tests/test_runio.py`, `tests/test_referee.py` (fake trees in `tmp_path` with a `.venv/bin/python` wrapper that records it was used, so the interpreter rule is checked too; also a no-venv `python3` fallback case, other-cwd cases with a decoy `tests/` in the cwd, a relative script path, slow tests excluded, and a JS-only milestone test), `tests/test_skeleton.py`, `web/test/package.test.js`. These cover every M0 acceptance check in SPEC except the by-hand one.

New names not in SPEC §2: the referee failure reason `missing root` (a guard: `RESULT: FAIL (missing root)` if the script can't `cd` to its own repo root; unreachable in practice after R1), `runio.TMP_PREFIX` (= `".tmp_"`), and the private helpers `_write_tmp`, `_fsync_dir`, `_unlink_quiet`, `_check_int`, `_check_float`, `_toml_value`.

## UNSURE

- The fresh-clone setup and import check is tracked in PROMISES.md for M1 (R3).
- Round 6: I couldn't run the tests or `bash -n`, so the orchestrator's run is the first evidence for the R21–R24 changes.
- The malformed-argument rejection reuses the reason `missing test` (SPEC §2.1 has no other reason that fits), so no new name is needed.
