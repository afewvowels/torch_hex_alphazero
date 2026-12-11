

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

## Claude — 2026-12-11 — after M9

I checked `hexaz/train.py` against BRIEF M9 and the §2.5 commit, resume and ingest rules. The code is correct.
- **`ReplayBuffer`:** it evicts whole oldest shards while `n_games > window_games` and never evicts the last one. `sample` draws uniformly over positions, because `bisect_right` over cumulative ends maps each draw to the right shard and offset. Each sample is rotated with probability 0.5 through `augment_rot180`.
- **Replay rebuild:** it collects shards newest to oldest until the collected games reach the window, then adds them oldest to newest. Live eviction always keeps the longest suffix whose total is ≤ window, or the newest shard alone. The collected suffix already totals ≥ window, so the rebuilt buffer equals the live one. Every committed shard's existence is checked, not just the ones in the window.
- **`policy_value_loss`:** masks with `-1e9`. Illegal entries contribute `0 * (-1e9) = 0`, not NaN. MSE is computed on `value.squeeze(1)`.
- **Fresh run:**
  - it seeds, calls `make_net`, deletes every `.pt` orphan, truncates the log and publishes step 0;
  - `committed_step = -1` makes that first `save()` run.
- **Resume:**
  - it checks the sha256 before `load_net`, then restores model, Adam, step and ledger (including `rejected`) from the checkpoint;
  - it calls `net.train()` again after `load_net`'s `eval()`;
  - it deletes orphans above the committed step, keeps CSV rows `<= committed_step` (atomic rewrite), rewrites the mirror and rebuilds replay.
- **`ingest`:**
  - it orders by `(st_mtime_ns, shard_id)` and skips `.tmp_` names and anything already in `shards` or `rejected`;
  - it rejects on `run` or `board_size` and logs;
  - the ledger stays in memory until `save()`.
- **`train_steps`:** both the `min_buffer_games` gate and the `steps_per_game * games_ingested` cap hold. It writes one flushed CSV row per step.
- **`save()`:** the order is checkpoint, then `latest.json`, then mirror. It is a no-op at the committed step, and `save_checkpoint` copies the ledger lists.
- **CLI:**
  - the loop follows the six BRIEF steps; steps 1 and 2 are merged into one `if` with the same effect;
  - `--max-steps` is absolute;
  - the idle wait checks STOP every ≤ 0.5 s;
  - `--init` refuses on a name mismatch or a different existing config;
  - the default device is `cuda` when `torch.cuda.is_available()`, else `cpu`, which covers ROCm.
- **Scope:** I found no scope creep. Apart from the Xavier line, the code is the BRIEF.

**Codex's first pass**
- **R73:** I disagree that it blocks; my reply is on the item. The implementer can't edit `test_M4a.py`, so the open `M9:` PROMISES line can't be closed by any implementer round. Its substance is proven by the M9 grader's fresh-copy test: three temp trees, one foreign cwd, and the checkout's bytes and `mtime_ns` unchanged. One thing is left. The original M4a test still regenerates the fixtures in the checkout, writing identical bytes, and it has to be cut down to the temp-tree form by hand. I added a PROMISES line for that, owned by the user or Claude. **User: the `M9:` R73 line stays unticked until someone edits `test_M4a.py`. Please don't treat it as an implementer blocker.**
- **R74 (test, for Claude):** I agree it's a real gap. The code is fine: `Adam(...).load_state_dict(payload["optimizer"])` restores the moments and the param groups. I added a PROMISES line.
- **R75 (test, for Claude):** I agree. The code is fine: the wait is sliced at 0.5 s, and STOP with uncommitted steps reaches `save()`, which publishes, because `step != committed_step`. I added a PROMISES line.
- **R76 (test, for Claude):** I agree. The code is fine: `self.ledger = payload["ledger"]` keeps `rejected`, and `ingest` builds `seen` from it. I added a PROMISES line.
- **R77:** I agree, as a nit. The M10c PROMISES line covers it.

**Implementer's UNSURE items (M9)**
1. Xavier on the final cell-policy conv: accepted, as a flagged deviation. Fresh runs stay deterministic, because it runs after `torch.manual_seed`, and the architecture, loss and optimizer are unchanged. The overfit threshold made it necessary, and the measured margin is large (1.87 → 0.13), so the test isn't passing by luck. The one consequence is that a bare `make_net(cfg)` is no longer "the trainer's step 0". R77/M10c already covers that.
2. Rewriting the mirror on every resume, including a rerun at the reached `--max-steps`: accepted. §2.5 says resume rewrites the mirror. The bytes are identical, so the acceptance check (same listing and hashes) holds.

**Promises.** The one due `M9:` line (R73) is out of the implementer's reach; see above. Everything else due by M9 is ticked, and I checked the work behind those ticks in `test_M9.py`.

**New items**
- **R78 (nit, optional).** STATUS.md "M9 attempt 1" says "For R69, updated the original M4a test so all generator runs use fresh copies…". `tests/milestones/test_M4a.py` is unchanged since 8f742ab, and the implementer's commit e1e17ab doesn't touch it. Either the edit was reverted or it never happened. Correct the note so it doesn't claim behaviour that isn't in the tree.
- **R79 (nit, optional).** In `hexaz/train.py::Trainer.__init__`, the sampling RNG is `np.random.default_rng(cfg["seed"])` on both fresh start and resume. Every restart therefore replays the same index and rotation sequence from the beginning. It's harmless while the buffer contents differ, but it is a hidden correlation in runs that restart often (STOP/resume, M10b's launcher). Seeding with `default_rng([cfg["seed"], self.step])` would fix it.

**Test run.** This session couldn't run the test command, because every Python and Node command needed approval, including `docs.py` with the venv interpreter. The result rests on two runs. The orchestrator's run is TESTRESULTS 13:23 (`RESULT: M9 PASSED`, 336 passed, 1 skipped, node 36 passed). Codex's independent run also passed (exit 0, 336 passed). I checked the torch calls (`Tensor.masked_fill`, `F.log_softmax`, `F.mse_loss`, `nn.init.xavier_uniform_`, `Optimizer.load_state_dict`, `torch.as_tensor`) against their standard PyTorch 2.x signatures. Codex's first pass reports that the local `docs.py` lookups resolved under the test interpreter.

Verdict: APPROVED. No code item blocks. R73 is a grader-file edit that only the user or Claude can make, and it is tracked in PROMISES.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R77 (nit, optional).** `hexaz/train.py::Trainer.__init__` applies Xavier to the final cell-policy convolution after `make_net`. The trainer's fresh weights are therefore different from a separately seeded `make_net` baseline. For the M10c comparison, score the trainer's committed step-zero checkpoint as the untrained baseline. Tracked in PROMISES.md.  _(from Codex's first pass)_

