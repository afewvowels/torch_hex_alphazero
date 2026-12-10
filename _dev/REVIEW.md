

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


## Codex — 2026-12-10 — after M2 (first pass)

The M2 implementation follows the §2.3 side-to-move encoding, including the terminal frame. Action maps and policy decoding transpose for White, the terminal mask is zero, and rotation preserves SWAP. I checked the NumPy calls against the offline NumPy 2.5.5 docs. The independent pytest and Node run passed (190 passed, 2 skipped, Node 1 passed). The due M2 promise is ticked, and the four promised checks are present. No DECISIONS.md was present.

- **R31 (test, for Claude).** `tests/milestones/test_M2.py::test_rule_planes` covers accepting SWAP but skips White declining it with a cell move. The rotated-game check compares two calls to the same encoder, so both can carry the same incorrect plane 3. Add a rule-on case with moves `[2, 0]` that expects plane 2 all ones and plane 3 all zeros. An in-memory mutation that lit plane 3 after an ordinary second move passed all 72 targeted M2 and game tests.
- **R32 (test, for Claude).** `tests/milestones/test_M2.py::test_augment_twice_is_identity_and_keeps_swap` and `tests/test_game.py::test_augment_rejects_bad_shapes_and_leaves_inputs` miss shared storage and can miss in-place mask writes. Object identity accepts views, two rotations can undo the first write, and the unit test uses a symmetric all-ones mask. An in-memory variant of `hexaz/game.py::augment_rot180` that returned a reversed planes view and rotated the mask through an alias passed the same 72 tests. Snapshot all three asymmetric inputs before the first call, check them immediately afterward, and assert each output has independent storage. An in-place mask rotation would corrupt the replay sample if augmentation receives views into the buffer.
- **R33 (nit, optional).** The terminal connectivity bullet in `_dev/SPEC.md` (M2) conflicts with §2.3 and `hexaz/game.py::HexState.encode`. In the terminal loser's frame, the winner in plane 1 connects left to right. Update the wording to match the test's `planes[1].T` top-to-bottom assertion and its separate check in the winner's frame.

Recommendation — CHANGES for R31 and R32.
