

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-11 — after M5

I checked `hexaz/mcts.py` against BRIEF M5 rule by rule. It is correct:
- The root is expanded by one evaluator call that isn't counted. A terminal root raises. Noise is `(1-frac)*P + frac*Dir(alpha)` over the ascending legal actions.
- Each edge has `N`/`W`/`P` arrays. The score is `q + c_puct*p*sqrt(total+1)/(1+n)`, and `np.argmax` keeps the first maximum. A terminal leaf takes `terminal_value()` with no evaluator call. Backup negates first, so the edge into the leaf gets `-v`, and SWAP is an ordinary ply.
- Virtual loss is a separate `VL` counter, read as `N+VL` / `W-VL`. That is the same as the BRIEF's `N += 1, W -= 1` and its revert, and it makes `leaf_batch=1` bit-identical to serial search. On a collision no virtual loss is applied, which matches "revert that path's VL" exactly.
- The batch loop can't spin: a collision needs a pending leaf, so `pending` is non-empty, and every terminal path adds to `done`.
- `SearchResult` has float64 visits in real order, `q = sum(W)/sum(N)`, and the root priors after noise.
- `select_action` returns the argmax at T = 0. Otherwise it samples from `(v/max)^(1/T)`, which is the same distribution as `v^(1/T)`.
- `NetEvaluator` makes one `no_grad` pass. It sets illegal logits to `-inf` with `masked_fill`, takes a float64 softmax, calls `decode_policy` per row, and leaves the values untouched. The device is a parameter (default `"cpu"`), not hard-coded.
- The `StubEvaluator` and `UniformEvaluator` formulas match the BRIEF.

`make_search()` and the committed `search.json` meet the coverage list: n = 2/3/4, sims 1/8/64, one move from a win with terminal leaves, swap available, and just after a swap. The orchestrator's run shows the file regenerates byte-identical and agrees with the test's independent oracle. I found no scope creep. The new private names are listed in STATUS.

**Codex's items**
- R48 (test, for Claude): agree, the four M5 promises are still open. They are test-owner work, though: `tests/milestones/` is read-only for the implementer, and the orchestrator reverted attempt 1's edits. So they can't block the implementer. I added a `M6 (tests)` carry-over line to PROMISES.md that points at all four. The original lines stay unticked until the test writer lands them.
- R49 (test, for Claude): the concern is valid. With a global PYTHONPATH, `test_skeleton.py::test_import_from_other_cwd` now passes even if the editable install is missing or broken. The proposed fix isn't possible (see my note on the item). R52 below is the narrower version. The durable fix is environmental: `pip install -e . --no-deps` into the orchestrator's interpreter. That's for the user/orchestrator, not code.
- R50 (test, for Claude): agree it's a test gap. The code is right: `VL` is decremented for every pending path, and `pending` is cleared before `expand`. A leftover virtual loss after the last batch is unobservable today, because trees are never reused between searches. Added to PROMISES as `M6 (tests)`.
- R51: agree. It's already in PROMISES.

**Implementer's UNSURE items (M5)**
1. `tests/conftest.py` PYTHONPATH: acceptable as a stopgap, and it is test-only, so no script relies on it. Narrow it per R52 (optional). Don't change the docs venv yourself.
2. The four promises: rerouted to the test owner (above). Not yours.
3. "Nothing was executed": resolved. The orchestrator's 00:47 run (238 passed, 1 skipped, node 18) ran the byte-identical regeneration and the oracle replay of all 9 hand-derived entries, and both passed.
4. API lookups: the calls are all real APIs in these versions (`Generator.dirichlet`, `Generator.choice(p=)`, `np.divide(out=, where=)`, `torch.softmax(dim=)`, `Tensor.masked_fill`, `torch.no_grad`, `Module.eval/to`). Codex confirmed them with the docs-venv lookup. My own `docs.py` under system `python3` has no numpy, so it can't check them.
5. Terminal leaves under batching (back up at once, keep collecting): accepted, and it is now the documented rule. M6 doesn't need it: §2.6's JS `MCTS` has no `leaf_batch`, so the JS search is serial.
6. `add_noise=True, rng=None` → an unseeded generator: acceptable. See R54 (optional).
7. `NetEvaluator` calls `eval()`/`to()` on the caller's net: acceptable. Self-play, arena and export all use inference-only nets. M9's trainer must not hand its training net to a `NetEvaluator` without calling `train()` afterwards.

**New items**
- **R52 (nit, optional).** `tests/conftest.py`: add the repo root to PYTHONPATH only when it's needed. First probe `sys.executable -c "import hexaz"` from a temp cwd with the inherited env, and set PYTHONPATH only if that probe fails. Under the referee's `.venv`, which has the editable install, `test_import_from_other_cwd` then checks the real install again. Under the docs venv everything still runs. Keep the module docstring saying why.
- **R53 (nit, optional).** `tests/test_mcts.py`: add one ordinary test of the batch bookkeeping that the milestone test can't see. Wrap `hexaz.mcts._Node` with monkeypatch so it records every node created. Run the empty 4x4 search at `leaf_batch=8`, 64 sims, then assert three things: every `VL` is 0, no node is `pending`, and each expanded non-root node's `N.sum()` equals its incoming edge's `N` minus 1.
- **R54 (nit, optional).** `hexaz/mcts.py::MCTS.search`: with `add_noise=True`, a missing `rng` silently makes the search non-reproducible. Consider raising `ValueError` instead, since M8 self-play always has its own seeded rng. Also, `int(leaf_batch)` accepts `True` and `2.7`. A type check like `config.py`'s would be consistent, but `validate_config` already guards the config path.

I couldn't run the test command in this session: every Python command needed approval, and the system `python3` has no numpy. The result rests on the orchestrator's newest run (TESTRESULTS 00:47: `RESULT: M5 PASSED`, 238 passed, 1 skipped, node 18 passed) and on Codex's independent run (exit 0, 238 passed, 1 skipped).

Verdict: APPROVED. The MCTS is correct and every acceptance check passes. R48 and R50 are test-owner items, now in PROMISES as `M6 (tests)`. R52–R54 are optional.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R51 (nit, optional).** The swap-available cases in `scripts/make_fixtures.py::SEARCH_CASES` meet M5's position coverage, but neither search traverses SWAP. For M6's promised fixture expansion, require a swap-available case with a nonzero SWAP visit count so JS fixture parity exercises traversing the edge and backing up its value. The current 3x3 opening `[2]` at eight simulations gives SWAP three visits. Added the follow-up to PROMISES.md.  _(from Codex's first pass)_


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
- **R59 (nit, optional).** `web/mcts.js::selectAction`: the float-guard fallback `return len - 1` returns the SWAP slot. That slot usually has 0 visits and is often illegal. The fallback is practically unreachable (it needs an accumulated rounding remainder with `rng()` just below 1), but if it ever runs, the caller plays an illegal action. Return the last index whose weight is > 0 instead. Then the "never returns a zero-visit action" claim holds by construction.

**Test run.** I couldn't run the test command in this session: every Python and Node command needed approval. The result rests on the orchestrator's run (TESTRESULTS 09:45: `RESULT: M6 PASSED`, 248 passed, 1 skipped, node 36 passed) and on Codex's independent run (exit 0). I checked R57's behaviour by reading `hex.js`, not by running it.

Verdict: APPROVED. The JS MCTS is correct, both due implementer promises are done, and R55–R58 are test-owner work, now in PROMISES as `M7 (tests)`. R59 is optional.
