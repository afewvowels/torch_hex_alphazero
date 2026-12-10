# PIPELINE.md
Written by the orchestrator. Don't edit by hand.

**Mod:** torch_hex_alphazero  
**Status:** running  
**Updated:** 2026-12-10 22:20

To pause: `touch /home/user/projects/projects/torch_hex_alphazero/_dev/PAUSE`. To resume: delete it and run `python3 /home/keith/ai-projects/orchestrator/orchestrate.py run torch_hex_alphazero`.

| Milestone | Phase | Attempts | Review rounds | Escalations | Last ftest |
|---|---|---|---|---|---|
| M0 Project skeleton, config, storage helper | done | 1 | 1 | 0 | RESULT: M0 PASSED (100 passed, 2 skipped; node 1 passed) |
| M1 Hex rules · impl: junior · tests: junior | done | 1 | 2 | 0 | RESULT: M1 PASSED (161 passed, 2 skipped; node 1 passed) |
| M2 Canonical encoding and augmentation · im | done | 2 | 1 | 0 | RESULT: M2 PASSED (190 passed, 2 skipped; node 1 passed) |
| M3 Exact solver (≤ 4x4) · impl: junior · te | done | 1 | 2 | 0 | RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed) |
| M4a Rules fixtures (games, encode) · impl: j | done | 3 | 4 | 0 | RESULT: M4a PASSED (213 passed, 2 skipped; node 1 passed) |
| M4b JS rules port · impl: junior · tests: ju | review | 0 | 1 | 0 | RESULT: M4b PASSED (213 passed, 2 skipped; node 18 passed) |
| M5 Python MCTS and the search fixture · imp | implement | 0 | 0 | 0 |  |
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
- 2026-12-10 22:06  M4b: the last write_test step was interrupted - redoing it; it doesn't count as a new try (its work is kept)
- 2026-12-10 22:06  M4b: test validation passed
- 2026-12-10 22:06  M4b: LANE: test_writer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 22:00  M4b: test-writer (junior) attempt 1
- 2026-12-10 22:00  M4b: the test has no [M4b] checks yet - the test-writer goes first
- 2026-12-10 22:00  run started (M4b to M4b)
- 2026-12-10 21:59  M4a: _dev compacted for the next milestone: REVIEW + STATUS 55 KB -> 43 KB (history in _dev/archive/)
- 2026-12-10 21:59  M4a: VERDICT APPROVED
- 2026-12-10 21:58  M4a: codex first pass recommends APPROVED
- 2026-12-10 21:56  M4a: review round 4 by codex or gemini then claude
- 2026-12-10 21:56  M4a: junior exited 0; orchestrator ftest -> RESULT: M4a PASSED (213 passed, 2 skipped; node 1 passed)
- 2026-12-10 21:49  M4a: junior attempt 3/3 (fixing review items)
- 2026-12-10 21:49  run started (M4a to M4a)
- 2026-12-10 21:18  M4a: junior attempt 2/3 (fixing review items)
- 2026-12-10 21:18  M4a: VERDICT CHANGES
- 2026-12-10 21:18  M4a: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-10 21:15  M4a: codex first pass recommends CHANGES
- 2026-12-10 21:13  M4a: review round 3 by codex or gemini then claude
- 2026-12-10 21:13  run started (M4a to M4a)
- 2026-12-10 21:07  stopped with Ctrl+C (run again to resume)
- 2026-12-10 21:07  M4a: review round 2 by codex or gemini then claude
- 2026-12-10 21:07  run started (M4a to M4a)
- 2026-12-10 20:48  M4a: review round 1 by codex or gemini then claude
- 2026-12-10 20:48  M4a: junior exited 0; orchestrator ftest -> RESULT: M4a PASSED (209 passed, 2 skipped; node 1 passed)
- 2026-12-10 20:31  M4a: junior attempt 1/3
- 2026-12-10 20:31  run started (M4a to M4a)
- 2026-12-10 20:31  M3: _dev compacted for the next milestone: REVIEW + STATUS 276 KB -> 38 KB (history in _dev/archive/)
- 2026-12-10 20:31  M3: VERDICT APPROVED
- 2026-12-10 20:27  M3: codex first pass recommends CHANGES
- 2026-12-10 20:27  M3: the review didn't reach REVIEW.md - the orchestrator saved the reply there (check the reviewer's write permissions)
- 2026-12-10 20:25  M3: review round 2 by codex or gemini then claude
- 2026-12-10 20:25  run started (M3 to M3)
- 2026-12-10 19:48  M3: review round 1 by codex or gemini then claude
- 2026-12-10 19:48  M3: junior exited 0; orchestrator ftest -> RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed)
- 2026-12-10 19:38  M3: junior attempt 1/3
- 2026-12-10 19:38  run started (M3 to M3)
- 2026-12-10 19:37  M2: _dev compacted for the next milestone: REVIEW + STATUS 34 KB -> 28 KB (history in _dev/archive/)
- 2026-12-10 19:37  M2: VERDICT APPROVED
- 2026-12-10 19:37  M2: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-10 19:34  M2: codex first pass recommends CHANGES
- 2026-12-10 19:32  M2: review round 1 by codex or gemini then claude
- 2026-12-10 19:32  M2: claude exited 0; orchestrator ftest -> RESULT: M2 PASSED (190 passed, 2 skipped; node 1 passed)
- 2026-12-10 19:30  M2: claude attempt 2/3
- 2026-12-10 19:30  M2: claude exited 0; orchestrator ftest -> RESULT: M2 FAILED (1 failed, 189 passed, 2 skipped)
- 2026-12-10 19:26  M2: claude attempt 1/3
- 2026-12-10 19:26  run started (M2 to M2)
- 2026-12-10 19:25  M1: _dev compacted for the next milestone: REVIEW + STATUS 42 KB -> 22 KB (history in _dev/archive/)
- 2026-12-10 19:25  M1: VERDICT APPROVED
- 2026-12-10 19:25  M1: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-10 19:25  M1: LANE: reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 19:23  M1: codex first pass recommends CHANGES
- 2026-12-10 19:23  M1: LANE: pre_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 19:21  M1: review round 2 by codex or gemini then claude
- 2026-12-10 19:21  run started (M1 to M1)
- 2026-12-10 18:07  M1: codex first pass recommends CHANGES
- 2026-12-10 18:07  M1: LANE: pre_reviewer changed `_dev/BRIEF.md`, which isn't theirs to edit - restored it
- 2026-12-10 18:06  M1: review round 1 by codex or gemini then claude
