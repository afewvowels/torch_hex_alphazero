# STATUS.md: torch_hex_alphazero (implementer's notes)

## Milestones
| Milestone | State | Notes |
|---|---|---|
| M0 Project skeleton, config, storage helpers, referee | complete, awaiting orchestrator run | Closed R21–R24. I couldn't run the tests in this session (see below). The last run that passed was round 5 (98 passed, 2 skipped, node 1/1). |
| M1 Hex rules | complete, awaiting orchestrator run | `hexaz/game.py` + tests. Full test command: 161 passed, 2 skipped (both pre-existing env skips), node 1/1, exit 0. Both M1 promises done and ticked. |
| M2 Canonical encoding and augmentation | attempt 2: test fixed, **not run by me**, awaiting orchestrator run | Attempt 1 failed 1 of 190, in `test_terminal_winner_connects_top_bottom_in_canonical_view`. The test was wrong, not `game.py` (see attempt 2 below). Again, every Python/Node command needed approval in this session. The M2 promise is done and ticked. |
| M3 Exact solver (≤ 4x4) | complete, awaiting orchestrator run | `hexaz/solver.py` + tests. Test command run by me: 203 passed, 2 skipped, node 1/1, exit 0 (59.5 s incl. the slow test). `scripts/referee.sh M3` → RESULT: PASS. See "M3 attempt 1" below. |
| M4a Rules fixtures (games, encode) | complete, round 3 (verified + re-run), awaiting orchestrator run | Round 1: `scripts/make_fixtures.py` + committed `tests/fixtures/{games,encode}.json` + `tests/milestones/test_M4a.py`. Claude's review: CHANGES on R40 (blocking) only. Round 2 fixed R40 + R42 (nit) but its run stopped; the work was saved by hand (3d6070b). Round 3 (this session) verified that saved state and re-ran the full suite: 213 passed, 2 skipped, node 1/1, exit 0. No open review items. See "M4a round 3", "M4a round 2" and "M4a attempt 1" below. |
| M4b JS rules port | complete, awaiting orchestrator run | `web/hex.js` + `web/test/hex.test.js`. Test command run by me: 213 passed, 2 skipped, node 18/18, exit 0; `scripts/referee.sh M4b` → RESULT: PASS. See "M4b attempt 1" below. |
| M5 Python MCTS and the search fixture | attempt 2: import fix via `tests/conftest.py`, **not run by me**, awaiting orchestrator run | Attempt 1: 236 passed, 1 failed (`test_search_fixture_regenerates_byte_identical`: `No module named 'hexaz'` in the subprocess). See "M5 attempt 2". |
| M6 JS MCTS | attempt 1: complete, awaiting orchestrator run | `web/mcts.js` + the search fixture expansion (both M6 promises ticked). Test command run by me: 248 passed, 1 skipped, node 36/36, exit 0; `scripts/referee.sh M6` → RESULT: PASS. See "M6 attempt 1" below. |
| M7 Network · impl: junior · tests: junior | attempt 1: complete, awaiting orchestrator run | `hexaz/model.py` + `tests/test_model.py`. Test command run by me: 272 passed, 1 skipped, node 36/36, exit 0; `scripts/referee.sh M7` → RESULT: PASS. The grader's 9 tests (5 acceptance + promises R55–R58) all pass. See "M7 attempt 1" below. |
| M8 Self-play and shards (single box) | round 1: review fixes R65/R70/R71, complete, awaiting orchestrator run | Claude's after-M8 review: CHANGES (R65 blocking). Fixed R65 (STOP-aware retry waits + checkpoint poll), R70 (retried fetch re-reads latest()), R71 (push_shard creates games/); all three marked DONE (M8). Test command run by me: 316 passed, 1 skipped, node 36/36, exit 0; `scripts/referee.sh M8` → RESULT: PASS. See "M8 round 1" below. |
| M9 Trainer with exactly-once ingest and resume | attempt 1 complete, awaiting orchestrator run | 336 pytest passed, 1 skipped, and 5 Node test files passed. Both due promises ticked. |
| M10a Held-out solver positions and solver accuracy | attempt 2: complete, awaiting orchestrator run | Attempt 1 built everything but its full-suite run timed out (the slow 4x4 solver tests cost ~30+ min with the M3 numpy-based solver). Attempt 2 rewrote `hexaz/solver.py` internals over bitmasks + connection tables — public contract untouched, verified behaviour-identical — cutting the full suite to ~112 s. Test command run by me: 364 passed, 1 skipped (pre-existing env skip), node 36/36, exit 0; `scripts/referee.sh M10a` → RESULT: PASS. See "M10a attempt 2". |
| M10b Local launcher and benchmark script | attempt 1: complete, awaiting orchestrator run | `scripts/run_local.py`, `scripts/bench_selfplay.py`, R79 fix in `hexaz/train.py`, R83 fix in `scripts/make_heldout.py`, `tests/test_run_local.py`. Test command run by me: 405 passed, 1 skipped (pre-existing env skip), node 36/36; grader `test_M10b.py` 32/32. See "M10b attempt 1". |
| M10c Learning proof and throughput numbers | done by keith (742fe5b) | `docs/BENCH.md` |
| M11 ONNX export and parity | attempt 2: complete, awaiting orchestrator run | Attempt 1 failed only because the docs venv has no `onnx`/`onnxruntime`. Attempt 2: `tests/conftest.py` links those packages in from the project's own `.venv` when the interpreter lacks them. `hexaz/export.py` is unchanged and passed on its first real run. Pins added to `requirements.txt`. See "M11 attempt 2". |
| M12 Browser spike | attempt 1: code complete; **hand steps pending (user)** | The worker, spike page, vendoring and asset scripts, `docs/SPIKE.md` (tables TBD), and the R94/R96 export fix are done. Not done in this session (no network, no `python -m hexaz.export` permission, no browser): vendoring ORT, generating the dev models/fixtures/manifest, and every laptop/phone measurement. Tracked as an `M15 (user)` PROMISES line. Test command: 467 passed, 1 skipped; node 53/53; exit 0. See "M12 attempt 1". |
| M13a … M22 | not started | |

## M12 attempt 1
- **Due promise (R94, R96), done and ticked.** `hexaz/export.py` has a new helper, `_export_checked(net, n, out_onnx)`.
  - It exports to a `.tmp_` sibling, runs `parity_check` on that file, and `os.replace`s it into place only if parity passes.
  - On any failure (diff > 1e-4, a non-finite diff, or an exception) it removes the tmp file and leaves an existing `out_onnx` untouched.
  - `export_dev` and `export_checkpoint` both go through it, so a failed `export_dev` leaves no model and writes no fixture.
  - `parity_check` now returns `math.inf` as soon as any difference is non-finite. Python's `max` hid NaN.
  - Tests in `tests/test_export.py`:
    - the checkpoint CLI via `main([...])`, with parity forced to 1e-3, NaN and inf: exit 1, the pre-existing file's bytes unchanged, no tmp left;
    - a passing CLI run replaces the file;
    - a failed `export_dev` leaves nothing behind;
    - a real ONNX round trip with NaN weights gives `inf`.

    The first of these also covers the `M12 (tests)` line (R95). I left that line for the test-writer to tick.
- **`web/worker.js`** (first version, §2.6):
  - `loadOrt()` dynamically imports `./vendor/ort/1.32.0/ort.wasm.min.mjs` (the version is written literally), sets `wasmPaths` to that folder resolved from `import.meta.url`, and sets `numThreads = 1`.
  - All logic is in `createWorkerHandler({post, createSession, makeTensor, now})`. The bootstrap runs only inside a real `WorkerGlobalScope`, so node can import the file.
  - It handles `load`, `search`, `cancel` and the spike-only `infer` (raw `policy_logits` and value, no masking).
  - It implements the §2.6 worker rules: superseded loads are released and answered `"superseded"`; `no model`; `size mismatch`; a new search stops the running one; there is no progress after a stopped result; each search captures its session; and a retired session is released only when its in-flight count reaches 0.
  - Evaluator: encode → `[1,4,n,n]` tensor → softmax over the legal canonical logits → `decodePolicy`. MCTS uses `cPuct` 1.5. The move comes from `selectAction(visits, temperature, mulberry32(seed))`. A stopped result has `action: null`.
- **`web/spike/index.html` + `spike.js`:**
  - Controls: size (7/9/11), visits (16/32/64/200/400), cold load (a fresh Worker each time, timed from `new Worker` to `loaded`), a move on the empty board and on the `black_mid` position, and a benchmark (64/200/400).
  - **Compare** checks each `infer` reply against `fixture_<N>.json`: every logit and the value within 1e-4, PASS/FAIL per case with the max diff, and FAIL if `model_file` isn't the loaded file.
  - The model is loaded directly from `../models/hex<N>_dev.onnx`, and every URL is relative.
  - The page collects markdown rows for SPIKE.md.
- **`scripts/vendor_ort.py`:** fetches the npm tarball for `web/vendor/ort/VERSION`, checks the sha512 integrity and the package name and version, copies only `ort.wasm.min.mjs`, `ort-wasm-simd-threaded.{mjs,wasm}` and `LICENSE`, and checks the literal pin in `worker.js`. `--tarball` allows an offline run.
- **`scripts/make_spike_assets.py`:** runs exactly the SPEC `python -m hexaz.export dev ...` command for 7, 9 and 11, then writes `web/models/manifest.json` (one `dev` level per size, sims 64, temperature 0, `swap_modes` off+on, `eval` {}).
- `docs/SPIKE.md`: the pin, setup, how to serve from a subpath, the page's controls, the MAC-count arithmetic, and the acceptance and timing tables. All results are TBD and it ends `max_sims_7 = TBD`, because nothing was measured.
- New tests:
  - `web/test/worker.test.js`: 11 tests with a fake session, including the session-retirement case.
  - `web/test/spike.test.js`: 6 tests. The fixture check notes when the assets aren't generated yet and checks them once they are.
  - `tests/test_spike_scripts.py`: 10 tests, using a fake tarball and generating assets at n = 4 and 5 into tmp.
- New names (not in §2.2/§2.6): `hexaz.export._export_checked`; in `web/worker.js` `ORT_VERSION`, `loadOrt`, `policyFromLogits`, `C_PUCT`; in `web/spike/spike.js` `TOLERANCE`, `BENCH_SIMS`, `midGameMoves`, `modelFile`, `compareCase`, `fixtureMatchesModel`, `markdownRow`; and the scripts `scripts/vendor_ort.py` and `scripts/make_spike_assets.py`.
- API lookup: `docs.py` reports `numpy` NOT FOUND because the system python3 has no numpy (the same as torch in earlier sessions). `np.append` and `np.isfinite` are exercised by the passing parity tests under the docs venv.
- **Last test run** (full command): **467 passed, 1 skipped (pre-existing env skip), 212 s; node 53/53 pass; exit 0. RESULT: M12 PASSED** (automated tests only; the hand acceptance checks are still pending).

## Changes per milestone

## UNSURE
- M12: **the hand acceptance checks are not done.** This session had no network (curl/npm need approval), couldn't run `python -m hexaz.export` (only `pytest` and `node --test` were allowed) and had no browser or phone. So `web/vendor/ort/1.32.0/`, the `*_dev.onnx` models, the fixtures and `manifest.json` don't exist yet. Every SPIKE.md result is TBD and `max_sims_7 = TBD`. To finish: `scripts/vendor_ort.py`, then `scripts/make_spike_assets.py`, then the steps in `docs/SPIKE.md` (PROMISES `M15 (user)` line). I didn't mark it BLOCKED, because that status is reserved for "7x7 misses the phone budget at 16 visits".
- M12: the ORT pin, **1.32.0**, is chosen to match the Python `onnxruntime==1.32.0`. I couldn't check that onnxruntime-web 1.32.0 exists on npm, or that its `dist/` still has `ort.wasm.min.mjs` and `ort-wasm-simd-threaded.{mjs,wasm}` (the layout since 1.19). `vendor_ort.py` fails loudly if they're missing. If it does, change the version in `VERSION` and in the two literal paths in `worker.js` together; a node test keeps the three in sync.
- M12: a stopped search's `result` has `action: null` (the SPEC doesn't say what a stopped result's action is, and the client drops stopped results anyway).
- M12: the dev manifest entries use `sims: 64` and `temperature: 0` as placeholders. The spike never reads the manifest.
- M12: the `M12 (user)` promise (install onnx/onnxruntime into `docs/venv`) is still open, so the `tests/conftest.py` bridge stays (R93 REPLY).

