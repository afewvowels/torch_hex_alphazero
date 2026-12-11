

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

## Codex — 2026-12-11 — after M8 (first pass)

- **R65.** `hexaz/selfplay.py::worker_main` (`_latest`, `_fetch`, `_push`) ignores STOP once it enters a retry loop. A worker waiting on a failed upload can keep running through shutdown, and the same applies to a worker retrying checkpoint verification. A probe that created STOP during the first backoff observed another retry at all three endpoints. Make the retry delays and the initial 10-second checkpoint polling delay STOP-aware. Preserve the initial replay attempt for pending outbox shards. On cancellation during a failed push, leave the shard in the outbox for the next start. Keep fatal errors fatal. A bounded worker test should create STOP during each retry and check that the worker returns without a second attempt, preserving the pending shard on push.
- **R66 (test, for Claude).** `tests/milestones/test_M8.py::test_play_game_shapes_dtypes_pi_mask_z_and_swap_alternation` checks plane dimensions and policy legality but misses the contents of both training arrays. Replacing every plane with zeros and every policy with a uniform legal distribution passes all M8 tests, even though the standalone canonical-policy helper is tested exactly. Compare each recorded plane with the encoding of the replayed pre-move state and each policy with a hand-mapped distribution from controlled, nonuniform search visits. Include an asymmetric White position so the real and canonical policy vectors differ.
- **R67 (test, for Claude).** The `play_game` checks in `tests/milestones/test_M8.py` and `tests/test_selfplay.py` also pass with root noise disabled and temperature fixed at zero. The test configs all set the noise fraction to zero. Use a recording search and action selector to check the configured MCTS settings, simulation budget, noise flag, supplied RNG and temperature on both sides of the cutoff.
- **R68 (test, for Claude).** `tests/milestones/test_M8.py::test_worker_main_max_shards_one_produces_one_shard_and_empty_outbox` and the worker/CLI tests use one checkpoint, one game per shard and `swap_mix=0` wherever a worker plays. A worker that loads only once, emits one game per shard and always disables swap passes. Use a fake transport and controlled game and RNG calls to publish a new step during game one, require that step for game two within the same shard, and assert the evaluator used for each whole game, the swap flags, the shard's game count and its ordered `ckpt_steps`. An unchanged-step control should reuse the loaded evaluator.
- **R69 (test, for Claude).** The ticked M8 promise from R62 is still open in substance. `tests/milestones/test_M4a.py::_run_script` always runs the checkout's generator, and `test_script_twice_is_byte_identical_and_matches_committed` invokes it three times, including from a foreign cwd. The script resolves output paths from its own location, so all three runs rewrite checkout fixtures. `tests/milestones/test_M8.py::test_promise_r62_make_fixtures_temp_tree_leaves_checkout_untouched` proves only that its own isolated invocations leave the checkout untouched. Move the original M4a invocations to fresh temp-tree copies and keep the byte, mtime and foreign-cwd checks there. This is a due test-owner item.

The M8 reads of `config.toml` and `latest.json` have separate polling requirements. The CLI waits for the config and the worker waits for the checkpoint. The run-directory identity check also agrees with SPEC. There is no `DECISIONS.md`. The NumPy shard I/O and array calls checked against the pinned offline docs match the installed APIs.

Independent required suite run exited 0 with 309 pytest passes, 1 skip and all 5 Node test files passing under the local runner. In a temporary copy, all 37 focused M8 tests passed with the deliberate mutations in R66–R68 applied together. The checkout code and tests were left as supplied.

VERDICT: CHANGES
