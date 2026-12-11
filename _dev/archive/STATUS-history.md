
<!-- archived after M0 -->
## UNSURE (archived)
- The fresh-clone setup and import check is tracked in PROMISES.md for M1 (R3).
- Round 6: I couldn't run the tests or `bash -n`, so the orchestrator's run is the first evidence for the R21–R24 changes.
- The malformed-argument rejection reuses the reason `missing test` (SPEC §2.1 has no other reason that fits), so no new name is needed.

<!-- archived after M1 -->
## Changes per milestone (archived)
### M0 (escalation)

- Cleared inherited `NODE_OPTIONS` so `--test-only` cannot skip a failing JavaScript test (R17, R20).
- Cleared `NODE_TEST_CONTEXT` to keep Node in its normal top-level test-runner mode and `PYTEST_PLUGINS` to prevent inherited plugin imports from altering pytest collection or execution.
- Disabled `failglob` before expanding the JavaScript test paths so Python-only trees pass without a Bash glob diagnostic (R19).
- Added `tests/test_referee_node_environment.py` with the R18 regression and a Python-only case with inherited `failglob`. Both reproduced their respective issues before the fix.
- Ran `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test`. Pytest passed 98 tests and skipped 2 (the system Python fallback and editable-install checks). Node passed 1 test.
- No promises were due for M0 and no new work was deferred.

### M0 (escalation)

- Cleared inherited `PYTEST_ADDOPTS` in `scripts/referee.sh` so collection-only options cannot turn a failing suite into a pass (R13, R16).
- Added `tests/test_referee_environment.py` for R14. It reproduced exit 0 and `RESULT: PASS` before the fix and now verifies exit 1 and `RESULT: FAIL (pytest)`.
- Documented the referee's milestone test-file exemptions in `README.md` (R15).
- Ran `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test`. Pytest passed 96 tests and skipped 2 (the system Python fallback and editable-install checks). Node passed 1 test.
- No promises were due for M0. The existing M1 promises remain open.

### M0 (escalation, takeover)

- Fixed `hexaz/runio.py` so a failed exclusive temp-file open cannot delete another writer's file. Cleanup still removes a temp file this call opened if writing or syncing fails.
- Added `tests/test_runio_temp_collision.py` and ran the regression directly. `node --test` also passed (one test).
- Found no decision or review files and no promises due.

### M0 (escalation)

- Made `scripts/referee.sh` executable so the documented invocation works.
- Fixed float-key validation in `hexaz/config.py` to raise a key-naming `ValueError` for integers too large to convert to float. Added `tests/milestones/test_M0.py` to cover this case and satisfy the referee's M0 test-file check.
- Ran the new regression test directly and `node --test` separately. Both passed. In a fresh local clone, installed the project in editable mode using the cached setuptools wheel and imported `hexaz` from `/tmp`.
- No review or decision files were present, and no promises were due.


<!-- archived after M2 -->
## UNSURE (archived)
- M1: `HexState.play` rejects non-int actions (floats, strings, bool, and even
  `np.integer`) with `ValueError`. SPEC §2.3 does not fix the action type; I chose strict
  Python `int` to match `config.py`'s "bool is not an int" convention, and every producer of
  actions in later milestones (`legal_actions()`, fixtures) yields Python ints. If a future
  milestone legitimately passes numpy scalars into `play`, this should be relaxed instead of
  worked around at the call site.
- M1 (environment note, resolved): `scripts/referee.sh` on the real repo needs the §2.1
  `.venv` (or a PATH `python3` with pytest); before I created the repo `.venv` this session it
  printed `RESULT: FAIL (pytest)` purely for that reason. With the `.venv` in place it prints
  `RESULT: PASS`. The orchestrator's test command (docs venv) was unaffected throughout.



<!-- archived after M3 -->
## UNSURE (archived)
- M2 (for the SPEC owner): the wording of M2 acceptance check 2 contradicts §2.3. §2.3 says the canonical view is the side to move's frame, where the side to move connects top↔bottom. At a terminal state the side to move is the loser, so in `encode()` of that state the winner's plane 1 connects **left↔right** (column 0 to column n-1), not row 0 to row n-1. I kept §2.3, which is a fixed contract that the JS mirror and the net depend on, and corrected the test to check the intended invariant in both frames (see "M2 attempt 2"). Suggest rewording the SPEC M2 check to match.
- M2: I couldn't run the offline docs lookup, so these numpy calls are unchecked against the pinned version:
  - in `game.py`: `np.asarray`, `ndarray.T`, `reshape`, negative-step slicing, `np.integer`, `np.uint8`/`np.float32` `zeros`;
  - in the tests: `np.array_equal`, `np.all`, `np.nonzero`, `astype`, `np.arange`.
  
  All of these are long-standing core numpy. I avoided `np.flatnonzero` and `default_rng` for this reason. Reviewers: please run `docs.py py numpy.<name>` for these.
- M2: `legal_mask()` returns `np.uint8`, not bool. This matches the shard `mask` dtype (§2.5) and JS `Uint8Array`, and SPEC doesn't fix the Python dtype.
- M2: `to_canonical_action`/`from_canonical_action`/`rot180_action` accept `np.integer` as well as `int`, so MCTS can pass numpy indices. `play` stays strict (M1 UNSURE below).
- M2: `augment_rot180` handles one sample only, as specified. It doesn't support a batch `[T,4,n,n]`.


<!-- archived after M4a -->
## UNSURE (archived)
- M3: `hexaz.solver._MEMO` grows for the life of the process (mandated module-level cache). One empty-4x4 solve leaves ~1.27M entries / ~261 MiB peak RSS. Harmless for correctness and for the tests here, but if M10a scores many held-out positions in one process it should clear or cap the memo between batches; recorded as an M10a promise. No cap added now because the BRIEF fixes the cache design and nothing in M3 needs it.
- M3: the swap acceptance check says "SWAP appears in `winning_moves` whenever swapping wins" (one direction). I test the equivalence (SWAP in the list ⟺ the independent minimax says the post-swap position loses for the side to move), which is stronger; it holds on all 9 openings. Flagging in case a reviewer reads the BRIEF literally one-way.
- M3: the orchestrator's test command (`pytest -q`, no marker filter) runs the slow empty-4x4 test, so the suite takes ~60 s instead of ~10 s (`scripts/referee.sh` deselects it). Expected, just noting the runtime change.


<!-- archived after M4b -->
## UNSURE (archived)
- M4a (RESOLVED by Claude's after-M4a review): "White swaps in about half of those" — I draw the five swapping game indices once with `rng.sample(range(10), 5)`. Reviewer: "fine. It is seeded, deterministic, and exactly 'about half'. No per-game Bernoulli draw is needed."
- M4a (RESOLVED by Claude's after-M4a review): "(Black 2, White SWAP, then play on)" read as a full game ending at the winning move (side effect: off-diagonal swap frees the opening cell, so `swap_offdiag_3` plays 2 again). Reviewer: "correct. Every games.json entry should be a full game."
- M4a (RESOLVED by Claude's after-M4a review): encode.json entry names and positions are my choice. Reviewer: "Keep them, apart from the R40 change" (done in round 2).


<!-- archived after M5 -->
## UNSURE (archived)
- M4b (open): `decodePolicy`'s RETURN type is not fixed in §2.6 (only the input, `canonicalArray`). I return a NEW plain `Array` — the closest JS mirror of Python's "new array of the same dtype"; the grader only checks length and values. Flagging in case a later milestone wants a typed array (then it would be a §2.6 surface change for the test owner).
- M4b (open): `swapRule` is stored via `Boolean(swapRule)`, mirroring `game.py`'s `bool(swap_rule)` coercion — the constructor does not type-check it, because Python does not either.
- M4b (open): all throws are `Error` per the BRIEF ("same errors (throw Error)"); Python's `ValueError` has no JS equivalent, so message text mirrors it where reasonable but the type is necessarily `Error`.


<!-- archived after M6 -->
## UNSURE (archived)
- M5 attempt 2 (open): `tests/conftest.py` sets PYTHONPATH to the repo root for all test subprocesses, standing in for the editable install the docs venv lacks. If the test owner meant the M5 regeneration test to *require* a real `pip install -e .` for the interpreter, the alternative is to install hexaz into the docs venv (`<docs venv>/bin/pip install -e . --no-deps`). That changes an environment outside this repo, so I didn't do it (and couldn't run it).
- M5 attempt 2 (open): the four M5 promises for `tests/milestones/test_M2/M3/M4a.py` are open again (see above). They need the test owner, or a ruling that the implementer may edit those files for promises.
- M5 (superseded by the attempt 2 note): the attempt 1 description of the promises as "done and ticked" is no longer true; the orchestrator reverted those test edits.
- M5 (open): **nothing was executed this session.** `hexaz/mcts.py`, the hand-derived `search.json` and the strengthened M2/M3/M4a tests are checked only by careful reading. The highest-risk item is `search.json` byte equality: if the orchestrator's run shows a mismatch, regenerating it with the script is the fix, not editing the test.
- M5 (open): API lookups couldn't run. `docs.py` under system `python3` reports torch/numpy NOT FOUND (they're not installed for that interpreter), and the docs-venv interpreter needed approval. I used only long-standing APIs: `torch.no_grad`, `torch.from_numpy`, `Tensor.to/masked_fill/reshape/cpu/numpy`, `torch.softmax(dim=)`, `nn.Module.eval/to`, `np.random.Generator.dirichlet/choice`, `np.divide(where=, out=)`, `np.shares_memory`. A reviewer with lookup access should confirm them.
- M5 (open): `search(add_noise=True, rng=None)` uses a fresh unseeded `np.random.default_rng()` instead of raising. Self-play (M8) should always pass its own rng.
- M5 (open): `NetEvaluator.__init__` calls `net.eval()` and `net.to(device)` on the caller's net (inference wrapper). If the trainer ever shares a net object with an evaluator, it must switch it back with `train()`.


<!-- archived after M7 -->
## UNSURE (archived)
- M6 (open): the six new `SEARCH_CASES` entries (names, sizes, sims, c_puct choices) are mine — the promise fixes the coverage (64 sims on 3x3/4x4; swap-available and post-swap at 8/64 sims; a nonzero-SWAP-visit case), not the entries. They are generated by the script itself, so `search.json` is the script's output, not hand-derived values.
- M6 (open): §2.6 does not fix the error type for a terminal root — `search` throws `Error` (Python raises `ValueError`). And `selectAction` at temperature 0 with all-zero visits returns 0 (argmax of zeros), mirroring Python's `np.argmax`; the grader does not test that combination.
- M5 (open): how terminal leaves mix with `leaf_batch > 1` isn't fixed by the BRIEF. I back them up immediately and keep collecting (described above). M6's JS port must copy this exactly.

