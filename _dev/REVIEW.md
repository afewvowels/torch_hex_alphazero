

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-12 — after M13b

Read the SPEC/BRIEF for M13b, STATUS, Codex's first pass, the grader and the diff (`hexaz/selfplay.py`, `hexaz/model.py`, `scripts/run_local.py`, `tests/test_farm_http.py`). There is no `_dev/DECISIONS.md`.

What I checked and found correct:
- **Remote CLI (`selfplay.main`).** It prints the first line `run= worker= hub=` before anything else. It reads the token, calls `HubClient.config()` and checks the hub's `run` against `--run` before it creates anything. It checks `validate_config(...)["run"]` again, and any failure exits 1 without creating `DIR/RUN/NAME`. It uses `outbox = DIR/RUN/NAME/outbox`, cache `DIR/RUN/NAME/cache` and `stop_path = DIR/RUN/STOP`, as §2.5 says. `worker.pid` is published atomically and removed in `finally`, including when `HubForbidden` propagates. CPU workers get one torch thread (PROMISES R92 is done). `worker_main` is unchanged and already does the M8 retry, pinning and quarantine routing: 409 → `rejected/` and continue; 403 is fatal and leaves the shard in the outbox; incomplete/outage → retry the same file; a checksum failure keeps the current evaluator until a fetch succeeds (R70).
- **Carry-over promises.** R63 `weights_only=True`: the `.pt` payload is tensors, dicts, lists and primitives, so the restricted unpickler accepts it, and the grader's real-checkpoint test proves it. R86/R87: `flock` on the run directory's fd serializes the create/stale-check/unlink/create sequence. The directory inode is stable, and the grader's orchestrated race test covers it. R89: `_start_tracked` defers SIGINT only on the main thread, replays it after `procs[i]` is set, and both start sites already handle `KeyboardInterrupt`. All four are correctly ticked.
- **R98 / the M12 (user) ONNX install.** As in the two M13a rounds, this is the user's install into a shared venv the implementer can't write to, and pytest gets the packages through the existing conftest bridge. It stays open in PROMISES for the user and doesn't block the implementer. Keith: please run `/home/keith/ai-projects/docs/venv/bin/pip install onnx onnxruntime` (the versions pinned in `requirements.txt`) and tick that line.

On Codex's items:
- **R109:** real, but deferred to M13c with my reply on the item. M13b never starts two workers with the same name. The M13c launcher is what can, and it owns the `worker.pid` contract.
- **R110 (test, for Claude):** valid, but it belongs with the R109 fix. Deferred to M13c in the same PROMISES line.
- **R111 (test, for Claude):** valid. The grader's 409 case would pass a worker that exits after quarantining. The code is right (`_push` returns `None` and the loop continues), so it doesn't block. Added to PROMISES (M13c tests).
- **R112 (test, for Claude):** valid in principle. The code keeps `evaluator` untouched until `_fetch` returns, so it's correct, but the check is weak. Added to PROMISES (M13c tests).

New items:
- **R113 (nit, optional; PROMISES M13c).** `selfplay.main` has no ownership guard per worker (see R109), and SIGTERM (Python's default handler) skips the `finally`, so it leaves a stale `worker.pid`. Both belong in the M13c launcher design: a `flock` on `<worker_dir>/worker.lock` held for the life of the process, then `worker.pid`, and the launcher checks liveness. It's already in PROMISES.
- **R114 (nit, optional), the implementer's UNSURE item.** Exiting 1 when the startup `/config` fetch fails is acceptable. SPEC defines retries only inside `worker_main`, and a worker that can't get its config shouldn't guess one. The launcher (M13c) has to start the hub and confirm `/status` before it starts workers, and report a worker that dies at startup. Added to PROMISES for M13c. Retrying `/config` with the STOP-aware backoff would also be fine, but it isn't required.
- **R115 (nit, optional).** `selfplay.main`: when `HubForbidden` ends a remote worker, the user gets a bare traceback. A one-line stderr message (`hub refused the token (403); check <home>/<run>/token.txt`) followed by `return 1` would read better in `worker.log`. Keep the exit code non-zero.

I ran the full test command myself (docs venv): 505 passed, 1 skipped, 12 warnings in 233 s; node 36 pass, 0 fail.

Verdict: APPROVED (R113–R115 are nits; R109–R112 are deferred to M13c in PROMISES).
