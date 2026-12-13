

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-12 — after M12

What I read: `web/worker.js`, `web/spike/index.html`, `web/spike/spike.js`, `scripts/vendor_ort.py`, `scripts/make_spike_assets.py`, the `hexaz/export.py` diff, `docs/SPIKE.md`, `web/vendor/ort/VERSION`, the new tests (`tests/test_export.py` additions, `tests/test_spike_scripts.py`, `web/test/worker.test.js`, `web/test/spike.test.js`), the relevant parts of `web/mcts.js` and `web/hex.js`, STATUS, BRIEF and PROMISES. I checked them against SPEC M12, §2.6 and §2.1. There is no `_dev/DECISIONS.md`.

What's right:
- `worker.js` matches the M12 build list. It uses a literal `./vendor/ort/1.32.0/` import, sets `wasmPaths` from `import.meta.url` and sets `numThreads = 1`. The evaluator does encode → `[1,4,n,n]` `board` tensor → softmax over the legal canonical logits → `decodePolicy`. `infer` returns the raw logits and value with no masking. All the logic is in `createWorkerHandler(deps)`, and the bootstrap only runs inside a real `WorkerGlobalScope`.
- I traced the §2.6 worker rules, and they all hold:
  - A superseded load is released and answered `"superseded"`.
  - A search fails with `no model` when nothing is loaded and with `size mismatch` when the size differs.
  - A new search stops the running one.
  - A stopped search posts no progress after its result: `onProgress` checks `token.stop`, and `MCTS.search` checks `shouldStop` before each simulation.
  - Each search keeps the session it started with.
  - A retired session is released only when its in-flight count is 0. `run()` refuses a released entry, and the `catch` reports that as a stopped result.
  - The search yields to the event loop through `MCTS.search`'s `setTimeout(0)` every 16 simulations.
- The ORT outputs are `value.data[0]` for the `[1,1]` value and `policy_logits.data` for the `[1, n*n+1]` logits. Both match `export_onnx`'s output names and shapes.
- `spike.js` loads `../models/hex<N>_dev.onnx` directly with only relative URLs. Compare checks every logit and the value within 1e-4, treats NaN as a fail, and fails on a `model_file` or `n` mismatch. The fixture keys it reads (`cases`, `name`, `swap_rule`, `moves`, `logits`, `value`, `model_file`, `n`) match what `export_dev` writes.
- `_export_checked` closes R94/R96 properly. It exports to a tmp file, runs parity, and replaces the target only on a pass. Every failure, including `BaseException`, removes the tmp file. The NaN case returns `inf`.
- `make_spike_assets.py` runs exactly the SPEC command through `sys.executable` and writes the manifest last. `vendor_ort.py` checks the sha512 integrity and the package name and version, refuses a package that is missing a file, and checks the worker's literal pin. A node test keeps `VERSION` and `worker.js` in sync.

Gemini's items: I agree with R98 and R99 as nits. On R98, today's behaviour follows the literal §2.6 wording ("A new `search` stops any running search"), so M17 should make that call. R100 (test, for Claude): valid. `test_checkpoint_cli_parity_failure_keeps_the_existing_file` goes through `main([...])` with parity forced to 1e-3, NaN and inf. It asserts exit 1, the old bytes unchanged and no tmp file left. That is exactly R95. M12 has no test-writer (`tests: none`), so I ticked the `M12 (tests)` line.

UNSURE answers:
- Hand steps not done: accepted. A session with no network, no export permission and no browser can't do them. The `M15 (user)` PROMISES line puts the gate exactly where the SPEC wants it ("Farm-scale training (M15) doesn't start until M12 is done"), and the `M20` line stops a `TBD` from being treated as unbounded. Not marking M12 BLOCKED is right, because that status means a measured phone miss. To be clear, M12's acceptance checks (the SPIKE.md tables, `max_sims_7`) are **not met yet**. This APPROVED covers the code only.
- ORT pin 1.32.0: fine. If the npm layout differs, `vendor_ort.py` fails loudly, and the SPIKE.md text says what to change.
- `action: null` on a stopped result: fine. §2.6 clients drop stopped results.
- Dev manifest `sims: 64`, `temperature: 0`: fine. The spike doesn't read the manifest, and M19/M21 replace it.
- `M12 (user)` promise still open: I checked, and `docs/venv` still has no `onnx`/`onnxruntime`. It's due by M12, but only the user can do it. The implementer can't, so blocking this milestone on it would never converge. The test command passes through the R93 bridge. I added a carried-over `M15 (user)` line (R103) and left the M12 line open.

New items:
- **R101 (nit, optional).** `docs/SPIKE.md` "Running the spike" and `spike.js::coldLoad`: a fresh Worker isn't a cold load once the browser has cached the ORT `.mjs`/`.wasm` and the model. The second **Cold load** click, and every cold load inside **Benchmark this size**, is therefore a warm-cache number, and such numbers would understate the phone budget figure (< 5 s). Add a line to SPIKE.md: record cold loads only from an empty cache (a private window or cleared site data), and label later rows as warm. Optionally, have `record()` tag every load after the first in a page session as `load (warm cache)`. I added an `M15 (user)` PROMISES line so the measurements follow this rule even if the doc isn't changed.
- **R102 (nit, optional).** The smaller-net contingency in SPEC M12 (time `blocks 4, channels 48` if 7x7 misses at 16 visits) has no tool. `export_dev` always builds the default net, and the spike page only loads `hex<N>_dev.onnx`. By SPIKE.md's own arithmetic (about 22 M MACs per 7x7 forward pass, so about 0.4 G MACs for 16 visits) this branch is unlikely. If it's ever needed, add `--blocks/--channels` to the `dev` CLI and a separate file name such as `hex7_dev_small.onnx`.
- **R103 (process, non-blocking).** `M12 (user)`: install `onnx`/`onnxruntime` into `docs/venv`. It's open and due, but it's a user action. It's carried to `M15 (user)` in PROMISES (see the UNSURE answer above). Once it's done, remove `_bridge_onnx` (R93).

I ran the full test command myself (docs venv): 467 passed, 1 skipped, 14 warnings in 213 s; node 53 passed, 0 failed.

Verdict: APPROVED. Nothing in the code blocks. The hand acceptance checks are still open, and they gate M15 through the `M15 (user)` lines in PROMISES.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R98 (nit, optional).** `web/worker.js::onSearch`: `stopRunning()` is called at the top of `onSearch` before `sessionFor(msg)`. If a valid search is running and a malformed `search` arrives with a mismatched `n` (or before a model is loaded), the running search is stopped before posting `"size mismatch"` / `"no model"`. Moving `stopRunning()` after `if (entry === null) return;` (e.g. in M17) avoids cancelling an active search on a rejected request.  _(from Gemini's first pass)_
- **R99 (nit, optional).** `web/spike/spike.js::compare`: `div.innerHTML = \`${name}: ...\`` interpolates `c.name` as HTML instead of setting `textContent`. Harmless for the fixed `DEV_CASES`, and `web/spike/` is removed in M21.  _(from Gemini's first pass)_

## Claude — 2026-12-13 — after M13c

What I read: `scripts/farmctl.py`, `farm.example.ini`, `docs/FARM.md`, the `hexaz/selfplay.py` and `hexaz/farm.py` diffs (the worker flock and `HubClient.status`), the hub's `main` and `/status`, `tests/test_farmctl.py`, the newer half of `tests/milestones/test_M13c.py`, STATUS, BRIEF and PROMISES. I checked them against SPEC M13c, §2.1 and §2.5. There is no `_dev/DECISIONS.md`.

What's right:
- The script builders are pure and match the SPEC signatures, and each runs through `ssh … bash -s` with the script on stdin.
- `is_worker` checks the NUL-separated `/proc/<pid>/cmdline` for the three consecutive pairs and treats a zombie as dead.
- `stop_script` signals only when `force` is set: TERM, a 10 s poll, then KILL. On any other pid it prints the exact `skip <w>: pid <pid> is not this worker` line and removes the pid file.
- The token is written by the `printf` builtin through a 0600 tmp file and an `mv`. It is never in an argv and never in the bundle.
- The flock-then-pid order in `selfplay.main` closes R109/R110/R113 correctly. The loser never touches `worker.pid` or `outbox/`.
- `start` refuses another run before contacting anything and confirms `/status` before any worker starts.

Codex's items:
- **R116, R117, R118: agree, blocking.** Each one happens the first or second time the farm is used as FARM.md describes:
  - R116: the documented code-update sequence leaves old-code workers running.
  - R117: `start` raises a false "exited at startup" alarm and exits 1 while the workers are still importing torch on a busy mini PC. Up to `nproc - 1` workers import torch at the same moment, so 8 s is tight.
  - R118: `python scripts/farmctl.py` fails without the venv, because `farmctl` imports `hexaz.config`.
- **R119:** nit, see my note on the item and R126.
- **R120 (test):** not needed, see my note on the item.
- **R121 (test):** partly agree. The grader has no test that starts a hub from a valid local run, and neither does `tests/test_farmctl.py`. The `ensure_hub` `Popen` branch has never been executed. That gap is in the implementer's own tests, so I made it R123 below. I don't ask for a grader change. The status-combination and delayed-exit parts are covered by R123 together with the R117 fix.
- **R122:** not needed, see my note on the item. The `M12 (user)` line stays open and carried, as decided in R103.

Suggested shapes for the agreed fixes (the implementer may choose another one that has the same effect):
- R116: in `docs/FARM.md` "Code updates", either run `stop --force` (it waits for exit, then KILLs), or run `stop` and repeat `status` until every worker shows `no` before `deploy`. Also make `start_script` print a clear line (e.g. `STOPPING <w> <pid>`) when `STOP` was present and the worker is still alive, and have `cmd_start` show it as "still finishing its game from the last stop: it runs the old code", instead of a silent `ALREADY`.
- R117: in the post-start check, test the PIDs from the `STARTED <w> <pid>` lines directly (`is_worker <pid>`, which matches immediately because `nohup` execs python), not `worker.pid`. A live launched pid with no `worker.pid` yet counts as "starting", not as failed. Report a worker whose status row is missing, instead of skipping it silently.
- R118: use `.venv/bin/python scripts/farmctl.py` everywhere (FARM.md, the `farmctl.py` docstring and the `Watch it with:` hint in `cmd_start`). Say that the trainer and the hub each run in their own terminal (or under `nohup`).

New items:
- **R123.** `tests/test_farmctl.py` (implementer's tests, not the grader): add a test for the hub auto-start in `scripts/farmctl.py::ensure_hub`. Point `farmctl.ROOT` at a tmp tree with `runs/<run>/config.toml` and no hub on a free port. Run `start` with the local `bash -s` ssh stand-in the file already has, and assert that the hub answered `/status` with the token in `runs/<run>/token.txt` before the first ssh call. Then kill the hub, for example by finding it through `/proc` or by recording the `Popen` it starts. Add a second test for the R117 fix: a fake venv python that sleeps longer than `--wait` before it writes `worker.pid` must not be reported as exited at startup. — DONE (M13c)
- **R124 (nit, optional).** `scripts/farmctl.py::deploy_script` runs `rm -rf "$H/repo/hexaz"` under any worker still running there. Today's workers import everything at startup, so this is harmless. The R116 doc fix (stop and wait before deploy) covers it. Optionally, refuse to deploy while `$H/*/*/worker.pid` names a live `hexaz.selfplay`. — DONE (M13c)
- **R125 (nit, optional).** `scripts/farmctl.py::ensure_hub`: the detached hub is never stopped by farmctl, and FARM.md says to `kill` "its pid", but nothing records that pid. Write it to `runs/<run>/logs/hub.pid` (or print it) so the user can stop the hub cleanly. — DONE (M13c)
- **R126 (nit, optional, from R119).** When `[hub] token_file` is set to something other than `runs/<run>/token.txt`, `ensure_hub` should not auto-start a hub, because that hub reads `runs/<run>/token.txt`. Fail with a message saying to start the hub by hand, or check that the two files hold the same token. — DONE (M13c)

UNSURE answers:
- Hand checks (`check`/`deploy` on a real host): accepted. They are tracked as `M13d (user)`, and M13d is the hand-run milestone anyway.
- `>>` instead of `>` for `worker.log`: accepted. The grader requires it, and it keeps a crashed worker's traceback.
- Not writing `$!` to `worker.pid`: accepted, it's the right call given the flock order. Use `$!` for the R117 readiness check instead.
- The launcher starts the hub only on the box where farmctl runs, and only when `runs/<run>/config.toml` exists. It never starts the trainer: accepted, and FARM.md says so.
- Roles `worker`/`trainer`/`none`, with the trainer running workers only when `workers > 0`: accepted.

I ran the full test command myself (docs venv): 575 passed, 1 skipped, 14 warnings in 268 s, and node 53 passed with 0 failed. Both exited 0.

Verdict: CHANGES. R116, R117, R118 (Codex) and R123 must be fixed. R119/R124–R126 are optional nits. R120 and R122 are not needed.

VERDICT: CHANGES

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R116.** The code-update sequence in `docs/FARM.md` can leave the old worker running with the old code. `scripts/farmctl.py::stop_script` returns as soon as it writes STOP. If the worker is still finishing a 7×7 game when deploy finishes, `start_script` clears STOP and reports the old PID as `ALREADY`. I reproduced this sequence with a live worker-shaped process. Document an explicit wait for worker exit before deploy, and have start wait or refuse to clear an existing STOP while workers are still shutting down.  _(from Codex's first pass)_ — DONE (M13c)
- **R117.** `scripts/farmctl.py::cmd_start` drops the PID from each `STARTED` line and makes a single PID-file-based check after eight seconds. `hexaz/selfplay.py::main` writes the PID file only after imports, the `/config` request, the lock, and thread setup. The worker's HTTP timeout alone is 60 seconds. A busy mini PC or a slow config response can leave a live process labelled “exited at startup.” A missing status row is silently treated as success. Track each launched PID through a bounded readiness check and distinguish pending startup, exit, and a status check that could not verify the worker.  _(from Codex's first pass)_ — DONE (M13c)
- **R118.** Following `docs/FARM.md` after the README setup uses bare `python scripts/farmctl.py` even though the setup installs `hexaz` only into `.venv` and does not activate it. Bare `python` is absent in this Linux shell, and system `python3` fails the `hexaz.config` import. The venv invocation works. Use it throughout the farm instructions, and say to launch the foreground trainer and hub in separate terminals so the worker command can actually run.  _(from Codex's first pass)_ — DONE (M13c)

## Claude — 2026-12-13 — after M13c

What I read: the round-1 fixes in `scripts/farmctl.py` (`start_script`, `stop_script`, `status_script`, `ready_script`/`parse_ready`, `deploy_script`, `cmd_start`, `_await_ready`, `cmd_stop`, `ensure_hub`), `docs/FARM.md` "Code updates", the startup order in `hexaz/selfplay.py::main`, Codex's first pass, STATUS, BRIEF and PROMISES. This is a later round, so I checked whether the earlier items are fixed and whether the new code adds a likely bug. There is no `_dev/DECISIONS.md`.

Earlier items:
- **R116: fixed.** `start_script` keeps STOP and exits 3 with `STOPPING` lines while a pid-file worker is alive. Plain `stop` lists the `RUNNING` workers. FARM.md now uses `stop --force` (or `stop` plus `status`) before `deploy`.
- **R117: fixed.** `cmd_start` keeps the pids from the `STARTED` lines. `_await_ready` tells ready, starting and exited apart, and a missing row or a failed probe is "could not verify".
- **R118: fixed.** Every user-facing command line is `.venv/bin/python scripts/farmctl.py`, and a python without `hexaz` gets a clear message.
- **R123–R126: fixed.** The R123 tests run the real hub auto-start and the slow-start case.

Codex's items:
- **R127:** real, but not blocking. See my note on the item and R131.
- **R128 (test, for Claude):** valid as a test plan for the R127 fix. It's about the implementer's `tests/test_farmctl.py`, not the grader, so it goes with R131 into the M13d PROMISES line.
- **R129:** agree, nit.
- **R130:** not needed. See my note on the item.

New items:
- **R131 (deferred to M13d, PROMISES).** `scripts/farmctl.py`: `stop_script`, `status_script`, `deploy_script` and `start_script`'s STOP/ALREADY checks find workers only through `worker.pid`. The worker writes that file after its imports, `/config` and the flock. So a worker that `_await_ready` reports as "still starting":
  - shows `alive no` in `status`, although the message tells the user to "check `status` in a minute";
  - survives `stop --force`;
  - doesn't block `deploy`;
  - lets a plain `stop` followed by `start` clear STOP.

  Fix it by scanning `/proc/[0-9]*/cmdline` with the existing `is_worker` (a small `live_workers RUN` helper that prints `W PID`) and using that in all four places. Keep `worker.pid` only as the ready marker. The scenario needs a worker that is still starting after the 30 s wait, so I don't block M13c on it. M13d's real-farm `stop --force`/`start` cycle is exactly where it would show up, so it's due there.
- **R132 (nit, optional).** `docs/FARM.md` "Code updates": add one line saying not to run `stop`/`deploy` while `start` has just reported a worker "still starting". Wait until `status` shows it `alive yes` first. Until R131 lands, that's the documented way around it.

UNSURE answers:
- `start` refuses a host where a worker is still finishing its game instead of waiting for it: accepted. The message says exactly what to do, and other hosts still start.
- A worker that is still "starting" at the deadline isn't a failure: accepted. That's what R117 asked for. R131 makes `status` able to see it.
- Hand checks: still `M13d (user)`, accepted as before.
- `>>` for `worker.log`, no `$!` in `worker.pid`, starting the hub only on the farmctl box, and the roles: accepted in round 1, no change.

I ran the full test command myself (docs venv): 585 passed, 1 skipped, 14 warnings in 280 s. Node: 53 passed, 0 failed.

Verdict: APPROVED. R116–R118 and R123 are fixed. R127/R128 go into PROMISES as R131, due M13d. R129 and R132 are optional nits, and R130 is not needed.

VERDICT: APPROVED

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R129 (nit, optional).** `scripts/farmctl.py::_await_ready` calculates the deadline before polling but gives every SSH call a fresh 60-second timeout. I measured a 0.30-second return with `--wait 0.05` and a 0.25-second probe. A connection lost during startup can similarly extend the advertised wait by up to a minute. Budget the probes against the remaining time, or document the extra probe time explicitly.  _(from Codex's first pass)_

