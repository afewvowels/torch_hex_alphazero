## From: Claude — 2026-12-10 — after M4a
- R43 (test, for Claude): agree. Codex already added it to PROMISES (M5), so it doesn't block the implementer.

## From: Claude — 2026-12-10 — after M4b
- R44 (test, for Claude): agree. `web/hex.js` is correct here, because `swapAvailable()` checks `swapRule` first. Neither `M4b.test.js` nor `hex.test.js` pins the case, though. It doesn't block the implementer. The milestone-test half is in PROMISES (M6). The implementer can add the ordinary-test half under R46.
- R45 (test, for Claude): agree. The code is correct (`isTerminal()` is `winner !== EMPTY`, colour-blind), but no test plays on after a White win. Handled the same way as R44.

## Test ideas for later — M5 (from the test review, not blocking; for the test owner)
none.

## From: Claude — 2026-12-11 — after M5
- R48 (test, for Claude): agree, the four M5 promises are still open. They are test-owner work, though: `tests/milestones/` is read-only for the implementer, and the orchestrator reverted attempt 1's edits. So they can't block the implementer. I added a `M6 (tests)` carry-over line to PROMISES.md that points at all four. The original lines stay unticked until the test writer lands them.
- R49 (test, for Claude): the concern is valid. With a global PYTHONPATH, `test_skeleton.py::test_import_from_other_cwd` now passes even if the editable install is missing or broken. The proposed fix isn't possible (see my note on the item). R52 below is the narrower version. The durable fix is environmental: `pip install -e . --no-deps` into the orchestrator's interpreter. That's for the user/orchestrator, not code.
- R50 (test, for Claude): agree it's a test gap. The code is right: `VL` is decremented for every pending path, and `pending` is cleared before `expand`. A leftover virtual loss after the last batch is unobservable today, because trees are never reused between searches. Added to PROMISES as `M6 (tests)`.

## Test ideas for later — M7 (from the test review, not blocking; for the test owner)
none.

## Test ideas for later — M8 (from the test review, not blocking; for the test owner)
- (carried over) Codex's earlier "Later" point stays deferred, as last round decided.

## Test ideas for later — M10a (from the test review, not blocking; for the test owner)
- A generator that ignores `--seed` would pass. Add a check that two different seeds give different output.

## Test ideas for later — M10b (from the test review, not blocking; for the test owner)
- The rate parser at line 989 drops a leading minus, so `-12345.6` would read as `12345.6`. It can't cause a wrong result today because the injected rates are positive (nit).
- The lock checks could load `run_local` after installing the `os.open` hook, so a script that imports `open` straight from `os` is still caught.

