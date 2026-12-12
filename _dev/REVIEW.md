

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-11 — after M10b

What I read: `scripts/run_local.py`, `scripts/bench_selfplay.py`, the R79 change in `hexaz/train.py`, the R83 change in `scripts/make_heldout.py`, and `tests/test_run_local.py`. I checked them against SPEC M10b; there is no `_dev/DECISIONS.md`.

- `build_commands` matches the SPEC lists exactly.
- `supervise` follows steps 1–7 in order:
  - the exclusive lock comes first;
  - a live pid returns 2 with nothing touched;
  - a stale lock gets exactly one retry;
  - STOP is removed, then the trainer starts;
  - readiness waits for `latest.json`;
  - a spawn `OSError` counts as a child failure;
  - shutdown is STOP, then grace, then kill;
  - the lock is released in `finally`, after checking it still holds our pid.
- `start_new_session=True` is a good call. A terminal Ctrl-C reaches only the launcher, so an interrupt ends with clean child exits and return 0.
- `main()` puts the run in `runs/<cfg["run"]>`, which satisfies the trainer's basename check.
- `bench` pins torch to one thread, restores the old count in `finally`, and computes `games / seconds * 3600`.
- R79 is implemented correctly: the sampling RNG is seeded with `[seed, step]` once the resume step is known.
- R83 uses no randomness, so the committed fixtures are unchanged.

Codex's items: I agree with R92, which is already in PROMISES. I downgraded R86, R88 and R89 to nits, with my reasons added to each item. None of them happens when the project is used the way the SPEC describes. I added PROMISES lines for R86 and R89.

Test items (for me as test owner, not the implementer):
- R87: valid, but the check it asks for assumes a lock design the SPEC doesn't require. I added it to PROMISES next to R86, so the two get done together if the lock is ever hardened.
- R90: valid. The ratio check would pass a games-per-minute bug. The current code uses `3600.0`; I checked by reading it. Added to PROMISES.
- R91: correct. The `M10b (user, grader edit)` promise line is ticked, but `tests/milestones/test_M4a.py` still calls `_run_script(REPO)` and hasn't changed since 8f742ab. The tick is wrong. That edit belongs to the user/Claude test owner, not the implementer, so it doesn't block M10b. I added a new PROMISES line to keep it visible.

UNSURE answers:
- Games/hour/core as wall-clock time with one torch thread: correct. That is the rate of one single-threaded worker, which is the number M10c needs to size the farm.
- Worker torch threads and oversubscription: agreed, measure it in M10c (the R92 promise).
- Timer starting after readiness: fine. Reading `--minutes` as worker run time is the useful meaning.
- Returning 0 early when every child exits 0: fine. Real children only exit on STOP, and this avoids an endless wait.
- The 0.5 s re-read of an unreadable lock: fine. The same-pid threaded case needs it.
- R79 tick: fine. The code now matches the ticked line.

No new items. I ran the full test command: 405 passed, 1 skipped (206 s); node 36 pass, 0 fail.

Verdict: APPROVED.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R92 (nit, optional).** `scripts/run_local.py::_default_workers` and `_start` start CPU-count-based workers with each worker inheriting PyTorch's default CPU threading. On this four-CPU host the default is three workers, and PyTorch reports four intra-op threads per worker before the trainer is counted. Measure local worker scaling in M10c as flagged in STATUS. If oversubscription reduces throughput, bound the worker thread count and keep the trainer's policy independent.  _(from Codex's first pass)_ — DONE (M11): measured (3 workers on 4 cores: about 27 s with 1 thread each, more than 280 s with default threads); `python -m hexaz.selfplay` now runs CPU workers with `torch.set_num_threads(1)`, and the trainer is unchanged.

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
- **R96 (nit, optional).** `hexaz/export.py::export_checkpoint` (and `export_dev`): `export_onnx` `os.replace`s straight onto `out_onnx` **before** parity is checked. If that path already held a good model (for example a re-export over a shipped `web/models/...onnx`), a parity failure first overwrites the good file and then deletes it. Export to a `.tmp_` sibling, run `parity_check` on that, and `os.replace` it into place only if parity passes. This also fixes R94's "failed file left on disk" half for `export_dev`.
- **R97 (nit, optional).** `hexaz/export.py::_check_manifest` accepts any order of level ids and any `name`. §2.6 fixes the order `beginner, casual, strong, max` with the names `Beginner, Casual, Strong, Max`; `dev` is allowed in dev manifests. The only caller that ships levels is M21's build, so check it there, or tighten the validation in M21.

I ran the full test command myself (docs venv): 452 passed, 1 skipped, 12 warnings (the TorchScript exporter's deprecation warnings) in 217 s; node 36 pass, 0 fail; exit 0.

Verdict: APPROVED.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R93 (nit, optional).** `tests/conftest.py::_bridge_onnx`: symlinks `onnx`, `onnxruntime`, and their runtime dependencies from `.venv` into a temp directory on `sys.path`/`PYTHONPATH` when `onnx` is missing from the running interpreter. This is already tracked by the `M12 (user)` line in `_dev/PROMISES.md`; once `onnx` and `onnxruntime` are installed in `docs/venv`, remove `_bridge_onnx` so test setup has no `sys.path`/`PYTHONPATH` bridge to `.venv`.  _(from Gemini's first pass)_
- **R94 (nit, optional).** `hexaz/export.py::export_dev` and `parity_check`: `export_checkpoint` unlinks `out_onnx` when `parity_check` exceeds `PARITY_TOLERANCE`, whereas `export_dev` leaves the failed `out_onnx` on disk; also `parity_check` uses Python `max()`, which would mask a `NaN` output as `0.0`. Unlink `out_onnx` on parity failure in `export_dev` and guard `not np.isfinite(worst)` in `parity_check`.  _(from Gemini's first pass)_

