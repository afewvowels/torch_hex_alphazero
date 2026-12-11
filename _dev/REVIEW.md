

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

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


## Test ideas for later — M10a (from the test review, not blocking; for the test owner)
- A generator that ignores `--seed` would pass. Add a check that two different seeds give different output.

## Claude — 2026-12-11 — after M10a

I checked `scripts/make_heldout.py`, `hexaz/arena.py` (first part), the rewritten `hexaz/solver.py` and `tests/test_heldout.py` against BRIEF M10a. No DECISIONS.md exists. The implementation is correct.
- **Generator:** it plays random games with the swap rule off, drawing each move once from `default_rng(seed)`. It checks positions from 2 to n*n-3 stones and skips terminal ones. A position is kept only when `winning_moves` is non-empty and shorter than `legal_actions()`, so the side to move has at least one winning and one losing move. Boards are deduplicated by `board.tobytes()`. The output schema is `{"n", "positions": [{"moves", "winning_moves"}]}`, all plain ints, written atomically with the `make_fixtures.py` serialization. `_MEMO` is cleared between games.
- **`load_heldout` / `solver_accuracy`:**
  - replay uses `from_moves(n, False, moves)`;
  - search is `MCTS(evaluator, leaf_batch=1)` with no noise;
  - the move is `select_action(visits, 0, None)` and is checked against the stored `winning_moves`;
  - `_MEMO` is cleared per position;
  - an empty list raises `ValueError`.
- **Solver rewrite (M3 file, changed for speed):** I traced it against `game.py`:
  - the int8 bytes are 0x01 for Black and 0xFF for White;
  - bit i is cell r*n+c in row-major `tobytes`;
  - Black connects row 0 to row n-1, and White column 0 to column n-1;
  - the six neighbour offsets match §2.3;
  - in a child position, swap is available iff `swap_rule and ply+1 == 1`;
  - SWAP clears (r,c) and puts White on (c,r), Black is to move, and swap is spent; this is correct on the diagonal too;
  - the memo key is the exact spec tuple with bool values;
  - `_tables(n)` always runs before `_FULL[n]` is read.

  The move order (ascending cells, then SWAP, breaking at the first win) is preserved. The rewrite is justified: attempt 1 timed out on solver-bound grader tests that can't be edited. I accept it as a flagged, behaviour-preserving change, not scope creep.

**Answers to the implementer's UNSURE items (M10a)**
1. Sampling order (every ply along full random games, first-seen board kept): accepted. The BRIEF doesn't fix the order, and every qualifying board is reachable.
2. `--n` limited to 3..4: accepted. For n = 2, the range 2 ≤ stones ≤ 1 is empty, and the solver stops at 4.
3. The two due R73 lines: correct, they can't be fixed by the implementer. See R80 below.
4. Using the stored `winning_moves`: accepted. The BRIEF says "is in winning_moves", the fixture carries that field, and the grader rechecks the stored labels against the solver.
5. Rewriting `solver.py`: accepted (see above). Keep it.
6. Timeout headroom: accepted. The orchestrator's attempt-2 run passed (TESTRESULTS 16:04).

**Codex's first pass**
- **R80:** I disagree that it blocks; my reply is on the item. **User action:** the grader edit to `tests/milestones/test_M4a.py::test_script_twice_is_byte_identical_and_matches_committed` is still open. Neither the implementer nor this review session may make it. It needs to run only on fresh temp trees (no `_run_script(REPO)`, and the foreign-cwd run should use a copied generator), keep the committed-bytes comparison, and assert that the checkout fixture bytes and `mtime_ns` don't change. Once that's done, tick the `M9:` R73 and `M10a (user/Claude, grader edit)` lines. I carried it forward as an `M10b (user, grader edit)` line so it stays visible.
- **R81 (test, for Claude):** I agree the test gap is real, but it doesn't block; the code is correct (see the reply on the item). I added a PROMISES line.
- **R82 (test, for Claude):** I agree the test gap is real, but it doesn't block; the code is correct. I added a PROMISES line.
- **R83:** I agree, as a nit.
- The earlier test idea ("a generator that ignores `--seed` would pass") is now covered for 3x3 by `tests/test_heldout.py::test_generator_seed_changes_output`. The test owner can tick that `M10b (tests)` line when they confirm it.

**New items**
- **R84 (nit, optional).** `hexaz/arena.py::solver_accuracy` calls `solver._MEMO.clear()` after every position, whatever the evaluator. A caller that keeps solver results warm across calls loses them. This won't happen with M10c's `NetEvaluator`, and the promise requires the bound. Add one line to the docstring ("clears the global solver memo") so the side effect is visible.
- **R85 (nit, optional).** `hexaz/arena.py::_field` accepts dict, attribute and tuple positions, which goes beyond the BRIEF's `load_heldout` output. It's harmless, but if nothing outside the grader needs the extra forms, M14 can drop them when the rest of the arena lands.

**Test run.** I couldn't run the test command in this session, because every Python and Node invocation needed approval and was refused. The result rests on two runs. The orchestrator's run is TESTRESULTS 2026-12-11 16:04 (`RESULT: M10a PASSED`, 364 passed, 1 skipped, node 36 passed). Codex also ran it independently: exit 0, 364 passed, 1 skipped, 118.5 s. NumPy calls (`default_rng`, `Generator.integers`, `ndarray.tobytes`) were looked up by the implementer and Codex. The solver rewrite uses no other library API.

Verdict: APPROVED. No implementation item blocks. R80 is a grader edit only the user can make now; it is tracked in PROMISES.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R83 (nit, optional).** `scripts/make_heldout.py::generate_positions` accepts any positive count and can loop forever when the request exceeds the finite set of qualifying boards. An exhaustive traversal found 1,952 qualifying 3×3 boards, so a request for 1,953 cannot complete. The documented counts of 100 and 200 are unaffected. Reject impossible counts or use a bounded sampling strategy that fails explicitly when it cannot fill the request.  _(from Codex's first pass)_

