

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

## Codex — 2026-12-10 — after M4a (first pass)

- **R38 (test, for Claude).** `tests/milestones/test_M4a.py::test_script_twice_is_byte_identical_and_matches_committed` reads the fixtures before running the script and checks those same paths afterward. All six M4a tests still passed in an isolated copy when the CLI entry point did nothing. The test also writes into the checkout when regeneration differs. Run a copy of the script in a fresh temporary tree with neither output present, require both files to be created, and compare their bytes with the committed fixtures. Start with absent outputs for each invocation, including the foreign-working-directory run.
- **R39 (test, for Claude).** `tests/milestones/test_M4a.py::test_required_named_cases_present` derives the required game properties from `scripts/make_fixtures.py::NAMED_GAMES`. All six M4a tests passed after substituting a legal off-diagonal 5×5 swap game under `swap_diag_5` and regenerating the fixtures in an isolated copy. Assert the milestone's requirements independently: separate Black and White 3×3 wins, `swap_offdiag_3` opening with `[2, 9]`, `swap_diag_5` taking SWAP after a diagonal opening on 5×5, and `swap_wins_4` taking SWAP on 4×4 and ending in a White win.
- **R40.** `scripts/make_fixtures.py::ENCODE_CASES` has no live White-to-move board with asymmetric occupancy. The live White cases open at 4 on 3×3, 12 on 5×5, and 24 on 7×7. The terminal White case has a zero mask. Removing the White transpose from `HexState.legal_mask` left the fixture bytes identical and all six M4a tests green in an isolated copy. This also leaves the fixture-based M4b JS parity check unable to catch a real-order White mask. Use an off-diagonal opening for a live White case, for example change `white_to_move_3_off` to `[2]`, and regenerate `encode.json`.
- **R41 (test, for Claude).** Extend `tests/milestones/test_M4a.py::test_encode_coverage` to require a live White fixture where the canonical cell mask differs from the real-order cell mask. For the suggested 3×3 case in R40, real cell 2 is occupied, so canonical cell 6 must be masked and canonical cell 2 must remain legal. Derive the coverage assertion from replayed positions so a future switch back to a diagonal opening fails the check.

The existing game fixtures meet the specified coverage and replay through the Python reference. A clean generation in a temporary tree using the project's editable install, invoked from a foreign working directory, reproduced both committed files byte for byte. No promises are due for M4a. Recommendation: CHANGES for R38–R41.

Independent full suite run exited 0 with 209 pytest passes, 2 skips, and 1 Node pass.
