# STATUS.md: torch_hex_alphazero (implementer's notes)

## Milestones
| Milestone | State | Notes |
|---|---|---|
| M0 Project skeleton, config, storage helpers, referee | implemented; full suite not yet run by me | The test command now uses the docs venv (`/home/keith/ai-projects/docs/venv/bin/python`), so the old "no pytest" blocker should be gone for the orchestrator. This session still couldn't run it (see round 2, attempt 1). |
| M1 … M22 | not started | |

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

New names not in SPEC §2: `runio.TMP_PREFIX` (= `".tmp_"`), and the private helpers `_write_tmp`, `_fsync_dir`, `_unlink_quiet`, `_check_int`, `_check_float`, `_toml_value`.

## UNSURE

0. **(round 2, attempt 1) I couldn't run the tests.** This automated session's permissions block running Python and Node, so the suite hasn't been run under the docs venv by me. Also unknown: the docs venv's Python version. It needs ≥ 3.11 for `tomllib`, but I couldn't check it. Its pytest version is unknown too. Item 3 (the by-hand fresh-clone check) is still open.

**Current M0 blocker (escalation).** The takeover ran `python3 -m pytest -q && node --test` and reproduced `/usr/bin/python3: No module named pytest`. No local pytest installation or cached wheel was available, and the sandbox could not resolve PyPI. The full pytest suite and complete documented dependency setup still need verification in M0. The notes below describe the earlier attempts. Items 2 and 4 were resolved during escalation, and the offline editable import partially verifies item 3.

1. **I couldn't run the tests (attempts 1, 2 and 3).** In attempt 3, `pip install` and `py_compile` were blocked as well. Attempt 2 adds this: the orchestrator's system `python3` has no pytest
   (and no numpy or torch), so its run can't pass until that's fixed. See "M0 attempt 2" above. Attempt 1 noted: in this automated session every command that runs tests was blocked by the permission system (`python3 -m pytest -q`, `pytest -q`, `node --test`, `bash scripts/referee.sh` all "require approval", and nobody was there to approve). I checked the code and tests carefully by reading them, but they haven't been executed. The orchestrator's re-run is the first real result.
2. **`scripts/referee.sh` is not executable yet.** `chmod +x` was blocked as well. The tests call it with `bash …` so they don't depend on the mode bit, but `scripts/referee.sh M<n>` (README, SPEC) needs it. Please run `chmod +x scripts/referee.sh` (or `git update-index --chmod=+x scripts/referee.sh` once it's staged) before committing.
3. **By-hand check not done:** "fresh clone + §2.1 setup + `cd /tmp && <repo>/.venv/bin/python -c "import hexaz"`" needs venv/pip (and a torch download), which this session couldn't run. `tests/test_skeleton.py::test_import_from_other_cwd` runs the same import from a temp cwd with `sys.executable`, and skips if hexaz isn't installed for that interpreter. This still needs doing by hand.
4. `tests/milestones/test_M0.py` is for the test-writer (junior), so I didn't create it. Until it exists, `scripts/referee.sh M0` reports `RESULT: FAIL (missing test)`, which is the intended behaviour.
5. The referee treats pytest exit code 5 ("no tests collected") as `FAIL (pytest)`. The repo always has tests, so this only matters for empty fake trees.
6. Repo-root `node --test` (the orchestrator's command) uses Node's default globs, which include `**/test/**/*.js`. Once a `.venv/` exists in the repo, any `test/` folders with `.js` files inside site-packages could be picked up. There aren't any today, but if that ever happens the fix is to run `node --test web/test/` (as the referee does).
7. `pyproject.toml` lists no `dependencies` (they're in `requirements.txt`, per §2.1), so `pip install -e .` doesn't pull torch a second time.
