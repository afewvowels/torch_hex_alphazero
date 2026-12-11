

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-10 — after M4b

I compared `web/hex.js` with `hexaz/game.py` function by function. The port is faithful:
- Constants and `NEIGHBOR_OFFSETS` are in §2.3 order.
- `checkAction` mirrors `_check_action`, `hasWon` mirrors `_has_won` (same seeds, same early exit on the far edge), and `swapAvailable` and `legalActions` match.
- `play` makes its checks in the same order: terminal first, then the type check, then the swap branch (no win check, same comment), then the range check, then the occupied-cell check. It flips `toMove` on the winning move.
- `toCanonicalAction` and `fromCanonicalAction` match the Python maps.
- `encode` produces a `Float32Array` in `[plane][r][c]` order, with the White transpose applied through `canon = c*n + r`. `legalMask` returns a `Uint8Array`, transposed for White and all zeros when terminal. `decodePolicy` returns `real[a] = canonical[toCanonical(a)]`.
- `play` never mutates the receiver: `copy()` slices both the board and the move list.
- There are no DOM or Node APIs, no scope creep, and the file stays within the §2.6 surface, plus a `copy()` method that mirrors `HexState.copy`.

Since R40, the off-diagonal White fixtures exercise the transpose in both `planes` and `legal_mask`, so the fixture parity check is meaningful. No promises are due by M4b.

**Codex's items**
- R44 (test, for Claude): agree. `web/hex.js` is correct here, because `swapAvailable()` checks `swapRule` first. Neither `M4b.test.js` nor `hex.test.js` pins the case, though. It doesn't block the implementer. The milestone-test half is in PROMISES (M6). The implementer can add the ordinary-test half under R46.
- R45 (test, for Claude): agree. The code is correct (`isTerminal()` is `winner !== EMPTY`, colour-blind), but no test plays on after a White win. Handled the same way as R44.

**Implementer's UNSURE items (M4b)**
1. `decodePolicy` returning a new plain `Array`: fine for M4b. §2.6 fixes only the input. M6's evaluator has to return `Float64Array` priors, so it should convert there (`Float64Array.from(...)`), or M6 may switch this to a typed array as long as every caller still indexes it the same way.
2. `swapRule` stored via `Boolean(swapRule)`, with no type check: correct, because it mirrors `bool(swap_rule)`.
3. Every error is a plain `Error`: correct, and it is what the BRIEF asks for.

**New items**
- **R46 (nit, optional).** `web/test/hex.test.js`: add the two cases R44 and R45 describe as ordinary tests. `new HexState(3, false).play(2).play(swapAction(3))` throws, while the rule-on control after `[2]` does not. After `HexState.fromMoves(3, false, [0, 2, 1, 4, 8, 6])` (assert White won), `play(3)` throws, and cell 3 is empty. Until the milestone test is strengthened, this pins both guards.
- **R47 (nit, optional).** STATUS.md says "the public surface is exactly the §2.6 list", but `HexState.copy()` is also public. Keeping it is fine (it mirrors `game.py`). Just list it as a name beyond §2.6 in STATUS.

I couldn't run the suite myself, because every Python and Node command needed approval in this session. The result rests on the orchestrator's newest run (TESTRESULTS 22:19: 213 passed, 2 skipped, node 18 passed).

Verdict: APPROVED. Nothing blocks the implementer. R44 and R45 are test-owner items, now in PROMISES, and R46 and R47 are optional.

## Test ideas for later — M5 (from the test review, not blocking; for the test owner)
none.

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

