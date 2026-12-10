# PIPELINE.md
Written by the orchestrator. Don't edit by hand.

**Mod:** torch_hex_alphazero  
**Status:** paused: M5: the test-writer and claude couldn't produce a valid test. Last problems: The test reviewer asked for changes (this list is final):
- **Blocking grading bug — per-edge accounting is still unchecked.** The new batch trace is compared against an independent oracle, but the per-edge assertions compare values inferred from that trace with the oracle’s values. They never obser. Needs you; resume with --retry.  
**Updated:** 2026-12-10 22:58

To pause: `touch /home/user/projects/projects/torch_hex_alphazero/_dev/PAUSE`. To resume: delete it and run `python3 /home/keith/ai-projects/orchestrator/orchestrate.py run torch_hex_alphazero`.

| Milestone | Phase | Attempts | Review rounds | Escalations | Last ftest |
|---|---|---|---|---|---|
| M0 Project skeleton, config, storage helper | done | 1 | 1 | 0 | RESULT: M0 PASSED (100 passed, 2 skipped; node 1 passed) |
| M1 Hex rules · impl: junior · tests: junior | done | 1 | 2 | 0 | RESULT: M1 PASSED (161 passed, 2 skipped; node 1 passed) |
| M2 Canonical encoding and augmentation · im | done | 2 | 1 | 0 | RESULT: M2 PASSED (190 passed, 2 skipped; node 1 passed) |
| M3 Exact solver (≤ 4x4) · impl: junior · te | done | 1 | 2 | 0 | RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed) |
| M4a Rules fixtures (games, encode) · impl: j | done | 3 | 4 | 0 | RESULT: M4a PASSED (213 passed, 2 skipped; node 1 passed) |
| M4b JS rules port · impl: junior · tests: ju | done | 0 | 1 | 0 | RESULT: M4b PASSED (213 passed, 2 skipped; node 18 passed) |
| M5 Python MCTS and the search fixture · imp | write_test | 0 | 0 | 0 |  |
| M6 JS MCTS · impl: junior · tests: junior | implement | 0 | 0 | 0 |  |
| M7 Network · impl: junior · tests: junior | implement | 0 | 0 | 0 |  |
| M8 Self-play and shards (single box) · impl | implement | 0 | 0 | 0 |  |
| M9 Trainer with exactly-once ingest and res | implement | 0 | 0 | 0 |  |
| M10a Held-out solver positions and solver acc | implement | 0 | 0 | 0 |  |
| M10b Local launcher and benchmark script · im | implement | 0 | 0 | 0 |  |
| M10c Learning proof and throughput numbers ·  | implement | 0 | 0 | 0 |  |
| M11 ONNX export and parity · impl: claude ·  | implement | 0 | 0 | 0 |  |
| M12 Browser spike · impl: claude · tests: no | implement | 0 | 0 | 0 |  |
| M13a Farm hub and HTTP client (protocol) · im | implement | 0 | 0 | 0 |  |
| M13b Remote worker over the hub (retries and  | implement | 0 | 0 | 0 |  |
| M13c Farm launcher · impl: claude · tests: cl | implement | 0 | 0 | 0 |  |
| M13d Farm interrupt/restart proof · impl: kei | implement | 0 | 0 | 0 |  |
| M14 Arena and fixed baseline · impl: junior  | implement | 0 | 0 | 0 |  |
| M15 7x7 training runs · impl: keith · tests: | implement | 0 | 0 | 0 |  |
| M16 Board page (human vs human) · impl: clau | implement | 0 | 0 | 0 |  |
| M17 Search worker, lifecycle and first AI op | implement | 0 | 0 | 0 |  |
| M18 Heatmap, swap share and win estimate · i | implement | 0 | 0 | 0 |  |
| M19 Exhibit flow: self-play demo, Play Again | implement | 0 | 0 | 0 |  |
| M20 Level qualification script · impl: junio | implement | 0 | 0 | 0 |  |
| M20b Pick and qualify the shipped levels · im | implement | 0 | 0 | 0 |  |
| M21 Ship-ready 7x7 build · impl: junior · te | implement | 0 | 0 | 0 |  |
| M22 Deploy and live verification · impl: kei | implement | 0 | 0 | 0 |  |

## Events (newest first)
- 2026-12-10 22:58  PAUSED: M5: the test-writer and claude couldn't produce a valid test. Last problems: The test reviewer asked for changes (this list is final):
- **Blocking grading bug — per-edge accounting is still unchecked.** The new batch trace is compared against an independent oracle, but the per-edge assertions compare values inferred from that trace with the oracle’s values. They never obser. Needs you; resume with --retry.
- 2026-12-10 22:58  M5: test review: CHANGES
- 2026-12-10 22:57  M5: codex reviews the new test
- 2026-12-10 22:57  M5: test validation passed
- 2026-12-10 22:55  M5: test-writer (claude) attempt 2
- 2026-12-10 22:55  M5: test review: CHANGES
- 2026-12-10 22:54  M5: codex reviews the new test
- 2026-12-10 22:54  M5: test validation passed
- 2026-12-10 22:53  M5: test-writer (claude) attempt 1
- 2026-12-10 22:53  M5: test review: CHANGES
- 2026-12-10 22:52  M5: codex reviews the new test
- 2026-12-10 22:52  M5: the last review_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:52  run started (M5 to M5)
- 2026-12-10 22:46  stopped with Ctrl+C (run again to resume)
- 2026-12-10 22:46  M5: gemini reviews the new test (first pass)
- 2026-12-10 22:46  M5: the last write_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:46  M5: test validation passed
- 2026-12-10 22:46  M5: LANE: test_writer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:45  M5: test-writer (claude) attempt 1
- 2026-12-10 22:45  M5: the last review_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:45  M5: test review: CHANGES
- 2026-12-10 22:45  M5: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:44  M5: codex reviews the new test (final say)
- 2026-12-10 22:44  M5: gemini first pass recommends APPROVED
- 2026-12-10 22:44  M5: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:43  M5: gemini reviews the new test (first pass)
- 2026-12-10 22:43  M5: the last write_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:43  M5: test validation passed
- 2026-12-10 22:43  M5: LANE: test_writer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:41  M5: test-writer (claude) attempt 1
- 2026-12-10 22:41  M5: the last review_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:41  M5: test review: CHANGES
- 2026-12-10 22:41  M5: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:40  M5: codex reviews the new test (final say)
- 2026-12-10 22:40  M5: gemini first pass recommends APPROVED
- 2026-12-10 22:40  M5: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:39  M5: gemini reviews the new test (first pass)
- 2026-12-10 22:39  M5: the last write_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:39  M5: test validation passed
- 2026-12-10 22:39  M5: LANE: test_writer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:32  M5: test-writer (claude) attempt 1
- 2026-12-10 22:32  M5: the last review_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:32  M5: test review: CHANGES
- 2026-12-10 22:32  M5: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:30  M5: codex reviews the new test (final say)
- 2026-12-10 22:30  M5: gemini first pass recommends CHANGES
- 2026-12-10 22:30  M5: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:29  M5: gemini reviews the new test (first pass)
- 2026-12-10 22:29  M5: the last write_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:29  M5: test validation passed
- 2026-12-10 22:29  M5: LANE: test_writer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:23  M5: test-writer (claude) attempt 1
- 2026-12-10 22:23  M5: SPEC says claude writes this test
- 2026-12-10 22:23  M5: the test has no [M5] checks yet - the test-writer goes first
- 2026-12-10 22:23  run started (M5 to M5)
- 2026-12-10 22:22  M4b: _dev compacted for the next milestone: REVIEW + STATUS 51 KB -> 43 KB (history in _dev/archive/)
- 2026-12-10 22:22  M4b: VERDICT APPROVED
- 2026-12-10 22:20  M4b: codex first pass recommends CHANGES
- 2026-12-10 22:19  M4b: review round 1 by codex or gemini then claude
- 2026-12-10 22:19  M4b: the last implement step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:19  M4b: junior exited 0; orchestrator ftest -> RESULT: M4b PASSED (213 passed, 2 skipped; node 18 passed)
- 2026-12-10 22:11  M4b: junior attempt 1/3
- 2026-12-10 22:11  M4b: the last review_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:11  M4b: test approved - the implementer starts
- 2026-12-10 22:11  M4b: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:11  M4b: claude reviews the new test (final say)
- 2026-12-10 22:11  M4b: codex first pass recommends APPROVED
- 2026-12-10 22:11  M4b: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:10  M4b: codex reviews the new test (first pass)
- 2026-12-10 22:10  M4b: the last write_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:10  M4b: test validation passed
- 2026-12-10 22:10  M4b: LANE: test_writer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:07  M4b: test-writer (junior) attempt 1
- 2026-12-10 22:07  M4b: the last review_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:07  M4b: test review: CHANGES
- 2026-12-10 22:07  M4b: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:07  M4b: claude reviews the new test (final say)
- 2026-12-10 22:07  M4b: codex first pass recommends CHANGES
- 2026-12-10 22:07  M4b: LANE: test_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:06  M4b: codex reviews the new test (first pass)
