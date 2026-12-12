# Self-play benchmark

Appended by `scripts/bench_selfplay.py`; rates are games per hour per core (one single-threaded worker).

## 2026-12-12T12:43:18 · factorio-server-0 · Intel(R) N95

- config: `configs/hex7_short.toml` (run hex7_short, 7x7, 6 blocks x 64 channels, sims_selfplay 200, swap_mix 0.5)
- machine: factorio-server-0, CPU: Intel(R) N95, 4 logical CPUs, torch 2.15.0+cu132, untrained net, 1 torch thread

| leaf batch | games | positions | seconds | games/hour/core |
|---:|---:|---:|---:|---:|
| 1 | 4 | 145 | 80.22 | 179.5 |
| 8 | 4 | 155 | 37.15 | 387.6 |
| 16 | 4 | 137 | 29.96 | 480.7 |

## M10c: learning proof (hex4_tiny)

- Box: Beelink (Intel N95, 4 cores), CPU only. `run_local.py`, 3 workers, 60 min, default `configs/hex4_tiny.toml` (no tunings needed).
- Reached step 1920 (<games_ingested> games).
- `solver_accuracy` on `tests/fixtures/heldout_4.json` (same seed and architecture):

| net | sims=1 (policy only) | sims=32 |
|---|---|---|
| untrained (step 0) | 0.185 | 0.39 |
| trained (step 1920) | 0.795 | **0.915** |

Bar: ≥ 0.85 at sims=32 and ≥ +0.15 over untrained. **Met** (0.915, +0.525).

## M10c: hex5 smoke run

- `configs/hex5_smoke.toml`, 30 min, 3 workers: no errors.
- Loss went down: policy 3.19 → 2.70, value 1.08 → 0.24 (steps 1 → 480, 24 -> 120 games ingested over ~25 min of training).

## M10c: is the farm fast enough for a ≤1-day 7x7 run?

On the farm's CPU (Intel N95), 7x7 self-play at 200 sims runs at 180 / 388 / 481 games/hour/core for leaf_batch 1 / 8 / 16 (untrained net; trained games run longer, so budget 1.5–2× slower). At leaf_batch 16, even the Beelink's 3 worker cores alone make ~35k games/day, so the farm is comfortably fast enough for a ≤1-day short 7x7 run. No fix is needed in PROMISES.md.
