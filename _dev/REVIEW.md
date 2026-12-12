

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

## Gemini — 2026-12-12 — after M11 (first pass)

What I read: `hexaz/export.py`, `hexaz/selfplay.py`, `hexaz/train.py`, `requirements.txt`, `tests/conftest.py`, `tests/milestones/test_M11.py`, `tests/test_export.py`, `tests/test_selfplay.py`, and `tests/test_skeleton.py`, checked against `_dev/SPEC.md` (M11, §2.1, §2.2, §2.5, §2.6) and `_dev/PROMISES.md`.

- `hexaz/export.py` implements all required §2.2 names (`export_onnx`, `parity_check`, `write_manifest`, `export_dev`, and `python -m hexaz.export` CLI for both checkpoints and `dev`).
- `export_onnx` puts the net in `eval()` mode, exports `[1, 4, n, n]` with `input_names=["board"]`, `output_names=["policy_logits", "value"]`, `opset_version=17`, `dynamo=False` (checked via `inspect.signature`), and writes atomically via a `.tmp_` sibling + `os.replace` with cleanup on error.
- `parity_check` covers both colours, both rule modes, and swap-available positions, compares PyTorch eval-mode outputs against CPU `onnxruntime`, and returns the max absolute error over both heads.
- `write_manifest` validates the §2.6 schema (including `file` existence in `out_dir` and consistent `swap_modes` per size) and writes `manifest.json` atomically with `sort_keys=True, indent=1`.
- `export_dev` exports the seeded default net, verifies parity `<= 1e-4`, and writes the 5 fixed cases (`empty_off`, `black_mid`, `white_mid`, `white_swap_turn`, `after_swap`) using raw CPU `onnxruntime` outputs.
- `requirements.txt` pins `torch==2.15.0`, `onnx==1.23.2`, and `onnxruntime==1.32.0`, and `STATUS.md` records the installed versions (M11 pin note done).
- `hexaz/selfplay.py::main` pins CPU workers to 1 intra-op torch thread and restores the previous thread count in `finally` (closes R92; `M13b` promise added for the remote worker). `hexaz/train.py::main` chunks training into at most `TRAIN_CHUNK = 16` steps between `STOP` checks while still saving on `ckpt_every` boundaries.
- All M11 promises are closed.

Non-blocking items:
- **R93 (nit, optional).** `tests/conftest.py::_bridge_onnx`: symlinks `onnx`, `onnxruntime`, and their runtime dependencies from `.venv` into a temp directory on `sys.path`/`PYTHONPATH` when `onnx` is missing from the running interpreter. This is already tracked by the `M12 (user)` line in `_dev/PROMISES.md`; once `onnx` and `onnxruntime` are installed in `docs/venv`, remove `_bridge_onnx` so test setup has no `sys.path`/`PYTHONPATH` bridge to `.venv`.
- **R94 (nit, optional).** `hexaz/export.py::export_dev` and `parity_check`: `export_checkpoint` unlinks `out_onnx` when `parity_check` exceeds `PARITY_TOLERANCE`, whereas `export_dev` leaves the failed `out_onnx` on disk; also `parity_check` uses Python `max()`, which would mask a `NaN` output as `0.0`. Unlink `out_onnx` on parity failure in `export_dev` and guard `not np.isfinite(worst)` in `parity_check`.
- **R95 (test, for Claude).** `tests/milestones/test_M11.py`: the milestone test does not exercise the `python -m hexaz.export` CLI entrypoints or the non-zero exit / file cleanup when `parity_check > 1e-4` (though `tests/test_export.py` covers both happy-path CLIs). Consider adding a parity-failure CLI check.

Verdict: APPROVED.


