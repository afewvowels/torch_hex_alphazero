

_Reviews of finished milestones are in `_dev/archive/REVIEW-history.md`._

## Claude — 2026-12-11 — after M10b

What I read: `scripts/run_local.py`, `scripts/bench_selfplay.py`, the R79 change in `hexaz/train.py`, the R83 change in `scripts/make_heldout.py`, and `tests/test_run_local.py`. I checked them against SPEC M10b; there is no `_dev/DECISIONS.md`.

- `build_commands` matches the SPEC lists exactly.
- `supervise` follows steps 1–7 in order:
  - the exclusive lock comes first;
  - a live pid returns 2 with nothing touched;
  - a stale lock gets exactly one retry;
  - STOP is removed, then the trainer starts;
  - readiness waits for `latest.json`;
  - a spawn `OSError` counts as a child failure;
  - shutdown is STOP, then grace, then kill;
  - the lock is released in `finally`, after checking it still holds our pid.
- `start_new_session=True` is a good call. A terminal Ctrl-C reaches only the launcher, so an interrupt ends with clean child exits and return 0.
- `main()` puts the run in `runs/<cfg["run"]>`, which satisfies the trainer's basename check.
- `bench` pins torch to one thread, restores the old count in `finally`, and computes `games / seconds * 3600`.
- R79 is implemented correctly: the sampling RNG is seeded with `[seed, step]` once the resume step is known.
- R83 uses no randomness, so the committed fixtures are unchanged.

Codex's items: I agree with R92, which is already in PROMISES. I downgraded R86, R88 and R89 to nits, with my reasons added to each item. None of them happens when the project is used the way the SPEC describes. I added PROMISES lines for R86 and R89.

Test items (for me as test owner, not the implementer):
- R87: valid, but the check it asks for assumes a lock design the SPEC doesn't require. I added it to PROMISES next to R86, so the two get done together if the lock is ever hardened.
- R90: valid. The ratio check would pass a games-per-minute bug. The current code uses `3600.0`; I checked by reading it. Added to PROMISES.
- R91: correct. The `M10b (user, grader edit)` promise line is ticked, but `tests/milestones/test_M4a.py` still calls `_run_script(REPO)` and hasn't changed since 8f742ab. The tick is wrong. That edit belongs to the user/Claude test owner, not the implementer, so it doesn't block M10b. I added a new PROMISES line to keep it visible.

UNSURE answers:
- Games/hour/core as wall-clock time with one torch thread: correct. That is the rate of one single-threaded worker, which is the number M10c needs to size the farm.
- Worker torch threads and oversubscription: agreed, measure it in M10c (the R92 promise).
- Timer starting after readiness: fine. Reading `--minutes` as worker run time is the useful meaning.
- Returning 0 early when every child exits 0: fine. Real children only exit on STOP, and this avoids an endless wait.
- The 0.5 s re-read of an unreadable lock: fine. The same-pid threaded case needs it.
- R79 tick: fine. The code now matches the ticked line.

No new items. I ran the full test command: 405 passed, 1 skipped (206 s); node 36 pass, 0 fail.

Verdict: APPROVED.

Agreed first-pass items, still to do (the first pass itself is in `_dev/archive/REVIEW-history.md`):
- **R92 (nit, optional).** `scripts/run_local.py::_default_workers` and `_start` start CPU-count-based workers with each worker inheriting PyTorch's default CPU threading. On this four-CPU host the default is three workers, and PyTorch reports four intra-op threads per worker before the trainer is counted. Measure local worker scaling in M10c as flagged in STATUS. If oversubscription reduces throughput, bound the worker thread count and keep the trainer's policy independent.  _(from Codex's first pass)_ — DONE (M11): measured (3 workers on 4 cores: about 27 s with 1 thread each, more than 280 s with default threads); `python -m hexaz.selfplay` now runs CPU workers with `torch.set_num_threads(1)`, and the trainer is unchanged.

