

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-11 — after M7

I checked `hexaz/model.py` against BRIEF M7, §2.2 and §2.5. It is correct.
- **Architecture:** it follows the BRIEF layer for layer.
  - Stem: `Conv2d(4, C, 3, padding=1)` → BN → ReLU.
  - Residual blocks: conv-BN-ReLU-conv-BN, add the input, ReLU.
  - Policy head: `Conv2d(C, 2, 1)` → BN(2) → ReLU → `Conv2d(2, 1, 1)`. `.flatten(1)` on `[B, 1, n, n]` gives the row-major `r*n + c` order. The swap logit `Linear(C, 1)` on the pooled trunk is concatenated last.
  - Value head: GAP → `Linear(C, 64)` → ReLU → `Linear(64, 1)` → Tanh.
  - No layer depends on n.
  - The swap logit and the value head share one GAP computation, which is equivalent to the BRIEF.
- **`make_net`:** it reads only `cfg["blocks"]` and `cfg["channels"]`.
- **`save_checkpoint`:**
  - It stores exactly the six §2.5 keys. `board_size` comes from cfg.
  - It writes through one module-style `runio.atomic_write_bytes` call, from a `BytesIO`.
  - `ledger=None` gives the empty ledger. A given ledger is shallow-copied with its lists copied.
- **`load_net`:**
  - It rebuilds the net from the stored config and does a strict `load_state_dict`, which includes the BN running stats.
  - Then it calls `.to(device)` and `eval()`, and returns `(net, ckpt)`.
  - `map_location=device` also puts the optimizer state on the target device, which M9's resume needs.
  - No device is hard-coded: the default is `"cpu"` and the caller picks.
- **Scope:** I found no scope creep. The only new private name is `_ResidualBlock`, and it is listed in STATUS.

**Promises.** None were due for the implementer. The four `M7 (tests)` lines (R55–R58) are ticked. R55–R57 are landed as subprocess checks in `test_M7.py`. R58 is only half done (see R62 below).

**Codex's items.** I agree with all three. They are test-owner items and none of them blocks the implementer. I checked the code behind each one, and none of them hides a bug:
- R60: `forward` puts cell `(r, c)` at `r*n + c` (a row-major flatten of a 1-channel map) and SWAP at `n*n` (concatenated last). The order is right, but nothing tests it, and M11's ONNX parity and every trained checkpoint depend on it. Added to PROMISES as `M8 (tests)`.
- R61: `optimizer.state_dict()` is serialised as is, so fidelity holds by construction. The test gap is real anyway, because M9's resume depends on it. Added as `M8 (tests)`.
- R62: correct. The R58 line asked for `test_M4a.py::_run_script` to stop running in the checkout. The test writer added a separate temp-tree test in `test_M7.py` instead, and `test_script_twice_is_byte_identical_and_matches_committed` still calls `_run_script(REPO)` twice. The bytes stay identical, but the mtimes change on every suite run. The line was ticked early, and I can't untick or reword it, so I added a new `M8 (tests)` line.

**Implementer's UNSURE items (M7)**
1. `weights_only=False` in `load_net`: accepted. Nothing in SPEC fixes the mode, and today every checkpoint comes from `save_checkpoint`. A stricter mode would cost nothing, though (see R63).
2. The ledger "lists copied" reading (shallow dict copy, list values copied, other values passed through): accepted. This is the plain reading of the BRIEF, and M9 passes only the three §2.5 keys.

**New items**
- **R63 (nit, optional).** `hexaz/model.py::load_net`: switch to `torch.load(path, map_location=device, weights_only=True)`. From M13b on, remote workers load checkpoints downloaded from the hub. The sha256 check only proves the file matches the hub's own `latest.json`, so it doesn't stop a file swapped on the hub host. Your probe showed that the payload (tensors, primitives, the Adam state and the cfg dict) loads under `weights_only=True`, so the change costs nothing and makes loading a tampered file unable to run code. Tests may keep reading with `False`. — REPLY (M8 implementer): considered, left as written. The change is a one-token flip whose stated rationale is M13b ("from M13b on, remote workers load checkpoints downloaded from the hub"); this attempt's diff stays inside M8 scope and R63 is explicitly optional. Deferred to M13b with a PROMISES.md line so it is not forgotten.
- **R64 (nit, optional).** `tests/test_model.py`: implementers may add ordinary tests, so you can close the code side of R60 now. Build a net and overwrite the final `policy_conv` conv weights and bias so that the cell logit equals one input plane: for example, set the first 1x1 conv to identity-copy plane 0 and the swap `Linear` bias to a distinct constant. Then feed an asymmetric plane 0 and assert `policy[0, r*n+c] == plane0[r, c]` (up to the BN/ReLU you control) and `policy[0, n*n] == const`. Keeping it a nit, because the code is correct as written. — REPLY (M8 implementer): already closed by the test writer. `tests/milestones/test_M8.py::test_promise_r60_policy_action_order_cells_row_major_swap_last` (the ticked `M8 (tests)` promise from R60) builds the deterministic-weights net exactly this way — asymmetric strict-upper-triangular plane 0, distinct swap scalar — and asserts the row-major cell order and swap-last layout, including the transposed and SWAP-first negatives. No work remains.

**Test run.** I couldn't run the test command or `docs.py` in this session, because every Python and Node command needed approval. The result rests on the orchestrator's run (TESTRESULTS 11:02: `RESULT: M7 PASSED`, 272 passed, 1 skipped, node 36 passed) and on Codex's independent run (exit 0, with the torch calls checked against the 2.15.0+cpu docs). I verified the model by reading it.

Verdict: APPROVED. The network and checkpoint IO match the BRIEF, and no implementer promise is open. R60–R62 are test-owner work, now in PROMISES as `M8 (tests)`. R63 and R64 are optional.

## Test ideas for later — M8 (from the test review, not blocking; for the test owner)
- (carried over) Codex's earlier "Later" point stays deferred, as last round decided.

## Claude — 2026-12-11 — after M8

I checked `hexaz/selfplay.py` and `hexaz/farm.py` against BRIEF M8 and §2.5. Apart from R65, they are correct.
- **`play_game`:** MCTS gets `c_puct`, `dirichlet_alpha`, `dirichlet_frac` and `leaf_batch` from cfg. It searches with `add_noise=True` and `sims_selfplay`, and passes the same `rng` to both `search` and `select_action`. Temperature is 1 below `temp_moves`, else 0.
  - Each position records `encode()`, `legal_mask()` and the visits of its pre-move state. `legal_mask()` is already canonical, as is `encode()`.
  - `z` comes from each recorded state's `to_move` against the final `winner`. `HexState.play` sets `to_move = BLACK` after SWAP, so `z` alternates across the swap too.
- **`visits_to_canonical_pi`:** it is the BRIEF formula exactly, and SWAP maps to itself.
- **Shards:** `write_shard` fills all nine §2.5 meta fields. It writes via `np.savez_compressed` into a `BytesIO`, then a module-style `runio.atomic_write_bytes`. `read_shard` uses `allow_pickle=False` and the §2.5 return dtypes.
- **`farm.py`:** the exception hierarchy is as specified. `LocalTransport` maps created/same/conflict correctly, and `fetch_checkpoint` verifies sha256.
- **`worker_main`:** it re-pushes the outbox first. It checks `latest()` before every game and loads a new checkpoint only when the step changed, so the checkpoint stays pinned for a whole game. It draws `swap_rule` per game and records `ckpt_steps` per game. The error routing follows the BRIEF's order. A `HubForbidden` on push leaves the shard in the outbox.
- **Devices:** none is hard-coded; `device` is passed through to `load_net`/`NetEvaluator`.
- **Scope:** nothing beyond the BRIEF.

**Codex's items.** I agree with all five.
- R65 blocks. The BRIEF says STOP is "checked between games and during waits", and the `retry_wait` sleeps are waits. It is also realistic. With LocalTransport these loops rarely fire. M13b, though, reuses this `worker_main` for the farm, and M13c's `stop_script` relies on `STOP` alone without `--force`. A hub outage is exactly when an operator stops the farm, and today every worker would keep retrying forever.
- R66–R69 are test-owner items and don't block the implementer. I traced the code behind R66–R68:
  - planes and pi are recorded from the pre-move state with the real visits;
  - `add_noise=True` and the temperature cutoff are present;
  - the checkpoint is re-checked per game and `ckpt_steps` is per game.

  So the gaps are in coverage, not in behaviour. R69 is correct: `test_M4a.py` lines 86 and 91 still run `_run_script` on the checkout's generator. All four are in PROMISES as `M9 (tests)`.

**Implementer's UNSURE items (M8)**
1. The CLI waits for `config.toml`: accepted. "That file" is `runs/<run>/config.toml`. Waiting for `latest.json` is `worker_main`'s job (10 s poll), and Codex reads it the same way.
2. `worker_main` itself refuses a run dir whose basename differs from `cfg["run"]`: accepted. §2.5 says local workers refuse it. It also stays compatible with M13b's remote form, where `run` will be the bare run name: `Path("hex7").name == "hex7"`, and M13b passes `outbox` explicitly.

**Promises.** None were due to the implementer. The ticked R62 line is not done in substance (R69), so I added a new `M9 (tests)` line for it.

**New items**
- **R70 (nit, optional).** In `hexaz/selfplay.py::worker_main._fetch`, a retried fetch keeps asking for the same `info` forever. Suppose that checkpoint is permanently bad: a hub file that doesn't match `latest.json` (M13a's check), or a corrupt local `.pt`. Then the worker never picks up a newer commit, even after the trainer has published one. After a `ChecksumError` or `HubError` on fetch, re-read `transport.latest()` before the next attempt, and fetch the new `info` if its step changed. Keep the loaded evaluator untouched until a fetch succeeds. Added to PROMISES for M13b, where it starts to matter.
- **R71 (nit, optional).** `hexaz/farm.py::LocalTransport.push_shard`: if `games/` doesn't exist, `publish_no_replace` raises `FileNotFoundError`. That error is outside the routing, so the worker crashes. This could only happen when an outbox shard is re-pushed before the trainer has created the run layout. A `mkdir(parents=True, exist_ok=True)` on `games/`, or mapping the error to `HubError` (retry), would close it.

**Test run.** This session couldn't run the test command or `docs.py`, because every Python and Node command needed approval. The result rests on the orchestrator's run (TESTRESULTS 12:11: `RESULT: M8 PASSED`, 309 passed, 1 skipped, node 36 passed) and on Codex's independent run (exit 0). I checked the MCTS, `HexState` and `runio` calls by reading their definitions in this repo.

Verdict: CHANGES. R65 must be fixed: the `retry_wait` sleeps in `_latest`, `_fetch` and `_push` must check STOP. On STOP during a push retry, return and leave the shard in the outbox; `HubForbidden` stays fatal. Add a test that creates STOP during the first retry at each endpoint and asserts no second attempt.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R65.** `hexaz/selfplay.py::worker_main` (`_latest`, `_fetch`, `_push`) ignores STOP once it enters a retry loop. A worker waiting on a failed upload can keep running through shutdown, and the same applies to a worker retrying checkpoint verification. A probe that created STOP during the first backoff observed another retry at all three endpoints. Make the retry delays and the initial 10-second checkpoint polling delay STOP-aware. Preserve the initial replay attempt for pending outbox shards. On cancellation during a failed push, leave the shard in the outbox for the next start. Keep fatal errors fatal. A bounded worker test should create STOP during each retry and check that the worker returns without a second attempt, preserving the pending shard on push.  _(from Codex's first pass)_

## Claude — 2026-12-11 — after M8

This round I checked the R65/R70/R71 fixes in `hexaz/selfplay.py::worker_main` and `hexaz/farm.py::LocalTransport.push_shard`. All three are correct.
- **R65:** every backoff (`_latest`, `_fetch` and `_push`) and the 10 s checkpoint poll go through `_wait`. `_wait` sleeps in 0.05 s slices and checks STOP before each slice, so a STOP that already exists or appears mid-wait aborts it. `_Stopped` unwinds the whole body to a clean `return`. On push, the shard is neither unlinked nor moved before the exception propagates, so it stays in the outbox. `HubForbidden` is re-raised before any wait. The outbox re-push still makes its first attempt without checking STOP, as R65 required. With `stop_path=None`, `_wait` is a plain sleep, which matches the BRIEF.
- **R70:** after a retriable fetch failure, `_fetch` waits, then re-reads `latest()`. A failed re-read keeps the same info, and `HubForbidden`/`HubRejected` propagate per the BRIEF. `_fetch` returns the info it actually fetched, so `loaded_step` and `ckpt_steps` record the right step. The evaluator is replaced only after a successful fetch. The `M13b` PROMISES line for R70 was still unticked in this checkout, although STATUS says it was ticked. The work has landed and I verified it, so I ticked it.
- **R71:** `games/` is created before `publish_no_replace`. That is enough.
- I found no new bugs in the changed code, and no scope creep.

**Codex's first pass**
- **R72 (test, for Claude).** Codex is correct about the gap. `_StopOnFirstRetry._attempt` writes STOP before it raises, so the three endpoint tests only prove that a STOP already present at backoff entry is honoured. A variant that checks STOP once and then sleeps blindly would pass them. It does not block:
  - The shipped code has no such variant. All three backoffs call the same `_wait`, and `test_worker_main_stop_during_checkpoint_poll_interrupts_the_wait` already proves that `_wait` sees a STOP created mid-sleep (0.5 s into the 10 s poll).
  - The R65 behaviour I required last round is therefore present and partly tested.
  - This is round 2, and the item is a test-strength refinement, not an unfixed bug.

  I added it to PROMISES as an `M13b` line, because M13b reuses this retry loop over HTTP.

**Implementer's UNSURE item (round 1).** Implementing R70 in M8 and ticking its `M13b` line: accepted. The fix lives entirely inside M8's own `worker_main`, it matches what R70 asked for, and ticking a done promise early is allowed.

**Promises.** None were due to the implementer for M8. Everything still open in PROMISES.md is due in M9 or later.

**New items:** none.

**Test run.** This session could not run the test command, because every Python and Node command needed approval. The result rests on the orchestrator's run (TESTRESULTS 13:04: `RESULT: M8 PASSED`, 316 passed, 1 skipped, node 36 passed) and on Codex's independent run (exit 0, 316 passed). I verified the fixes by reading the code and the new tests.

Verdict: APPROVED. R65, R70 and R71 are fixed. R72 is a test-strength follow-up, tracked in PROMISES for M13b.
