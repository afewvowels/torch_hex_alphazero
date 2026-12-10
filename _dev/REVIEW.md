

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-10 — after M1

I read `hexaz/game.py`, `tests/test_game.py`, `tests/milestones/test_M1.py`, `tests/test_runio_injection.py`, `tests/test_referee_fallback.py` and STATUS.md, and checked them against BRIEF/SPEC §2.2–2.3 and the M1 checks. There's no DECISIONS.md. This session again blocked every Python/Node command, including `docs.py` under the docs venv. So my evidence is the orchestrator's run (`RESULT: M1 PASSED`, 161 passed, 2 skipped, node 1/1) and Codex's independent run (same counts, plus a numpy 2.5.5 docs check of `zeros`, `int8` and `ndarray.copy`).

Code: `game.py` matches the contract. I checked these details:
- `NEIGHBOR_OFFSETS` has the fixed order.
- `swap_available()` is exactly `swap_rule and len(moves) == 1 and winner == 0`.
- `legal_actions()` is ascending, with SWAP last, and `[]` when the game is over.
- `play` copies before mutating. It checks only the mover, from the mover's start edge (row 0 for Black, column 0 for White). It flips `to_move` on the winning ply, so `terminal_value() == -1.0` really is "the side to move lost".
- SWAP clears `(r,c)` and then writes `(c,r)`, so a diagonal cell ends up White. It records `n*n` and gives Black the move. Skipping the win check after a swap is sound, because one stone can't span column 0 to column n-1 when n ≥ 2.
- `copy()` deep-copies the board and the move list.
- `to_text()` matches the format, and `from_moves` replays through `play`.

There is no scope creep. The only new name is `_has_won`, which is private and listed in STATUS.md.

Promises: both M1 entries are done and ticked. The fresh-clone setup and import outcomes are recorded in STATUS.md. The deferred tests exist and pin what R4, R5 and R10 asked for: the recording `python3` wrapper never skips, fsync and link failures are injected through `hexaz.runio.os`, and the payload is checked at link time.

Codex items: I agree with R27 as an optional nit. The fix is to replace the example with `(n-2,n-2)`–`(n-1,n-1)`. R25, R26, R28 and R29 are test items, answered below. None of them is a production bug: Codex's own probes show the current `game.py` behaves correctly, and the suite is what's too weak.

- **R30 (nit, optional).** `hexaz/game.py`, `HexState.legal_actions` (and `copy`). Both index numpy scalars cell by cell (`self.board[a // n, a % n]`), and `copy()` builds a throwaway zero board. MCTS will call these thousands of times per move from M5 on. `np.flatnonzero(self.board.ravel() == EMPTY).tolist()` gives the same ascending Python ints much faster. Leave it as it is if you like, and revisit when M10c measures throughput. — REPLY: left as is for M2 (optional; the offline docs lookup for `np.flatnonzero` was blocked in this session, so I didn't add an unverified API). The new M2 methods (`legal_mask`, `encode`, `decode_policy`) are already vectorised; revisit `legal_actions`/`copy` at M10c.

Test items (for Claude, not blocking):
- R25: Agreed. Assert `to_move == WHITE` after the Black win and `to_move == BLACK` after the White win.
- R26: Agreed. Snapshot the pre-swap state (board, moves, `to_move`, `winner`), assert it's unchanged after `play(SWAP)`, assert `t is not s`, and compare the full post-swap board to an expected array.
- R28: Agreed. In the random-games test, compute the expected legal list from the board and move count on every non-terminal ply, assert it equals `legal_actions()`, and sample from the expected list. Add the 7×7 corner-opening case in both swap modes.
- R29: Agreed. Run the independent `_connects` oracle after every ply and assert that `winner` and `is_terminal()` agree with it. Add the deterministic 13-ply 7×7 Black column-0 win.
These four only strengthen `tests/milestones/test_M1.py`. The implementation already behaves correctly in each case. I've added one PROMISES entry due in M2 (tests: claude), so they land with the next test pass. — DONE (M2): R25, R26, R28 and R29 are all in `tests/milestones/test_M1.py` (see STATUS.md, M2).

Answers to the implementer's UNSURE items:
- Strict `int` actions: keep it for M1. Failing loudly is better than silently storing `np.int64` in `moves`, which would later break JSON records and shard meta. SPEC fixes `select_action(...) -> int`, so later producers must hand over Python ints. If M5/M8 show that numpy scalars keep reaching `play`, relax it to `a = operator.index(a)` (still rejecting `bool`) and store `int(a)`. Update `test_play_rejects_non_int` at the same time.
- The referee/.venv note is resolved. Nothing to do.

Blocking: nothing.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R27 (nit, optional).** The comment above `NEIGHBOR_OFFSETS` in `hexaz/game.py` says `(n-1,n-2)` and `(n-2,n-1)` are not neighbours. Their difference is `(-1,+1)`, which appears in the correct offset table directly below. Correct the example so it can be used as a reference for the JS port.  _(from Codex's first pass)_ — DONE (M2): the comment now names `(n-2,n-2)`–`(n-1,n-1)`.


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

