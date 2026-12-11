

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
