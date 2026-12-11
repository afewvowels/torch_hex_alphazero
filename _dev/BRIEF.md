# BRIEF for M5
Written by the orchestrator from SPEC.md for this milestone: the shared rules, then M5's own section. The full SPEC (every milestone) is _dev/SPEC.md; you shouldn't need it.


The plan. Follows `_dev/OUTLINE.md` (approved, with the user's answers from `_dev/OUTLINE-NOTES.md` folded in). `_dev/DECISIONS.md` overrides this file.

> **Not a Factorio mod.** This is a Python/PyTorch training project plus a static JS web page. `ftest.py` and `api.py` don't apply. The referee is `scripts/referee.sh M<n>` (pytest + `node --test`), built in M0. Wherever WORKFLOW.md says "ftest", read "referee".

## 1. Goal

An AlphaZero-style Hex player, shown as an exhibit in the AI Playground on keithbsmith.com. When the page opens, the AI plays itself, with a heatmap of the moves it's considering and its win estimate. A **Play Against AI** button starts a game against the easiest level (Beginner). Each win offers the next level up, and a difficulty picker lets visitors jump ahead. The four levels are four snapshots of one network, trained by self-play on the home mini PC farm (CPU self-play workers, one GPU trainer). Everything runs in the browser (onnxruntime-web, WASM), with no server.

**In scope**
- Hex rules in pure Python (board sizes 2–13, optional swap rule with the piece-swap convention), mirrored exactly in JS and checked by shared fixtures.
- An exact solver for boards up to 4x4, used as ground truth.
- PUCT MCTS, a small residual policy/value net, self-play, and a trainer, first on one box and then on the farm, using python_ctf_league's pattern (an HTTP hub plus an SSH launcher).
- An arena with a fixed baseline, short 7x7 training runs (≤ about 1 day of farm time each), and 4 difficulty levels chosen by benchmark.
- ONNX export with parity checks, a browser spike before the farm is scaled, and the static web page, deployed from the repo via Vercel.

**Non-goals**
- Any server, accounts, leaderboards, multiplayer, or storing visitors' games.
- Training 9x9 or 11x11. The code stays size-agnostic, and the spike measures 9x9/11x11 browser cost, but training them is a follow-up.
- A shared library with Tilt Four or python_ctf_league. Code is copied and adapted now; extraction comes later.
- Human playtests. Strength is judged only by arena benchmarks.
- State-of-the-art strength, native/C++ speedups (unless the M10c measurements demand them), cloud/Kubernetes, mobile apps, training in the browser, and user-uploaded models.

## 2. Fixed names

Everything below is fixed. Don't rename it, and don't add parallel versions of it. If a milestone needs a name that isn't here, it uses the closest pattern here and lists the new name in STATUS.md.

### 2.1 Environment and referee
- Python ≥ 3.11 (`tomllib`), with packages in `requirements.txt`: `torch`, `numpy`, `onnx`, `onnxruntime`, `pytest`. **Setup (the only documented one):** `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e .`. The editable install is what puts `hexaz` on the path for `scripts/*.py` and subprocesses; nothing may rely on the cwd or on `sys.path` hacks.
- Node ≥ 20, no npm dependencies for tests. `web/package.json` = `{"private": true, "type": "module"}`.
- `pyproject.toml`: `[build-system]` setuptools, `[project] name = "hexaz"`, `[tool.setuptools] packages = ["hexaz"]`, plus the pytest config `markers = ["slow: long-running, excluded from the referee"]` and `testpaths = ["tests"]`.
- **Interpreter rule:** the referee uses `.venv/bin/python` if it exists, else `python3`, for pytest. Anything a test starts as a Python subprocess uses `sys.executable` (never a bare `python`).
- **Referee:** `scripts/referee.sh M<n>` runs `<interpreter> -m pytest -q -m "not slow" tests/`, then `node --test web/test/*.test.js` (if any match). It prints `RESULT: PASS` or `RESULT: FAIL (<pytest|node|missing test>)` as its **last line**, and exits 0 or 1. Given `M<n>`, it also fails with `missing test` unless `tests/milestones/test_M<n>.py` or `web/test/M<n>.test.js` exists, except for milestones tagged `tests: none` (the script keeps that list in a `NO_TEST_MILESTONES` variable: `M10c M12 M15 M20b M22`). It finds the repo root from its own location (`dirname "$0"/..`), so a copy of the script inside a fake repo tree tests that tree.
- **Milestone tests:** `tests/milestones/test_M<n>.py` (Python) and `web/test/M<n>.test.js` (JS), written by the test-writer. They are read-only for implementers. Ordinary unit tests go in `tests/test_<module>.py` and `web/test/<module>.test.js`.
- Git-ignored: `.venv/`, `runs/`, `farm.ini`, `__pycache__/`, `.tmp_*`. Everything in `web/` is committed (including the M12 `*_dev.onnx` models, so a preview deploy can serve them).

### 2.2 Python package `hexaz/`
| File | Public names |
|---|---|
| `hexaz/__init__.py` | `__version__ = "0.1.0"` |
| `hexaz/config.py` | `DEFAULTS`, `RUN_NAME_RE = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"`, `validate_config(d) -> dict`, `load_config(path) -> dict`, `save_config(cfg, path)` |
| `hexaz/runio.py` | `atomic_write_bytes(path, data)`, `atomic_write_json(path, obj)`, `publish_no_replace(path, data) -> "created" \| "same" \| "conflict"`, `read_json(path, default=None)`, `sha256_file(path) -> str`, `ckpt_name(step) -> str`, `RunPaths` (dataclass), `run_paths(run_dir) -> RunPaths`, `is_tmp(name) -> bool` |
| `hexaz/game.py` | `BLACK = 1`, `WHITE = -1`, `EMPTY = 0`, `NEIGHBOR_OFFSETS`, `swap_action(n)`, `HexState`, `rot180_action(n, a)`, `augment_rot180(planes, pi, mask)` |
| `hexaz/solver.py` | `solve(state) -> bool`, `winning_moves(state) -> list[int]` |
| `hexaz/mcts.py` | `MCTS`, `SearchResult`, `select_action(visits, temperature, rng) -> int`, `NetEvaluator`, `StubEvaluator`, `UniformEvaluator` |
| `hexaz/model.py` | `HexNet`, `make_net(cfg) -> HexNet`, `save_checkpoint(path, net, optimizer, step, cfg, *, ledger=None)`, `load_net(path, device="cpu") -> (HexNet, dict)` |
| `hexaz/selfplay.py` | `play_game(evaluator, n, swap_rule, cfg, rng) -> (samples, record)`, `visits_to_canonical_pi(state, visits) -> np.ndarray`, `write_shard(out_dir, worker, samples_list, meta) -> (shard_id, path)`, `read_shard(path) -> (arrays, meta)`, `new_shard_id(worker) -> str`, `worker_main(...)`, CLI `python -m hexaz.selfplay` |
| `hexaz/train.py` | `ReplayBuffer`, `Trainer`, `policy_value_loss(...)`, CLI `python -m hexaz.train` |
| `hexaz/farm.py` | `ChecksumError`, `HubError` (retriable), `HubRejected` (permanent), `ShardConflict`, `HubForbidden` (403, always fatal), `LocalTransport`, `HubClient`, `serve_hub(run_dir, host, port, token)`, CLI `python -m hexaz.farm hub ...` |
| `hexaz/arena.py` | `RolloutEvaluator`, `rollout_value(state, rng) -> float`, `Player`, `play_match_game(...)`, `make_openings(n, count, seed)`, `run_match(...)`, `append_result(run_dir, result)`, `load_heldout(path)`, `solver_accuracy(evaluator, positions, n, sims) -> float`, `make_player(spec, run_dir, n)`, `BASELINE_SIMS = 200`, CLI `python -m hexaz.arena` |
| `hexaz/export.py` | `export_onnx(net, n, out_path)`, `parity_check(net, onnx_path, n, count=50, seed=0) -> float`, `write_manifest(out_dir, sizes, ort_version)`, `export_dev(n, seed, out_onnx, fixture_json)`, CLI `python -m hexaz.export` |

Scripts: `scripts/referee.sh`, `scripts/make_fixtures.py`, `scripts/make_heldout.py`, `scripts/run_local.py`, `scripts/bench_selfplay.py`, `scripts/farmctl.py`, `scripts/pick_levels.py`. Each Python script keeps its logic in importable functions and has `if __name__ == "__main__": main()`. Farm config: `farm.example.ini` (committed) and `farm.ini` (ignored).

### 2.3 Rules contract (Python is the reference; JS matches it exactly)
- Board `board[r][c]`, with `r` = row from the top and `c` = column from the left. Python uses `np.int8` shape `(n, n)`. Cell action `a = r*n + c`. `SWAP = n*n`. Policy/mask vectors have length `n*n + 1`, with `SWAP` last.
- Neighbours of `(r, c)`: offsets `(-1,0), (-1,1), (0,-1), (0,1), (1,-1), (1,0)` (`NEIGHBOR_OFFSETS`, in this order). So `(0,0)` and `(n-1,n-1)` are the acute corners.
- `BLACK = 1` moves first and connects row 0 to row n-1. `WHITE = -1` connects column 0 to column n-1. `EMPTY = 0`.
- **Swap (piece-swap):** legal only when `swap_rule` is on and exactly one move has been played (White's first turn). Black's stone at `(r, c)` is removed and a White stone is placed at `(c, r)` (the same cell if `r == c`). Then **Black** is to move. `moves` records `SWAP`.
- **Canonical view** (what the net sees): for Black to move, it's the real board. For White to move, it's the transpose (`canon[r][c] = board[c][r]`) with the roles of the colours swapped, so the side to move always connects top↔bottom. `to_canonical_action` and `from_canonical_action` are both `(r,c) -> (c,r)` for White and the identity for Black. `SWAP -> SWAP` always.
- **Encode:** `float32 [4, n, n]`. Plane 0 = side to move's stones, plane 1 = opponent's stones (both canonical), plane 2 = all 1 if `swap_rule` else all 0, plane 3 = all 1 if swap is available now else all 0.
- **Legal mask:** canonical order, length `n*n+1`, empty cells plus `SWAP` iff available. All zeros when terminal.
- **Rotation (augmentation):** `(r,c) -> (n-1-r, n-1-c)`, i.e. cell action `a -> n*n-1-a`. `SWAP` is unchanged.
- **Values:** the net's `value` is from the side to move's perspective, in [-1, 1]. `terminal_value()` is `-1.0` when the game is over (the side to move has lost), else `None`. MCTS backup negates at every ply, swap included.

### 2.4 Config keys (`configs/<run>.toml`; `DEFAULTS` in `hexaz/config.py`)
| Key | Default | Meaning |
|---|---|---|
| `run` | file stem | run name (= `runs/<run>/`) |
| `board_size` | 7 | n |
| `swap_mix` | 0.5 | fraction of self-play games with the swap rule on |
| `blocks` | 6 | residual blocks |
| `channels` | 64 | trunk channels |
| `sims_selfplay` | 200 | MCTS simulations per self-play move |
| `c_puct` | 1.5 | PUCT constant |
| `dirichlet_alpha` | 0.3 | root noise |
| `dirichlet_frac` | 0.25 | root noise weight |
| `leaf_batch` | 8 | leaves per evaluator call in self-play |
| `temp_moves` | 8 | plies sampled at temperature 1, then argmax |
| `games_per_shard` | 8 | games per shard file |
| `batch_size` | 256 | training batch |
| `lr` | 0.001 | Adam learning rate |
| `weight_decay` | 0.0001 | Adam weight decay |
| `window_games` | 5000 | replay window, in games |
| `min_buffer_games` | 50 | no training below this |
| `steps_per_game` | 4 | trainer never runs more than `steps_per_game × games ingested` steps |
| `ckpt_every` | 500 | steps between checkpoints |
| `seed` | 0 | trainer init seed |

**Validation (`validate_config(d)`, the only place these rules live; every failure is a `ValueError` naming the key):** unknown key; `run` a `str` matching `RUN_NAME_RE`; ints (`bool` is not an int): `2 <= board_size <= 13`, `blocks >= 1`, `channels >= 1`, `sims_selfplay >= 1`, `leaf_batch >= 1`, `temp_moves >= 0`, `games_per_shard >= 1`, `batch_size >= 1`, `window_games >= 1`, `min_buffer_games >= 1`, `steps_per_game >= 1`, `ckpt_every >= 1`, `seed >= 0`; finite floats (an int is accepted and stored as float): `0 <= swap_mix <= 1`, `c_puct > 0`, `dirichlet_alpha > 0`, `0 <= dirichlet_frac <= 1`, `lr > 0`, `weight_decay >= 0`; cross-field: `min_buffer_games <= window_games`. It fills missing keys from `DEFAULTS` except `run`, which has no default inside `validate_config` (missing `run` → `ValueError`). `load_config(path)` = read TOML, set `run` to the file stem **only if absent**, then `validate_config`. So the stem is resolved exactly once, when a source config is loaded; `--init` saves that resolved `run` into `runs/<run>/config.toml`, and every later load reads it from there. **Run identity:** the trainer, local workers and hub refuse (exit non-zero / `ValueError`) a run dir whose basename differs from `config.toml`'s `run`. Committed configs: `configs/hex4_tiny.toml` (board_size 4, blocks 2, channels 32, sims_selfplay 64, swap_mix 0.0, batch_size 128, window_games 2000, ckpt_every 200, min_buffer_games 20), `configs/hex5_smoke.toml` (same as hex4_tiny but board_size 5, swap_mix 0.5) and `configs/hex7_short.toml` (the defaults).

### 2.5 Run directory (storage layout)
```
runs/<run>/
  config.toml
  token.txt                      hub token (farm only)
  latest.json                    {"step": int, "file": "ckpt_0001500.pt", "sha256": hex, "board_size": n}   (THE commit point)
  ingested.json                  read-only mirror of the committed ledger, for humans; never read on resume
  train_log.csv                  step,policy_loss,value_loss,games_ingested,unix_time
  STOP                           if present: trainer saves and exits; local workers exit
  run_local.lock                 {"pid": int} while scripts/run_local.py supervises this run
  logs/                          subprocess logs from run_local.py
  ckpt/ckpt_<step:07d>.pt        never overwritten once committed
  games/<shard_id>.npz           shard_id = <worker>_<uuid4 hex, 32 chars>
  workers/<worker>/outbox/       shards waiting to be pushed (local workers); outbox/rejected/ for permanent failures
  arena/results.json             list of match result dicts
```
- **Atomic writes:** `runio.atomic_write_*` writes `.tmp_<basename>.<uuid4hex>` in the same directory, `fsync`s it, then `os.replace`s it. Every directory scan ignores names where `is_tmp(name)` is true (they start with `.tmp_`). Callers use them through the module (`from hexaz import runio; runio.atomic_write_bytes(...)`), never `from hexaz.runio import ...`, so tests can inject failures by patching `hexaz.runio`.
- **No-replace publication (shards):** `publish_no_replace(path, data)` writes a tmp file as above, then `os.link(tmp, path)` (atomic, fails if `path` exists), then removes the tmp. If `path` already exists it compares sha256: equal → `"same"`, different → `"conflict"`; nothing is replaced in either case. Two concurrent publishers of one id therefore produce one file and one `"created"`.
- **Checkpoint file names:** `latest.json.file` is always a basename. Local path = `ckpt/<file>`; hub URL = `GET /ckpt/<file>`; worker cache path = `<cache>/ckpt/<file>`.
- **Checkpoint `.pt`:** `{"model": state_dict, "optimizer": state_dict, "step": int, "config": dict, "board_size": int, "ledger": {"shards": [ids in ingest order], "rejected": [ids], "games_ingested": int}}`. The ledger travels inside the immutable checkpoint, so model, optimizer and ledger can never disagree.
- **Commit protocol (trainer `save()`):** (1) write `ckpt/ckpt_<step>.pt` atomically; (2) write `latest.json` atomically — **this is the commit**; (3) write the `ingested.json` mirror; (4) rewrite nothing else. `save()` is a no-op when `step` equals the committed step (so STOP right after a save, or at step 0 after the fresh publication, writes nothing).
- **Resume (trainer start):** if `latest.json` is missing, every `ckpt/*.pt` is an orphan: delete them and start fresh. Otherwise verify the sha256, load model/optimizer/step/ledger from that checkpoint, delete orphan checkpoints whose step is greater than the committed step, rewrite `train_log.csv` keeping only rows with `step <= committed step` (atomic), rewrite the mirror, and rebuild the replay buffer: walk `ledger.shards` from newest to oldest, collecting shards until the collected games reach `window_games`, then `add_shard` them **oldest to newest** (same order as live ingestion). A ledger shard missing from `games/` is a `RuntimeError`.
- **Ingest order:** new shard files sorted by `(mtime, shard_id)`.
- **Shard `.npz`:** arrays `planes` (`uint8 [T,4,n,n]`), `pi` (`float32 [T,n*n+1]`, canonical), `mask` (`uint8 [T,n*n+1]`, canonical), `z` (`float32 [T]`), and `meta` (0-d str array holding JSON: `shard_id, run, worker, board_size, swap_mix, ckpt_steps (list, one per game), n_games, n_positions, created`). `read_shard` returns `planes` as float32 and `mask` as bool.
- **Remote worker layout** (on each farm host; `<home>` = `~/hexaz-farm`): `<home>/repo/` (deployed code + venv), `<home>/<run>/token.txt`, `<home>/<run>/STOP` (stops only this run's workers on this host), and per worker `<home>/<run>/<worker>/{outbox/, cache/ckpt/, worker.pid, worker.log}`. The remote worker gets its config from the hub (`GET /config`), never from a local file.

### 2.6 Web (`web/`)
| File | Contents |
|---|---|
| `web/index.html` | page shell; loads `ui.js` as a module |
| `web/style.css` | styles; colours as CSS variables `--black-stone`, `--white-stone`, `--black-edge`, `--white-edge`, `--heat` |
| `web/hex.js` | `BLACK, WHITE, EMPTY, NEIGHBOR_OFFSETS, swapAction(n), rot180Action(n,a)`, class `HexState` (`constructor(n, swapRule=false)`, `static fromMoves(n, swapRule, moves)`, fields `n, swapRule, board (Int8Array n*n), toMove, moves, winner`, methods `legalActions(), swapAvailable(), play(a), isTerminal(), terminalValue(), encode() -> Float32Array(4*n*n), legalMask() -> Uint8Array(n*n+1), toCanonicalAction(a), fromCanonicalAction(a), decodePolicy(canonicalArray)`) |
| `web/mcts.js` | class `MCTS` (`constructor(evaluate, {cPuct=1.5})`, `async search(state, sims, {onProgress, shouldStop, progressEvery=16, yieldEvery=16}) -> {visits: Float64Array, q, stopped}`), `selectAction(visits, temperature, rng)`, `stubEvaluate(state)`, `mulberry32(seed)` |
| `web/worker.js` | module Web Worker; `createWorkerHandler(deps)`; protocol below |
| `web/search_client.js` | class `SearchClient` (main-thread side of the protocol) |
| `web/controller.js` | `createController(deps)`: the DOM-free exhibit logic (M19); `deps = {client, manifest, setTimeout, clearTimeout, render}` |
| `web/ui.js` | `init(root)` plus pure exported helpers (named per milestone); no DOM access at import time |
| `web/vendor/ort/` | `VERSION` (exact version string) and `<VERSION>/` holding the pinned onnxruntime-web files (versioned path, so they can be cached forever) |
| `web/models/` | `manifest.json`; dev models `hex<N>_dev.onnx`; shipped models `hex<N>_<level>_<sha8>.onnx` (`sha8` = first 8 hex chars of the file's sha256, so a new release gets a new URL) |
| `web/spike/index.html`, `web/spike/spike.js`, `web/spike/fixture_<N>.json` | the M12 throwaway spike page and its parity fixtures (from `export_dev`); removed in M21 together with the `infer` request and the `*_dev.onnx` models |
| `web/test/` | node tests |

- **Worker protocol.** Every request carries a client-assigned integer id, unique per `SearchClient` (one counter for loads and searches), and every reply echoes it.
  - Main → worker: `{type:"load", id, modelUrl, n}`, `{type:"search", id, gameId, ply, n, swapRule, moves, sims, temperature, seed}`, `{type:"cancel", id}` (`id` = the search to cancel).
  - Worker → main: `{type:"loaded", id, n, ms}`, `{type:"progress", id, gameId, ply, visits, q, sims}`, `{type:"result", id, gameId, ply, action, visits, q, sims, ms, stopped}`, `{type:"error", id, message}` (`id` = the request that failed, or `null` for a failure not tied to one request).
  - `visits` is a plain array in real action order, length `n*n+1`. `q` is the root Q from the perspective of the side to move at the root.
  - **Worker rules:** it remembers the id of the newest `load` received. When a session finishes loading and its id is not the newest, the worker disposes it (`session.release()`) and posts `error` with message `"superseded"` for that id; only the newest load becomes the current session (with its `n`). A new `search` stops any running search (that one posts `result` with `stopped: true`). A search with no current session posts `error` `"no model"`; a search whose `n` differs from the current session's `n` posts `error` `"size mismatch"`. The search awaits a macrotask (`setTimeout(0)`) every `yieldEvery` sims, so `cancel`/`search`/`load` messages are delivered within a bounded number of visits.
  - **Session ownership:** each search captures the current session object when it starts and uses only that one for every `run()`. A session has a count of in-flight `run()` calls. When a new session replaces it (a newer load finishes), the worker (1) stops any running search on the old session (it posts `result` with `stopped: true`, so its client promise resolves `null`), (2) marks the old session retired, and (3) calls `release()` only once its in-flight count is 0 — immediately if idle, otherwise right after the in-flight `run()` settles. A stopped search posts no `progress` after its `stopped` result.
  - **Client rules (`SearchClient`):** `load()` resolves `{n, ms}` on its own `loaded`, rejects on its own `error`, and resolves `null` if a newer `load` was issued first. `search()` resolves the result on its own `result` (only if `stopped` is false), rejects on its own `error`, resolves `null` when superseded by a newer `search` or by `cancel()`. Messages whose `id` is not a pending request are dropped. A worker `error` event or an `error` reply with `id: null` rejects every pending promise.
- **Manifest:** `{"ort_version": "<VERSION>", "sizes": {"7": [{"level", "name", "file", "sims", "temperature", "swap_modes", "eval"}]}}`. Level ids, in order, are `beginner`, `casual`, `strong`, `max`, with names `Beginner`, `Casual`, `Strong`, `Max`. `swap_modes` ⊆ `["off", "on"]` and is identical for every level of a size; it drives the swap toggle (shown only if both modes), the default (`"off"` for 7x7 if allowed, `"on"` for 9x9+ if allowed, else the only mode) and the demo. `eval` is the arena summary for that level. A dev manifest may also use the level id `dev` (M12) or all four ids pointing at a dev model (M19), with `eval: {}`. `manifest.json` is always written last, after every model it names exists and passed parity.
- All URLs in web files are relative (the page must work under any subpath).

### 2.7 Docs written by milestones
`docs/BENCH.md` (M10c), `docs/SPIKE.md` (M12), `docs/FARM.md` (M13c, M13d), `docs/TRAINING.md` (M15), `docs/LEVELS.md` and `docs/levels_report.json` (M20b), `docs/DEPLOY.md` (M21, M22). `configs/levels_hex7.toml` (M20b).

## 3. Milestones

All milestones:
- M0: Project skeleton, config, storage helpers, referee · impl: claude · tests: junior (done)
- M1: Hex rules · impl: junior · tests: junior (done)
- M2: Canonical encoding and augmentation · impl: claude · tests: claude (done)
- M3: Exact solver (done)
- M4a: Rules fixtures (done)
- M4b: JS rules port · impl: junior · tests: junior (done)
- M5: Python MCTS and the search fixture · impl: claude · tests: claude (this one)
- M6: JS MCTS · impl: junior · tests: junior (later)
- M7: Network · impl: junior · tests: junior (later)
- M8: Self-play and shards (later)
- M9: Trainer with exactly-once ingest and resume · impl: codex · tests: codex (later)
- M10a: Held-out solver positions and solver accuracy · impl: junior · tests: junior (later)
- M10b: Local launcher and benchmark script · impl: claude · tests: claude (later)
- M10c: Learning proof and throughput numbers · impl: keith · tests: none (later)
- M11: ONNX export and parity · impl: claude · tests: junior (later)
- M12: Browser spike · impl: claude · tests: none (later)
- M13a: Farm hub and HTTP client (later)
- M13b: Remote worker over the hub (later)
- M13c: Farm launcher · impl: claude · tests: claude (later)
- M13d: Farm interrupt/restart proof · impl: keith · tests: claude (later)
- M14: Arena and fixed baseline · impl: junior · tests: junior (later)
- M15: 7x7 training runs · impl: keith · tests: none (later)
- M16: Board page (later)
- M17: Search worker, lifecycle and first AI opponent · impl: codex · tests: claude (later)
- M18: Heatmap, swap share and win estimate · impl: junior · tests: junior (later)
- M19: Exhibit flow: self-play demo, Play Against AI, levels · impl: claude · tests: claude (later)
- M20: Level qualification script · impl: junior · tests: junior (later)
- M20b: Pick and qualify the shipped levels · impl: keith · tests: none (later)
- M21: Ship-ready 7x7 build · impl: junior · tests: junior (later)
- M22: Deploy and live verification · impl: keith · tests: none (later)

### M5: Python MCTS and the search fixture · impl: claude · tests: claude
- Build: `hexaz/mcts.py`.
  - Evaluator interface: `evaluate(states: list[HexState]) -> (priors np.float64 [B, n*n+1] in **real** order, masked and normalised; values np.float64 [B] from each state's side to move)`.
  - `StubEvaluator` (deterministic, mirrored in JS): weights `w[a] = 1 + ((a*7 + len(moves)) % 5)` over legal actions, priors `w / sum(w)`; value `((sum((i+1)*m for i, m in enumerate(moves)) % 9) - 4) / 4`. `UniformEvaluator`: uniform priors, value 0. `NetEvaluator(net, device="cpu")`: stacks `encode()` into one batch, runs the net in `torch.no_grad()`, sets illegal canonical logits to `-inf`, softmaxes, and maps to real order with `decode_policy`.
  - `MCTS(evaluator, c_puct=1.5, dirichlet_alpha=0.3, dirichlet_frac=0.25, leaf_batch=1)`; `search(state, sims, add_noise=False, rng=None) -> SearchResult(visits, q, priors)`. Rules, all exact (JS copies them):
    - The root is expanded with one evaluator call that isn't counted as a simulation. A terminal root raises `ValueError`. With `add_noise`, root priors become `(1-frac)*P + frac*Dirichlet(alpha)` over legal actions (numpy `rng`).
    - Each edge stores `N`, `W` (from the perspective of the player who made the move) and `P`. Selection score: `q + c_puct * p * sqrt(total + 1) / (1 + n)`, where `q = W/N` (0 if `N == 0`) and `total` = sum of the children's `N`. Scan actions in ascending order and keep the first maximum (strict `>`).
    - A leaf is a node not yet expanded. A terminal leaf has value `terminal_value()` and needs no evaluator call; it still counts as a simulation.
    - Backup: with `v` = leaf value from the leaf's side to move, the edge into the leaf gets `W += -v`, the edge above it `W += v`, and so on, alternating (swap is an ordinary ply).
    - `leaf_batch > 1`: collect up to `leaf_batch` leaves per evaluator call, applying virtual loss (`N += 1`, `W -= 1`) on each path edge while pending and reverting it at backup. If a selected leaf is already pending, revert that path's virtual loss and stop collecting for this batch. `leaf_batch = 1` must give results identical to plain serial search.
    - `SearchResult.visits`: root child `N` in real order (zeros for illegal actions, float64). `q`: `sum(W)/sum(N)` over root children (root side to move's perspective). `priors`: root priors after noise.
  - `select_action(visits, temperature, rng)`: temperature 0 → argmax (lowest index on ties); otherwise sample proportional to `visits ** (1/temperature)`.
  - Extend `scripts/make_fixtures.py` with `make_search()` writing `tests/fixtures/search.json`: list of `{"name", "n", "swap_rule", "moves", "sims", "c_puct", "visits", "q"}`, using `StubEvaluator`, no noise, `leaf_batch=1`. Cover n = 2, 3, 4 (including positions one move from a win, so terminal leaves occur), a swap-available position, a position just after a swap, and sims 1, 8, 64.
- Acceptance checks:
  - `search.json` regenerates byte-identical and replays exactly (visits equal, `q` within 1e-12).
  - Value sign: with `UniformEvaluator` and 800 sims, the most-visited move is a solver winning move (M3) from the empty 2x2 board and from 10 fixed 3x3 positions with ≥ 3 stones where the side to move has a win (pick positions where it does at 800 sims and fix them in the test; a sign bug makes this fail badly, not marginally).
  - A position where the side to move wins in one: that move gets most visits and `q > 0.9`. A position where every move loses: `q < 0`.
  - Swap backup (non-terminal, exact): 3x3, `swap_rule=True`, moves `[2]` (White to move, swap available). A test evaluator gives root priors 1.0 on `SWAP` (0 elsewhere) and returns value `+0.5` for every non-root state. With `sims=1` the single simulation goes through `SWAP`: assert `visits[SWAP] == 1`, all other visits 0, and `q == -0.5` exactly (the leaf after swap has Black to move with value +0.5, so White's edge gets `W = -0.5`).
  - Terminal backup (exact): a 3x3 position where the side to move has exactly one winning cell `a`, with an evaluator putting prior 1.0 on `a`: `sims=1` gives `visits[a] == 1` and `q == 1.0` (terminal leaf value -1 for the loser to move, negated once).
  - `leaf_batch` 1 vs serial gives identical results. Batching, with a recording evaluator (wraps `StubEvaluator`, records each call's list of states) on the empty 4x4 board, `leaf_batch=8`, `sims=64`: at least one call after the root receives ≥ 2 states; no call contains the same state (same `moves`) twice; total root visits equal 64; after search every edge's `N` equals the number of simulations through it and every root edge's `W` equals the sum of its backed-up values (no virtual loss left; check by recomputing from a test-side record of backups, or by asserting `sum(N)` over each node's children equals that node's own visit count minus 1). `leaf_batch=8` still finds the win-in-one.
  - `select_action` with temperature 0 picks the lowest-index argmax; with temperature 1 and a seeded rng, sampled frequencies match visit proportions within 5% over 10,000 draws.
- Depends on: M2, M3, M4a

## Promises due by M5 (from _dev/PROMISES.md)
Earlier milestones put these off until now. They are part of this milestone: do each one and tick it `- [x]` in _dev/PROMISES.md. Reviewers treat an open one as a blocking item.

- [ ] M5: strengthen `tests/milestones/test_M2.py`: rule-on declined-swap case `[2, 0]` expecting plane 2 = 1 and plane 3 = 0 in `test_rule_planes` (R31); `augment_rot180` with asymmetric inputs snapshotted and checked right after the first call, plus `np.shares_memory` false for every output/input pair (R32) (from R31, R32 / M2)
- [ ] M5: strengthen `tests/milestones/test_M3.py`: compare `solve` with the independent minimax on 100 seeded **non-terminal** 3x3 positions cut at random plies, in both rule modes, including positions after a taken swap and after a declined swap, and assert that both oracle outcomes occur (R34). Compare each timed 4x4 result with the oracle outside the timed interval, and add the fixed forced loss `[0, 4, 1, 5, 2, 6]` (swap off), where the expected result is `False` and `[]` (R35). Make the oracle model the swap at an empty swap-on root, or skip ply 0 in swap mode (R36). (from R34, R35, R36 / M3)
- [ ] M5: strengthen `tests/milestones/test_M4a.py`: run a copy of `make_fixtures.py` in a fresh temp tree with no outputs present (each run, incl. foreign cwd), require both files created and byte-equal to the committed ones, and never write into the checkout (R38); assert the named-game requirements independently of `NAMED_GAMES` (3x3 Black win, 3x3 White win, `swap_offdiag_3` starts `[2, 9]`, `swap_diag_5` takes SWAP after a diagonal 5x5 opening, `swap_wins_4` takes SWAP on 4x4 and White wins) (R39); require a live White-to-move encode entry whose cell mask differs from its transpose (R41) (from R38, R39, R41 / M4a)
- [ ] M5: strengthen `tests/milestones/test_M4a.py::test_encode_coverage` to require a rule-on empty position before the swap turn and a rule-on position reached by declining SWAP with a cell move (from R43 / M4a)
