

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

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


## Codex — 2026-12-11 — after M6 (first pass)

- **R55 (test, for Claude).** In `web/test/M6.test.js`, “search yields to a timer that requests cancellation” accepts either five or six completed simulations. Changing `web/mcts.js::MCTS.search` to yield on `progressEvery` instead of `yieldEvery` passed the entire Node suite in a temporary copy. With progress every five simulations and yields every two, the timer queued by progress at five should run at the yield after six. Assert exactly six and add a case with no progress callback to verify that the default yield at 16 also delivers cancellation.
- **R56 (test, for Claude).** The fixture parity test in `web/test/M6.test.js` checks terminal backup through visits and Q, while its recording evaluator in “async evaluator drives real-order SWAP descent and alternating backup” only visits live positions. Inserting an evaluator call in the terminal branch of `web/mcts.js::MCTS.search` and ignoring its return value passed the entire Node suite in a temporary copy. That would run inference on a position with an all-zero legal mask. Search the forced last-cell win on 2×2 after `[0, 2, 1]` with a recording evaluator that rejects terminal positions. Assert one evaluator call (the root), one visit to cell 3, and Q of +1.
- **R57 (test, for Claude).** The due M6 promise for archived R44/R45 is ticked in `_dev/PROMISES.md`, but `web/test/M4b.test.js` still checks rule-off SWAP only before the opening and rejects moves only after a Black win. The ordinary tests leave the same holes. In separate temporary copies of `web/hex.js::HexState.play`, allowing SWAP after a rule-off opening or allowing play after a White win each passed the full Node suite. Land the promised assertions in “play throws on an illegal action or a finished game” for rule-off `[2]` followed by SWAP and for `play(3)` after the White win `[0, 2, 1, 4, 8, 6]`. Keep the legal SWAP control.
- **R58 (test, for Claude).** The R38 clause of the due M6 test-owner carry-over is also ticked before completion. `tests/milestones/test_M6.py::test_rules_fixtures_are_created_from_scratch_and_match_committed` adds fresh-tree coverage, but `tests/milestones/test_M4a.py::_run_script` still runs the checkout's generator three times. Those runs rewrite the checkout's fixture files, including `search.json`, and the test checks only the bytes of games and encode. Have the test owner run the older checks in fresh temporary trees too. Assert the foreign working directory stays empty and the checkout's fixture bytes and mtimes stay unchanged, as promised.

The current JS implementation uses the configured yield interval, skips evaluation at terminal leaves, and matches the independent serial oracle and regenerated fixtures. The six added cases cover the promised deep searches. The swap-available 3×3 and 4×4 cases visit SWAP three and five times, respectively. The search tree is local to each invocation. The worker and session lifecycle are covered by the M17 scope.

Independent run of `/home/keith/ai-projects/docs/venv/bin/python -m pytest -q && node --test` exited 0 with 248 Python passes and one skip. Node reported five passing test files in this session. The newest orchestrator entry reports 36 individual JS tests passing. No `_dev/DECISIONS.md` was present.

Recommendation: CHANGES for the test-owner findings and outstanding promised coverage.
