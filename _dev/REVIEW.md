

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
