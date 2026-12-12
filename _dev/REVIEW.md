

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
- **R96 (nit, optional).** `hexaz/export.py::export_checkpoint` (and `export_dev`): `export_onnx` `os.replace`s straight onto `out_onnx` **before** parity is checked. If that path already held a good model (for example a re-export over a shipped `web/models/...onnx`), a parity failure first overwrites the good file and then deletes it. Export to a `.tmp_` sibling, run `parity_check` on that, and `os.replace` it into place only if parity passes. This also fixes R94's "failed file left on disk" half for `export_dev`. — DONE (M13a)
- **R97 (nit, optional).** `hexaz/export.py::_check_manifest` accepts any order of level ids and any `name`. §2.6 fixes the order `beginner, casual, strong, max` with the names `Beginner, Casual, Strong, Max`; `dev` is allowed in dev manifests. The only caller that ships levels is M21's build, so check it there, or tighten the validation in M21. — REPLY: Tracked by the existing M21 promise.

I ran the full test command myself (docs venv): 452 passed, 1 skipped, 12 warnings (the TorchScript exporter's deprecation warnings) in 217 s; node 36 pass, 0 fail; exit 0.

Verdict: APPROVED.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R93 (nit, optional).** `tests/conftest.py::_bridge_onnx`: symlinks `onnx`, `onnxruntime`, and their runtime dependencies from `.venv` into a temp directory on `sys.path`/`PYTHONPATH` when `onnx` is missing from the running interpreter. This is already tracked by the `M12 (user)` line in `_dev/PROMISES.md`; once `onnx` and `onnxruntime` are installed in `docs/venv`, remove `_bridge_onnx` so test setup has no `sys.path`/`PYTHONPATH` bridge to `.venv`.  _(from Gemini's first pass)_ — REPLY: The docs venv still lacks these packages and is outside the writable workspace. The existing bridge remains in use.
- **R94 (nit, optional).** `hexaz/export.py::export_dev` and `parity_check`: `export_checkpoint` unlinks `out_onnx` when `parity_check` exceeds `PARITY_TOLERANCE`, whereas `export_dev` leaves the failed `out_onnx` on disk; also `parity_check` uses Python `max()`, which would mask a `NaN` output as `0.0`. Unlink `out_onnx` on parity failure in `export_dev` and guard `not np.isfinite(worst)` in `parity_check`.  _(from Gemini's first pass)_ — DONE (M13a)


## Codex — 2026-12-12 — after M13a (first pass)

Reviewed SPEC §2.4–2.5 and M13a, the previous review and milestone record, the CTF server/client patterns, the farm implementation and its callers, the export changes, and both M13a test files. There is no `_dev/DECISIONS.md`. The orchestrator recorded 480 pytest passes, one skip, and 36 Node passes. The export changes stage and verify the artifact before replacing the destination and cover the earlier R94/R96 findings.

- **R98 (blocking, user-owned).** `_dev/PROMISES.md` and `_dev/BRIEF.md` still list the M12 ONNX installation due by M13a. A direct import using the required interpreter still raises `ModuleNotFoundError: No module named 'onnx'`. `tests/conftest.py::_bridge_onnx` supplies dependencies during pytest, so the recorded green run leaves the promise open. Install the pinned `onnx` and `onnxruntime` in `/home/keith/ai-projects/docs/venv`, verify both imports directly, and tick the existing promise.
- **R99 (blocking).** `hexaz/farm.py::_hub_handler.Handler.do_POST` replies to a wrong token before consuming the body and immediately lets the server close. `HubClient._request` uses urllib, which sends the entire request body before attempting to read the response. For a slow or sufficiently large shard upload, the server can close while the client is still sending, so the client can receive a broken pipe or reset and classify the attempt as a retriable `HubError`. This affects the specified token-change-during-a-game case in M13b. Ensure a well-framed shard POST delivers its fatal 403 even when the body arrives after the headers. One approach is to discard the body in bounded chunks under the socket timeout before sending the rejection. The rejected upload must never be parsed or stored.
- **R100 (test, for Claude).** `tests/milestones/test_M13a.py::test_rejects_unauthorized_invalid_and_truncated_requests` checks wrong-token POSTs only with the tiny one-game 2×2 shard. Add a socket test that controls body delivery after the headers so buffering cannot hide R99. Assert a 403 on the wire, `HubForbidden` through `HubClient.push_shard`, and an empty `games/`.
- **R101 (test, for Claude).** `tests/milestones/test_M13a.py::test_incomplete_upload_is_retriable_and_stores_nothing` uses a complete body and the fault hook. The raw test half-closes its write side, triggering EOF, and `tests/test_farm_http.py::test_partial_and_invalid_uploads_leave_games_empty` also uses EOF. An implementation that drops the body-read `TimeoutError` branch still passes. Inject a read timeout after receipt of the headers and assert 408 with `{"status": "incomplete"}` and an empty `games/`. The existing in-memory connection can exercise this deterministically.
- **R102 (test, for Claude).** `tests/milestones/test_M13a.py::test_happy_path_status_config_latest_checkpoint_and_push` reads `/status` only when both counts are zero. Hard-coded zero counts pass. Seed the committed `ingested.json` mirror with a nonzero count, publish a shard, and assert both status fields update. Include a temporary filename in `games/` to prove the count ignores it.

An independent in-memory probe injected a body read timeout and observed 408 with an empty `games/`. R99 follows from the handler and the installed CPython HTTP send order. The review sandbox refused IPv4 socket creation, so I could not reproduce R99 over TCP here.

Independent full run with the required interpreter finished with 473 passed, 4 failed, 4 skipped, and 12 warnings in 211.26 s. All four failures were `PermissionError` at IPv4 socket creation in the M13a grader. The separate `node --test` run passed all five test files.

Recommendation: CHANGES.
