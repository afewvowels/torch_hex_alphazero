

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

## Codex — 2026-12-13 — after M13c (first pass)

- **R116.** The code-update sequence in `docs/FARM.md` can leave the old worker running with the old code. `scripts/farmctl.py::stop_script` returns as soon as it writes STOP. If the worker is still finishing a 7×7 game when deploy finishes, `start_script` clears STOP and reports the old PID as `ALREADY`. I reproduced this sequence with a live worker-shaped process. Document an explicit wait for worker exit before deploy, and have start wait or refuse to clear an existing STOP while workers are still shutting down.
- **R117.** `scripts/farmctl.py::cmd_start` drops the PID from each `STARTED` line and makes a single PID-file-based check after eight seconds. `hexaz/selfplay.py::main` writes the PID file only after imports, the `/config` request, the lock, and thread setup. The worker's HTTP timeout alone is 60 seconds. A busy mini PC or a slow config response can leave a live process labelled “exited at startup.” A missing status row is silently treated as success. Track each launched PID through a bounded readiness check and distinguish pending startup, exit, and a status check that could not verify the worker.
- **R118.** Following `docs/FARM.md` after the README setup uses bare `python scripts/farmctl.py` even though the setup installs `hexaz` only into `.venv` and does not activate it. Bare `python` is absent in this Linux shell, and system `python3` fails the `hexaz.config` import. The venv invocation works. Use it throughout the farm instructions, and say to launch the foreground trainer and hub in separate terminals so the worker command can actually run.
- **R119.** `scripts/farmctl.py::ensure_hub` and `hexaz/farm.py::main` disagree about the token source for an auto-started hub. With the supported `[hub] token_file` override, the launcher probes with the override while its new hub reads or creates `runs/<run>/token.txt`. After a restart, a missing default token file can therefore produce a healthy hub that immediately rejects the launcher's credential. Make the child and readiness probe use the same token file, and check the configured credential before leaving a detached hub behind.
- **R120 (test, for Claude).** `tests/milestones/test_M13c.py::test_checksum_retry_keeps_old_evaluator_during_backoff` snapshots the history of checkpoint loads and games. It never observes the active evaluator. I injected `evaluator = None` into the fetch retry handler in memory and the test still passed. Observe the old evaluator's identity or liveness during the retry and retain the existing assertions on games and checkpoint steps. The implementation retains the evaluator, but the R112 test promise is still open in substance.
- **R121 (test, for Claude).** Neither `test_M13c.py::test_farmctl_start_fails_and_starts_no_worker_when_the_hub_is_unreachable` nor the startup tests in `tests/test_farmctl.py` exercise starting a hub from a valid local run. A launcher that only probes an externally started hub passes those checks. Add a temp-run CLI test with a closed port and a local SSH stand-in. Require the hub to become reachable with the intended token before the first SSH launch. Check that `farmctl status` actually combines the hub counters and remote worker rows. Also cover a live worker that publishes readiness after the initial probe and a delayed startup exit that logs the actual failure.
- **R122.** The open `M12 (user)` ONNX install is still explicitly due in the current `_dev/BRIEF.md`. Both packages are absent from the docs venv and the suite uses `tests/conftest.py::_bridge_onnx`. The earlier carry-over in `_dev/PROMISES.md` does not close the line. Under the current review instructions this is blocking until the install is verified and the promise is ticked, or the user changes its due date.

The real-host `check` and `deploy` acceptance checks remain unverified and are already tracked by the M13d user promise. R104–R115 were assigned in earlier reviews before those reviews were archived or removed from the active file.

Independent test run using the requested command returned 1. Pytest reported 537 passed, 34 failed, and 5 skipped. The failing cases exercise loopback sockets, which this sandbox denies at socket creation with `PermissionError: [Errno 1] Operation not permitted`. The separate `node --test` run passed all seven test files. Focused runs passed 26 launcher unit cases and five milestone cases without loopback.

VERDICT: CHANGES

