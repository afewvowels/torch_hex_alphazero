

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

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

## Codex — 2026-12-11 — after M9 (first pass)

- **R73 (test, for Claude).** The M9 promise from R69 is still open in substance. `tests/milestones/test_M4a.py::test_script_twice_is_byte_identical_and_matches_committed` runs the checkout's generator three times through `_run_script`, including the foreign-cwd invocation. M9's separate temp-copy test passes independently and leaves those calls in place. STATUS reports that M4a itself was updated, but the checkout still has the original test. Update the original M4a helper and test to run each invocation from its own clean temp tree. Retain the comparisons against the committed bytes, assert unchanged checkout fixture bytes and mtimes, and keep the empty foreign-cwd check.
- **R74 (test, for Claude).** `tests/milestones/test_M9.py::test_crash_after_commit_recovers_ledger_and_repairs_stale_mirror` checks Adam's step counters after one resumed update but never compares the restored running moments or parameter groups. An in-memory mutation that zeroed both moment tensors during optimizer load while preserving the counters passed all four selected crash, cap, and CLI tests. Compare every restored optimizer state tensor and the parameter groups against the committed checkpoint immediately after restart, before the first update. Keep the existing continued-step assertion.
- **R75 (test, for Claude).** `tests/milestones/test_M9.py::test_stop_at_committed_step_does_not_publish_again` puts STOP on disk during checkpoint publication, before the CLI can enter its idle wait. Both cases would pass if `hexaz/train.py::main` replaced its sliced wait with a single full poll sleep. Add a case that creates STOP after the idle wait starts, with a long poll and a controlled clock or a bounded subprocess. Also exercise STOP when trained steps are still uncommitted and confirm that it publishes the pending checkpoint.
- **R76 (test, for Claude).** `tests/milestones/test_M9.py::test_ingest_counts_games_orders_shards_and_skips_rejected` proves deduplication within one trainer instance. Every crash/restart fixture uses an empty `rejected` list, so dropping committed rejected IDs on restore passes. Commit a ledger with an accepted shard and rejected IDs, reopen the trainer, and assert the rejected IDs survive and are never passed to `read_shard` on the next scan.
- **R77 (nit, optional).** `hexaz/train.py::Trainer.__init__` applies Xavier to the final cell-policy convolution after `make_net`. The trainer's fresh weights are therefore different from a separately seeded `make_net` baseline. For the M10c comparison, score the trainer's committed step-zero checkpoint as the untrained baseline. Tracked in PROMISES.md.

The checkpoint and ledger recovery paths matched the specified process-crash protocol on inspection. Resume always republishes the mirror, including for an already reached CLI limit. This satisfies the stated listing-and-hashes check and changes the mirror's filesystem metadata. The local PyTorch and NumPy API lookups resolved using the project test interpreter. The PyTorch build is CPU-only, so CUDA and ROCm were reviewed by inspection.

Independent full suite exited 0 with 336 pytest passes, 1 skip, and all 5 Node test files passing.

VERDICT: CHANGES. R73 is a due promise, and R74–R76 are test-owner gaps.
