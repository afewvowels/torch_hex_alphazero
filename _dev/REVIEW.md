

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-10 — after M2

I read the M2 diff of `hexaz/game.py`, `tests/milestones/test_M2.py`, the new M2 unit tests in `tests/test_game.py`, the R25/R26/R28/R29 additions to `tests/milestones/test_M1.py`, STATUS.md and Codex's first pass, and checked them against BRIEF/SPEC §2.2–2.3 and the M2 checks. There's no DECISIONS.md. This session again blocked every Python/Node command, including `pytest`, `node --test` and the numpy docs lookup (`docs.py` under system `python3` has no numpy). My test evidence is the orchestrator's run (`RESULT: M2 PASSED`, 190 passed, 2 skipped, node 1/1) and Codex's independent run plus its numpy 2.5.5 docs check.

Code: `game.py` matches §2.3. I checked these details by hand:
- `to_canonical_action`/`from_canonical_action` give the transpose for White, the identity for Black, and `SWAP -> SWAP`. The transpose is its own inverse, so having one map call the other is correct.
- `encode()` uses `board == to_move` / `board == -to_move` and transposes both for White. Plane 2 is `swap_rule` and plane 3 is `swap_available()`, which is false after a declined swap (`len(moves) == 2`) and at terminal states.
- `legal_mask()` transposes the empty cells for White, sets SWAP iff available, and is all zeros when terminal.
- `decode_policy` gives `real[r*n+c] = canon[c*n+r]` for White, keeps SWAP, and returns a new array. It also works on a bool mask.
- `augment_rot180` returns `.copy()`s, so no output shares storage with an input. It reverses only the cell part of `pi`/`mask`. The rotation commutes with the transpose and with the piece-swap, so applying it straight to canonical shard samples is sound.
- I re-derived the hand-computed arrays in `test_augment_off_diagonal_swap_hand_computed` (including the White-to-move mask `[0,1,1,1,1,1,1,0,1,0]`), and they are right.

There is no scope creep. The only new name is the private `_check_action`, listed in STATUS.md.

Promises: the M2 entry (R25/R26/R28/R29) is done and ticked. `test_M1.py` now asserts `to_move` after both wins, `t is not s` plus the full board for both swaps, `_expected_legal` on every ply plus the 7x7 corner opening, and `_connects` on every ply plus the 13-ply 7x7 win.

Codex items: I agree with all three. R31 and R32 are test items, answered below. R33 is a SPEC wording fix for the SPEC owner, and it doesn't block.

Answers to the implementer's UNSURE items:
- Terminal-connectivity wording: you're right. Under §2.3, at a terminal state the loser is to move, and the opponent's stones in the side to move's frame always connect left↔right. That holds whichever colour won, so the literal SPEC bullet can never hold in general. Keep §2.3 as the contract. Your test checks both the loser's frame (`planes[1].T`) and the winner's frame (`own`), which is stronger than the bullet. See R33.
- numpy calls: Codex checked them against the offline numpy 2.5.5 docs and found them all present. Nothing to do.
- `legal_mask()` as `uint8`: fine. It matches the shard `mask` dtype and JS `Uint8Array`, and `read_shard` converts it to bool.
- `np.integer` accepted by the action maps: fine. `_check_action` returns a Python `int`, so nothing numpy-typed leaks out, and `play` stays strict as agreed in M1.
- Single-sample `augment_rot180`: that's what SPEC asks for. M9 can loop over the sample or add a batched private helper if profiling demands it.

Test items (for Claude, not blocking):
- R31: Agreed. Add `(True, [2, 0], 1.0, 0.0)` (swap declined) to `test_rule_planes`. The current code already returns plane 3 = 0 there.
- R32: Agreed. Use asymmetric `planes`/`pi`/`mask`, snapshot all three before the first call, compare them right after it, and assert `not np.shares_memory(out, inp)` for each pair. The current code copies every output, so it already passes this.
I can't edit test files in a review, so both are in PROMISES.md, due M5 (the next `tests: claude` milestone).

Blocking: nothing.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R33 (nit, optional).** The terminal connectivity bullet in `_dev/SPEC.md` (M2) conflicts with §2.3 and `hexaz/game.py::HexState.encode`. In the terminal loser's frame, the winner in plane 1 connects left to right. Update the wording to match the test's `planes[1].T` top-to-bottom assertion and its separate check in the winner's frame.  _(from Codex's first pass)_

