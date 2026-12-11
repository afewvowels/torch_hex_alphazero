# PROMISES.md
Work pushed to a later milestone, so nobody forgets it. The orchestrator copies the entries due by the current
milestone into BRIEF.md, and reviewers treat an open entry that is due as a blocking item.

Rules:
- Anyone who defers something adds a line: `- [ ] M<n>: what to do (from R12 / M3)`. M<n> = the milestone it's due in.
- Tick it `- [x]` when it's done. Never delete or reword someone else's line.

- [x] M1: in a fresh clone, run the §2.1 setup command (with network access), then `cd /tmp && <repo>/.venv/bin/python -c "import hexaz"`, and record both outcomes in STATUS.md (from R3 / M0)
- [x] M1: add the deferred M0 runio/referee tests: python3-fallback test via a recording `python3` wrapper on PATH (no skip), fsync-failure injection for `atomic_write_bytes`/`publish_no_replace`, and an `os.link` boundary test (full tmp payload before link, link failure leaves no target/tmp) (from R4, R5, R10 / M0)
- [x] M2: strengthen `tests/milestones/test_M1.py`: `to_move` after a win (R25), pre-swap state unchanged + full post-swap board (R26), exact `legal_actions()` vs an independent expectation every ply + 7x7 corner opening (R28), independent connectivity oracle after every ply + the 13-ply 7x7 win (R29) (from R25, R26, R28, R29 / M1)
- [ ] M10c: revisit the cost of HexState.legal_actions and HexState.copy when measuring throughput (from R30 / M2)
- [ ] M5: strengthen `tests/milestones/test_M2.py`: rule-on declined-swap case `[2, 0]` expecting plane 2 = 1 and plane 3 = 0 in `test_rule_planes` (R31); `augment_rot180` with asymmetric inputs snapshotted and checked right after the first call, plus `np.shares_memory` false for every output/input pair (R32) (from R31, R32 / M2)
- [ ] M10a: if scoring many held-out positions in one process, clear or cap `hexaz.solver._MEMO` between batches; it grows unboundedly (observed in M3: one empty-4x4 solve left ~1.27M entries, ~261 MiB peak RSS) (from M3)
- [ ] M5: strengthen `tests/milestones/test_M3.py`: compare `solve` with the independent minimax on 100 seeded **non-terminal** 3x3 positions cut at random plies, in both rule modes, including positions after a taken swap and after a declined swap, and assert that both oracle outcomes occur (R34). Compare each timed 4x4 result with the oracle outside the timed interval, and add the fixed forced loss `[0, 4, 1, 5, 2, 6]` (swap off), where the expected result is `False` and `[]` (R35). Make the oracle model the swap at an empty swap-on root, or skip ply 0 in swap mode (R36). (from R34, R35, R36 / M3)
- [ ] M5: strengthen `tests/milestones/test_M4a.py`: run a copy of `make_fixtures.py` in a fresh temp tree with no outputs present (each run, incl. foreign cwd), require both files created and byte-equal to the committed ones, and never write into the checkout (R38); assert the named-game requirements independently of `NAMED_GAMES` (3x3 Black win, 3x3 White win, `swap_offdiag_3` starts `[2, 9]`, `swap_diag_5` takes SWAP after a diagonal 5x5 opening, `swap_wins_4` takes SWAP on 4x4 and White wins) (R39); require a live White-to-move encode entry whose cell mask differs from its transpose (R41) (from R38, R39, R41 / M4a)
- [ ] M5: strengthen `tests/milestones/test_M4a.py::test_encode_coverage` to require a rule-on empty position before the swap turn and a rule-on position reached by declining SWAP with a cell move (from R43 / M4a)
- [ ] M6: strengthen `web/test/M4b.test.js` "play throws": SWAP with the rule off after an opening (`new HexState(3, false).play(2).play(swapAction(3))` throws) (R44); `play(3)` throws after the White win `[0, 2, 1, 4, 8, 6]` on 3x3, swap off (R45) (from R44, R45 / M4b)
- [ ] M6 (tests): none. (from the M5 test review)
