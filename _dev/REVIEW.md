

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

## Gemini — 2026-12-12 — after M12 (first pass)

What I read: `hexaz/export.py`, `scripts/vendor_ort.py`, `scripts/make_spike_assets.py`, `web/vendor/ort/VERSION`, `web/worker.js`, `web/spike/index.html`, `web/spike/spike.js`, `docs/SPIKE.md`, `tests/test_export.py`, `tests/test_spike_scripts.py`, `web/test/spike.test.js`, `web/test/worker.test.js`, `_dev/STATUS.md`, `_dev/PROMISES.md`, `_dev/TESTRESULTS.md`. Checked against SPEC M12 and §2.6.

No blocking issues found in the code:
- `hexaz/export.py` (`_export_checked`, `parity_check`, `export_dev`, `export_checkpoint`): exports to a `.tmp_` sibling, checks parity (returning `math.inf` on any non-finite diff), and `os.replace`s only on pass, leaving any existing `out_onnx` untouched on failure. Matches R94/R96.
- `web/worker.js`: `loadOrt()` imports `./vendor/ort/1.32.0/ort.wasm.min.mjs`, sets `wasmPaths` relative to `import.meta.url`, and sets `numThreads = 1`. `policyFromLogits` masks illegal canonical logits, applies stable softmax, guards non-finite totals, and maps to real order via `decodePolicy`. `createWorkerHandler` implements `load`, `search`, `cancel`, spike-only `infer`, superseded-load release, and in-flight session retirement.
- `scripts/vendor_ort.py` and `scripts/make_spike_assets.py`: clean, offline-testable, and match SPEC M12 (`dev` CLI args and `manifest.json` written last).
- `web/spike/index.html` and `web/spike/spike.js`: relative URLs only, loads `../models/hex<N>_dev.onnx` directly, times cold load and whole moves, and `Compare` checks raw `infer` outputs element-by-element within `1e-4` plus `model_file`/`n`.
- Hand acceptance checks (vendoring ORT from npm, generating `*_dev.onnx`/fixtures/`manifest.json`, and browser/phone measurements in `docs/SPIKE.md`) were not possible in the automated session and are properly deferred to `M15 (user)` in `_dev/PROMISES.md` with `max_sims_7 = TBD` guarded by an `M20` promise.

Items:
- **R98 (nit, optional).** `web/worker.js::onSearch`: `stopRunning()` is called at the top of `onSearch` before `sessionFor(msg)`. If a valid search is running and a malformed `search` arrives with a mismatched `n` (or before a model is loaded), the running search is stopped before posting `"size mismatch"` / `"no model"`. Moving `stopRunning()` after `if (entry === null) return;` (e.g. in M17) avoids cancelling an active search on a rejected request.
- **R99 (nit, optional).** `web/spike/spike.js::compare`: `div.innerHTML = \`${name}: ...\`` interpolates `c.name` as HTML instead of setting `textContent`. Harmless for the fixed `DEV_CASES`, and `web/spike/` is removed in M21.
- **R100 (test, for Claude).** `M12 (tests)` promise (R95: checkpoint CLI parity failure) is covered by `tests/test_export.py::test_checkpoint_cli_parity_failure_keeps_existing_file_and_exits_1` (added by the M12 implementer) and can be ticked in `_dev/PROMISES.md` if you accept it as satisfying R95.

Full test run: `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test` — 467 passed, 1 skipped, 14 warnings (pytest); 53 passed, 0 failed (node); exit 0.

VERDICT: APPROVED

