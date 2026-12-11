# PIPELINE.md
Written by the orchestrator. Don't edit by hand.

**Mod:** torch_hex_alphazero  
**Status:** paused: M10b: the test-writer and claude couldn't produce a valid test. Last problems: The test reviewer asked for changes (this list is final):
, flag `== 0` and exactly one stop per child.
- **Bench numbers compared as numbers: done.** The parser handles grouped digits and exponents. Both rates are checked within 2% in stdout and in `BENCH.md`, and the machine-name and CPU-name chec. Needs you; resume with --retry.  
**Updated:** 2026-12-11 17:46

To pause: `touch /home/user/projects/projects/torch_hex_alphazero/_dev/PAUSE`. To resume: delete it and run `python3 /home/keith/ai-projects/orchestrator/orchestrate.py run torch_hex_alphazero`.

| Milestone | Phase | Attempts | Review rounds | Escalations | Last ftest |
|---|---|---|---|---|---|
| M0 Project skeleton, config, storage helper | done | 1 | 1 | 0 | RESULT: M0 PASSED (100 passed, 2 skipped; node 1 passed) |
| M1 Hex rules · impl: junior · tests: junior | done | 1 | 2 | 0 | RESULT: M1 PASSED (161 passed, 2 skipped; node 1 passed) |
| M2 Canonical encoding and augmentation · im | done | 2 | 1 | 0 | RESULT: M2 PASSED (190 passed, 2 skipped; node 1 passed) |
| M3 Exact solver (≤ 4x4) · impl: junior · te | done | 1 | 2 | 0 | RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed) |
| M4a Rules fixtures (games, encode) · impl: j | done | 3 | 4 | 0 | RESULT: M4a PASSED (213 passed, 2 skipped; node 1 passed) |
| M4b JS rules port · impl: junior · tests: ju | done | 0 | 1 | 0 | RESULT: M4b PASSED (213 passed, 2 skipped; node 18 passed) |
| M5 Python MCTS and the search fixture · imp | done | 2 | 1 | 0 | RESULT: M5 PASSED (238 passed, 1 skipped; node 18 passed) |
| M6 JS MCTS · impl: junior · tests: junior | done | 1 | 1 | 0 | RESULT: M6 PASSED (248 passed, 1 skipped; node 36 passed) |
| M7 Network · impl: junior · tests: junior | done | 1 | 1 | 0 | RESULT: M7 PASSED (272 passed, 1 skipped; node 36 passed) |
| M8 Self-play and shards (single box) · impl | done | 2 | 2 | 0 | RESULT: M8 PASSED (316 passed, 1 skipped; node 36 passed) |
| M9 Trainer with exactly-once ingest and res | done | 1 | 1 | 0 | RESULT: M9 PASSED (336 passed, 1 skipped; node 36 passed) |
| M10a Held-out solver positions and solver acc | done | 2 | 1 | 0 | RESULT: M10a PASSED (364 passed, 1 skipped; node 36 passed) |
| M10b Local launcher and benchmark script · im | write_test | 0 | 0 | 0 |  |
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
- 2026-12-11 17:46  PAUSED: M10b: the test-writer and claude couldn't produce a valid test. Last problems: The test reviewer asked for changes (this list is final):
, flag `== 0` and exactly one stop per child.
- **Bench numbers compared as numbers: done.** The parser handles grouped digits and exponents. Both rates are checked within 2% in stdout and in `BENCH.md`, and the machine-name and CPU-name chec. Needs you; resume with --retry.
- 2026-12-11 17:46  M10b: test review: CHANGES
- 2026-12-11 17:45  M10b: claude reviews the new test (final say)
- 2026-12-11 17:45  M10b: codex first pass recommends CHANGES
- 2026-12-11 17:44  M10b: codex reviews the new test (first pass)
- 2026-12-11 17:44  M10b: test validation passed
- 2026-12-11 17:43  M10b: test-writer (claude) attempt 3
- 2026-12-11 17:43  M10b: test review: CHANGES
- 2026-12-11 17:42  M10b: claude reviews the new test (final say)
- 2026-12-11 17:42  M10b: codex first pass recommends CHANGES
- 2026-12-11 17:41  M10b: codex reviews the new test (first pass)
- 2026-12-11 17:41  M10b: test validation passed
- 2026-12-11 17:38  M10b: test-writer (claude) attempt 2
- 2026-12-11 17:38  M10b: SPEC says claude writes this test
- 2026-12-11 17:38  M10b: test review: CHANGES
- 2026-12-11 17:37  M10b: claude reviews the new test (final say)
- 2026-12-11 17:37  M10b: codex first pass recommends CHANGES
- 2026-12-11 17:36  M10b: codex reviews the new test (first pass)
- 2026-12-11 17:36  M10b: its test was written but never approved - reviewing it before the build starts
- 2026-12-11 17:36  run started (M10b to M10b)
- 2026-12-11 17:36  M10b: --retry: counters reset, starting again with the junior
- 2026-12-11 16:24  PAUSED: M10b: the test-writer and claude couldn't produce a valid test. Last problems: The test reviewer asked for changes (this list is final):
ns 60 --allowedTools Read,Grep,Glob,Edit(_dev/REVIEW.md),Edit(//home/keith/ai-pro...

The test still needs changes before it can grade the implementer. Two of last round's items aren't done, and two checks can fail a correct launcher.

**What. Needs you; resume with --retry.
- 2026-12-11 16:24  M10b: test review: CHANGES
- 2026-12-11 16:23  M10b: claude reviews the new test (final say)
- 2026-12-11 16:23  M10b: codex first pass recommends CHANGES
- 2026-12-11 16:22  M10b: codex reviews the new test (first pass)
- 2026-12-11 16:22  M10b: test validation passed
- 2026-12-11 16:22  M10b: LANE: test_writer changed `tests/milestones/test_M4a.py`, which isn't theirs to edit - restored it
- 2026-12-11 16:19  M10b: test-writer (claude) attempt 2
- 2026-12-11 16:19  M10b: test review: CHANGES
- 2026-12-11 16:17  M10b: claude reviews the new test (final say)
- 2026-12-11 16:17  M10b: codex first pass recommends CHANGES
- 2026-12-11 16:16  M10b: codex reviews the new test (first pass)
- 2026-12-11 16:16  M10b: test validation passed
- 2026-12-11 16:11  M10b: test-writer (claude) attempt 1
- 2026-12-11 16:11  M10b: SPEC says claude writes this test
- 2026-12-11 16:11  M10b: the test has no [M10b] checks yet - the test-writer goes first
- 2026-12-11 16:11  run started (M10b to M10b)
- 2026-12-11 16:11  M10a: _dev compacted for the next milestone: REVIEW + STATUS 31 KB -> 21 KB (history in _dev/archive/)
- 2026-12-11 16:11  M10a: VERDICT APPROVED
- 2026-12-11 16:11  M10a: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-11 16:06  M10a: codex first pass recommends CHANGES
- 2026-12-11 16:04  M10a: review round 1 by codex or gemini then claude
- 2026-12-11 16:04  M10a: junior exited 0; orchestrator ftest -> RESULT: M10a PASSED (364 passed, 1 skipped; node 36 passed)
- 2026-12-11 16:02  M10a: LANE: junior changed `_dev/REVIEW.md`, which isn't theirs to edit - restored it
- 2026-12-11 15:26  M10a: junior attempt 2/3
- 2026-12-11 15:26  M10a: junior exited -1; orchestrator ftest -> RESULT: M10a FAILED ((orchestrator: the test command timed out))
- 2026-12-11 14:10  M10a: junior attempt 1/3
- 2026-12-11 14:10  M10a: test approved - the implementer starts
- 2026-12-11 14:10  M10a: 1 test idea(s) from the review became promises for M10b's test-writer
- 2026-12-11 14:10  M10a: claude reviews the new test (final say)
- 2026-12-11 14:10  M10a: codex first pass recommends APPROVED
- 2026-12-11 14:09  M10a: codex reviews the new test (first pass)
- 2026-12-11 14:09  M10a: test validation passed
- 2026-12-11 13:51  M10a: test-writer (junior) attempt 2
- 2026-12-11 13:51  M10a: test review: CHANGES
- 2026-12-11 13:50  M10a: claude reviews the new test (final say)
- 2026-12-11 13:50  M10a: codex first pass recommends CHANGES
- 2026-12-11 13:49  M10a: codex reviews the new test (first pass)
- 2026-12-11 13:49  M10a: test validation passed
- 2026-12-11 13:31  M10a: test-writer (junior) attempt 1
- 2026-12-11 13:31  M10a: the test has no [M10a] checks yet - the test-writer goes first
- 2026-12-11 13:31  run started (M10a to M10a)
- 2026-12-11 13:30  M9: _dev compacted for the next milestone: REVIEW + STATUS 36 KB -> 12 KB (history in _dev/archive/)
- 2026-12-11 13:30  M9: VERDICT APPROVED
- 2026-12-11 13:30  M9: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-11 13:26  M9: codex first pass recommends CHANGES
- 2026-12-11 13:23  M9: review round 1 by codex or gemini then claude
- 2026-12-11 13:23  M9: codex exited 0; orchestrator ftest -> RESULT: M9 PASSED (336 passed, 1 skipped; node 36 passed)
- 2026-12-11 13:22  M9: LANE: junior changed `/home/keith/ai-projects/projects/torch_hex_alphazero/tests/milestones/test_M4a.py` - restored it (tests and WORKFLOW are read only)
- 2026-12-11 13:17  M9: codex attempt 1/3
- 2026-12-11 13:16  M9: test approved - the implementer starts
- 2026-12-11 13:14  M9: claude reviews the new test
- 2026-12-11 13:14  M9: test validation passed
- 2026-12-11 13:09  M9: test-writer (codex) attempt 1
- 2026-12-11 13:09  M9: SPEC says codex writes this test
- 2026-12-11 13:09  M9: the test has no [M9] checks yet - the test-writer goes first
- 2026-12-11 13:09  run started (M9 to M9)
- 2026-12-11 13:08  M8: _dev compacted for the next milestone: REVIEW + STATUS 90 KB -> 27 KB (history in _dev/archive/)
- 2026-12-11 13:08  M8: VERDICT APPROVED
