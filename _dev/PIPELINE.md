# PIPELINE.md
Written by the orchestrator. Don't edit by hand.

**Mod:** torch_hex_alphazero  
**Status:** paused: M13c: the test-writer and claude couldn't produce a valid test. Last problems: The test reviewer asked for changes (this list is final):
`_kill_groups` kills the tracked groups.
- **Status check:** finds the worker's line by name, checks yes/no as whole words outside the log text, and requires the worker's last log line.
- **Swapped run/worker decoy (`a-4`)** is added. The esc. Needs you; resume with --retry.  
**Updated:** 2026-12-12 17:45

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
| M10b Local launcher and benchmark script · im | done | 1 | 1 | 0 | RESULT: M10b PASSED (405 passed, 1 skipped; node 36 passed) |
| M10c Learning proof and throughput numbers ·  | implement | 0 | 0 | 0 |  |
| M11 ONNX export and parity · impl: claude ·  | done | 2 | 1 | 0 | RESULT: M11 PASSED (452 passed, 1 skipped, 12 warnings; node 36 passed) |
| M12 Browser spike · impl: claude · tests: no | implement | 0 | 0 | 0 |  |
| M13a Farm hub and HTTP client (protocol) · im | done | 2 | 2 | 0 | RESULT: M13a PASSED (484 passed, 1 skipped, 12 warnings; node 36 passed) |
| M13b Remote worker over the hub (retries and  | done | 1 | 1 | 0 | RESULT: M13b PASSED (505 passed, 1 skipped, 12 warnings; node 36 passed) |
| M13c Farm launcher · impl: claude · tests: cl | write_test | 0 | 0 | 0 |  |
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
| M45 Grader edit: run the M4a fixture test in | implement | 0 | 0 | 0 |  |

## Events (newest first)
- 2026-12-12 17:45  PAUSED: M13c: the test-writer and claude couldn't produce a valid test. Last problems: The test reviewer asked for changes (this list is final):
`_kill_groups` kills the tracked groups.
- **Status check:** finds the worker's line by name, checks yes/no as whole words outside the log text, and requires the worker's last log line.
- **Swapped run/worker decoy (`a-4`)** is added. The esc. Needs you; resume with --retry.
- 2026-12-12 17:45  M13c: test review: CHANGES
- 2026-12-12 17:45  M13c: claude reviews the new test (final say)
- 2026-12-12 17:45  M13c: codex first pass recommends CHANGES
- 2026-12-12 17:44  M13c: codex reviews the new test (first pass)
- 2026-12-12 17:44  M13c: test validation passed
- 2026-12-12 17:40  M13c: test-writer (claude) attempt 2
- 2026-12-12 17:40  M13c: test review: CHANGES
- 2026-12-12 17:39  M13c: claude reviews the new test (final say)
- 2026-12-12 17:39  M13c: codex first pass recommends CHANGES
- 2026-12-12 17:38  M13c: codex reviews the new test (first pass)
- 2026-12-12 17:38  M13c: test validation passed
- 2026-12-12 17:30  M13c: test-writer (claude) attempt 1
- 2026-12-12 17:30  M13c: SPEC says claude writes this test
- 2026-12-12 17:30  M13c: the test has no [M13c] checks yet - the test-writer goes first
- 2026-12-12 17:30  run started (M13c to M13c)
- 2026-12-12 17:29  M13b: _dev compacted for the next milestone: REVIEW + STATUS 22 KB -> 11 KB (history in _dev/archive/)
- 2026-12-12 17:29  M13b: VERDICT APPROVED
- 2026-12-12 17:20  M13b: codex first pass recommends CHANGES
- 2026-12-12 17:16  M13b: review round 1 by codex or gemini then claude
- 2026-12-12 17:16  M13b: codex exited 0; orchestrator ftest -> RESULT: M13b PASSED (505 passed, 1 skipped, 12 warnings; node 36 passed)
- 2026-12-12 17:05  M13b: codex attempt 1/3
- 2026-12-12 17:05  M13b: test approved - the implementer starts
- 2026-12-12 17:03  M13b: claude reviews the new test
- 2026-12-12 17:03  M13b: test validation passed
- 2026-12-12 16:59  M13b: test-writer (codex) attempt 1
- 2026-12-12 16:59  M13b: the test has no [M13b] checks yet - the test-writer goes first
- 2026-12-12 16:59  run started (M13b to M13b)
- 2026-12-12 16:58  M13a: _dev compacted for the next milestone: REVIEW + STATUS 32 KB -> 16 KB (history in _dev/archive/)
- 2026-12-12 16:58  M13a: VERDICT APPROVED
- 2026-12-12 16:50  M13a: codex first pass recommends CHANGES
- 2026-12-12 16:45  M13a: review round 2 by codex or gemini then claude
- 2026-12-12 16:45  M13a: codex exited 0; orchestrator ftest -> RESULT: M13a PASSED (484 passed, 1 skipped, 12 warnings; node 36 passed)
- 2026-12-12 16:36  M13a: codex attempt 2/3 (fixing review items)
- 2026-12-12 16:36  M13a: VERDICT CHANGES
- 2026-12-12 16:36  M13a: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-12 16:28  M13a: codex first pass recommends CHANGES
- 2026-12-12 16:24  M13a: review round 1 by codex or gemini then claude
- 2026-12-12 16:24  M13a: codex exited 0; orchestrator ftest -> RESULT: M13a PASSED (480 passed, 1 skipped, 12 warnings; node 36 passed)
- 2026-12-12 16:13  M13a: codex attempt 1/3
- 2026-12-12 16:13  M13a: test approved - the implementer starts
- 2026-12-12 16:11  M13a: claude reviews the new test
- 2026-12-12 16:11  M13a: test validation passed
- 2026-12-12 16:09  M13a: test-writer (codex) attempt 1
- 2026-12-12 16:09  M13a: the test has no [M13a] checks yet - the test-writer goes first
- 2026-12-12 16:09  run started (M13a to M13a)
- 2026-12-12 15:20  M11: _dev compacted for the next milestone: REVIEW + STATUS 31 KB -> 21 KB (history in _dev/archive/)
- 2026-12-12 15:20  M11: VERDICT APPROVED
- 2026-12-12 15:20  M11: kept 2 open first-pass item(s) in REVIEW.md
- 2026-12-12 15:12  M11: gemini first pass recommends APPROVED
- 2026-12-12 15:07  M11: codex (first pass) stopped before answering (exit -1)
- 2026-12-12 14:47  M11: review round 1 by codex or gemini then claude
- 2026-12-12 14:47  M11: claude exited 0; orchestrator ftest -> RESULT: M11 PASSED (452 passed, 1 skipped, 12 warnings; node 36 passed)
- 2026-12-12 14:37  M11: claude attempt 2/3
- 2026-12-12 14:37  M11: claude exited 0; orchestrator ftest -> RESULT: M11 FAILED (1 failed, 443 passed, 4 skipped, 2 warnings, 5 errors)
- 2026-12-12 13:49  M11: claude attempt 1/3
- 2026-12-12 13:49  M11: test approved - the implementer starts
- 2026-12-12 13:48  M11: claude reviews the new test
- 2026-12-12 13:48  M11: test validation passed
- 2026-12-12 13:43  M11: test-writer (codex) attempt 1
- 2026-12-12 13:42  M11: the test has no [M11] checks yet - the test-writer goes first
- 2026-12-12 13:42  run started (M11 to M11)
- 2026-12-12 13:42  new milestone(s) from SPEC.md: M45
- 2026-12-11 21:35  M10b: _dev compacted for the next milestone: REVIEW + STATUS 32 KB -> 14 KB (history in _dev/archive/)
- 2026-12-11 21:35  M10b: VERDICT APPROVED
- 2026-12-11 21:35  M10b: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-11 21:27  M10b: codex first pass recommends CHANGES
- 2026-12-11 21:23  M10b: review round 1 by codex or gemini then claude
- 2026-12-11 21:23  M10b: claude exited 0; orchestrator ftest -> RESULT: M10b PASSED (405 passed, 1 skipped; node 36 passed)
- 2026-12-11 21:07  M10b: claude attempt 1/3
- 2026-12-11 21:06  M10b: test approved - the implementer starts
- 2026-12-11 21:06  M10b: 2 test idea(s) from the review became promises for M10c's test-writer
- 2026-12-11 21:05  M10b: claude reviews the new test (final say)
- 2026-12-11 21:05  M10b: codex first pass recommends CHANGES
- 2026-12-11 21:04  M10b: codex reviews the new test (first pass)
- 2026-12-11 21:04  M10b: test validation passed
- 2026-12-11 21:04  M10b: LANE: test_writer changed `tests/milestones/test_M4a.py`, which isn't theirs to edit - restored it
- 2026-12-11 20:50  M10b: test-writer (claude) attempt 2
- 2026-12-11 20:50  M10b: SPEC says claude writes this test
- 2026-12-11 20:50  M10b: test review: CHANGES
