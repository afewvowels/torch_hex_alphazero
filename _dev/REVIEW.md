

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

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
