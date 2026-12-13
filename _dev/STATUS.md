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
| M13a Farm hub and HTTP client | done (merged, #51) | not by me; see the PR |
| M13b Remote worker over the hub | done (merged, #52) | not by me; see the PR |
| M13c Farm launcher | round 1: review fixes R116–R118, R123 (+ optional R124–R126) done, awaiting orchestrator run | Claude's after-M13c review: CHANGES. All 7 items are fixed and marked DONE (M13c). Test command run by me: 585 passed, 1 skipped; node 53/53; exit 0. Hand checks are still `M13d (user)`. See "M13c round 1" and "M13c attempt 1". |
| M13d … M22 | not started | |

## M13c round 1 (review fixes)
All of these are in `scripts/farmctl.py` and `docs/FARM.md`, with tests in `tests/test_farmctl.py`. No grader change.
- **R116 (old workers left running after a code update):**
  - `start_script`: if `<home>/<run>/STOP` exists and a `worker.pid` still names a live worker of this run (`is_worker`), it keeps STOP and starts nothing. It prints `STOPPING <w> <pid>` per such worker and exits 3.
  - `cmd_start` turns that into: "worker <w> (pid <pid>) is still finishing its game from the last stop: it runs the code it started with", plus what to do. It exits 1.
  - Plain `stop_script` prints `RUNNING <w> <pid>` for each worker still alive. `cmd_stop` reports the count and says to wait for `status` to show alive no before a deploy.
  - FARM.md "Code updates" now uses `stop --force` (which returns once every worker has exited) or `stop` plus repeated `status`, then deploy, then start.
- **R124 (optional):** `deploy_script` (now with the `is_worker` prelude) refuses while any `<home>/*/*/worker.pid` names a live worker of that run/worker. It prints `BUSY <run> <w> <pid>`, removes the copied bundle, touches nothing in `repo/`, and exits 3. `cmd_deploy` names each busy worker.
- **R117 (false "exited at startup"):**
  - `cmd_start` keeps the `(worker, pid)` from each `STARTED` line. The new `_await_ready` polls the new pure builder `ready_script(home, run, launched)` every `STARTUP_POLL` (2 s) until each launched pid is `ready` or `exited`, for at most `--wait` s.
  - The states are: `ready` = the pid is alive and `worker.pid` holds it (written after /config and the lock); `starting` = alive, no pid file yet; `exited` = gone.
  - Only `exited` is reported as "exited at startup", with the last log line. A worker still `starting` at the deadline is reported as "still starting", and that's no failure.
  - A host whose check fails at the deadline, or a launched worker missing from the answer, is reported as "could not verify" and makes start exit 1.
  - `--wait` now defaults to 30 s, but start returns as soon as every new worker is ready.
- **R118:** `.venv/bin/python scripts/farmctl.py` everywhere (FARM.md, the docstring, the `Watch it with:` hint). FARM.md says to run the trainer and the hub each in their own terminal (or tmux/nohup), and farmctl in a third. A python without `hexaz` now gets a clear "Run it with the repo's venv: .venv/bin/python scripts/farmctl.py" message with exit 1, not a traceback.
- **R125 (optional):** a hub started by `ensure_hub` has its pid written to `runs/<run>/logs/hub.pid`, and farmctl prints it with the `kill $(cat ...)` command. FARM.md is updated.
- **R126 (optional, from R119):** `ensure_hub` auto-starts a hub only if the token farmctl uses (`[hub] token_file`) equals `runs/<run>/token.txt`. It's the same file by default. Otherwise it exits 1, saying to start the hub by hand or fix `token_file`.
- **R123 tests**, 10 new tests (38 in the file):
  - Hub auto-start through the real CLI on a tmp tree with no hub on a free port. The ssh stand-in asks the hub's `/status` with the token in `runs/<run>/token.txt` before each `bash -s`, and every call answered `HUB-OK`. The test checks `hub.pid` names the `hexaz.farm hub` process, then kills the hub and the fake workers.
  - A slow worker (writes `worker.pid` after 4 s, with `--wait 1`) is "still starting", with exit 0 and no "exited". A worker that is ready within the wait gives no warning.
  - `_await_ready` with a missing row or a failed ssh gives "could not verify" (False).
  - `ready_script` states.
  - R116/R124 end to end: RUNNING, STOPPING/exit 3, STOP kept, nothing launched, deploy BUSY/exit 3 with `repo/` untouched, the CLI message, then a clean restart after the old worker exits.
  - R118: a `-I` interpreter gets the venv message.
  - R126: no auto-start.
- New names: `ready_script`, `parse_ready`, `_await_ready`, `_READY_FN`, `STARTUP_POLL`, the script output lines `STOPPING`/`RUNNING`/`BUSY`, and `runs/<run>/logs/hub.pid`.
- API lookup: stdlib only (no torch/numpy API added).
- **Last test run** (full command): **585 passed, 1 skipped (pre-existing env skip), 281 s; node 53/53; exit 0. RESULT: M13c PASSED.**

## M13c attempt 1
- **No open review items.** REVIEW.md's newest review (after M12) is APPROVED. R98/R99 are optional nits for M17/M21. There is no DECISIONS.md.
- **`scripts/farmctl.py`** (adapted from `python_ctf_league/farm.py`):
  - Kept `keys`, `check`, `deploy` and `run` (with `--serial`) plus `--only`/`--group`, dropped the league commands, and added `start <run>`, `stop <run> [--force]` and `status <run>`. `--ini` picks another config file. A `<run>` other than `[hub] run` → exit 1 before any host is contacted.
  - Pure script builders `start_script`, `stop_script`, `status_script` (SPEC signatures), plus `check_script` and `deploy_script`. Each runs as `ssh <opts> user@host bash -s` with the script on stdin, through `ssh_script`.
  - Scripts share a bash `is_worker PID RUN WORKER`. It reads `/proc/<pid>/cmdline` NUL-separated with `mapfile -d ''` and requires the consecutive pairs `-m hexaz.selfplay`, `--run <run>`, `--worker <w>`. A zombie's cmdline is empty, so it counts as dead. `start_script` uses the same check for "already running" (stricter than the SPEC's "contains `--worker <w>`").
  - `home` may start with `~`, which becomes `"$HOME"` and expands on the host (`_sh_path`). Everything else is `shlex.quote`d.
  - `start_script`: `umask 077`. The token goes to a `.tmp_` file via `printf` (a builtin, so it's in no argv), then `chmod 600` and `mv` → `token.txt`. Then `rm -f STOP`, and the script fails clearly if `<home>/repo/.venv/bin/python` is missing. Per worker: skip if live (`ALREADY w pid`), else remove the stale pid file and `nohup ... &` (`STARTED w pid`). `workers=None` → `nproc - 1`, at least 1.
  - `stop_script(force)`: STOP, then TERM to every matching pid, polling 50 × 0.2 s, then KILL the survivors. Non-matching pid files print `skip <w>: pid <pid> is not this worker` and are removed. The pid files of signalled workers are removed too (the worker's `finally` doesn't run on a signal).
  - `status_script`: `name<TAB>yes|no<TAB>last non-blank log line`, parsed by `parse_status`.
  - `start` (R114 launcher part): confirms the hub's `/status` with the token from `runs/<run>/token.txt` (or `[hub] token_file`). If the hub doesn't answer and `runs/<run>/config.toml` exists here, it starts `python -m hexaz.farm hub runs/<run> --port <url port>` detached (log `runs/<run>/logs/hub.log`) and waits 30 s. Otherwise it exits 1 before any worker starts. A 403 or a different run → exit 1. After starting, it waits `--wait` s (default 8), runs `status_script` on the hosts that started workers, and reports `worker <w> exited at startup: <last log line>` with exit 1.
  - `deploy` tars a whitelist (`hexaz scripts configs pyproject.toml requirements.txt README.md`, no `__pycache__`/`.tmp_*`) to a temp dir, `scp`s it, then runs the §2.1 setup in `<home>/repo`. torch is installed first from `torch_index` (default the CPU wheel index, so mini PCs don't download CUDA builds; empty = PyPI) at the `requirements.txt` pin.
  - Hosts: roles `worker`/`trainer`/`none`. start/stop/status act on `role = worker`, or `trainer` with `workers > 0`. Only `os = linux` is accepted, and Windows is dropped (FARM.md says why). A `[hub] url` of `0.0.0.0` is refused (R105: workers get a reachable URL). Section names must match `HOST_NAME_RE` so `<host>-<i>` is a valid worker name.
- **`hexaz/selfplay.py` (M13c impl+tests promise, R109/R110/R113):** after the config is validated, remote mode takes a non-blocking `fcntl.flock(LOCK_EX|LOCK_NB)` on `<worker_dir>/worker.lock` (created 0600), held until exit, and only then writes `worker.pid`. The loser prints why and returns 1 without touching `worker.pid` or `outbox/`. Remote mode also turns on `logging.basicConfig(INFO)`, so `worker.log` (and `status`) show progress lines. Before this it held only the startup print.
- **`hexaz/farm.py`:** `HubClient.status()` (GET `/status`), used by farmctl.
- **`farm.example.ini`**, **`docs/FARM.md`** (setup, start, watch, stop, code updates, crash resume, Linux-only note).
- **Promises:**
  - R63 `weights_only=True`, R86/R87 (flock'd stale-lock recovery + grader race test), R89 (SIGINT deferral) and R92 (`set_num_threads(1)` in both CLI modes) were already in the code from M13b. I checked each and ticked them.
  - R72: three new tests in `tests/test_selfplay.py` (`_StopDuringBackoff`). A timer writes STOP 0.3 s after the first failure with `retry_wait=8`. They assert a return in < 3 s, one call at that endpoint, and for push the shard bytes unchanged and no `rejected/`.
  - R104/R105: the hub token is written 0600 (M13a) and the grader checks the hub URL. The host token is 0600 via `start_script`.
  - R114: the worker's `/config` failure → exit 1 with no retry (grader), plus the launcher part above.
  - `M12 (user)` stays open (a user action, already carried to M15).
- **New tests:** `tests/test_farmctl.py`, 28 tests:
  - script builders: tilde home, bad args, `workers=None` = nproc-1, the token never in an argv, 0 workers, missing venv;
  - farm.ini parsing and refusals, trainer/worker host selection, and the bundle having no secrets;
  - `start` against a real hub thread with an ssh that runs `bash -s` locally. It reports both workers that exit at startup and exits 1, and a hub with another token is refused before any host is touched.
- New names (not in §2.2): `scripts/farmctl.py` (`start_script`, `stop_script`, `status_script`, `check_script`, `deploy_script`, `load_farm`, `select_hosts`, `worker_hosts`, `parse_status`, `ensure_hub`, `make_bundle`, `Host`, `Farm`, constants), `HubClient.status`, `farm.ini` keys `[hub] token_file` and per-host `workers`, `group`, `torch_index`, and `<worker_dir>/worker.lock`.
- API lookup: only stdlib (`fcntl.flock`, `configparser`, `tarfile`, `shlex`); no torch/numpy API was added.
- **Last test run** (full command): **575 passed, 1 skipped (pre-existing env skip), 265 s; node 53/53; exit 0. RESULT: M13c PASSED** (the hand checks are still open, see UNSURE).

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
- M13c round 1: `start` refuses a host where a worker from the last `stop` is still finishing its game (R116), instead of waiting for it. A 7×7 game can take a while, and a blocking wait inside `start` would hide that. The message says to wait for `status` or use `stop --force`. Other hosts still start normally.
- M13c round 1: a worker still "starting" when `--wait` (now 30 s) runs out doesn't make `start` fail (R117 says pending ≠ failed). Only an exited or unverifiable worker gives exit 1.
- M13c: **hand checks not done.** This session had no SSH and no real host, so `farmctl check` and `deploy` against a real Linux box are still open. They're tracked as a PROMISES `M13d (user)` line. `deploy` in particular (the pip/torch CPU index step) has only been checked as script text, never run.
- M13c: `start_script` appends (`>>`) to `worker.log` where the SPEC writes `>`. The grader requires a second `start` not to truncate logs, and appending also keeps a crashed worker's traceback across the restart.
- M13c: `start_script` doesn't write `$!` to `worker.pid`. The worker writes its own pid after it wins the flock (the promise's order). If `start` writes `$!` for a process that then loses the lock, the pid file would point at a dead loser while the owner keeps running.
- M13c: "the launcher starts the hub" is read as follows: `farmctl start` starts it on the machine where farmctl runs (expected to be the GPU box), and only if `runs/<run>/config.toml` exists there. It never starts the trainer (FARM.md gives that command). The hub binds 0.0.0.0 on the `[hub] url` port.
- M13c: roles are `worker`/`trainer`/`none` (the SPEC names the `role` key but no values). A trainer host runs workers only with an explicit `workers > 0`.
- M12: **the hand acceptance checks are not done.** This session had no network (curl/npm need approval), couldn't run `python -m hexaz.export` (only `pytest` and `node --test` were allowed) and had no browser or phone. So `web/vendor/ort/1.32.0/`, the `*_dev.onnx` models, the fixtures and `manifest.json` don't exist yet. Every SPIKE.md result is TBD and `max_sims_7 = TBD`. To finish: `scripts/vendor_ort.py`, then `scripts/make_spike_assets.py`, then the steps in `docs/SPIKE.md` (PROMISES `M15 (user)` line). I didn't mark it BLOCKED, because that status is reserved for "7x7 misses the phone budget at 16 visits".
- M12: the ORT pin, **1.32.0**, is chosen to match the Python `onnxruntime==1.32.0`. I couldn't check that onnxruntime-web 1.32.0 exists on npm, or that its `dist/` still has `ort.wasm.min.mjs` and `ort-wasm-simd-threaded.{mjs,wasm}` (the layout since 1.19). `vendor_ort.py` fails loudly if they're missing. If it does, change the version in `VERSION` and in the two literal paths in `worker.js` together; a node test keeps the three in sync.
- M12: a stopped search's `result` has `action: null` (the SPEC doesn't say what a stopped result's action is, and the client drops stopped results anyway).
- M12: the dev manifest entries use `sims: 64` and `temperature: 0` as placeholders. The spike never reads the manifest.
- M12: the `M12 (user)` promise (install onnx/onnxruntime into `docs/venv`) is still open, so the `tests/conftest.py` bridge stays (R93 REPLY).

