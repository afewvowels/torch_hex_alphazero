# PIPELINE.md
Written by the orchestrator. Don't edit by hand.

**Mod:** torch_hex_alphazero  
**Status:** running  
**Updated:** 2026-12-10 19:48

To pause: `touch /home/user/projects/projects/torch_hex_alphazero/_dev/PAUSE`. To resume: delete it and run `python3 /home/keith/ai-projects/orchestrator/orchestrate.py run torch_hex_alphazero`.

| Milestone | Phase | Attempts | Review rounds | Escalations | Last ftest |
|---|---|---|---|---|---|
| M0 Project skeleton, config, storage helper | done | 1 | 1 | 0 | RESULT: M0 PASSED (100 passed, 2 skipped; node 1 passed) |
| M1 Hex rules · impl: junior · tests: junior | done | 1 | 2 | 0 | RESULT: M1 PASSED (161 passed, 2 skipped; node 1 passed) |
| M2 Canonical encoding and augmentation · im | done | 2 | 1 | 0 | RESULT: M2 PASSED (190 passed, 2 skipped; node 1 passed) |
| M3 Exact solver (≤ 4x4) · impl: junior · te | review | 1 | 1 | 0 | RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed) |
| M4a Rules fixtures (games, encode) · impl: j | implement | 0 | 0 | 0 |  |
| M4b JS rules port · impl: junior · tests: ju | implement | 0 | 0 | 0 |  |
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
- 2026-12-10 18:06  M1: junior exited 0; orchestrator ftest -> RESULT: M1 PASSED (161 passed, 2 skipped; node 1 passed)
- 2026-12-10 17:57  M1: junior attempt 1/3
- 2026-12-10 17:56  run started (M1 to M1)
- 2026-12-10 17:00  M0: _dev compacted for the next milestone: REVIEW + STATUS 32 KB -> 32 KB (history in _dev/archive/)
- 2026-12-10 17:00  M0: VERDICT APPROVED
- 2026-12-10 16:59  M0: codex first pass recommends APPROVED
- 2026-12-10 16:58  M0: review round 1 by codex or gemini then claude
- 2026-12-10 16:58  M0: claude exited 0; orchestrator ftest -> RESULT: M0 PASSED (100 passed, 2 skipped; node 1 passed)
- 2026-12-10 16:57  M0: claude attempt 1/3
- 2026-12-10 16:57  run started (M0 to M0)
- 2026-12-10 16:57  M0: --retry: counters reset, starting again with the junior
- 2026-12-10 16:49  PAUSED: M0: still CHANGES after the junior's and codex's tries. Stopping for re-planning: the milestone may need splitting or a clearer spec/test plan. Resume with --retry.
- 2026-12-10 16:49  M0: VERDICT CHANGES
- 2026-12-10 16:49  M0: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-10 16:48  M0: codex first pass recommends CHANGES
- 2026-12-10 16:46  M0: review round 5 by codex or gemini then claude
- 2026-12-10 16:46  M0: codex exited 0; orchestrator ftest -> RESULT: M0 PASSED (# duration_ms 79.024559)
- 2026-12-10 16:45  M0: codex fixes review items (fix 1)
- 2026-12-10 16:45  M0: VERDICT CHANGES
- 2026-12-10 16:45  M0: kept 2 open first-pass item(s) in REVIEW.md
- 2026-12-10 16:44  M0: codex first pass recommends CHANGES
- 2026-12-10 16:43  M0: review round 4 by codex or gemini then claude
- 2026-12-10 16:43  M0: codex exited 0; orchestrator ftest -> RESULT: M0 PASSED (# duration_ms 79.269357)
- 2026-12-10 16:42  M0: escalating to codex
- 2026-12-10 16:42  M0: junior used 3 sessions without approval - escalating
- 2026-12-10 16:42  M0: VERDICT CHANGES
- 2026-12-10 16:42  M0: kept 2 open first-pass item(s) in REVIEW.md
- 2026-12-10 16:41  M0: codex first pass recommends CHANGES
- 2026-12-10 16:40  M0: review round 3 by codex or gemini then claude
- 2026-12-10 16:40  M0: claude exited 0; orchestrator ftest -> RESULT: M0 PASSED (# duration_ms 77.219724)
- 2026-12-10 16:39  M0: claude attempt 3/3 (fixing review items)
- 2026-12-10 16:39  M0: VERDICT CHANGES
- 2026-12-10 16:39  M0: kept 2 open first-pass item(s) in REVIEW.md
- 2026-12-10 16:38  M0: codex first pass recommends CHANGES
- 2026-12-10 16:37  M0: review round 2 by codex or gemini then claude
- 2026-12-10 16:37  M0: claude exited 0; orchestrator ftest -> RESULT: M0 PASSED (# duration_ms 78.372222)
- 2026-12-10 16:35  M0: claude attempt 2/3 (fixing review items)
- 2026-12-10 16:35  M0: VERDICT CHANGES
- 2026-12-10 16:35  M0: kept 1 open first-pass item(s) in REVIEW.md
- 2026-12-10 16:34  M0: codex first pass recommends CHANGES
- 2026-12-10 16:33  M0: review round 1 by codex or gemini then claude
- 2026-12-10 16:33  M0: claude exited 0; orchestrator ftest -> RESULT: M0 PASSED (# duration_ms 77.336223)
- 2026-12-10 16:31  M0: claude attempt 1/3
- 2026-12-10 16:31  run started (M0 to M0)
- 2026-12-10 16:31  M0: --retry: counters reset, starting again with the junior
- 2026-12-10 16:20  PAUSED: M0: codex used all its tries and ftest still fails (`RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)`). Stopping for re-planning: the milestone may need splitting or a clearer spec/test plan. Resume with --retry.
- 2026-12-10 16:20  M0: codex exited 0; orchestrator ftest -> RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
- 2026-12-10 16:19  M0: codex fixes review items (fix 1)
- 2026-12-10 16:19  M0: codex's work fails ftest - it gets another try
- 2026-12-10 16:19  M0: codex exited 0; orchestrator ftest -> RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
- 2026-12-10 16:18  M0: escalating to codex
- 2026-12-10 16:18  M0: junior used 3 attempts without a pass - escalating
- 2026-12-10 16:18  M0: claude exited 0; orchestrator ftest -> RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
- 2026-12-10 16:17  M0: claude attempt 3/3
- 2026-12-10 16:17  M0: claude exited 0; orchestrator ftest -> RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
