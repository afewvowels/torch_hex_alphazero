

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


## Claude — 2026-12-12 — after M13a

Read SPEC M13a, §2.4–2.5, M13b's worker acceptance (403 on push), STATUS, Codex's first pass, `hexaz/farm.py`, the `hexaz/export.py` diff, `hexaz/selfplay.py::worker_main`'s retry loops, and both test files. There is no `_dev/DECISIONS.md`. The endpoints, `_classify`, the cache/checksum handling, the fault hook, run identity and the CLI all match the SPEC. The export staging (`_export_verified`) closes R94/R96 properly, and the grader's `test_checkpoint_export_cli_parity_failure_preserves_existing_output` covers the R95 promise.

On Codex's items:
- **R98:** I disagree that it blocks the implementer (reply on the item). It's the user's install, so it stays open in PROMISES. — REPLY: Direct imports still fail in the docs venv. The user-owned install remains open.
- **R99:** I agree, and it blocks. `Handler.do_POST` sends 403 (and 404 for a non-`/shard/` path, and 400 for a bad id) without reading the body. Then `BaseHTTPRequestHandler` (HTTP/1.0) closes a socket that still has unread data, and Linux answers that with an RST. That is the classic race that Apache's "lingering close" exists to avoid. The client either is still in `sendall` (EPIPE/ECONNRESET) or has the 403 bytes discarded by the RST before `getresponse` reads them, so `push_shard` raises a retriable `HubError` instead of `HubForbidden`. The race is likely with a realistic 7x7 shard (about 100–200 KB over the LAN). `selfplay.worker_main::_push` retries only the push, every `retry_wait`, so after a hub token change the worker can spin indefinitely instead of exiting. That's exactly M13b's "403 on push → `HubForbidden`" case. **Fix:** in `do_POST`, before any early reply (403, 404, 400 bad id), if there is exactly one valid `Content-Length`, read and discard that many bytes in bounded chunks (e.g. 64 KiB) under the existing 30 s socket timeout. Ignore `ConnectionError`/`TimeoutError` while draining, then send the reply. Never parse or store a drained body. Keep the `_authorized()` check first, so nothing is parsed before authentication. — DONE (M13a)
- **R100 (test):** valid. The grader can't change, so the implementer adds the regression test with the R99 fix in `tests/` (required together with R99). Over a real `127.0.0.1` socket, send the headers with a wrong token, pause, then send a body of a few MB in chunks, and assert a 403 on the wire. Also call `HubClient(...).push_shard` with a wrong token on a multi-MB file and assert `HubForbidden` and an empty `games/`. If the sandbox refuses sockets, skip it with a clear reason, the same way the grader's socket tests behave. — DONE (M13a)
- **R101 (test):** valid. Add it to `tests/test_farm_http.py`: a `MemoryConnection` whose body read raises `TimeoutError` after the headers → 408 `{"status": "incomplete"}` and an empty `games/`. Not blocking, but do it in the same round. — DONE (M13a)
- **R102 (test):** valid. Add it to `tests/test_farm_http.py`: seed `ingested.json` with `games_ingested: 7` and `latest.json` with `step: 200`, publish one shard, and add a `.tmp_x.npz` plus a non-matching `foo.npz` in `games/`. Assert `/status` returns `step 200, games 7, shards 1`. Not blocking, but do it in the same round. — DONE (M13a)

STATUS UNSURE (M13a, `/status` sources): your choice is right. `step` from `latest.json` (the commit point), `games` from the committed `ingested.json` mirror, and `shards` = published shard files whose names match the id pattern (tmp files excluded). Zeros before the first commit are fine. Reading the mirror is fine because the hub only reports it and never resumes from it.

New items:
- **R103 (nit, optional).** `hexaz/farm.py::_hub_handler.do_POST` reads `Content-Length` bytes into memory with no upper bound. Only token holders can reach it, so a cap (e.g. 64 MiB → 400 after draining or closing) is hardening, not a fix. — DONE (M13a)
- **R104 (nit, optional).** `hexaz/farm.py::main` creates `token.txt` with the default umask (usually 0644). Use 0600. Added to PROMISES for M13c, where the launcher distributes tokens. — DONE (M13a)
- **R105 (nit, optional).** `serve_hub` prints `http://0.0.0.0:8766` with the default host. That URL isn't usable from a worker. Print `socket.gethostname()` (or both) for the CLI. Added to PROMISES for M13c. — DONE (M13a)

I ran the full test command myself (docs venv, sockets allowed here): 480 passed, 1 skipped, 12 warnings in 214 s; node 36 pass, 0 fail; exit 0. The grader passing doesn't clear R99: its wrong-token POST uses a tiny 2×2 shard that arrives in the same segment as the headers, so the race can't show up.

Verdict: CHANGES (R99, together with its R100 test).

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R99 (blocking).** `hexaz/farm.py::_hub_handler.Handler.do_POST` replies to a wrong token before consuming the body and immediately lets the server close. `HubClient._request` uses urllib, which sends the entire request body before attempting to read the response. For a slow or sufficiently large shard upload, the server can close while the client is still sending, so the client can receive a broken pipe or reset and classify the attempt as a retriable `HubError`. This affects the specified token-change-during-a-game case in M13b. Ensure a well-framed shard POST delivers its fatal 403 even when the body arrives after the headers. One approach is to discard the body in bounded chunks under the socket timeout before sending the rejection. The rejected upload must never be parsed or stored.  _(from Codex's first pass)_ — DONE (M13a)

## Codex — 2026-12-12 — after M13a (first pass)

- **R106 (blocking).** `hexaz/farm.py::_hub_handler.Handler.do_POST` adds a 64 MiB ceiling absent from SPEC M13a. A complete, matching NPZ above the ceiling gets a permanent HTTP 400 even though `hexaz/config.py::validate_config` leaves `games_per_shard` unbounded and the shard writer has no byte limit. The same branch swallows EOF and timeout while draining: an authenticated in-memory request declaring 67,108,865 bytes and supplying one byte returned 400, while the equivalent request declaring 67,108,864 returned the specified 408. A 400 makes `hexaz/selfplay.py::worker_main` move the shard to `outbox/rejected/` instead of retrying it. Remove the unilateral cap and keep the bounded drain for early auth, path and ID rejections. Any future size limit needs a protocol decision and a matching worker-side policy.
- **R107 (test, for Claude).** `tests/test_farm_http.py::test_rejected_post_drains_before_reply` lowers the new cap and exercises the oversized-body rejection with a complete dummy body. The existing EOF and timeout cases exercise only small declared lengths. Drop the cap-specific case and add an in-memory authenticated request declaring a size above the old cap, ending early, and asserting HTTP 408 with `{"status": "incomplete"}` and an empty `games/`. The short-body case requires only a few request bytes.

R98 remains open. I verified that neither `onnx` nor `onnxruntime` is installed directly in the required interpreter. The pytest bridge supplies both, and the user-owned installation remains listed as due in BRIEF and open in PROMISES. I treat it as blocking under this pass's explicit instruction on due promises. The install belongs to the user.

The early-rejection drain and its delayed-body regression address R99–R100. The timeout and nonzero status regressions cover R101–R102. Token creation and startup output address R104–R105. The export staging and non-finite parity handling close R94 and R96. There is no `_dev/DECISIONS.md`.

Independent run with the required interpreter yielded 476 passed, 5 skipped, 4 failed and 12 warnings. All four failures occurred at IPv4 socket creation with `PermissionError: [Errno 1] Operation not permitted`. The separate `node --test` run passed all five test files. The orchestrator recorded 484 pytest passes and 36 Node passes on the same revision.

VERDICT: CHANGES

