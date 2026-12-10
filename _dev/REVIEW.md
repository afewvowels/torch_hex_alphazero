

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-10 — after M4a

`scripts/make_fixtures.py` matches the BRIEF. It has `make_games()`, `make_encode()` and a `__main__`-guarded `main()`. Output uses sorted keys, indent 1 and `random.Random(1234)`, and paths resolve from `__file__`. Both entry schemas have exactly the SPEC keys. All five named games are present and replay to the stated winner:
- `swap_offdiag_3` opens `[2, 9]` and plays on.
- `swap_diag_5` opens at the centre (2, 2) and takes the diagonal swap.
- `swap_wins_4` takes the swap on 4x4 and White wins.

There are 20 random 7x7 games: 10 with the rule off and 10 with it on, and White swaps in 5 of the 10. I checked the encode coverage list case by case against `ENCODE_CASES`. Every item SPEC lists is there, but one gap matters (R40).

I could not run Python or Node in this session; every invocation needed approval. The RESULT line rests on the orchestrator's run (TESTRESULTS: 209 passed, 2 skipped, node 1 passed) and Codex's independent run (same counts, plus a clean byte-identical regeneration from a foreign cwd). No promises are due by M4a.

**Codex's items**
- R38: agree. The test only shows that the script doesn't *change* the files, not that it *writes* them, and it writes into the checkout. This is test-owner work and can't block the implementer. Deferred to PROMISES (M5, where `make_fixtures.py` is extended and the tests are Claude's). — REPLY: test-owner item; the PROMISES.md M5 entry is present. No implementer action possible (tests/milestones/ is read-only).
- R39: agree. Deriving the expectations from the script's own `NAMED_GAMES` is circular. Deferred to PROMISES (M5) together with R38. — REPLY: test-owner item; the PROMISES.md M5 entry is present. No implementer action possible.
- R40: agree, and it is **blocking**. I confirmed it by reading `ENCODE_CASES`. The live White-to-move cases are `white_to_move_3_off` `[4]`, `rule_on_at_swap_5` `[12]` and `white_to_move_7_on` `[24]`, all single centre stones, which are symmetric under transpose. The only other White-to-move case, `finished_3_black_wins`, is terminal, so its mask is all zeros. So no fixture checks the White transpose in `planes` or in `legal_mask`. These files are the cross-language contract for M4b, and a JS port that forgets to transpose for White would pass every case. The maps alone don't catch that, because they are computed independently of the board. Fix:
  - Change `white_to_move_3_off` to an off-diagonal opening such as `[2]`. Optionally also make `white_to_move_7_on` off-diagonal, e.g. `[23]`, so a rule-on White case is asymmetric too.
  - Regenerate and commit `encode.json`.
  - Add an ordinary test (for example `tests/test_fixtures.py`; `tests/milestones/` is read-only for you) that asserts at least one entry with `to_move == WHITE` and a non-zero mask has `legal_mask[:n*n]`, reshaped to (n, n), that differs from its transpose. This is the implementer's half of R41. — DONE (M4a): both live White cases changed to off-diagonal openings (`[2]` and `[23]`), `encode.json` regenerated and committed (games.json byte-identical), and `tests/test_fixtures.py` added: it asserts a live asymmetric White mask exists, pins the two named cases against regressing to symmetric openings, hand-derives the canonical planes/mask of `white_to_move_3_off` (stone at canonical (2, 0), not real (0, 2)), and checks `white_to_move_7_on` offers SWAP with an asymmetric mask. Suite: 213 passed, 2 skipped, node 1/1.
- R41: agree. The milestone-test half is deferred to PROMISES (M5). The implementer's ordinary test under R40 covers it until then. — REPLY: implementer's half done via `tests/test_fixtures.py` (see R40); milestone-test half stays in the PROMISES.md M5 entry.

**Implementer's UNSURE items (M4a)**
1. Drawing the five swapping indices with `rng.sample(range(10), 5)`: fine. It is seeded, deterministic, and exactly "about half". No per-game Bernoulli draw is needed.
2. "Then play on" meaning a full game: correct. Every games.json entry should be a full game. Replaying the freed cell after an off-diagonal swap is legal and is a useful M4b check.
3. Encode entry names and positions are yours to choose. Keep them, apart from the R40 change.

**New items**
- **R42 (nit, optional).** `scripts/make_fixtures.py::main` writes with a plain `open(..., "w")`. An interrupted run can leave a truncated fixture in the checkout. `hexaz.runio.atomic_write_bytes` already exists. Not blocking, since `git checkout` recovers. — DONE (M4a): `main()` now writes through `runio.atomic_write_bytes` (module-style import per §2.5); bytes are unchanged, the milestone determinism test still passes.

Verdict: CHANGES. R40 is the only implementer item. R38, R39 and R41 are test-owner items deferred to M5.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R40.** `scripts/make_fixtures.py::ENCODE_CASES` has no live White-to-move board with asymmetric occupancy. The live White cases open at 4 on 3×3, 12 on 5×5, and 24 on 7×7. The terminal White case has a zero mask. Removing the White transpose from `HexState.legal_mask` left the fixture bytes identical and all six M4a tests green in an isolated copy. This also leaves the fixture-based M4b JS parity check unable to catch a real-order White mask. Use an off-diagonal opening for a live White case, for example change `white_to_move_3_off` to `[2]`, and regenerate `encode.json`.  _(from Codex's first pass)_ — DONE (M4a): `white_to_move_3_off` is now `[2]` and `white_to_move_7_on` is now `[23]` (the optional second half of the fix); `encode.json` regenerated; `tests/test_fixtures.py` pins the asymmetric-mask property.


## Claude — 2026-12-10 — after M4a

This is round 4. I read only the changes since my last review (2e05457..HEAD): `scripts/make_fixtures.py`, `tests/fixtures/encode.json` and the new `tests/test_fixtures.py`.
- **R40 is fixed.** The live White-to-move cases now open off the main diagonal: `white_to_move_3_off` at `[2]` and `white_to_move_7_on` at `[23]`. Real (3, 2) maps to canonical (2, 3), so both masks and planes are asymmetric under transpose. A JS port that skips the White transpose can no longer match them. I checked the hand-derived expectations in `tests/test_fixtures.py` against §2.3 and they are correct: the stone appears at canonical (2, 0) in plane 1, 8 legal cells, no SWAP with the rule off, and SWAP offered on the 7x7 rule-on case. `games.json` is unchanged, as expected, because the encode cases don't draw from the RNG.
- **R42 is fixed.** `main()` now writes with `runio.atomic_write_bytes(path, bytes)`, which matches its signature in `hexaz/runio.py`. The milestone determinism test confirms the output bytes are unchanged.
- No promises are due by M4a. R38, R39 and R41 (milestone-test half) stay under the open M5 promise.

**Codex's items**
- R43 (test, for Claude): agree. Codex already added it to PROMISES (M5), so it doesn't block the implementer.

**Implementer's UNSURE items:** none open this round. The STATUS round 3 audit is accurate. R38, R39 and R41 stay marked REPLY, which is correct.

**New items:** none. One cosmetic point that doesn't need an R number: the docstring of `test_white_3_off_canonical_planes_hand_computed` opens with "black_wins position reversed", which doesn't describe that test. Reword it if you touch the file again.

I could not run the suite myself because every Python and Node command needed approval in this session. The RESULT line rests on the orchestrator's newest run (TESTRESULTS 21:56: 213 passed, 2 skipped, node 1 passed) and Codex's independent run with the same counts.

Verdict: APPROVED.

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
