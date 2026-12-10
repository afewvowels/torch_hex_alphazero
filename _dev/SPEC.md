# SPEC.md: torch_hex_alphazero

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
| `hexaz/config.py` | `DEFAULTS`, `validate_config(d) -> dict`, `load_config(path) -> dict`, `save_config(cfg, path)` |
| `hexaz/runio.py` | `atomic_write_bytes(path, data)`, `atomic_write_json(path, obj)`, `publish_no_replace(path, data) -> "created" \| "same" \| "conflict"`, `read_json(path, default=None)`, `sha256_file(path) -> str`, `ckpt_name(step) -> str`, `RunPaths` (dataclass), `run_paths(run_dir) -> RunPaths`, `is_tmp(name) -> bool` |
| `hexaz/game.py` | `BLACK = 1`, `WHITE = -1`, `EMPTY = 0`, `NEIGHBOR_OFFSETS`, `swap_action(n)`, `HexState`, `rot180_action(n, a)`, `augment_rot180(planes, pi, mask)` |
| `hexaz/solver.py` | `solve(state) -> bool`, `winning_moves(state) -> list[int]` |
| `hexaz/mcts.py` | `MCTS`, `SearchResult`, `select_action(visits, temperature, rng) -> int`, `NetEvaluator`, `StubEvaluator`, `UniformEvaluator` |
| `hexaz/model.py` | `HexNet`, `make_net(cfg) -> HexNet`, `save_checkpoint(path, net, optimizer, step, cfg)`, `load_net(path, device="cpu") -> (HexNet, dict)` |
| `hexaz/selfplay.py` | `play_game(evaluator, n, swap_rule, cfg, rng) -> (samples, record)`, `visits_to_canonical_pi(state, visits) -> np.ndarray`, `write_shard(out_dir, worker, samples_list, meta) -> (shard_id, path)`, `read_shard(path) -> (arrays, meta)`, `new_shard_id(worker) -> str`, `worker_main(...)`, CLI `python -m hexaz.selfplay` |
| `hexaz/train.py` | `ReplayBuffer`, `Trainer`, `policy_value_loss(...)`, CLI `python -m hexaz.train` |
| `hexaz/farm.py` | `ChecksumError`, `HubError` (retriable), `HubRejected` (permanent), `ShardConflict`, `LocalTransport`, `HubClient`, `serve_hub(run_dir, host, port, token)`, CLI `python -m hexaz.farm hub ...` |
| `hexaz/arena.py` | `RolloutEvaluator`, `rollout_value(state, rng) -> float`, `Player`, `play_match_game(...)`, `make_openings(n, count, seed)`, `run_match(...)`, `append_result(run_dir, result)`, `load_heldout(path)`, `solver_accuracy(evaluator, positions, n, sims) -> float`, `make_player(spec, run_dir, n)`, `BASELINE_SIMS = 200`, CLI `python -m hexaz.arena` |
| `hexaz/export.py` | `export_onnx(net, n, out_path)`, `parity_check(net, onnx_path, n, count=50, seed=0) -> float`, `write_manifest(out_dir, sizes, ort_version)`, CLI `python -m hexaz.export` |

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

Unknown keys are a `ValueError` (`validate_config` does the key/range checks and fills defaults; `load_config` = read TOML + `validate_config`). Committed configs: `configs/hex4_tiny.toml` (board_size 4, blocks 2, channels 32, sims_selfplay 64, swap_mix 0.0, batch_size 128, window_games 2000, ckpt_every 200, min_buffer_games 20), `configs/hex5_smoke.toml` (same as hex4_tiny but board_size 5, swap_mix 0.5) and `configs/hex7_short.toml` (the defaults).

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
| `web/spike/index.html`, `web/spike/spike.js` | the M12 throwaway spike page |
| `web/test/` | node tests |

- **Worker protocol.** Every request carries a client-assigned integer id, unique per `SearchClient` (one counter for loads and searches), and every reply echoes it.
  - Main → worker: `{type:"load", id, modelUrl, n}`, `{type:"search", id, gameId, ply, n, swapRule, moves, sims, temperature, seed}`, `{type:"cancel", id}` (`id` = the search to cancel).
  - Worker → main: `{type:"loaded", id, n, ms}`, `{type:"progress", id, gameId, ply, visits, q, sims}`, `{type:"result", id, gameId, ply, action, visits, q, sims, ms, stopped}`, `{type:"error", id, message}` (`id` = the request that failed, or `null` for a failure not tied to one request).
  - `visits` is a plain array in real action order, length `n*n+1`. `q` is the root Q from the perspective of the side to move at the root.
  - **Worker rules:** it remembers the id of the newest `load` received. When a session finishes loading and its id is not the newest, the worker disposes it (`session.release()`) and posts `error` with message `"superseded"` for that id; only the newest load becomes the current session, and the previous session is disposed when it is replaced. A new `search` stops any running search (that one posts `result` with `stopped: true`). A search with no current session posts `error`. The search awaits a macrotask (`setTimeout(0)`) every `yieldEvery` sims, so `cancel`/`search` messages are delivered within a bounded number of visits.
  - **Client rules (`SearchClient`):** `load()` resolves `{n, ms}` on its own `loaded`, rejects on its own `error`, and resolves `null` if a newer `load` was issued first. `search()` resolves the result on its own `result` (only if `stopped` is false), rejects on its own `error`, resolves `null` when superseded by a newer `search` or by `cancel()`. Messages whose `id` is not a pending request are dropped. A worker `error` event or an `error` reply with `id: null` rejects every pending promise.
- **Manifest:** `{"ort_version": "<VERSION>", "sizes": {"7": [{"level", "name", "file", "sims", "temperature", "swap_modes", "eval"}]}}`. Level ids, in order, are `beginner`, `casual`, `strong`, `max`, with names `Beginner`, `Casual`, `Strong`, `Max`. `swap_modes` ⊆ `["off", "on"]` and is identical for every level of a size; it drives the swap toggle (shown only if both modes), the default (`"off"` for 7x7 if allowed, `"on"` for 9x9+ if allowed, else the only mode) and the demo. `eval` is the arena summary for that level. A dev manifest may also use the level id `dev` (M12) or all four ids pointing at a dev model (M19), with `eval: {}`. `manifest.json` is always written last, after every model it names exists and passed parity.
- All URLs in web files are relative (the page must work under any subpath).

### 2.7 Docs written by milestones
`docs/BENCH.md` (M10c), `docs/SPIKE.md` (M12), `docs/FARM.md` (M13c, M13d), `docs/TRAINING.md` (M15), `docs/LEVELS.md` (M20b), `docs/DEPLOY.md` (M21, M22). `configs/levels_hex7.toml` (M20b).

## 3. Milestones

### M0: Project skeleton, config, storage helpers, referee · impl: claude · tests: junior
- Build:
  - `requirements.txt`, `pyproject.toml` (§2.1, editable-installable), `.gitignore` (§2.1), `hexaz/__init__.py`, `web/package.json`, empty `tests/fixtures/`, `tests/milestones/`, `web/test/` (with `.gitkeep`), and a `README.md` with exactly the §2.1 setup command and the referee command.
  - `hexaz/config.py`: `DEFAULTS` exactly as §2.4. `load_config(path)` reads TOML with `tomllib`, raises `ValueError` naming any unknown key, fills missing keys from `DEFAULTS`, sets `run` to the file stem if absent, and checks `2 <= board_size <= 13`. `save_config(cfg, path)` writes `key = value` lines (strings quoted, floats with `repr`, bools as `true`/`false`) through `atomic_write_bytes`; loading it back gives an equal dict.
  - `configs/hex4_tiny.toml`, `configs/hex5_smoke.toml` and `configs/hex7_short.toml` (§2.4).
  - `hexaz/runio.py`: everything in §2.2 with the §2.5 temp-file and no-replace rules. `RunPaths` fields: `root, config, token, latest, ingested, train_log, stop, run_local_lock, logs_dir, ckpt_dir, games_dir, workers_dir, arena_dir, arena_results`. `run_paths()` doesn't create directories; `RunPaths.ensure()` creates `ckpt_dir`, `games_dir`, `workers_dir`, `arena_dir`, `logs_dir`.
  - `scripts/referee.sh` as §2.1 (bash, `set -u`, repo root from its own location whatever the cwd, interpreter rule from §2.1).
- Acceptance checks (the test never runs the referee on the real repo, to avoid recursion; it copies `scripts/referee.sh` into a temp tree with its own `tests/`, `tests/milestones/` and optional `web/test/`, and runs it there with `bash`):
  - Fake tree with a passing `tests/milestones/test_M0.py`: last line `RESULT: PASS`, exit 0.
  - `M99` with no milestone test: `RESULT: FAIL (missing test)`, exit 1. A milestone in `NO_TEST_MILESTONES` (e.g. `M12`) with no test file and passing tests: `RESULT: PASS`.
  - A failing pytest test: `RESULT: FAIL (pytest)`, exit 1. A failing `web/test/x.test.js`: `RESULT: FAIL (node)`, exit 1.
  - Running it from another cwd gives the same result.
  - By hand (noted in STATUS.md): in a fresh clone, the §2.1 setup command followed by `cd /tmp && <repo>/.venv/bin/python -c "import hexaz"` works.
- Depends on: none
  - `load_config` on both committed configs gives the §2.4 values; an unknown key raises `ValueError`; `save_config` then `load_config` round-trips.
  - `atomic_write_json` then `read_json` round-trips; `read_json` of a missing file returns the default; no `.tmp_` file is left behind; `is_tmp(".tmp_x.json.ab12")` is true and `is_tmp("x.json")` false.
  - `publish_no_replace`: first call `"created"`, same bytes again `"same"`, other bytes `"conflict"` with the original content unchanged; 8 threads publishing different bytes to one path give exactly one `"created"`, one file, and no `.tmp_` leftovers.
  - `ckpt_name(1500) == "ckpt_0001500.pt"`; `sha256_file` matches `hashlib.sha256` of the bytes.

### M1: Hex rules · impl: junior · tests: junior
- Build: `hexaz/game.py` (rules only; encoding comes in M2):
  - Constants from §2.2/§2.3, `swap_action(n) = n*n`.
  - `class HexState`: `__init__(self, n, swap_rule=False)` (raise `ValueError` unless `2 <= n <= 13`); fields `n`, `swap_rule`, `board` (`np.int8 (n,n)`), `to_move` (starts `BLACK`), `moves` (list of ints), `winner` (0 until someone wins).
  - `swap_available()`: `swap_rule and len(moves) == 1 and winner == 0`.
  - `legal_actions()`: ascending list of empty-cell actions, plus `SWAP` last if `swap_available()`; `[]` if the game is over.
  - `play(a) -> HexState`: returns a **new** state (the old one is unchanged). Raises `ValueError` for an illegal action or a finished game. Cell: place the mover's stone, then check only the mover for a win (BFS/DFS over `NEIGHBOR_OFFSETS` from the mover's start edge), then flip `to_move`. `SWAP`: as §2.3; `to_move` becomes `BLACK`.
  - `is_terminal()`, `terminal_value()` (§2.3), `copy()`, `classmethod from_moves(n, swap_rule, moves)`, `to_text()` (one line per row, row `r` indented by `r` spaces, cells `.`, `B`, `W` separated by spaces).
- Acceptance checks:
  - Black filling column 0 top to bottom on 3x3 wins (White playing elsewhere on non-winning cells), and `winner == BLACK`, `legal_actions() == []`, `terminal_value() == -1.0`, `play` then raises.
  - White filling row 0 left to right wins. Black stones at `(0,1),(1,1),(2,1)` win (connected), but `(0,0),(1,1),(2,2)` don't (`(0,0)`–`(1,1)` aren't neighbours under `NEIGHBOR_OFFSETS`). White stones on the short diagonal `(2,0),(1,1),(0,2)` do win (they are connected and span column 0 to column 2).
  - Swap: with `swap_rule=True` on 3x3, after Black plays `(0,2)` (action 2), `legal_actions()` ends with `SWAP` (9); after `SWAP`, `board[0][2] == 0`, `board[2][0] == WHITE`, `to_move == BLACK`, `moves == [2, 9]`, and `SWAP` is no longer legal. Swap on a diagonal cell keeps the cell and changes its colour. Swap is illegal with `swap_rule=False`, on move 1, and on move 3+.
  - `play` doesn't mutate the original; `from_moves` equals playing the moves one by one.
  - 200 random seeded games on sizes 2–9 (both rule modes) always end with exactly one winner, and the winner really is connected (independent check in the test).
- Depends on: M0

### M2: Canonical encoding and augmentation · impl: claude · tests: claude
- Build: add to `HexState`: `to_canonical_action(a)`, `from_canonical_action(a)`, `encode()`, `legal_mask()`, `decode_policy(canonical_vec) -> np.ndarray` (real order: `real[a] = canonical[to_canonical_action(a)]`), all exactly as §2.3. Add module functions `rot180_action(n, a)` and `augment_rot180(planes, pi, mask) -> (planes, pi, mask)` (works on one sample `[4,n,n]`, `[n*n+1]`, `[n*n+1]`, returns new arrays).
- Acceptance checks:
  - For Black to move, `encode()` planes 0/1 equal `board == BLACK` / `board == WHITE`. For White to move, plane 0 equals `(board == WHITE).T` and plane 1 `(board == BLACK).T`.
  - In canonical view the side to move always connects top↔bottom: for 50 random finished games, rebuilding a board from the last mover's planes shows plane 0 connects row 0 to row n-1.
  - Planes 2/3 for the four cases: rule off; rule on at move 0; rule on at move 1 (swap available); rule on after swap. Plane 3 is 1 only in the "move 1, rule on" case.
  - `legal_mask()[to_canonical_action(a)] == 1` exactly for `a` in `legal_actions()`; `SWAP` maps to itself; both maps are inverses for every action and both colours.
  - `decode_policy` of a one-hot canonical vector at `to_canonical_action(a)` is one-hot at `a`.
  - `augment_rot180` applied twice is the identity; it keeps `SWAP` entries fixed; and it agrees with encoding the rotated game (play the rotated move list on a fresh state, for games without swap; and for a game with an off-diagonal swap, check against hand-computed planes).
- Depends on: M1

### M3: Exact solver (≤ 4x4) · impl: junior · tests: junior
- Build: `hexaz/solver.py`. `solve(state) -> bool` returns whether the side to move wins with perfect play. Negamax over `state.legal_actions()`, stopping at the first winning move, memoised in a module-level dict keyed by `(n, swap_rule, board.tobytes(), to_move, swap_available)`. A terminal state returns `False`. `winning_moves(state)` returns every legal action `a` where `state.play(a)` is terminal or `not solve(state.play(a))`, ascending. Raises `ValueError` if `n > 4`.
- Acceptance checks:
  - Empty boards with `swap_rule=False`, n = 2, 3, 4: `solve` is `True` (first player wins).
  - 2x2: `winning_moves(empty) == [1, 2]`. 3x3: `winning_moves(empty) == [2, 4, 6]` (the short diagonal `(0,2),(1,1),(2,0)`). If the test's own independent brute force disagrees with these hand-derived values, the test reports both, and the brute force is the truth (note it in STATUS UNSURE).
  - On 100 random 3x3 positions (both rule modes), `solve` agrees with an independent minimax written in the test.
  - On 4x4 positions with ≥ 4 stones, each solve takes under 10 s. The full empty 4x4 solve is marked `@pytest.mark.slow`.
  - With `swap_rule=True` on 3x3 after any Black opening, `solve` (White to move) is computed without error and `SWAP` appears in `winning_moves` whenever swapping wins.
- Depends on: M1

### M4a: Rules fixtures (games, encode) · impl: junior · tests: junior
- Build: `scripts/make_fixtures.py` with functions `make_games()`, `make_encode()` and a `main()` that writes `tests/fixtures/games.json` and `tests/fixtures/encode.json` (sorted keys, indent 1, deterministic: `random.Random(1234)`). It's run as `python scripts/make_fixtures.py`, and M5 adds `search.json` to it. Commit the generated files.
  - `games.json`: list of `{"name", "n", "swap_rule", "moves", "winners", "final_board"}` where `winners[i]` is `state.winner` after move `i` and `final_board` is the flat row-major board. Include: Black win 3x3, White win 3x3, off-diagonal swap on 3x3 (Black 2, White SWAP, then play on), diagonal swap on 5x5, a swap game won by the swapper on 4x4, and 20 seeded random full games at n = 7 (10 with swap on, where White swaps in about half of those).
  - `encode.json`: list of `{"name", "n", "swap_rule", "moves", "to_move", "planes" (flat 4*n*n), "legal_mask", "to_canonical" (list over real actions), "from_canonical" (list over canonical actions)}`. Cover n = 3, 4, 5, 7; both colours to move; rule off; rule on before, at and after the swap turn; after an off-diagonal swap; and a finished game (all-zero mask).
- Acceptance checks:
  - Running the script twice gives byte-identical files, which equal the committed ones.
  - Every `games.json` entry replays through `HexState` with the stored winners and board; every `encode.json` entry matches `encode()`, `legal_mask()` and the maps.
  - The required named cases are present (`swap_offdiag_3`, `swap_diag_5`, `swap_wins_4`, and the rest named in the script).
- Depends on: M2

### M4b: JS rules port · impl: junior · tests: junior
- Build: `web/hex.js` exactly per §2.6, mirroring `game.py` (M1 + M2) line for line in behaviour: same neighbour order, same errors (throw `Error`), same canonical maps. `encode()` returns a `Float32Array` laid out `[plane][r][c]`. No DOM or Node APIs.
- Acceptance checks (`web/test/M4b.test.js`, reading the fixtures from `tests/fixtures/` via `fs` and `import.meta.url`):
  - Every `games.json` game replays with identical winners after each move and an identical final board.
  - Every `encode.json` case gives identical planes, legal mask, `toCanonicalAction`/`fromCanonicalAction` maps.
  - `play` on an illegal action or a finished game throws; `play` doesn't mutate the original.
- Depends on: M4a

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

### M6: JS MCTS · impl: junior · tests: junior
- Build: `web/mcts.js` per §2.6, mirroring `mcts.py` with `leaf_batch = 1` (serial) and no Dirichlet noise. `evaluate(state)` is async and returns `{priors: Float64Array (real order), value}`. Same selection formula, evaluated in the same order (`q + cPuct * p * Math.sqrt(total + 1) / (1 + n)`), same tie rule, same backup. `search` calls `onProgress({visits, q, sims})` every `progressEvery` sims and stops early, returning `stopped: true`, if `shouldStop()` returns true (checked before each simulation). Every `yieldEvery` sims it awaits `new Promise(r => setTimeout(r, 0))` so the worker's message loop can deliver a cancel. `stubEvaluate` mirrors `StubEvaluator`. `selectAction(visits, temperature, rng)` mirrors Python, with `rng()` returning [0,1). `mulberry32(seed)` is the standard 32-bit PRNG.
- Acceptance checks (`web/test/M6.test.js`):
  - Every `search.json` case gives identical visits and `q` within 1e-12.
  - `shouldStop` after 5 sims stops with `stopped: true` and 5 total visits; `onProgress` is called `floor(sims/progressEvery)` times.
  - `selectAction` with temperature 0 picks the lowest-index argmax; with temperature 1 and a fixed seed it never returns an action with 0 visits.
- Depends on: M4b, M5

### M7: Network · impl: junior · tests: junior
- Build: `hexaz/model.py`.
  - `HexNet(blocks=6, channels=64)`: stem `Conv2d(4, C, 3, padding=1)` → `BatchNorm2d` → ReLU; `blocks` residual blocks (conv3x3-BN-ReLU-conv3x3-BN, add the input, ReLU); policy head: `Conv2d(C, 2, 1)` → BN → ReLU → `Conv2d(2, 1, 1)` giving `[B, n*n]` cell logits (flattened row-major), plus a swap logit `Linear(C, 1)` on the global-average-pooled trunk, concatenated last → `[B, n*n+1]`; value head: global average pool → `Linear(C, 64)` → ReLU → `Linear(64, 1)` → `tanh` → `[B, 1]`. `forward(x)` returns `(policy_logits, value)`. No layer may depend on n.
  - `make_net(cfg)` uses `cfg["blocks"]`, `cfg["channels"]`.
  - `save_checkpoint(path, net, optimizer, step, cfg)` writes the §2.5 dict through `atomic_write_bytes` (serialise with `torch.save` into a `BytesIO`). `load_net(path, device)` builds the net from the stored config, loads weights, sets `eval()` and returns `(net, ckpt_dict)`.
- Acceptance checks:
  - Output shapes for n = 4, 7, 11 with the same weights; values in [-1, 1].
  - The default net has fewer than 600,000 parameters (fp32 under ~2.4 MB); the `hex4_tiny` net fewer than 60,000.
  - `save_checkpoint` → `load_net` gives identical outputs; no `.tmp_` files are left.
  - `NetEvaluator(net)` (M5) on an untrained net gives priors that sum to 1 and are 0 on illegal actions, for both colours to move and with swap available.
- Depends on: M0, M5

### M8: Self-play and shards (single box) · impl: junior · tests: junior
- Build: `hexaz/selfplay.py` and `LocalTransport` in `hexaz/farm.py`.
  - `play_game(evaluator, n, swap_rule, cfg, rng)`: plays one game from the empty board with `MCTS(evaluator, cfg c_puct/dirichlet/leaf_batch)` and `add_noise=True`, `sims = cfg["sims_selfplay"]`. Before each move, record `encode()`, `legal_mask()` and `visits_to_canonical_pi(state, visits)` = the visit distribution converted to **canonical** order (`pi[state.to_canonical_action(a)] = visits[a] / sum(visits)` for every real action `a`). Pick the move with `select_action`, temperature 1 for plies `< cfg["temp_moves"]`, else 0. At the end, `z = +1` for positions whose side to move is the winner, else `-1`. Returns `(samples, record)` with `samples = {"planes", "pi", "mask", "z"}` numpy arrays and `record = {"moves", "winner", "swap_rule"}`.
  - `new_shard_id(worker)` = `f"{worker}_{uuid.uuid4().hex}"` (worker names match `[A-Za-z0-9-]+`). `write_shard(out_dir, worker, samples_list, meta)` concatenates games, fills `meta` (§2.5), writes `out_dir/<id>.npz` atomically (`np.savez_compressed` into a `BytesIO`, then `atomic_write_bytes`), and returns `(shard_id, path)`. `read_shard(path)` returns `(arrays, meta)` per §2.5.
  - `hexaz/farm.py`: `class ChecksumError(Exception)`, `class HubError(Exception)` (retriable), `class HubRejected(Exception)` (permanent), `class ShardConflict(HubRejected)`; `LocalTransport(run_dir)` with `latest() -> dict | None` (reads `latest.json`), `fetch_checkpoint(info) -> path` (path `ckpt/<info["file"]>` per §2.5; verifies `sha256`, raises `ChecksumError` on mismatch), and `push_shard(local_path, shard_id) -> "accepted" | "duplicate"` via `publish_no_replace(games/<id>.npz, bytes)`: `"created"` → `"accepted"`, `"same"` → `"duplicate"`, `"conflict"` → raise `ShardConflict`.
  - `worker_main(transport, run, worker, cfg, device="cpu", max_shards=None, outbox=None, seed=None, stop_path=None, retry_wait=15)`: first re-pushes anything left in `outbox`; then loops: wait (poll every 10 s) until `transport.latest()` exists; before **each game**, if the latest step differs from the loaded one, fetch and load that checkpoint (pinned for the whole game); per game `swap_rule = rng.random() < cfg["swap_mix"]`; after `games_per_shard` games, write the shard to `outbox`, push it, delete it from `outbox` after `accepted`/`duplicate`. **Errors:** `HubError` or `ChecksumError` → keep the shard / don't switch checkpoint, sleep `retry_wait`, retry; `ShardConflict` or other `HubRejected` on a push → move the shard to `outbox/rejected/`, log, continue; `HubRejected` on `latest`/`fetch` (e.g. 403) → raise (the worker exits non-zero). Stops after `max_shards` or when `stop_path` (if given) exists, checked between games and during waits.
  - CLI (local form): `python -m hexaz.selfplay runs/<run> --worker NAME [--shards K] [--device cpu] [--seed S]` (local transport; config from `runs/<run>/config.toml`; `outbox` = `runs/<run>/workers/<worker>/outbox`; `stop_path` = `runs/<run>/STOP`). M13b adds the remote form.
- Acceptance checks (use `StubEvaluator` or a tiny untrained net, n = 3 or 4, small sims):
  - Shapes and dtypes per §2.5; each `pi` row sums to 1 and is 0 wherever `mask` is 0; `z` is ±1 and alternates sign between consecutive plies, **including across a swap**.
  - Canonical target on White's swap turn (exact): 3x3, `swap_rule=True`, moves `[1]` (Black at `(0,1)`, White to move). Visits in real order: `visits[3] = 6` (cell `(1,0)`), `visits[5] = 1` (cell `(1,2)`), `visits[9] = 3` (`SWAP`), others 0. `visits_to_canonical_pi` gives `pi[1] = 0.6` (`(1,0)` transposed is `(0,1)`), `pi[7] = 0.1` (`(1,2)` → `(2,1)`), `pi[9] = 0.3`, all others 0.
  - A recorded game replays legally and its winner matches `z` of the first position (Black to move: `z = +1` iff Black won).
  - `write_shard` → `read_shard` round-trips; the meta has every §2.5 field; the file name matches `^[A-Za-z0-9-]+_[0-9a-f]{32}\.npz$`.
  - `push_shard` twice with the same id and bytes returns `accepted` then `duplicate`, leaving one file; the same id with different bytes raises `ShardConflict` and the stored file is unchanged.
  - `fetch_checkpoint` with a wrong `sha256` raises `ChecksumError`.
  - `worker_main` with a hand-made `latest.json` and `max_shards=1` produces exactly one shard in `games/` and an empty outbox; a shard left in the outbox beforehand is pushed on start; a conflicting outbox shard ends up in `outbox/rejected/`; creating `stop_path` makes it return.
- Depends on: M5, M7

### M9: Trainer with exactly-once ingest and resume · impl: codex · tests: codex
- Build: `hexaz/train.py`.
  - `ReplayBuffer(window_games)`: `add_shard(shard_id, arrays, n_games)`; `n_games`, `n_positions`; evicts whole oldest shards while `n_games > window_games` (never evicts the newest shard); `sample(batch_size, rng) -> (planes, pi, mask, z)` uniform over positions, each sample rotated with `augment_rot180` with probability 0.5.
  - `policy_value_loss(logits, value, pi, mask, z)`: masked logits (illegal → `-1e9`), cross-entropy `-(pi * log_softmax).sum(1).mean()` plus `mse(value.squeeze(1), z)`; returns `(total, policy_loss, value_loss)`.
  - `Trainer(run_dir, device="cpu")`:
    - **Fresh run** and **resume** exactly as §2.5 "Resume" (orphan deletion, ledger from the checkpoint, CSV truncation, oldest-to-newest buffer rebuild). A fresh run: `torch.manual_seed(cfg["seed"])`, `make_net`, `Adam(lr, weight_decay)`, step 0, empty ledger, then publishes step 0 with the §2.5 commit protocol. Restored buffer shards don't count as new games.
    - `ingest() -> int`: new shard files in `games/` (not tmp, not in ledger `shards` or `rejected`), in §2.5 ingest order; reject (append to `rejected`, log a line) any shard whose meta `run` or `board_size` doesn't match; otherwise append to `shards`, add `n_games` to `games_ingested`, and `add_shard` to the buffer. Returns the number of new games. The ledger lives in memory until the next commit.
    - `train_steps(k) -> int`: runs up to `k` steps, but only while `buffer.n_games >= min_buffer_games` and `step < steps_per_game * games_ingested`; appends a `train_log.csv` row per step.
    - `save()`: the §2.5 commit protocol (checkpoint with ledger → `latest.json` → mirror); no-op at the committed step.
    - `committed_step` attribute: the step of the last commit.
  - CLI: `python -m hexaz.train runs/<run> [--init configs/<x>.toml] [--device cpu|cuda] [--max-steps K]`. `--init` copies the config to `runs/<run>/config.toml` (refuses if the run dir already has one with different content). Loop: `ingest`; `train_steps(ckpt_every - step % ckpt_every)`; `save` whenever `step % ckpt_every == 0` and the step advanced; sleep 5 s when nothing happened; on `STOP`, `save` (no-op if nothing changed) and exit; exit at `--max-steps` after `save`.
- Acceptance checks (failures are injected by patching `hexaz.runio.atomic_write_bytes`/`atomic_write_json` to raise on the k-th call, then building a fresh `Trainer` as the "restart"):
  - A fresh run creates `ckpt_0000000.pt` whose embedded ledger is empty, and a `latest.json` whose sha256 matches. Crash between the step-0 checkpoint and `latest.json` → restart deletes the orphan and starts fresh (one `ckpt_0000000.pt`, valid `latest.json`).
  - Ingest: 3 shards → `games_ingested` equals their games; a second `ingest()` adds 0; a shard with another `board_size` or `run` is rejected and never retried. Ingest order follows `(mtime, shard_id)` (set mtimes with `os.utime`, two shards with equal mtime).
  - **Crash before commit:** commit at step S with shards A,B; ingest C,D, train to S', then crash after writing `ckpt_S'` but before `latest.json`. Restart: `committed_step == S`, model weights equal the step-S weights, `ckpt_S'` is deleted, ledger `shards == [A, B]`, `train_log.csv` has no row with step > S; the next `ingest()` adds exactly C,D (in that order) and the ledger is `[A, B, C, D]`.
  - **Crash after commit, before mirror:** same, but the crash is after `latest.json` and before `ingested.json`. Restart: `committed_step == S'`, ledger `[A, B, C, D]` from the checkpoint (even though the mirror still says `[A, B]`), the mirror is rewritten, and the next `ingest()` adds 0.
  - **Replay restore:** with `window_games` smaller than the total, after restart the buffer holds the same shard ids in the same order as the live buffer had at the commit.
  - STOP right after a save writes no new files; STOP at step 0 after the fresh publication writes no new files.
  - The step cap holds (`step <= steps_per_game * games_ingested`) and no training happens below `min_buffer_games`.
  - Committed checkpoints are never overwritten (hash of an earlier committed `.pt` unchanged after later saves); the write order is checkpoint, `latest.json`, mirror.
  - Loss decreases on a fixed small buffer over 200 steps (overfit check) for `hex4_tiny`.
  - Window eviction keeps `n_games <= window_games` except for the single newest shard.
- Depends on: M8

### M10a: Held-out solver positions and solver accuracy · impl: junior · tests: junior
- Build:
  - `scripts/make_heldout.py --n 4 --count 200 --seed 7 --out tests/fixtures/heldout_4.json` (and the same for n = 3, count 100): random positions reached by random legal play without swap, 2 to n*n-3 stones, not terminal, where the side to move has at least one winning move **and** at least one losing move (`solver.winning_moves` is non-empty and not all legal moves). Deduplicated by board. Writes `{"n", "positions": [{"moves", "winning_moves"}]}`. Commit both files.
  - `hexaz/arena.py` (first part): `load_heldout(path) -> (n, positions)`; `solver_accuracy(evaluator, positions, n, sims) -> float`: fraction of positions where `MCTS(evaluator, leaf_batch=1).search(state, sims)` then `select_action(visits, 0)` is in `winning_moves`.
- Acceptance checks:
  - Files are deterministic for the given seed; every position satisfies the win/lose condition when re-checked with the solver; no duplicates.
  - `solver_accuracy` with a perfect stub (an evaluator whose priors put all mass on a solver winning move) is 1.0; with `UniformEvaluator` and `sims=1` it's well below 1.0 (in practice the share of winning moves), and it's deterministic.
- Depends on: M3, M5

### M10b: Local launcher and benchmark script · impl: claude · tests: claude
- Build:
  - `scripts/run_local.py --config configs/<x>.toml [--workers K] [--minutes M] [--device cpu|cuda]`, with importable pieces:
    - `build_commands(config_path, run_dir, workers, device) -> list[list[str]]`: index 0 is the trainer (`[sys.executable, "-m", "hexaz.train", run_dir, "--init", config_path, "--device", device]`), then K workers (`[sys.executable, "-m", "hexaz.selfplay", run_dir, "--worker", f"local{i}", "--seed", str(i)]`).
    - `supervise(cmds, run_dir, minutes, poll=1.0, grace=60) -> int`: refuses (returns 2, starts nothing) if `run_local.lock` names a live pid (`os.kill(pid, 0)`); a lock with a dead pid is stale and replaced. Deletes a leftover `STOP` before starting. Writes the lock, starts every command with stdout/stderr to `logs/<i>.log`. Stops by creating `STOP` when the timer runs out, on `KeyboardInterrupt`, or when any child exits non-zero; waits up to `grace` seconds, then kills survivors. Removes the lock. Returns 0 on a timer/interrupt stop with all children exiting 0, else 1 (and names the failed child).
  - `scripts/bench_selfplay.py --config configs/hex7_short.toml [--games 4] [--leaf-batch 1,8,16]`: games per hour per core with an untrained net at `sims_selfplay`, printed and appended to `docs/BENCH.md` with the machine name and CPU. Its logic is in `bench(cfg, games, leaf_batches) -> list[dict]`.
- Acceptance checks (children are fake: small `python -c` programs that loop until `STOP` exists, or exit 1 at once):
  - Timer stop: with `minutes=0.02` all children see `STOP` and exit, return code 0, lock removed.
  - Child failure: one fake child exits 1 → `STOP` is created, the others exit, return code 1.
  - A child that ignores `STOP` is killed after `grace` (use `grace=1`).
  - A stale `STOP` from a previous run is removed at start (children don't exit immediately); a stale lock with a dead pid is replaced; a second `supervise` while the first runs returns 2 without starting anything.
  - `build_commands` gives the exact lists above. `bench` on `hex4_tiny` with `games=1`, `leaf_batches=[1, 4]` returns one dict per leaf batch with a positive `games_per_hour_per_core`.
- Depends on: M9

### M10c: Learning proof and throughput numbers · impl: claude · tests: none
- Build (time budget: at most 1 day of wall time on one box in total):
  - Train `hex4_tiny` with `run_local.py` until the learning bar below is met; at most 3 config tunings, each recorded in `docs/BENCH.md`.
  - Smoke run: `configs/hex5_smoke.toml` for 30 minutes with `run_local.py`.
  - `bench_selfplay.py` on `hex7_short` on the farm's CPU type (no 7x7 training here).
- Acceptance checks (by hand, results recorded in `docs/BENCH.md`):
  - On `heldout_4.json`, at `sims=32`, the trained `hex4_tiny` net scores `solver_accuracy` ≥ 0.85 **and** at least 0.15 above the untrained net (same seed and architecture). Also report `sims=1` (policy only).
  - The `hex5_smoke` run trains without errors and the loss goes down (no oracle claim).
  - `docs/BENCH.md` has 7x7 games/hour/core for leaf_batch 1, 8, 16, and a sentence on whether the farm is fast enough for a ≤1-day run (if not, the proposed fix is added to PROMISES.md).
  - **If the learning bar is missed** after the budget: record the best numbers, mark M10c BLOCKED in STATUS.md with the evidence, and stop; farm-scale work (M15) doesn't start until the user decides.
- Depends on: M10a, M10b

### M11: ONNX export and parity · impl: junior · tests: junior
- Build: `hexaz/export.py`.
  - `export_onnx(net, n, out_path)`: `net.eval()`, dummy input `zeros(1, 4, n, n)`, `torch.onnx.export` with `input_names=["board"]`, `output_names=["policy_logits", "value"]`, fixed batch 1, `opset_version=17`. Use the TorchScript-based exporter (`dynamo=False`) if the installed torch accepts that argument (check with `inspect.signature`), so the graph names stay exactly as given. Write to a temp file, then `os.replace`.
  - `parity_check(net, onnx_path, n, count=50, seed=0) -> float`: encodes `count` random positions (both colours, both rule modes, swap-available ones included), runs PyTorch and `onnxruntime` (CPU), returns the max absolute difference over both outputs.
  - `write_manifest(out_dir, sizes, ort_version)`: writes `manifest.json` per §2.6 atomically (sorted keys, indent 1).
  - CLI: `python -m hexaz.export runs/<run>/ckpt/ckpt_XXXXXXX.pt <out>.onnx` (loads with `load_net`, uses the checkpoint's `board_size`, runs `parity_check`, and fails if it's > 1e-4).
- Acceptance checks:
  - The exported model's input is named `board` with shape `[1, 4, n, n]`, and its outputs `policy_logits` `[1, n*n+1]` and `value` `[1, 1]` (checked with `onnx.load`).
  - `parity_check` < 1e-4 for an untrained default net at n = 7 and a `hex4_tiny` net at n = 4.
  - The default 7x7 ONNX file is under 2 MB.
  - `write_manifest` output round-trips through `json.load` and has the §2.6 shape.
- Depends on: M7

### M12: Browser spike · impl: claude · tests: none
- Build:
  - Choose and pin an onnxruntime-web release; vendor only the files the single-thread WASM path needs into `web/vendor/ort/<VERSION>/`, and write the exact version to `web/vendor/ort/VERSION`.
  - First version of `web/worker.js` (module worker): imports ORT from `./vendor/ort/<VERSION>/` (the version string written literally in the import path), sets `ort.env.wasm.wasmPaths` to that folder (resolved from `import.meta.url`) and `numThreads = 1`, handles `load` and `search` from §2.6 using `HexState.fromMoves`, `MCTS` from `mcts.js`, and a net evaluator (encode → `board` tensor → mask illegal canonical logits → softmax → `decodePolicy`). `createWorkerHandler(deps)` holds the logic so node tests can import the file without a worker global.
  - Export an untrained 7x7 default net to `web/models/hex7_dev.onnx` (plus 9x9 and 11x11 `hex9_dev.onnx`, `hex11_dev.onnx`) and a `web/models/manifest.json` with a single `dev` level per size.
  - `web/spike/index.html` + `spike.js`: pick a size and visit count, load the model through the worker, make a move on an empty board and on a mid-game position, and show the cold-load time, the whole-move time and the chosen move. A "compare" button runs the net once on fixed positions and shows the outputs next to Python reference numbers from `docs/SPIKE.md` (produce those with `python -m hexaz.export` plus a small print).
  - Serve `web/` from a subpath (e.g. `python -m http.server` one level up, open `/web/spike/`) and, if possible, a Vercel preview deploy of the repo.
- Acceptance checks (by hand, recorded in `docs/SPIKE.md`):
  - A legal move is made through the real Worker + WASM path on a laptop browser and on a representative phone.
  - Browser outputs match Python within 1e-4 on the fixed positions.
  - A table of cold load and whole-move time at 64, 200 and 400 visits for 7x7, 9x9 and 11x11 on laptop and phone, against the budgets (cold load < 5 s on a phone, AI move < 2 s).
  - A recommendation: shipped visit count per level for 7x7, and whether 9x9/11x11 would fit the budget later (answers Q3's feasibility question).
  - `docs/SPIKE.md` ends with a line `max_sims_7 = <k>`: the largest measured 7x7 visit count whose phone whole-move time is under 2 s. Levels may only ship with `sims <= max_sims_7` (enforced by M20's script).
  - **If 7x7 misses the phone budget even at 64 visits:** measure 32 and 16 visits as well; if 16 still misses, also time a smaller net (`blocks 4, channels 48`), record it, mark M12 BLOCKED in STATUS.md and stop for the user's decision (smaller net for M15, or a longer move budget). Farm-scale training (M15) doesn't start until M12 is done.
- Depends on: M6, M11

### M13a: Farm hub and HTTP client (protocol) · impl: codex · tests: codex
- Build: in `hexaz/farm.py`, copying the pattern of `/home/keith/ai-projects/projects/python_ctf_league/league_server.py` and `ctf/league_client.py` (read them first; stdlib only, adapted, not imported):
  - `serve_hub(run_dir, host="0.0.0.0", port=8766, token)`: a `ThreadingHTTPServer` whose handler sets a 30 s socket timeout. Every request needs header `X-Hex-Token` equal to the token (else 403). Endpoints:
    - `GET /status` → `{"run", "step", "games", "shards"}`.
    - `GET /config` → `{"run": <run name>, "config": <the run's config dict>}`.
    - `GET /latest` → `latest.json` (404 if none).
    - `GET /ckpt/<file>` → bytes, only for basenames matching `^ckpt_\d{7}\.pt$` that exist (else 404). `<file>` is exactly `latest.json.file` (§2.5).
    - `POST /shard/<shard_id>` → body is the npz. The id must match `^[A-Za-z0-9-]+_[0-9a-f]{32}$`. Read exactly `Content-Length` bytes; a short body or a socket timeout → 400 and nothing stored. Load the npz from memory and check `meta.shard_id == id`, `meta.run` and `meta.board_size` match the run (else 400). Then `publish_no_replace(games/<id>.npz, body)`: `"created"` → 200 `{"status": "accepted"}`, `"same"` → 200 `{"status": "duplicate"}`, `"conflict"` → 409 `{"status": "conflict"}`.
  - `HubClient(url, token, cache_dir, timeout=60)` with the same interface as `LocalTransport` plus `config() -> dict`: `latest()` (`None` on 404), `fetch_checkpoint(info)` (downloads `GET /ckpt/<info["file"]>` to `cache_dir/ckpt/<file>` via tmp + rename, verifies sha256, deletes the file and raises `ChecksumError` on mismatch, reuses a cached file whose hash matches; a body shorter than `Content-Length` is a `HubError`), `push_shard(local_path, shard_id)` → `"accepted"` / `"duplicate"`.
  - **Error mapping (one function, `_classify(exc_or_status)`):** connection refused/reset, timeouts, incomplete reads and HTTP 5xx → `HubError`; HTTP 409 → `ShardConflict`; HTTP 400, 403, 404 (except `latest()`'s 404) → `HubRejected`.
  - CLI: `python -m hexaz.farm hub runs/<run> [--port 8766]` (creates `token.txt` with `secrets.token_hex(16)` if missing and prints the URL).
- Acceptance checks (hub in a background thread on `127.0.0.1` with a temp run dir). **Happy path first:** one test does `/status`, `/config`, `/latest`, a checkpoint fetch and a shard push; the fault tests are skipped if it failed.
  - Wrong token → 403 on every endpoint (`HubRejected` in the client); a bad shard id, a mismatched meta or a truncated body (raw socket sending half the body, then closing) → 400 with no file (and no stray non-tmp file) in `games/`.
  - Push twice with the same bytes → `accepted`, then `duplicate`, one file. Same id, different bytes → `ShardConflict`, file unchanged. 8 threads pushing the same id concurrently → exactly one `accepted`, the rest `duplicate`, one file.
  - Lost response: a hook that stores the shard but drops the connection before replying makes `push_shard` raise `HubError`; the retry returns `duplicate`.
  - `fetch_checkpoint` downloads, verifies and caches; a corrupted cached file is re-downloaded; a hub serving a file whose hash doesn't match `latest.json` makes it raise `ChecksumError` and leaves no file in the cache.
  - `_classify` maps each listed case to the listed exception.
- Depends on: M8, M9

### M13b: Remote worker over the hub (retries and pinning) · impl: codex · tests: codex
- Build:
  - `hexaz.selfplay` remote CLI form: `python -m hexaz.selfplay --hub URL --run RUN --token-file F --worker NAME --home DIR [--device cpu] [--seed S]`. It calls `HubClient.config()`, exits non-zero with a clear message if the returned `run` differs from `--run`, validates the config with `validate_config`, and calls `worker_main` with `outbox = DIR/RUN/NAME/outbox`, cache `DIR/RUN/NAME/cache`, `stop_path = DIR/RUN/STOP` (§2.5 remote layout). It writes `DIR/RUN/NAME/worker.pid` at start and removes it on exit, and prints `run=<run> worker=<name> hub=<url>` as its first log line.
- Acceptance checks (hub thread on `127.0.0.1`, `StubEvaluator`-sized config, `retry_wait=0.1`):
  - `worker_main` through `HubClient` with `max_shards=1` lands one shard in the hub's `games/` and leaves an empty outbox.
  - Hub stopped: the shard stays in the outbox; once the hub is back it is pushed and the outbox is empty. A `ChecksumError` on fetch is retried and doesn't change the loaded checkpoint.
  - A 409 on push moves the shard to `outbox/rejected/`; a 403 makes `worker_main` raise.
  - A worker never switches checkpoint mid-game: publish a new `latest.json` during a game and check that every position of that game came from the old step (`meta.ckpt_steps`).
  - Remote CLI (a subprocess with `sys.executable`): a mismatched `--run` exits non-zero without creating an outbox; with the right run it produces a shard, writes then removes `worker.pid`, and stops when `DIR/RUN/STOP` appears; a `STOP` for another run does not stop it.
- Depends on: M13a

### M13c: Farm launcher · impl: claude · tests: claude
- Build:
  - `scripts/farmctl.py`, adapted from `python_ctf_league/farm.py` (keep its `keys`, `check`, `deploy`, `run` commands and the `--only` / `--group` options; drop the league commands). `deploy` puts the code and a venv (§2.1 setup) in `<home>/repo/` on each host. `farm.example.ini` with a `[hub]` section (`url`, `run`, `home`, default `~/hexaz-farm`) and per-host `host`, `user`, `os`, `role`, `workers` (default = cores - 1). Linux hosts are required; Windows support is kept only if it carries over unchanged (otherwise say so in `docs/FARM.md`).
  - Each remote action is a bash script built by a pure function and run as `ssh user@host bash -s` with the script on stdin, so the same script runs locally with `bash -s`:
    - `start_script(home, run, hub_url, token, workers, host) -> str`: creates `<home>/<run>/`, writes `token.txt` (mode 600) from the script, removes `<home>/<run>/STOP`, and for each `i` in `range(workers)` with worker `<host>-<i>`: if `<home>/<run>/<host>-<i>/worker.pid` names a live pid whose `/proc/<pid>/cmdline` contains `--worker <host>-<i>`, skip; otherwise remove the stale pid file and start `nohup <home>/repo/.venv/bin/python -m hexaz.selfplay --hub <url> --run <run> --token-file <home>/<run>/token.txt --worker <host>-<i> --home <home> > <home>/<run>/<host>-<i>/worker.log 2>&1 &`.
    - `stop_script(home, run, force) -> str`: creates `<home>/<run>/STOP`; with `force`, also kills the pids in that run's `worker.pid` files only.
    - `status_script(home, run) -> str`: one line per worker of that run: name, alive yes/no, last log line.
  - Commands: `start <run>`, `stop <run> [--force]`, `status <run>` (hub `/status` plus each host's `status_script` output). `<run>` must equal `[hub] run` (else exit 1). The token never goes in the repo.
  - `docs/FARM.md`: how to start the hub and trainer on the GPU box, start/stop the workers, and resume after a crash.
- Acceptance checks:
  - `farmctl` parses `farm.example.ini`; a `<run>` different from `[hub] run` is refused.
  - Local start–stop–start (no SSH): a hub thread on `127.0.0.1` with a tiny run; `bash -s` runs `start_script` with a temp `home` and `workers=2` (the test makes `<home>/repo/.venv/bin/python` a symlink to `sys.executable`): two workers run and push shards; running `start_script` again starts no extra worker; `stop_script` makes both exit; a pid file pointing at a dead pid doesn't block the next `start_script`, which also clears the old `STOP`; `stop_script` for a different run leaves these workers running.
  - By hand: `farmctl check` and `deploy` to one real host.
- Depends on: M13b

### M13d: Farm interrupt/restart proof · impl: claude · tests: claude
- Build: run the proof on the real farm: a small run (`hex4_tiny` or `hex5_smoke`) with the hub and trainer on the GPU box and workers on ≥ 2 other machines, started with `farmctl start`. On each worker host, check that the token file exists and that the worker log shows the same run name as the hub. Kill a worker mid-upload, let it retry, kill and restart the trainer, `farmctl stop`, then `farmctl start` again. Record the result in `docs/FARM.md`.
- Acceptance checks:
  - Automated end-to-end on one machine: hub thread + trainer + 2 workers via `HubClient`; a worker's upload is cut mid-body (a test hook or a raw socket sending half the body) and retried; the trainer is killed without saving and restarted. Afterwards no shard id appears twice in the committed ledger, `games_ingested` equals the sum of `n_games` over the ledger's shards, every shard in `games/` is in the ledger exactly once (after one more `ingest()`), and training continues past the restart.
  - By hand (recorded in `docs/FARM.md`): the same on the real farm, `farmctl status` showing every worker, and the stop–start cycle.
- Depends on: M13c

### M14: Arena and fixed baseline · impl: junior · tests: junior
- Build: the rest of `hexaz/arena.py`.
  - `rollout_value(state, rng) -> float`: for a terminal state, `terminal_value()`. Otherwise shuffle the empty cells with `rng` (a `random.Random`) and assign them alternately, starting with the side to move (swap never played); the full board has exactly one connected winner, found with one win check at the end (no early stop, so the result is the same either way). Returns `+1.0` if the side to move at `state` won, else `-1.0`.
  - `RolloutEvaluator(seed)`: uniform priors over legal actions; value = `rollout_value(state, self.rng)`. `self.rng = random.Random(seed)`; `reseed(seed)` replaces it.
  - `Player(name, evaluator, sims, temperature=0.0, seed=0)`. Players come from spec strings via `make_player(spec, run_dir, n)`: `"baseline"` → `RolloutEvaluator`, `sims=BASELINE_SIMS`, temperature 0; `"ckpt:<step>[:sims=<k>][:temp=<t>]"` → `NetEvaluator` on `runs/<run>/ckpt/ckpt_<step>.pt`, default sims 64.
  - `make_openings(n, count, seed)`: `count` distinct single Black opening cells, seeded; `ValueError` if `count > n*n` or `count < 1`. `play_match_game(black, white, n, swap_rule, opening, rng) -> winner`: plays the opening, then alternates with `MCTS(..., leaf_batch=1)` (no noise) and `select_action(visits, player.temperature, rng)`.
  - `run_match(a, b, n, swap_rule, openings, seed) -> dict`: each opening twice, once with `a` as Black and once as White. **RNG lifetime:** game `g` (0-based, in play order) uses `rng = random.Random(seed * 1_000_003 + g)` for move selection, and before it starts each player's evaluator with a `reseed` method is reseeded with `seed * 1_000_003 + g + 500_000 * (0 for a, 1 for b)`. So any single game is reproducible on its own. Returns `{"a", "b", "n", "swap_rule", "openings", "games", "a_wins", "a_winrate", "a_as_black_wins", "a_as_white_wins", "seed", "time"}`; every field except `time` is deterministic. `append_result(run_dir, result)` appends to `arena/results.json` atomically.
  - CLI: `python -m hexaz.arena runs/<run> --a SPEC --b SPEC [--swap off|on|both] [--openings 16] [--seed 0]`, printing the result(s) and appending them.
- Acceptance checks:
  - `run_match` plays exactly `2 * len(openings)` games, colours balanced, and two runs with the same seed give equal dicts once `time` is removed.
  - Rollout signs: on non-terminal 3x3 positions with two empty cells whose result doesn't depend on which cell each side gets (hand-computed, checked in the test by playing both fills), `rollout_value` returns that result for every seed — one position where the side to move wins (+1) and one where it loses (-1); on a terminal state it equals `terminal_value()`. On a 5x5 position where the side to move has a full column except one cell and it is their move, the mean over 200 seeds is > 0.5.
  - Rollouts change search: on a fixed 4x4 position, `MCTS(RolloutEvaluator(0)).search(state, 64)` gives a visit distribution different from `MCTS(UniformEvaluator()).search(state, 64)`, and its most-visited move is a solver winning move (pick the position so this holds with seed 0 and fix it in the test).
  - `make_openings(3, 10, 0)` raises `ValueError`.
  - A player whose evaluator is the solver (stub returning a winning move as prior 1.0) beats the baseline on 3x3 in every game it plays as Black from a winning opening, and the counts add up.
  - `append_result` keeps earlier results; `make_player` parses every spec form and rejects bad ones with `ValueError`.
- Depends on: M5, M7, M10a

### M15: 7x7 training runs · impl: claude · tests: none
- Build: run short 7x7 runs on the farm (each ≤ about 1 day of farm time), in fresh run dirs from `configs/hex7_*.toml` variants (start with `hex7_short`; at most 3 variants, e.g. sims or net size, chosen from M10c's numbers; the net size must be one M12 timed within budget). Every few hours, and at the end, run `hexaz.arena` for the latest checkpoint vs `baseline` in both swap modes (16 openings), and for checkpoints spaced across the run vs each other. Write `docs/TRAINING.md`: each run's config, farm time, games, steps, the curve of win rate vs baseline, and 4–6 candidate checkpoints for the levels with their arena numbers.
- Acceptance checks (by hand):
  - At least one run's best checkpoint wins ≥ 90% vs the baseline over the paired openings in both swap modes, **or** `docs/TRAINING.md` says the bar wasn't met and which snapshot is best (Q8).
  - Candidate checkpoints span clearly different strengths (the weakest should lose to the strongest most of the time). All candidates come from one run (the one picked for shipping), at distinct steps.
- Depends on: M10c, M12, M13d, M14

### M16: Board page (human vs human) · impl: claude · tests: junior
- Build: `web/index.html`, `web/style.css`, `web/ui.js`. Establishes the UI patterns later milestones copy.
  - Pure helpers exported from `ui.js`: `cellCenter(r, c, size, margin) -> {x, y}` with `x = margin + size*√3*(c + r/2)`, `y = margin + size*1.5*r` (pointy-top hexes, rows shifting right going down, matching `NEIGHBOR_OFFSETS`); `hexPoints(cx, cy, size) -> string` (6 corners at 30° + 60°k, SVG `points` format); `boardPixelSize(n, size, margin) -> {width, height}`; `statusText(state) -> string` ("Black to move", "White to move", "Black wins!", "White wins!").
  - `init(root)`: builds an SVG board (n from the page state, 7 by default) with coloured edge bands (Black's top/bottom, White's left/right), clickable empty cells, a status line, a **Swap** button shown only when swap is available, and a **New game** button. Hot-seat play through `hex.js`. The board scales to the viewport width (usable on a phone, no horizontal scroll at 360 px).
- Acceptance checks:
  - Automated (`web/test/M16.test.js`, helpers only): neighbouring cells per `NEIGHBOR_OFFSETS` are exactly `size*√3` apart and non-neighbours are further; `boardPixelSize` contains every hex; `hexPoints` gives 6 points; `statusText` covers all four cases; importing `ui.js` in node doesn't touch the DOM.
  - By hand: a full hot-seat game with a swap on desktop and phone; the winner banner; the edge colours match who connects which sides.
- Depends on: M4b

### M17: Search worker, lifecycle and first AI opponent · impl: codex · tests: claude
- Build:
  - `web/worker.js` finished: handles `load`, `search`, `cancel` exactly per the §2.6 worker protocol and worker rules (ids, superseded loads, session disposal, search stopping, `yieldEvery`). `createWorkerHandler({createSession, post})` returns `onMessage(msg)`; `createSession(modelUrl)` is async and returns `{run(feeds), release()}` (ORT in the browser, a stub in tests). Search sends `progress` every 16 sims, then `result` with `action = selectAction(visits, temperature, mulberry32(seed))`. A thrown error becomes `{type: "error", id, message}`.
  - `web/search_client.js`: `SearchClient(worker)` (anything with `postMessage` and `onmessage`/`onerror`) with `load(modelUrl, n) -> Promise`, `search(req, onProgress) -> Promise<result | null>`, `cancel()`, exactly per the §2.6 client rules. `onProgress` is only called for the current search id.
  - In `ui.js`: a "vs AI" mode where the human is Black and the AI plays White using the first level for the current size in `models/manifest.json` (the `dev` level until M19/M20). A new game or a settings change calls `cancel()` and bumps `gameId`; the UI applies a result only if the promise resolved non-null **and** its `gameId`/`ply` equal the board's current ones. The board is locked while the AI thinks.
- Acceptance checks (`web/test/M17.test.js`). Worker and client are wired through a real `MessageChannel` (node global): the handler's `post` is `port1.postMessage`, the client's worker is `port2`, so every message goes through actual asynchronous delivery. Stub sessions return fixed logits after an optional delay.
  - Out-of-order loads: two `load`s for the same size where the first session is slower → the first `load()` resolves `null`, the second resolves `{n, ms}`, the first session's `release()` was called, and a following search uses the second session (stub sessions are distinguishable by their logits).
  - Two searches for the same `gameId`/`ply`: the first resolves `null`, only the second resolves with a result, and the first's `progress` after the second was sent never reaches the second's `onProgress`.
  - `cancel()` mid-search: the promise resolves `null` and the worker posts a `result` with `stopped: true` within `yieldEvery` sims of the cancel (count the stub's `run` calls after the cancel).
  - Stale error: a search whose session throws after a newer search was issued → the old promise resolved `null`, the new one isn't rejected. A load error rejects only that load. A worker `error` event rejects every pending promise.
  - Search with no session loaded → rejects.
  - The worker's chosen action is legal for the position, for both colours and with swap available.
  - By hand: play a game vs the dev model in a browser; New game mid-think never shows an old move on the new board.
- Depends on: M12, M16

### M18: Heatmap, swap share and win estimate · impl: junior · tests: junior
- Build: in `ui.js`, following M16/M17's patterns:
  - Helpers: `visitShares(visits, n) -> {cells: number[n*n], swap: number}` (each visit / total; all zeros if total is 0; cells + swap sum to 1); `heatOpacity(share, maxShare) -> number` in [0, 0.85] (`0.85 * share / maxShare`, 0 if `maxShare` is 0); `aiWinPercent(q, aiIsRootMover) -> integer` = `round(100 * (1 + qAi) / 2)` with `qAi = aiIsRootMover ? q : -q`; `winText(percent, label="AI's chance to win") -> string` like `"AI's chance to win: 63%"`; `swapButtonState(swapAvailable, humanToMove, swapShare) -> {visible, enabled, label}`: visible iff `swapAvailable`; enabled iff also `humanToMove`; label `"Swap"` when `swapShare` is `null`, else `"Swap <round(100*swapShare)>%"`. So when the AI is the one deciding whether to swap, the button is shown **disabled (read-only)** with the AI's live swap share.
  - Rendering: on every `progress`/`result` for the current position, draw a heat layer over empty cells using `--heat` with `heatOpacity`, write the percentage on the top 3 cells, render the Swap button from `swapButtonState` (share from `visitShares(...).swap`), and update the win estimate line. Clear the heatmap and set the swap share back to `null` when the position changes.
- Acceptance checks (`web/test/M18.test.js`):
  - `visitShares` sums to 1 (within 1e-9) whenever total > 0, puts swap visits only in `swap`, and gives all zeros for all-zero visits.
  - `aiWinPercent(0.5, true) == 75`, `aiWinPercent(0.5, false) == 25`, `aiWinPercent(-1, true) == 0`; `heatOpacity` stays in range.
  - AI-root swap position: 7x7, swap on, moves `[3]`, AI (White) to move, visits with `visits[49] = 30` out of 100 → `visitShares(...).swap == 0.3` and `swapButtonState(true, false, 0.3)` is `{visible: true, enabled: false, label: "Swap 30%"}`; `swapButtonState(true, true, null)` is enabled with label `"Swap"`; `swapButtonState(false, ...)` is not visible.
  - By hand: the heatmap follows the search live; the read-only swap share shows while the AI (as White) decides whether to swap; the win estimate doesn't flip between turns.
- Depends on: M17

### M19: Exhibit flow: self-play demo, Play Against AI, levels · impl: claude · tests: claude
- Build: in `ui.js`, `web/controller.js` (and `index.html`/`style.css` as needed):
  - **Dev manifest first:** replace `web/models/manifest.json` with a deterministic 4-level dev manifest for size 7, all pointing at `hex7_dev.onnx`: `beginner` (sims 8, temperature 1.0), `casual` (32, 0.5), `strong` (100, 0), `max` (200, 0), `swap_modes: ["off", "on"]`, `eval: {}`. M20b replaces it with the real one. This makes the whole flow runnable before training is done.
  - **Demo on load:** the AI plays itself on 7x7 using the strongest level in the manifest (both sides), with the heatmap, a "Black's chance to win" line, about 400 ms between moves, and a new game 3 s after each finish, using the default swap mode (§2.6). Visible header button **Play Against AI**.
  - **Timers:** every pending demo timer (the 400 ms move delay and the 3 s restart) is held by the controller and cleared with `clearTimeout` when leaving demo mode, on restart, and on any new game; a cleared timer never fires a move.
  - **Play Against AI:** stops the demo (cancel + clear timers), starts a game with the human as Black vs **Beginner**, with the default swap mode (§2.6).
  - **Escalation:** when the human wins, a prompt: "You beat <Level>! Try <Next level>?" with Yes (new game at the next level) and Not now. After beating Max: "You beat the strongest AI!". When the AI wins: "Rematch" and "Easier" (if not Beginner).
  - **Pickers:** difficulty picker (the manifest's levels, in order), size picker (sizes in the manifest only), swap toggle (shown only if the size's `swap_modes` has both). Changing any of them during a game asks for confirmation, then starts a new game (cancelling any search); nothing changes mid-game. A "Watch AI vs AI" link returns to the demo.
  - Level settings (`sims`, `temperature`) come from the manifest entry.
  - A pure, exported state machine `nextUiState(state, event) -> state` in `controller.js` holds the mode/level/prompt logic (modes `demo`, `play`, `prompt`; events `start_play`, `human_won`, `ai_won`, `accept_next`, `decline`, `rematch`, `easier`, `pick_level`, `pick_size`, `toggle_swap`, `confirm`, `cancel_change`, `watch_demo`). `decline` ("Not now") goes back to `play` mode with the finished board shown and the same level; `rematch` starts a new game at the same level; `easier` starts a new game one level down.
  - `createController(deps)` (§2.6) drives everything without the DOM: it owns the state, the `SearchClient`, the board, the timers, and calls `render(viewModel)`; it exposes `clickCell(a)`, `clickSwap()`, `clickButton(name)`. `ui.js` only renders the view model and forwards clicks.
- Acceptance checks:
  - Automated (`web/test/M19.test.js`, `nextUiState`): load → `demo`; `start_play` → `play` at `beginner`; `human_won` at `casual` → prompt offering `strong`; `accept_next` → `play` at `strong` with a new `gameId`; `decline` → `play`, same level, no new game; `human_won` at `max` → final message, no next level; `ai_won` → prompt with `rematch` (same level, new `gameId`) and `easier` (one level down), and no `easier` at `beginner`; `pick_level` mid-game → confirmation pending, then `confirm` → new game at that level, or `cancel_change` → unchanged; swap default is `off` for 7 and `on` for 9 when both are allowed, and the only mode when one is; the toggle is hidden with one mode.
  - Automated (`createController` with a fake client returning scripted moves, fake `setTimeout`/`clearTimeout` that record and fire on demand, and a recording `render`): a scripted game where the human wins at `beginner` reaches the "Try Casual?" prompt; `accept_next` starts a `casual` game; a scripted AI win shows Rematch/Easier; `start_play` during the demo clears every pending timer (firing the recorded callbacks afterwards changes nothing) and cancels the search; `watch_demo` restarts the demo with exactly one pending timer.
  - By hand: the full flow on desktop and phone (demo → play → win → escalate; pick a level; toggle swap mid-game with confirm).
- Depends on: M18

### M20: Level qualification script · impl: junior · tests: junior
- Build: `scripts/pick_levels.py` with this fixed contract (logic in importable functions; `main()` only parses args):
  - **Input** (`--levels <toml>`): top-level keys `board_size` (int), `run` (one run name for all levels), `max_sims` (int, copied from `docs/SPIKE.md`'s `max_sims_7`), `swap_modes` (list ⊆ `["off", "on"]`); then exactly four tables `[beginner]`, `[casual]`, `[strong]`, `[max]`, each with `step`, `sims`, `temperature`. `load_levels(path) -> dict` raises `ValueError` if a key is missing or unknown, if the steps aren't strictly increasing from `beginner` to `max` (four distinct snapshots of one run), if any `sims > max_sims`, if `swap_modes` is empty or has other values, or if a checkpoint file `runs/<run>/ckpt/ckpt_<step:07d>.pt` doesn't exist.
  - **Evaluation:** `evaluate(levels, openings, seed, match_fn=run_match) -> dict`: for each adjacent pair (weaker, stronger) and each mode in `swap_modes`, `match_fn(stronger_player, weaker_player, n, swap_rule, openings, seed)` with players from `make_player(f"ckpt:<step>:sims=<k>:temp=<t>", run_dir, n)` (the exact shipped settings); a gap **passes** if the stronger level's `a_winrate >= 0.60`. Also each level vs `baseline` per mode — **report only**, never a failure (the 90% bar belongs to M15). Returns `{"gaps": [{pair, mode, winrate, passed}], "vs_baseline": {level: {mode: winrate}}, "passed": bool}`.
  - **Output** (`--out web/models`, `--ort-version-file web/vendor/ort/VERSION`): only if `passed` (or `--allow-fail`). Exports each level to a temp dir with `export_onnx` and `parity_check` (≤ 1e-4, else exit 1), names it `hex<n>_<level>_<sha8>.onnx`, moves the files into `--out`, removes `hex*_dev.onnx` and older `hex<n>_*.onnx` files not in the new manifest, and writes `manifest.json` **last** (§2.6; `swap_modes` from the input, identical for all levels; `eval` = `{"vs_baseline": {mode: winrate}, "vs_prev": {mode: winrate}}`, `vs_prev` absent for `beginner`). Prints a table.
  - **Exit codes:** 0 written; 1 a gap failed (nothing written to `--out`) or parity failed; 2 invalid levels file.
- Acceptance checks (tiny 4x4 checkpoints made in the test via `save_checkpoint` in a temp `runs/` dir, a temp levels file and a temp VERSION file):
  - Valid input with a `match_fn` stub returning fixed win rates of 0.7 for every gap: exit 0; the manifest matches §2.6 with levels in order, every `file` exists and matches `hex4_<level>_[0-9a-f]{8}\.onnx` whose 8 hex chars are the start of its sha256; `eval` holds the stubbed numbers; no `*_dev.onnx` remains; exported files pass parity < 1e-4.
  - Injected gap failure (stub returns 0.55 for `casual` vs `beginner` in `"on"`): exit 1, `--out` unchanged (byte-identical listing and contents); with `--allow-fail` it writes the manifest and the failed gap shows `passed: false`.
  - A baseline win rate of 0.2 (stubbed) does not fail the run.
  - `load_levels` rejects: non-increasing steps, `sims > max_sims`, a missing checkpoint, an unknown key, `swap_modes = ["maybe"]` (exit 2 from `main`).
- Depends on: M11, M12, M14

### M20b: Pick and qualify the shipped levels · impl: claude · tests: none
- Build: from M15's candidates of the chosen run, write `configs/levels_hex7.toml` (Beginner low sims, e.g. 8, and temperature ≥ 0.5; all `sims <= max_sims_7`), run `scripts/pick_levels.py --levels configs/levels_hex7.toml --out web/models`, and record the table in `docs/LEVELS.md`. If gaps fail, retune (other steps or sims of the same run) at most twice.
- Acceptance checks (by hand):
  - `pick_levels.py` exits 0 and `web/models/` holds the four levels and the manifest; commit them.
  - **If four levels can't qualify after two retunes:** don't ship; write the failing tables to `docs/LEVELS.md`, mark M20b BLOCKED in STATUS.md, and ask the user to choose between (a) the outline's swap-on-only fallback (`swap_modes = ["on"]`, which hides the toggle), (b) more training, or (c) holding the release. The user decides; Claude doesn't pick the fallback alone.
- Depends on: M15, M20

### M21: Ship-ready 7x7 build · impl: junior · tests: junior
- Build:
  - `vercel.json` at the repo root: static output from `web/` (`"outputDirectory": "web"`, no build command, no framework), `Content-Type: application/wasm` for `*.wasm`. Cache headers: `Cache-Control: public, max-age=31536000, immutable` for `/vendor/ort/:version/(.*)` and for `/models/(.*)_([0-9a-f]{8}).onnx` (both have versioned names); `Cache-Control: no-cache` for `/models/manifest.json` and for every `.html`/`.js`/`.css` file, so a new release is picked up on the next visit.
  - Delete `web/spike/` (the numbers stay in `docs/SPIKE.md`).
  - `docs/DEPLOY.md`: how to deploy (Vercel from the repo), how to release new models (run `pick_levels.py`, commit, deploy; the new hashed names plus the `no-cache` manifest make clients switch), and a placeholder section for the AI Playground integration that M22 fills in.
- Acceptance checks:
  - Automated (`tests/milestones/test_M21.py`): every file listed in `manifest.json` exists, is < 2 MB, and its name's 8 hex chars match its sha256; `ort_version` equals `web/vendor/ort/VERSION`, the folder `web/vendor/ort/<VERSION>/` exists and `web/worker.js` contains the string `vendor/ort/<VERSION>/`; the manifest has exactly the 4 levels for size 7, all with the same `swap_modes`; no `*_dev.onnx` remains and `web/spike/` is gone; no `web/` HTML/JS/CSS file contains an absolute URL path (`src="/`, `href="/`, `fetch("/`, `import ... from "/`); `vercel.json` parses, sets `outputDirectory` to `web`, marks `manifest.json` `no-cache`, and marks only versioned paths `immutable`.
  - By hand: `python -m http.server` one level above `web/` and the full M19 flow works at `/web/`.
- Depends on: M19, M20b

### M22: Deploy and live verification · impl: claude · tests: none
- **External dependency (owner: the user):** how the exhibit joins the AI Playground on keithbsmith.com (a link, an iframe, or a subpath rewrite) and, for the last two, access to that site's repo or Vercel project. Completion check for the dependency: the user's answer recorded in `_dev/DECISIONS.md`. Claude asks for it in STATUS.md as soon as M21 starts, and M22 waits for it.
- Build: deploy the repo to Vercel; do the agreed AI Playground integration; fill in `docs/DEPLOY.md`'s integration section.
- Acceptance checks (by hand, recorded in `docs/DEPLOY.md`):
  - On the live URL (reached from the AI Playground): the page on a phone meets the M12 budgets (cold load < 5 s, AI move < 2 s at Max), and the full M19 flow works; response headers match `vercel.json` (`no-cache` manifest, `immutable` model and ORT files, `application/wasm`).
  - Model update, on the production URL (preview URLs don't share the phone's cache): with the phone having loaded the live page, deploy a test release where one level uses a different checkpoint step from M20b's candidates (re-run `pick_levels.py` with `--allow-fail` into the repo, so its file gets a new hash), reload on the same phone, and confirm in the remote-debugging network log that the new model file is fetched and the old one isn't requested. Then deploy the real release again and confirm the same switch back.
- Depends on: M21
