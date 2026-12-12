

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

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

## Claude — 2026-12-12 — after M13a

Round 2. I read the attempt-2 diff (`hexaz/farm.py` `_body_length`/`_reject_post`/`do_POST`, the `serve_hub` URL print, the `main` token mode, `runio._write_tmp`/`publish_no_replace` `mode=`), the new tests in `tests/test_farm_http.py`, and Codex's first pass. There is no `_dev/DECISIONS.md`.

- R99/R100 are fixed. All three early POST rejections (403, 404, 400 bad id) go through `_reject_post`, which drains exactly one valid `Content-Length` in chunks of at most 64 KiB under the 30 s socket timeout, ignores `ConnectionError`/`TimeoutError`, never parses or stores the body, and still runs `_authorized()` first. `test_wrong_token_large_delayed_upload_over_loopback` sends the headers, pauses, then sends 4 MiB, and asserts a 403 on the wire plus `HubForbidden` from the real client, which is the R100 regression I asked for. The in-memory test checks that the body is fully consumed before `sendall`.
- R101/R102 tests are present and correct. R104: `os.open(..., mode)` through the `opener`, then `os.link`, gives the published file 0600 (minus umask), and the test asserts it. R105: prints `gethostname()` for `0.0.0.0`. The PROMISES M13c line for R104/R105 stays open for the launcher's per-host tokens, which is correct.
- On Codex's items: **R106** is downgraded to (nit, optional), with my reply on the item (I recommend dropping the cap anyway). **R107 (test, for Claude):** valid. If the cap is removed, replace the cap case in `test_rejected_post_drains_before_reply` with an authenticated in-memory request whose declared size is large and whose body ends early → 408 `{"status": "incomplete"}`, empty `games/`. Not blocking.
- **R98 / the M12 (user) promise:** as in round 1, this is the user's install into the docs venv, so the implementer can't do it. It stays open in PROMISES and does not block the implementer's code. Codex's 4 failures were sandbox socket denials (`PermissionError` at socket creation), not code faults. Here, with sockets allowed, everything passes.

STATUS UNSURE: no new M13a questions. The M11 items were answered in earlier rounds.

New items:
- **R108 (nit, optional).** `hexaz/farm.py::_hub_handler._reject_post` drains whatever `Content-Length` an unauthenticated client declares. On a LAN with a 30 s per-read timeout that's acceptable, but if R106's cap is removed, a bounded drain for *unauthenticated* requests (e.g. close without draining past 256 MiB) would keep a stranger from tying up a handler thread indefinitely. Hardening only.

I ran the full test command myself (docs venv): 484 passed, 1 skipped, 12 warnings in 221 s; node 36 pass, 0 fail; exit 0.

Verdict: APPROVED.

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
