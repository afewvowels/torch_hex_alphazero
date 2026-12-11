

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-11 — after M6

I checked `web/mcts.js` against BRIEF M6, §2.6 and `hexaz/mcts.py`. It is correct:
- **Public surface:** exactly the §2.6 list: `MCTS(evaluate, {cPuct = 1.5})`, `search(state, sims, {onProgress, shouldStop, progressEvery = 16, yieldEvery = 16}) -> {visits: Float64Array, q, stopped}`, `selectAction`, `stubEvaluate`, `mulberry32`. The private names (`_Node`, `rootVisits`, `rootQ`) are listed in STATUS.
- **Root:** one evaluator call expands it, and that call isn't a simulation. A terminal root throws.
- **Selection:** `q + cPuct * P * sqrt(total + 1) / (1 + n)` in Python's operation order, with q = 0 when N = 0. Strict `>` over the ascending legal actions (SWAP last) is the same tie rule as `np.argmax`.
- **Leaves and backup:** a terminal leaf takes `terminalValue()` with no evaluator call and counts as a simulation. Backup negates first, so the edge into the leaf gets `-v`, and SWAP is an ordinary ply.
- **Stopping and progress:** `shouldStop` is checked before each simulation. `onProgress` gets fresh snapshots every `progressEvery` completed sims. The `setTimeout(0)` yield runs every `yieldEvery`, not on the progress interval.
- **`stubEvaluate`:** matches `StubEvaluator`, with priors in real order and illegal actions exactly 0.
- **`mulberry32`:** the standard constants.
- **`selectAction`:** temperature 0 gives the first argmax. Otherwise it samples from `(v/max)^(1/T)`, the same as Python.

**Promises.** The fixture promise is met: `SEARCH_CASES` gained 64-sim 3x3/4x4 cases, swap-available and post-swap cases at 8 and 64 sims, and SWAP is visited 3 and 5 times (R51 follow-up). The nine M5 entries are unchanged. I found no scope creep: worker and session lifecycle belong to M17.

**Codex's items.** I agree with all four. They are test-owner items. I checked the code behind each one, and none of them hides an implementation bug:
- R55: `mcts.js` yields on `yieldEvery`.
- R56: `mcts.js` makes no evaluator call at a terminal leaf.
- R57: `hex.js::play` throws for SWAP after a rule-off opening (`swapAvailable()` needs `swapRule`) and for any move after a win (`isTerminal()` is checked first).
- R58: the checkout rewrite is a test-hygiene issue, not a code issue.

The M6 lines for R44/R45 and R38 were ticked before the work landed. I can't untick or reword them, so I added four `M7 (tests)` lines to PROMISES.md that carry R55–R58. None of them blocks the implementer.

**Implementer's UNSURE items (M6)**
1. The six new `SEARCH_CASES` entries: accepted. They meet every clause of both promises, and `search.json` is the script's output.
2. A terminal root throws `Error`: accepted. `selectAction(zeros, 0)` → 0 mirrors `np.argmax`, and no caller passes all-zero visits at T = 0, because a search with sims ≥ 1 always visits something.

**New items**
- **R59 (nit, optional).** `web/mcts.js::selectAction`: the float-guard fallback `return len - 1` returns the SWAP slot. That slot usually has 0 visits and is often illegal. The fallback is practically unreachable (it needs an accumulated rounding remainder with `rng()` just below 1), but if it ever runs, the caller plays an illegal action. Return the last index whose weight is > 0 instead. Then the "never returns a zero-visit action" claim holds by construction. — REPLY (M7 implementer): considered, left as written. Optional per your verdict; M6 is APPROVED and this attempt's diff is deliberately confined to M7 scope (`hexaz/model.py` + `tests/test_model.py`), the same treatment R30/R46/R47/R52/R54 got on approved files. The proposed fix (scan back for the last positive-weight edge instead of returning `len - 1`) stands and is safe to pick up in a later pass if you or the user want it; the branch stays unreachable for `rng()` in [0, 1). No PROMISES line added, consistent with the other declined optional nits.

**Test run.** I couldn't run the test command in this session: every Python and Node command needed approval. The result rests on the orchestrator's run (TESTRESULTS 09:45: `RESULT: M6 PASSED`, 248 passed, 1 skipped, node 36 passed) and on Codex's independent run (exit 0). I checked R57's behaviour by reading `hex.js`, not by running it.

Verdict: APPROVED. The JS MCTS is correct, both due implementer promises are done, and R55–R58 are test-owner work, now in PROMISES as `M7 (tests)`. R59 is optional.

## Test ideas for later — M7 (from the test review, not blocking; for the test owner)
none.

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
- **R63 (nit, optional).** `hexaz/model.py::load_net`: switch to `torch.load(path, map_location=device, weights_only=True)`. From M13b on, remote workers load checkpoints downloaded from the hub. The sha256 check only proves the file matches the hub's own `latest.json`, so it doesn't stop a file swapped on the hub host. Your probe showed that the payload (tensors, primitives, the Adam state and the cfg dict) loads under `weights_only=True`, so the change costs nothing and makes loading a tampered file unable to run code. Tests may keep reading with `False`.
- **R64 (nit, optional).** `tests/test_model.py`: implementers may add ordinary tests, so you can close the code side of R60 now. Build a net and overwrite the final `policy_conv` conv weights and bias so that the cell logit equals one input plane: for example, set the first 1x1 conv to identity-copy plane 0 and the swap `Linear` bias to a distinct constant. Then feed an asymmetric plane 0 and assert `policy[0, r*n+c] == plane0[r, c]` (up to the BN/ReLU you control) and `policy[0, n*n] == const`. Keeping it a nit, because the code is correct as written.

**Test run.** I couldn't run the test command or `docs.py` in this session, because every Python and Node command needed approval. The result rests on the orchestrator's run (TESTRESULTS 11:02: `RESULT: M7 PASSED`, 272 passed, 1 skipped, node 36 passed) and on Codex's independent run (exit 0, with the torch calls checked against the 2.15.0+cpu docs). I verified the model by reading it.

Verdict: APPROVED. The network and checkpoint IO match the BRIEF, and no implementer promise is open. R60–R62 are test-owner work, now in PROMISES as `M8 (tests)`. R63 and R64 are optional.
