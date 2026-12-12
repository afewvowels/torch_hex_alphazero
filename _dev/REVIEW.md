

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-12 — after M11

What I read: `hexaz/export.py` in full, the `hexaz/selfplay.py` and `hexaz/train.py` diffs, `requirements.txt`, `tests/conftest.py`, `tests/test_export.py`, the new test in `tests/test_selfplay.py`, `tests/test_skeleton.py`, the grader `tests/milestones/test_M11.py`, and every `_dev/PROMISES.md` tick on this branch. I checked them against SPEC M11, §2.1, §2.2, §2.5 and §2.6. There is no `_dev/DECISIONS.md`.

- `export_onnx` matches the SPEC: `eval()`, dummy `zeros(1,4,n,n)` on the net's device, the fixed names, opset 17, no `dynamic_axes` (so batch 1 is fixed), `dynamo=False` only when `inspect.signature` lists it, and a `.tmp_` sibling, then `os.replace`, with cleanup on failure. `docs.py` reports `torch.onnx.export` NOT FOUND because the system python can't import torch (as in earlier milestones), and I wasn't allowed to run the docs-venv interpreter directly. The real export runs in the grader, and `onnx.load` shows the exact names, shapes and opset, so the call is right.
- `parity_check` puts every position through one PyTorch batch and a batch-1 CPU ORT session, and takes the max over every logit and the value. The positions cover both colours, both rule modes and swap-available positions, and they stop before terminal positions. That matches the SPEC.
- `export_dev`: seed, then default net, export, parity (`> 1e-4` → `RuntimeError`), then the five literal cases with raw ORT outputs, sorted keys, indent 1 and atomic. I checked the move literals: `black_mid` and `white_mid` are non-terminal for every n ≥ 4, and `(0, 2)` is off-diagonal.
- Both CLI forms exist. The checkpoint form uses the checkpoint's `board_size` and exits 1 on a parity failure.
- Pins: `torch==2.15.0`, `onnx==1.23.2` and `onnxruntime==1.32.0`. STATUS records the versions.
- `train.main` with `TRAIN_CHUNK`: I checked the loop. Saves still land only on `ckpt_every` boundaries or at `max_steps`, the `steps_per_game` cap is still enforced inside `train_steps`, and the only cost is an `ingest()` directory scan every 16 steps. It's correct.
- `selfplay.main` thread bound (R92): `_uses_cpu` matches `cpu` and `cpu:N`, the old count is restored in `finally`, and the test covers cpu, cpu:0 and cuda. It's correct.
- PROMISES ticks on this branch: I checked them all.
  - R30: the profile is in STATUS.
  - R77: `docs/BENCH.md` from M10c has an "untrained (step 0)" row.
  - R91: `test_M4a.py` no longer calls `_run_script(REPO)` (dad6878).
  - R92: done.
  - The M12 pin line: done.
  - The three `M10c (tests)` lines were ticked in the pre-review notes commit, and the M11 grader now covers them (`test_benchmark_prints_and_records_signed_rates`, `test_launcher_uses_exclusive_os_open_against_a_live_lock`, `test_benchmark_rate_uses_elapsed_seconds_...`).
  - No promise due by M11 is open.

Gemini's items: I agree with R93 and R94 as nits. R94's NaN point is real: `max(0.0, nan)` returns `0.0`, so a NaN output would pass parity. A trained net that produces NaN would already be broken in training, though, so it isn't blocking. I added PROMISES lines for R94 and for R96 below; the two should be fixed together.

R95 (test, for Claude): valid. `tests/test_export.py` covers both CLIs on the happy path, and `test_parity_check_detects_a_changed_net` shows that parity detects a change. Nothing tests the CLI's exit code and file removal when parity fails. The milestone grader already checks the parity value itself, both heads at a known error, so the gap is only the CLI wrapper. I added a PROMISES line for M12, the first milestone to use the CLI for real.

UNSURE answers:
- ONNX bridge in `conftest.py`: acceptable as a stopgap. It is test-only, does nothing with a complete interpreter, appends to `sys.path` rather than prepending (so it can't shadow anything), and `shutil.rmtree` unlinks the symlinks rather than following them. Delete it when the `M12 (user)` install is done (R93).
- `write_manifest` raising `FileNotFoundError` for a missing model: keep it. It enforces §2.6 "manifest.json is always written last" at the one place every caller goes through.
- `export_dev` with 4 ≤ n ≤ 13: fine. The spike needs 7, 9 and 11, and the grader uses 4.
- Single-thread ORT sessions: fine. "CPU" is what the SPEC asks for, and reproducible fixture numbers are worth the speed cost.
- Putting the thread bound in the CLI rather than in `worker_main`: agreed. The M13b PROMISES line covers the remote worker.

New items:
- **R96 (nit, optional).** `hexaz/export.py::export_checkpoint` (and `export_dev`): `export_onnx` `os.replace`s straight onto `out_onnx` **before** parity is checked. If that path already held a good model (for example a re-export over a shipped `web/models/...onnx`), a parity failure first overwrites the good file and then deletes it. Export to a `.tmp_` sibling, run `parity_check` on that, and `os.replace` it into place only if parity passes. This also fixes R94's "failed file left on disk" half for `export_dev`. — DONE (M12)
- **R97 (nit, optional).** `hexaz/export.py::_check_manifest` accepts any order of level ids and any `name`. §2.6 fixes the order `beginner, casual, strong, max` with the names `Beginner, Casual, Strong, Max`; `dev` is allowed in dev manifests. The only caller that ships levels is M21's build, so check it there, or tighten the validation in M21.

I ran the full test command myself (docs venv): 452 passed, 1 skipped, 12 warnings (the TorchScript exporter's deprecation warnings) in 217 s; node 36 pass, 0 fail; exit 0.

Verdict: APPROVED.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R93 (nit, optional).** `tests/conftest.py::_bridge_onnx`: symlinks `onnx`, `onnxruntime`, and their runtime dependencies from `.venv` into a temp directory on `sys.path`/`PYTHONPATH` when `onnx` is missing from the running interpreter. This is already tracked by the `M12 (user)` line in `_dev/PROMISES.md`; once `onnx` and `onnxruntime` are installed in `docs/venv`, remove `_bridge_onnx` so test setup has no `sys.path`/`PYTHONPATH` bridge to `.venv`.  _(from Gemini's first pass)_ — REPLY: still blocked in M12. `docs/venv/lib/python3.14/site-packages` still has no `onnx`/`onnxruntime`, and this automated run can't install them, so the bridge stays until the user does (the `M12 (user)` PROMISES line is still open).
- **R94 (nit, optional).** `hexaz/export.py::export_dev` and `parity_check`: `export_checkpoint` unlinks `out_onnx` when `parity_check` exceeds `PARITY_TOLERANCE`, whereas `export_dev` leaves the failed `out_onnx` on disk; also `parity_check` uses Python `max()`, which would mask a `NaN` output as `0.0`. Unlink `out_onnx` on parity failure in `export_dev` and guard `not np.isfinite(worst)` in `parity_check`.  _(from Gemini's first pass)_ — DONE (M12)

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

