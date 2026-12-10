

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Codex — 2026-12-10 — after M3 (saved by the orchestrator)
_The reviewer couldn't write this file, so the orchestrator copied its reply here unchanged. Treat it exactly like a normal review._

Reading additional input from stdin...
OpenAI Codex v0.173.0
--------
workdir: /home/keith/ai-projects/projects/torch_hex_alphazero
model: gpt-6.2-sol
provider: openai
approval: never
sandbox: workspace-write [workdir, /tmp, $TMPDIR]
reasoning effort: none
reasoning summaries: none
session id: 01a261a2-60be-7630-b7ee-1552b931e409
--------
user
You are the first-pass reviewer (Codex) for the PyTorch + JavaScript project torch_hex_alphazero, milestone M3 (Exact solver (≤ 4x4) · impl: junior · tests: junior).
The implementer's code passes the in-game test: `RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed)`. A second reviewer (Claude) reads your notes next
and makes the final call. Your job is a hard, independent look at correctness and at the tests themselves.

Read:
1. /home/keith/ai-projects/WORKFLOW.md
2. /home/keith/ai-projects/projects/torch_hex_alphazero/_dev/SPEC.md and _dev/DECISIONS.md (DECISIONS override SPEC)
3. /home/keith/ai-projects/projects/torch_hex_alphazero/_dev/STATUS.md and _dev/REVIEW.md (earlier reviews; don't repeat items already DONE). Older
   milestones' reviews and notes are in _dev/archive/, if you need them.
4. The newest entry in /home/keith/ai-projects/projects/torch_hex_alphazero/_dev/TESTRESULTS.md
5. The test for this milestone: /home/keith/ai-projects/factorio-test/tests/torch_hex_alphazero_test.lua (tests live in /home/keith/ai-projects/factorio-test/tests/torch_hex_alphazero_test.lua; the checks tagged [M3])
6. The mod's code. Files changed during this milestone:
```
_dev/BRIEF.md               |  24 ++---
 _dev/PROMISES.md            |   1 +
 _dev/REVIEW.md              |  11 +++
 _dev/STATUS.md              |  26 +++++-
 hexaz/solver.py             |  80 ++++++++++++++++
 tests/milestones/test_M3.py | 218 ++++++++++++++++++++++++++++++++++++++++++++
 tests/test_solver.py        |  76 +++++++++++++++
 7 files changed, 423 insertions(+), 13 deletions(-)
```

Look for:
- Code that doesn't do what SPEC milestone M3 says, or only passes the test by luck.
- API misuse. Verify anything doubtful with: python3 /home/keith/ai-projects/factorio-api/api.py <Class> [member]
- Edge cases: invalid entities, removed pads/players mid-operation, multiplayer and per-force state, save/load
  (no on_load state, nothing cached outside `storage`), events registered more than once.
- Test gaps: parts of the milestone the test doesn't check, or checks that would pass with a wrong implementation.
- Promises: BRIEF.md ends with the promises due by M3 (from _dev/PROMISES.md). One still open is a blocking item.
  When you or the implementer put something off to a later milestone, add `- [ ] M<n>: what (from R12 / M3)`
  to /home/keith/ai-projects/projects/torch_hex_alphazero/_dev/PROMISES.md. Never delete or reword its lines.

What blocks (VERDICT: CHANGES) and what doesn't:
- Blocking: problems that will realistically happen when the project is used the way SPEC describes. Wrong
  behaviour, a missing piece, a check that would pass a wrong implementation, an open promise that's due.
- Not blocking: hardening against inputs or environments nothing in the project produces (hostile environment
  variables, malformed arguments the pipeline never passes, deliberately corrupted files), unless SPEC asks for it.
  Mark it (nit, optional) or add it to PROMISES.md.
- Later rounds (REVIEW.md already has a review after M3): block only on earlier items that still aren't
  fixed, or on bugs the newest changes introduced. A new finding in code earlier rounds already read is a nit or a
  PROMISES entry unless it's a real, likely bug. The goal is a milestone that converges, not one more edge case
  per round.

Write your review:
- Append a section to /home/keith/ai-projects/projects/torch_hex_alphazero/_dev/REVIEW.md headed `## Codex — 2026-12-10 — after M3 (first pass)`.
- Number items R1, R2... continuing after the highest R number already in the file. Never reuse one.
- Each item: what is wrong, where (file and function), and what to do. Mark optional ones `(nit, optional)`.
- Mark test gaps `(test, for Claude)`: the implementer can't edit tests, so these go to the test owner.
- Edit no other file (except PROMISES.md, above). Not the code (that's the implementer's job) and not locale/changelog/info.json text
  (that's Claude's, D4). Mention text problems as items instead.

The very last line of your reply must be exactly one of (a recommendation; Claude decides):
VERDICT: APPROVED
VERDICT: CHANGES


TESTS: this project's tests run with `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test` in the project folder (exit code 0 = passed). Ignore any ftest wording above. Tests are part of every milestone: add or extend tests (pytest, in tests/) that prove this milestone's acceptance checks, and keep the earlier ones passing. Never weaken or delete a test to make it pass. Run the command yourself before you finish, and end your reply with `RESULT: M3 PASSED` or `RESULT: M3 FAILED`.

API LOOKUP (mandatory): before using any Python (PyTorch, NumPy, mlagents) API, look it up with the offline docs for the exact versions this project uses:
  python3 /home/keith/ai-projects/docs/docs.py <command>   (batch several with && to save turns)
  py torch.nn.Linear | py numpy -s argmax | py mlagents_envs.base_env   Python: signature + docstring
Hardware: training runs on a mix of CPUs, NVIDIA and AMD (ROCm) GPUs. Never hard-code a device: pick it with torch.cuda.is_available() (ROCm builds use the same torch.cuda API) and fall back to CPU; for mlagents-learn leave --torch-device to the command line. No CUDA-only extras (custom kernels, apex, bitsandbytes) unless the SPEC asks for them.
If it prints NOT FOUND, that API does not exist in these versions: pick a real one from the suggestions or search. Reviewers: check calls against these lookups too.
codex
I’ll read the M3 requirements, prior reviews, and test coverage, then run the Python and Node suites before appending my findings.
exec
/bin/bash -lc 'cat /home/keith/ai-projects/WORKFLOW.md _dev/{SPEC,DECISIONS,STATUS,REVIEW,BRIEF,PROMISES}.md; tail -65 _dev/TESTRESULTS.md' in /home/keith/ai-projects/projects/torch_hex_alphazero
 succeeded in 0ms:
# WORKFLOW.md: how this team works

Read this once at the start of every chat. It applies to every mod in `/home/user/projects/mods/`.

## Claude — 2026-12-10 — after M3

The solver matches the BRIEF on every point. `solve` is negamax over `legal_actions()` that stops at the first winning move: a terminal child counts as a win, and otherwise the mover wins iff the child loses. Terminal states return `False`. The memo is a module-level dict keyed by exactly `(n, swap_rule, board.tobytes(), to_move, swap_available())`. `winning_moves` uses exactly the specified predicate and comes out ascending because `legal_actions()` is ascending and SWAP = n*n sorts last. The `n > 4` guard runs before any memo access in both functions. The only public names are `solve` and `winning_moves`; the private helpers are listed in STATUS. `ndarray.tobytes` (C order, default) matches the docs for the pinned numpy, and `int8` boards give a stable key. The memo is safe because the key holds every input that decides the outcome: the board fixes connectivity, and the board plus `swap_available` fixes where the swap stone goes. Nothing is mutated, since `play` returns new states.

Codex's transcript (logged above in this file) shows two independent runs:
- an exhaustive sweep of every reachable non-root 2x2/3x3 state in both rule modes, where `solve` matched the test's oracle (5,514 + 11,026 states on 3x3);
- a full suite run: 203 passed, 2 skipped, node 1/1.

I checked the one mismatch it reported (empty board, swap on) by hand; see R36. **I could not run anything myself in this session.** Every Python/pytest/node invocation needed approval that wasn't available, so the RESULT line below rests on the orchestrator's run (TESTRESULTS: 203 passed, 2 skipped, node 1 passed) and Codex's independent run. No promises are due by M3.

**Codex's items**
- R34: agree. The 100-random loop plays every game to the end, so `_independent_value` returns `False` without searching, and the check proves nothing. This is a test-owner item, so it is deferred to PROMISES (M5) together with R35/R36. It doesn't block the implementer: they can't edit `tests/milestones/`, and the solver itself was checked exhaustively on every reachable non-root 3x3 state.
- R35: agree, for the same reasons. Also deferred to PROMISES (M5).

**New items**
- **R36 (test, for Claude / test-writer).** `tests/milestones/test_M3.py::_position`/`_independent_value` model the swap only when it is *currently* available. At an empty board with `swap_rule=True` (Black to move, no stones yet), `_mm` is called with `swap_from=None`, and its recursion always passes `None`. So the oracle never offers White the swap after Black's opening and answers `True`. The solver correctly answers `False`. I checked 2x2 by hand: Black's only winning openings are 1 and 2 (the literal), White swaps both of them into a win, and the acute openings 0 and 3 lose outright. 3x3 behaves the same way: STATUS records that the swap wins after exactly {2..6} = the winning openings. No current test reaches this state, because every random game runs to the end and every 4x4 position has at least 4 stones. The R34 fix samples positions at random plies, though, and it would hit this at ply 0 and fail against a correct solver. When R34 is done, either set `swap_from` inside `_mm` when the board has exactly one Black stone and the rule is on, or skip ply 0 in swap mode. Included in the M5 promise.
- **R37 (nit, optional, orchestrator).** `_dev/REVIEW.md` grew from 41 to ~2,600 lines in Codex's first-pass commit (`577e58e`). It now holds a copy of the BRIEF, TESTRESULTS, STATUS, the Codex shell transcript, numpy doc dumps, and Codex's section twice (once at about line 1077 and again at about 2071). The orchestrator should capture only the agent's final section, not its full stdout. I didn't remove anything because these lines aren't mine to delete.

**Implementer's UNSURE items (M3)**
1. `_MEMO` growth: fine as it is. The BRIEF fixes the design, and the M10a promise covers clearing it.
2. Testing the swap check as an equivalence instead of one direction: correct, and better than the BRIEF's wording. Keep it.
3. The slow test running under the plain `pytest -q`: expected. The referee deselects it, and ~60 s is acceptable.

Verdict: APPROVED. The code is correct and complete for M3. The weak acceptance tests (R34/R35/R36) are test-owner work, deferred to the M5 promise.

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
