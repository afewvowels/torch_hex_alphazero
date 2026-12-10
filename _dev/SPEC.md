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
- State-of-the-art strength, native/C++ speedups (unless the M10b measurements demand them), cloud/Kubernetes, mobile apps, training in the browser, and user-uploaded models.

## 2. Fixed names

Everything below is fixed. Don't rename it, and don't add parallel versions of it. If a milestone needs a name that isn't here, it uses the closest pattern here and lists the new name in STATUS.md.

### 2.1 Environment and referee
- Python ≥ 3.11 (`tomllib`), with packages in `requirements.txt`: `torch`, `numpy`, `onnx`, `onnxruntime`, `pytest`. Install with `pip install -r requirements.txt` into `.venv/`.
- Node ≥ 20, no npm dependencies for tests. `web/package.json` = `{"private": true, "type": "module"}`.
- `pyproject.toml`: package `hexaz`, plus the pytest config `markers = ["slow: long-running, excluded from the referee"]` and `testpaths = ["tests"]`.
- **Referee:** `scripts/referee.sh M<n>` runs `python -m pytest -q -m "not slow" tests/`, then `node --test web/test/*.test.js` (if any match). It prints `RESULT: PASS` or `RESULT: FAIL (<pytest|node|missing test>)` as its **last line**, and exits 0 or 1. Given `M<n>`, it also fails with `missing test` unless `tests/milestones/test_M<n>.py` or `web/test/M<n>.test.js` exists, except for milestones tagged `tests: none` (the script keeps that list in a `NO_TEST_MILESTONES` variable: `M10b M12 M15`).
- **Milestone tests:** `tests/milestones/test_M<n>.py` (Python) and `web/test/M<n>.test.js` (JS), written by the test-writer. They are read-only for implementers. Ordinary unit tests go in `tests/test_<module>.py` and `web/test/<module>.test.js`.
- Git-ignored: `.venv/`, `runs/`, `farm.ini`, `__pycache__/`, `.tmp_*`. Everything in `web/` is committed (including the M12 `*_dev.onnx` models, so a preview deploy can serve them).

### 2.2 Python package `hexaz/`
| File | Public names |
|---|---|
| `hexaz/__init__.py` | `__version__ = "0.1.0"` |
| `hexaz/config.py` | `DEFAULTS`, `load_config(path) -> dict`, `save_config(cfg, path)` |
| `hexaz/runio.py` | `atomic_write_bytes(path, data)`, `atomic_write_json(path, obj)`, `read_json(path, default=None)`, `sha256_file(path) -> str`, `ckpt_name(step) -> str`, `RunPaths` (dataclass), `run_paths(run_dir) -> RunPaths`, `is_tmp(name) -> bool` |
| `hexaz/game.py` | `BLACK = 1`, `WHITE = -1`, `EMPTY = 0`, `NEIGHBOR_OFFSETS`, `swap_action(n)`, `HexState`, `rot180_action(n, a)`, `augment_rot180(planes, pi, mask)` |
| `hexaz/solver.py` | `solve(state) -> bool`, `winning_moves(state) -> list[int]` |
| `hexaz/mcts.py` | `MCTS`, `SearchResult`, `select_action(visits, temperature, rng) -> int`, `NetEvaluator`, `StubEvaluator`, `UniformEvaluator` |
| `hexaz/model.py` | `HexNet`, `make_net(cfg) -> HexNet`, `save_checkpoint(path, net, optimizer, step, cfg)`, `load_net(path, device="cpu") -> (HexNet, dict)` |
| `hexaz/selfplay.py` | `play_game(evaluator, n, swap_rule, cfg, rng) -> (samples, record)`, `write_shard(out_dir, worker, samples_list, meta) -> (shard_id, path)`, `read_shard(path) -> (arrays, meta)`, `new_shard_id(worker) -> str`, `worker_main(...)`, CLI `python -m hexaz.selfplay` |
| `hexaz/train.py` | `ReplayBuffer`, `Trainer`, `policy_value_loss(...)`, CLI `python -m hexaz.train` |
| `hexaz/farm.py` | `ChecksumError`, `LocalTransport`, `HubClient`, `serve_hub(run_dir, host, port, token)`, CLI `python -m hexaz.farm hub ...` |
| `hexaz/arena.py` | `RolloutEvaluator`, `Player`, `play_match_game(...)`, `make_openings(n, count, seed)`, `run_match(...)`, `append_result(run_dir, result)`, `load_heldout(path)`, `solver_accuracy(evaluator, positions, n, sims) -> float`, `make_player(spec, run_dir, n)`, `BASELINE_SIMS = 200`, CLI `python -m hexaz.arena` |
| `hexaz/export.py` | `export_onnx(net, n, out_path)`, `parity_check(net, onnx_path, n, count=50, seed=0) -> float`, `write_manifest(out_dir, sizes, ort_version)`, CLI `python -m hexaz.export` |

Scripts: `scripts/referee.sh`, `scripts/make_fixtures.py`, `scripts/make_heldout.py`, `scripts/run_local.py`, `scripts/bench_selfplay.py`, `scripts/farmctl.py`, `scripts/pick_levels.py`. Farm config: `farm.example.ini` (committed) and `farm.ini` (ignored).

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

Unknown keys are a `ValueError`. Committed configs: `configs/hex4_tiny.toml` (board_size 4, blocks 2, channels 32, sims_selfplay 64, swap_mix 0.0, batch_size 128, window_games 2000, ckpt_every 200, min_buffer_games 20) and `configs/hex7_short.toml` (the defaults).

### 2.5 Run directory (storage layout)
```
runs/<run>/
  config.toml
  token.txt                      hub token (farm only)
  latest.json                    {"step": int, "file": "ckpt/ckpt_0001500.pt", "sha256": hex, "board_size": n}
  ingested.json                  {"step": int, "shards": [ids], "rejected": [ids], "games_ingested": int}
  train_log.csv                  step,policy_loss,value_loss,games_ingested,unix_time
  STOP                           if present: trainer saves and exits
  ckpt/ckpt_<step:07d>.pt        never overwritten
  games/<shard_id>.npz           shard_id = <worker>_<uuid4 hex, 32 chars>
  workers/<worker>/outbox/       shards waiting to be pushed (local workers)
  arena/results.json             list of match result dicts
```
- **Atomic writes:** `runio.atomic_write_*` writes `.tmp_<basename>.<uuid4hex>` in the same directory, `fsync`s it, then `os.replace`s it. Every directory scan ignores names where `is_tmp(name)` is true (they start with `.tmp_`).
- **Publish order (trainer):** checkpoint file, then `latest.json`, then `ingested.json`.
- **Checkpoint `.pt`:** `{"model": state_dict, "optimizer": state_dict, "step": int, "config": dict, "board_size": int}`.
- **Shard `.npz`:** arrays `planes` (`uint8 [T,4,n,n]`), `pi` (`float32 [T,n*n+1]`, canonical), `mask` (`uint8 [T,n*n+1]`, canonical), `z` (`float32 [T]`), and `meta` (0-d str array holding JSON: `shard_id, run, worker, board_size, swap_mix, ckpt_steps (list, one per game), n_games, n_positions, created`). `read_shard` returns `planes` as float32 and `mask` as bool.

### 2.6 Web (`web/`)
| File | Contents |
|---|---|
| `web/index.html` | page shell; loads `ui.js` as a module |
| `web/style.css` | styles; colours as CSS variables `--black-stone`, `--white-stone`, `--black-edge`, `--white-edge`, `--heat` |
| `web/hex.js` | `BLACK, WHITE, EMPTY, NEIGHBOR_OFFSETS, swapAction(n), rot180Action(n,a)`, class `HexState` (`constructor(n, swapRule=false)`, `static fromMoves(n, swapRule, moves)`, fields `n, swapRule, board (Int8Array n*n), toMove, moves, winner`, methods `legalActions(), swapAvailable(), play(a), isTerminal(), terminalValue(), encode() -> Float32Array(4*n*n), legalMask() -> Uint8Array(n*n+1), toCanonicalAction(a), fromCanonicalAction(a), decodePolicy(canonicalArray)`) |
| `web/mcts.js` | class `MCTS` (`constructor(evaluate, {cPuct=1.5})`, `async search(state, sims, {onProgress, shouldStop, progressEvery=16}) -> {visits: Float64Array, q, stopped}`), `selectAction(visits, temperature, rng)`, `stubEvaluate(state)`, `mulberry32(seed)` |
| `web/worker.js` | module Web Worker; `createWorkerHandler(deps)`; protocol below |
| `web/search_client.js` | class `SearchClient` (main-thread side of the protocol) |
| `web/ui.js` | `init(root)` plus pure exported helpers (named per milestone); no DOM access at import time |
| `web/vendor/ort/` | pinned onnxruntime-web files; `web/vendor/ort/VERSION` holds the exact version string |
| `web/models/` | `hex<N>_<level>.onnx`, `manifest.json` |
| `web/spike/index.html`, `web/spike/spike.js` | the M12 throwaway spike page |
| `web/test/` | node tests |

- **Worker protocol.** Main → worker: `{type:"load", modelUrl, n}`, `{type:"search", gameId, ply, n, swapRule, moves, sims, temperature, seed}`, `{type:"cancel"}`. Worker → main: `{type:"loaded", n, ms}`, `{type:"progress", gameId, ply, visits, q, sims}`, `{type:"result", gameId, ply, action, visits, q, sims, ms}`, `{type:"error", message}`. `visits` is a plain array in real action order, length `n*n+1`. `q` is the root Q from the perspective of the side to move at the root.
- **Manifest:** `{"ort_version": "<VERSION>", "sizes": {"7": [{"level", "name", "file", "sims", "temperature", "swap_modes", "eval"}]}}`. Level ids, in order, are `beginner`, `casual`, `strong`, `max`, with names `Beginner`, `Casual`, `Strong`, `Max`. `swap_modes` ⊆ `["off", "on"]`. `eval` is the arena summary for that level.
- All URLs in web files are relative (the page must work under any subpath).

### 2.7 Docs written by milestones
`docs/BENCH.md` (M10b), `docs/SPIKE.md` (M12), `docs/FARM.md` (M13b), `docs/TRAINING.md` (M15), `docs/DEPLOY.md` (M21). `configs/levels_hex7.toml` (M20).

## 3. Milestones

### M0: Project skeleton, config, storage helpers, referee · impl: claude · tests: junior
- Build:
  - `requirements.txt`, `pyproject.toml` (§2.1), `.gitignore` (§2.1), `hexaz/__init__.py`, `web/package.json`, empty `tests/fixtures/`, `tests/milestones/`, `web/test/` (with `.gitkeep`), and a `README.md` with setup and referee commands.
  - `hexaz/config.py`: `DEFAULTS` exactly as §2.4. `load_config(path)` reads TOML with `tomllib`, raises `ValueError` naming any unknown key, fills missing keys from `DEFAULTS`, sets `run` to the file stem if absent, and checks `2 <= board_size <= 13`. `save_config(cfg, path)` writes `key = value` lines (strings quoted, floats with `repr`, bools as `true`/`false`) through `atomic_write_bytes`; loading it back gives an equal dict.
  - `configs/hex4_tiny.toml` and `configs/hex7_short.toml` (§2.4).
  - `hexaz/runio.py`: everything in §2.2 with the §2.5 temp-file rule. `RunPaths` fields: `root, config, token, latest, ingested, train_log, stop, ckpt_dir, games_dir, workers_dir, arena_dir, arena_results`. `run_paths()` doesn't create directories; `RunPaths.ensure()` creates `ckpt_dir`, `games_dir`, `workers_dir`, `arena_dir`.
  - `scripts/referee.sh` as §2.1 (bash, `set -u`, runs from the repo root whatever the cwd, uses `.venv/bin/python` if it exists else `python3`).
- Acceptance checks:
  - `scripts/referee.sh M0` prints `RESULT: PASS` as its last line with exit 0 when `tests/milestones/test_M0.py` exists and passes; it prints `RESULT: FAIL (missing test)` and exits 1 for `M99`.
  - `load_config` on both committed configs gives the §2.4 values; an unknown key raises `ValueError`; `save_config` then `load_config` round-trips.
  - `atomic_write_json` then `read_json` round-trips; `read_json` of a missing file returns the default; no `.tmp_` file is left behind; `is_tmp(".tmp_x.json.ab12")` is true and `is_tmp("x.json")` false.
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

### M2: Canonical encoding and augmentation · impl: claude · tests: claude
- Build: add to `HexState`: `to_canonical_action(a)`, `from_canonical_action(a)`, `encode()`, `legal_mask()`, `decode_policy(canonical_vec) -> np.ndarray` (real order: `real[a] = canonical[to_canonical_action(a)]`), all exactly as §2.3. Add module functions `rot180_action(n, a)` and `augment_rot180(planes, pi, mask) -> (planes, pi, mask)` (works on one sample `[4,n,n]`, `[n*n+1]`, `[n*n+1]`, returns new arrays).
- Acceptance checks:
  - For Black to move, `encode()` planes 0/1 equal `board == BLACK` / `board == WHITE`. For White to move, plane 0 equals `(board == WHITE).T` and plane 1 `(board == BLACK).T`.
  - In canonical view the side to move always connects top↔bottom: for 50 random finished games, rebuilding a board from the last mover's planes shows plane 0 connects row 0 to row n-1.
  - Planes 2/3 for the four cases: rule off; rule on at move 0; rule on at move 1 (swap available); rule on after swap. Plane 3 is 1 only in the "move 1, rule on" case.
  - `legal_mask()[to_canonical_action(a)] == 1` exactly for `a` in `legal_actions()`; `SWAP` maps to itself; both maps are inverses for every action and both colours.
  - `decode_policy` of a one-hot canonical vector at `to_canonical_action(a)` is one-hot at `a`.
  - `augment_rot180` applied twice is the identity; it keeps `SWAP` entries fixed; and it agrees with encoding the rotated game (play the rotated move list on a fresh state, for games without swap; and for a game with an off-diagonal swap, check against hand-computed planes).

### M3: Exact solver (≤ 4x4) · impl: junior · tests: junior
- Build: `hexaz/solver.py`. `solve(state) -> bool` returns whether the side to move wins with perfect play. Negamax over `state.legal_actions()`, stopping at the first winning move, memoised in a module-level dict keyed by `(n, swap_rule, board.tobytes(), to_move, swap_available)`. A terminal state returns `False`. `winning_moves(state)` returns every legal action `a` where `state.play(a)` is terminal or `not solve(state.play(a))`, ascending. Raises `ValueError` if `n > 4`.
- Acceptance checks:
  - Empty boards with `swap_rule=False`, n = 2, 3, 4: `solve` is `True` (first player wins).
  - 2x2: `winning_moves(empty) == [1, 2]`. 3x3: `winning_moves(empty) == [2, 4, 6]` (the short diagonal `(0,2),(1,1),(2,0)`). If the test's own independent brute force disagrees with these hand-derived values, the test reports both, and the brute force is the truth (note it in STATUS UNSURE).
  - On 100 random 3x3 positions (both rule modes), `solve` agrees with an independent minimax written in the test.
  - On 4x4 positions with ≥ 4 stones, each solve takes under 10 s. The full empty 4x4 solve is marked `@pytest.mark.slow`.
  - With `swap_rule=True` on 3x3 after any Black opening, `solve` (White to move) is computed without error and `SWAP` appears in `winning_moves` whenever swapping wins.

### M4a: Rules fixtures (games, encode) · impl: junior · tests: junior
- Build: `scripts/make_fixtures.py` with functions `make_games()`, `make_encode()` and a `main()` that writes `tests/fixtures/games.json` and `tests/fixtures/encode.json` (sorted keys, indent 1, deterministic: `random.Random(1234)`). It's run as `python scripts/make_fixtures.py`, and M5 adds `search.json` to it. Commit the generated files.
  - `games.json`: list of `{"name", "n", "swap_rule", "moves", "winners", "final_board"}` where `winners[i]` is `state.winner` after move `i` and `final_board` is the flat row-major board. Include: Black win 3x3, White win 3x3, off-diagonal swap on 3x3 (Black 2, White SWAP, then play on), diagonal swap on 5x5, a swap game won by the swapper on 4x4, and 20 seeded random full games at n = 7 (10 with swap on, where White swaps in about half of those).
  - `encode.json`: list of `{"name", "n", "swap_rule", "moves", "to_move", "planes" (flat 4*n*n), "legal_mask", "to_canonical" (list over real actions), "from_canonical" (list over canonical actions)}`. Cover n = 3, 4, 5, 7; both colours to move; rule off; rule on before, at and after the swap turn; after an off-diagonal swap; and a finished game (all-zero mask).
- Acceptance checks:
  - Running the script twice gives byte-identical files, which equal the committed ones.
  - Every `games.json` entry replays through `HexState` with the stored winners and board; every `encode.json` entry matches `encode()`, `legal_mask()` and the maps.
  - The required named cases are present (`swap_offdiag_3`, `swap_diag_5`, `swap_wins_4`, and the rest named in the script).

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
  - Swap backup: a hand-built 3x3 stub case where `SWAP` leads to an immediate known result shows the correct sign in `q`.
  - `leaf_batch` 1 vs serial gives identical results; `leaf_batch=8` gives the same total visit count and still finds the win-in-one.
  - `select_action` with temperature 0 picks the lowest-index argmax; with temperature 1 and a seeded rng, sampled frequencies match visit proportions within 5% over 10,000 draws.
- Depends on: M2, M3, M4a

### M6: JS MCTS · impl: junior · tests: junior
- Build: `web/mcts.js` per §2.6, mirroring `mcts.py` with `leaf_batch = 1` (serial) and no Dirichlet noise. `evaluate(state)` is async and returns `{priors: Float64Array (real order), value}`. Same selection formula, evaluated in the same order (`q + cPuct * p * Math.sqrt(total + 1) / (1 + n)`), same tie rule, same backup. `search` calls `onProgress({visits, q, sims})` every `progressEvery` sims and stops early, returning `stopped: true`, if `shouldStop()` returns true (checked before each simulation). `stubEvaluate` mirrors `StubEvaluator`. `selectAction(visits, temperature, rng)` mirrors Python, with `rng()` returning [0,1). `mulberry32(seed)` is the standard 32-bit PRNG.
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
  - `play_game(evaluator, n, swap_rule, cfg, rng)`: plays one game from the empty board with `MCTS(evaluator, cfg c_puct/dirichlet/leaf_batch)` and `add_noise=True`, `sims = cfg["sims_selfplay"]`. Before each move, record `encode()`, `legal_mask()` and the visit distribution converted to **canonical** order (`pi[to_canonical_action(a)] = visits[a] / sum`). Pick the move with `select_action`, temperature 1 for plies `< cfg["temp_moves"]`, else 0. At the end, `z = +1` for positions whose side to move is the winner, else `-1`. Returns `(samples, record)` with `samples = {"planes", "pi", "mask", "z"}` numpy arrays and `record = {"moves", "winner", "swap_rule"}`.
  - `new_shard_id(worker)` = `f"{worker}_{uuid.uuid4().hex}"` (worker names match `[A-Za-z0-9-]+`). `write_shard(out_dir, worker, samples_list, meta)` concatenates games, fills `meta` (§2.5), writes `out_dir/<id>.npz` atomically (`np.savez_compressed` into a `BytesIO`, then `atomic_write_bytes`), and returns `(shard_id, path)`. `read_shard(path)` returns `(arrays, meta)` per §2.5.
  - `hexaz/farm.py`: `class ChecksumError(Exception)`; `LocalTransport(run_dir)` with `latest() -> dict | None` (reads `latest.json`), `fetch_checkpoint(info) -> path` (verifies `sha256` against the file, raises `ChecksumError` on mismatch), and `push_shard(local_path, shard_id) -> "accepted" | "duplicate"` (if `games/<id>.npz` exists → `"duplicate"`; else copy it in atomically).
  - `worker_main(transport, run, worker, cfg, device="cpu", max_shards=None, outbox=None, seed=None)`: first re-pushes anything left in `outbox`; then loops: wait (poll every 10 s) until `transport.latest()` exists; before **each game**, if the latest step differs from the loaded one, fetch and load that checkpoint (pinned for the whole game); per game `swap_rule = rng.random() < cfg["swap_mix"]`; after `games_per_shard` games, write the shard to `outbox`, push it, delete it from `outbox` after `accepted`/`duplicate`. Stops after `max_shards` or if `runs/<run>/STOP` exists (local) or a `STOP` file exists in the cwd.
  - CLI: `python -m hexaz.selfplay runs/<run> --worker NAME [--shards K] [--device cpu] [--seed S]` (local transport; `outbox` = `runs/<run>/workers/<worker>/outbox`). M13a adds `--hub URL --token-file F`.
- Acceptance checks (use `StubEvaluator` or a tiny untrained net, n = 3 or 4, small sims):
  - Shapes and dtypes per §2.5; each `pi` row sums to 1 and is 0 wherever `mask` is 0; `z` is ±1 and alternates sign between consecutive plies, **including across a swap**.
  - A recorded game replays legally and its winner matches `z` of the first position (Black to move: `z = +1` iff Black won).
  - `write_shard` → `read_shard` round-trips; the meta has every §2.5 field; the file name matches `^[A-Za-z0-9-]+_[0-9a-f]{32}\.npz$`.
  - `push_shard` twice with the same id returns `accepted` then `duplicate`, leaving one file.
  - `fetch_checkpoint` with a wrong `sha256` raises `ChecksumError`.
  - `worker_main` with a hand-made `latest.json` and `max_shards=1` produces exactly one shard in `games/` and an empty outbox; a shard left in the outbox beforehand is pushed on start.
- Depends on: M5, M7

### M9: Trainer with exactly-once ingest and resume · impl: codex · tests: codex
- Build: `hexaz/train.py`.
  - `ReplayBuffer(window_games)`: `add_shard(shard_id, arrays, n_games)`; `n_games`, `n_positions`; evicts whole oldest shards while `n_games > window_games` (never evicts the newest shard); `sample(batch_size, rng) -> (planes, pi, mask, z)` uniform over positions, each sample rotated with `augment_rot180` with probability 0.5.
  - `policy_value_loss(logits, value, pi, mask, z)`: masked logits (illegal → `-1e9`), cross-entropy `-(pi * log_softmax).sum(1).mean()` plus `mse(value.squeeze(1), z)`; returns `(total, policy_loss, value_loss)`.
  - `Trainer(run_dir, device="cpu")`:
    - **Fresh run** (no `latest.json`): `torch.manual_seed(cfg["seed"])`, `make_net`, `Adam(lr, weight_decay)`, step 0; publish `ckpt_0000000.pt`, `latest.json`, `ingested.json` in the §2.5 order.
    - **Resume:** load the checkpoint named by `latest.json` (verify sha256), with optimizer state and step; load `ingested.json`; refill the buffer from the ledger's shards, newest first, until `window_games` (these don't count as new games).
    - `ingest() -> int`: new shard files in `games/` (not tmp, not in `shards` or `rejected`), oldest mtime first; reject (add to `rejected`, log a line) any shard whose meta `run` or `board_size` doesn't match; returns the number of new games added. The ledger in memory is updated; on disk it's only written by `save()`.
    - `train_steps(k) -> int`: runs up to `k` steps, but only while `buffer.n_games >= min_buffer_games` and `step < steps_per_game * games_ingested`; appends a `train_log.csv` row per step.
    - `save()`: checkpoint, then `latest.json`, then `ingested.json`, all atomic.
  - CLI: `python -m hexaz.train runs/<run> [--init configs/<x>.toml] [--device cpu|cuda] [--max-steps K]`. `--init` copies the config to `runs/<run>/config.toml` (refuses if the run dir already has one with different content). Loop: `ingest`; `train_steps(ckpt_every - step % ckpt_every)`; `save` whenever `step % ckpt_every == 0` and the step advanced; sleep 5 s when nothing happened; on `STOP`, `save` and exit; exit at `--max-steps`.
- Acceptance checks:
  - A fresh run creates `ckpt_0000000.pt`, a `latest.json` whose sha256 matches, and an empty ledger.
  - Ingest: 3 shards → `games_ingested` equals their games; a second `ingest()` adds 0; a shard with another `board_size` or `run` is rejected and never retried.
  - Exactly once across a crash: ingest + train + `save()`, then add 2 shards, ingest them and train **without** saving, then build a new `Trainer` (simulated crash): it resumes from the saved step, re-ingests exactly those 2 shards, and no shard id appears twice in the ledger.
  - The step cap holds (`step <= steps_per_game * games_ingested`) and no training happens below `min_buffer_games`.
  - Checkpoints are never overwritten (mtime/hash of an earlier `.pt` unchanged after later saves); a `latest.json` is never written before its checkpoint exists (check that the trainer's write order is checkpoint, latest, ledger, e.g. by patching `atomic_write_*`).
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

### M10b: Local training loop, learning proof, throughput · impl: claude · tests: none
- Build:
  - `scripts/run_local.py --config configs/<x>.toml [--workers K] [--minutes M] [--device cpu|cuda]`: initialises the run (as `train --init`), starts the trainer and K `hexaz.selfplay` processes (`--worker local<i>`, distinct seeds) as subprocesses with logs in `runs/<run>/logs/`, stops them all by creating `STOP` after M minutes or on Ctrl-C, and waits for them to exit.
  - `scripts/bench_selfplay.py --config configs/hex7_short.toml [--games 4] [--leaf-batch 1,8,16]`: games per hour per core with an untrained net at `sims_selfplay`, printed and appended to `docs/BENCH.md` with the machine name and CPU.
  - Train `hex4_tiny` locally to the learning bar below, tuning its config if needed (record any change in `docs/BENCH.md`), and run a short 7x7 sanity run.
- Acceptance checks (by hand, results recorded in `docs/BENCH.md`):
  - On `heldout_4.json`, at `sims=32`, the trained `hex4_tiny` net scores `solver_accuracy` ≥ 0.85 **and** at least 0.15 above the untrained net (same seed and architecture). Also report `sims=1` (policy only).
  - The 5x5 smoke run trains without errors and the loss goes down (no oracle claim).
  - `docs/BENCH.md` has 7x7 games/hour/core for leaf_batch 1, 8, 16, and a sentence on whether the farm is fast enough for a ≤1-day run (if not, the proposed fix is added to PROMISES.md).
- Depends on: M9, M10a

### M11: ONNX export and parity · impl: junior · tests: junior
- Build: `hexaz/export.py`.
  - `export_onnx(net, n, out_path)`: `net.eval()`, dummy input `zeros(1, 4, n, n)`, `torch.onnx.export` with `input_names=["board"]`, `output_names=["policy_logits", "value"]`, fixed batch 1, `opset_version=17`. Use the TorchScript-based exporter (`dynamo=False`) if the installed torch accepts that argument (check with `inspect.signature`), so the graph names stay exactly as given. Write to a temp file, then `os.replace`.
  - `parity_check(net, onnx_path, n, count=50, seed=0) -> float`: encodes `count` random positions (both colours, both rule modes, swap-available ones included), runs PyTorch and `onnxruntime` (CPU), returns the max absolute difference over both outputs.
  - `write_manifest(out_dir, sizes, ort_version)`: writes `manifest.json` per §2.6 atomically (sorted keys, indent 1).
  - CLI: `python -m hexaz.export runs/<run>/ckpt/ckpt_XXXXXXX.pt web/models/hex7_<level>.onnx` (loads with `load_net`, uses the checkpoint's `board_size`, runs `parity_check`, and fails if it's > 1e-4).
- Acceptance checks:
  - The exported model's input is named `board` with shape `[1, 4, n, n]`, and its outputs `policy_logits` `[1, n*n+1]` and `value` `[1, 1]` (checked with `onnx.load`).
  - `parity_check` < 1e-4 for an untrained default net at n = 7 and a `hex4_tiny` net at n = 4.
  - The default 7x7 ONNX file is under 2 MB.
  - `write_manifest` output round-trips through `json.load` and has the §2.6 shape.
- Depends on: M7

### M12: Browser spike · impl: claude · tests: none
- Build:
  - Choose and pin an onnxruntime-web release; vendor only the files the single-thread WASM path needs into `web/vendor/ort/`, and write the exact version to `web/vendor/ort/VERSION`.
  - First version of `web/worker.js` (module worker): imports ORT from `./vendor/ort/`, sets `ort.env.wasm.wasmPaths` to the vendor folder (resolved from `import.meta.url`) and `numThreads = 1`, handles `load` and `search` from §2.6 using `HexState.fromMoves`, `MCTS` from `mcts.js`, and a net evaluator (encode → `board` tensor → mask illegal canonical logits → softmax → `decodePolicy`). `createWorkerHandler(deps)` holds the logic so node tests can import the file without a worker global.
  - Export an untrained 7x7 default net to `web/models/hex7_dev.onnx` (plus 9x9 and 11x11 `hex9_dev.onnx`, `hex11_dev.onnx`) and a `web/models/manifest.json` with a single `dev` level per size.
  - `web/spike/index.html` + `spike.js`: pick a size and visit count, load the model through the worker, make a move on an empty board and on a mid-game position, and show the cold-load time, the whole-move time and the chosen move. A "compare" button runs the net once on fixed positions and shows the outputs next to Python reference numbers from `docs/SPIKE.md` (produce those with `python -m hexaz.export` plus a small print).
  - Serve `web/` from a subpath (e.g. `python -m http.server` one level up, open `/web/spike/`) and, if possible, a Vercel preview deploy of the repo.
- Acceptance checks (by hand, recorded in `docs/SPIKE.md`):
  - A legal move is made through the real Worker + WASM path on a laptop browser and on a representative phone.
  - Browser outputs match Python within 1e-4 on the fixed positions.
  - A table of cold load and whole-move time at 64, 200 and 400 visits for 7x7, 9x9 and 11x11 on laptop and phone, against the budgets (cold load < 5 s on a phone, AI move < 2 s).
  - A recommendation: shipped visit count per level for 7x7, and whether 9x9/11x11 would fit the budget later (answers Q3's feasibility question).
- Depends on: M6, M11

### M13a: Farm hub and remote workers · impl: codex · tests: codex
- Build: in `hexaz/farm.py`, copying the pattern of `/home/keith/ai-projects/projects/python_ctf_league/league_server.py` and `ctf/league_client.py` (read them first; stdlib only, adapted, not imported):
  - `serve_hub(run_dir, host="0.0.0.0", port=8766, token)`: a `ThreadingHTTPServer`. Every request needs header `X-Hex-Token` equal to the token (else 403). `GET /status` → `{"run", "step", "games", "shards"}`; `GET /latest` → `latest.json` (404 if none); `GET /ckpt/<file>` → bytes, only for names matching `^ckpt_\d{7}\.pt$` that exist (else 404); `POST /shard/<shard_id>` → body is the npz. The id must match `^[A-Za-z0-9-]+_[0-9a-f]{32}$`. Read exactly `Content-Length` bytes; a short body → 400 and nothing stored. Load the npz from memory and check `meta.shard_id == id`, `meta.run` and `meta.board_size` match the run (else 400). If `games/<id>.npz` exists → `{"status": "duplicate"}`, else write atomically → `{"status": "accepted"}`.
  - `HubClient(url, token, cache_dir)` with the same interface as `LocalTransport`: `latest()` (`None` on 404), `fetch_checkpoint(info)` (downloads to `cache_dir/ckpt/<file>` via tmp + rename, verifies sha256, deletes and raises `ChecksumError` on mismatch, reuses a cached file whose hash matches), `push_shard(local_path, shard_id)`. Network errors raise `HubError`; `worker_main` retries them every 15 s, keeping the shard in the outbox.
  - CLI: `python -m hexaz.farm hub runs/<run> [--port 8766]` (creates `token.txt` with `secrets.token_hex(16)` if missing and prints the URL). `hexaz.selfplay` gains `--hub URL --token-file F [--cache DIR]` (default cache `~/.cache/hexaz/<run>/<worker>`, outbox inside it).
- Acceptance checks (hub in a background thread on `127.0.0.1` with a temp run dir):
  - Wrong token → 403 on every endpoint; a bad shard id, a mismatched meta or a truncated body → 400 with no file (and no stray non-tmp file) in `games/`.
  - Push twice → `accepted`, then `duplicate`, with one file.
  - `fetch_checkpoint` downloads, verifies and caches; a corrupted cached file is re-downloaded; a hub serving a file whose hash doesn't match `latest.json` makes it raise `ChecksumError` and leaves no file in the cache.
  - `worker_main` through `HubClient` with `max_shards=1` and a `StubEvaluator`-sized config lands one shard in the hub's `games/`; with the hub stopped it keeps the shard in the outbox and pushes it once the hub is back.
  - A worker never switches checkpoint mid-game: publish a new `latest.json` during a game and check that every position of that game came from the old step (`meta.ckpt_steps`).
- Depends on: M8, M9

### M13b: Farm launcher and the interrupt/restart proof · impl: claude · tests: claude
- Build:
  - `scripts/farmctl.py`, adapted from `python_ctf_league/farm.py` (keep its `keys`, `check`, `deploy`, `run` commands and the `--only` / `--group` options; drop the league commands). New commands: `start <run>` (on each host with `role = worker`, start `workers` (farm.ini key, default = cores - 1) `python -m hexaz.selfplay <run> --worker <host>-<i> --hub <hub> --token-file ...` processes with `nohup`, skipping ones already running), `stop [--force]` (a `STOP` file, or kill), `status` (hub `/status` plus each host's running worker count and last log line). `farm.example.ini` with a `[hub]` section (`url`, `run`) and per-host `host`, `user`, `os`, `role`, `workers`. The token is copied to each host's deploy folder by `start`, never committed. Linux hosts are required; Windows support is kept only if it carries over unchanged (otherwise say so in `docs/FARM.md`).
  - `docs/FARM.md`: how to start the hub and trainer on the GPU box, start/stop the workers, and resume after a crash.
  - Run the proof: a small farm run (hex4_tiny or a 5x5 config) with ≥ 2 machines, killing a worker mid-upload, retrying, and restarting the trainer; record the result in `docs/FARM.md`.
- Acceptance checks:
  - Automated (local, no SSH): `farmctl` parses `farm.example.ini` and builds the expected start/stop command lines (pure functions, tested without running ssh).
  - Automated end-to-end on one machine: hub thread + trainer + 2 workers via `HubClient`; a worker's upload is cut mid-body (a test hook or a raw socket sending half the body) and retried; the trainer is stopped without saving and restarted. Afterwards no shard id appears twice in `ingested.json`, `games_ingested` equals the sum of `n_games` over the accepted shards, and training continues past the restart.
  - By hand (recorded in `docs/FARM.md`): the same on the real farm, plus `farmctl status` showing every worker.
- Depends on: M13a

### M14: Arena and fixed baseline · impl: junior · tests: junior
- Build: the rest of `hexaz/arena.py`.
  - `RolloutEvaluator(seed)`: uniform priors over legal actions; value = the result of one random playout (fill all empty cells in random order, alternating colours from the side to move, swap never played) from the side to move's perspective. Own `random.Random(seed)`.
  - `Player(name, evaluator, sims, temperature=0.0, seed=0)`. Players come from spec strings via `make_player(spec, run_dir, n)`: `"baseline"` → `RolloutEvaluator`, `sims=BASELINE_SIMS`, temperature 0; `"ckpt:<step>[:sims=<k>][:temp=<t>]"` → `NetEvaluator` on `runs/<run>/ckpt/ckpt_<step>.pt`, default sims 64.
  - `make_openings(n, count, seed)`: `count` distinct single Black opening cells, seeded. `play_match_game(black, white, n, swap_rule, opening, rng) -> winner`: plays the opening, then alternates with `MCTS(..., leaf_batch=1)` (no noise) and `select_action(visits, player.temperature, rng)`.
  - `run_match(a, b, n, swap_rule, openings, seed) -> dict`: each opening twice, once with `a` as Black and once as White → `{"a", "b", "n", "swap_rule", "openings", "games", "a_wins", "a_winrate", "a_as_black_wins", "a_as_white_wins", "seed", "time"}`. `append_result(run_dir, result)` appends to `arena/results.json` atomically.
  - CLI: `python -m hexaz.arena runs/<run> --a SPEC --b SPEC [--swap off|on|both] [--openings 16] [--seed 0]`, printing the result(s) and appending them.
- Acceptance checks:
  - `run_match` plays exactly `2 * len(openings)` games, colours balanced, and is deterministic for a seed.
  - Baseline vs `UniformEvaluator` at sims 1 on 5x5: the baseline wins clearly more than half (it's a real player).
  - A player whose evaluator is the solver (stub returning a winning move as prior 1.0) beats the baseline on 3x3 in every game it plays as Black from a winning opening, and the counts add up.
  - `append_result` keeps earlier results; `make_player` parses every spec form and rejects bad ones with `ValueError`.
- Depends on: M5, M7, M10a

### M15: 7x7 training runs · impl: claude · tests: none
- Build: run short 7x7 runs on the farm (each ≤ about 1 day of farm time), in fresh run dirs from `configs/hex7_*.toml` variants (start with `hex7_short`; at most 3 variants, e.g. sims or net size, chosen from M10b's numbers). Every few hours, and at the end, run `hexaz.arena` for the latest checkpoint vs `baseline` in both swap modes (16 openings), and for checkpoints spaced across the run vs each other. Write `docs/TRAINING.md`: each run's config, farm time, games, steps, the curve of win rate vs baseline, and 4–6 candidate checkpoints for the levels with their arena numbers.
- Acceptance checks (by hand):
  - At least one run's best checkpoint wins ≥ 90% vs the baseline over the paired openings in both swap modes, **or** `docs/TRAINING.md` says the bar wasn't met and which snapshot is best (Q8).
  - Candidate checkpoints span clearly different strengths (the weakest should lose to the strongest most of the time).
- Depends on: M13b, M14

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
  - `web/worker.js` finished: handles `load`, `search`, `cancel` per §2.6. One model session at a time (a new `load` replaces it). Search uses `shouldStop` = "a cancel or a newer search arrived", sends `progress` every 16 sims, then `result` with `action = selectAction(visits, temperature, mulberry32(seed))`. Errors become `{type: "error"}`.
  - `web/search_client.js`: `SearchClient(worker)` with `load(modelUrl, n) -> Promise`, `search(req, onProgress) -> Promise<result | null>`, `cancel()`. It keeps the current `{gameId, ply}`; a new `search` or `cancel` makes the previous promise resolve `null`; any `progress`/`result` whose `gameId`/`ply` doesn't match the current request is dropped (§3c of the outline).
  - In `ui.js`: a "vs AI" mode where the human is Black and the AI plays White using the first level for the current size in `models/manifest.json` (the `dev` level until M20). A new game or a settings change sends `cancel` and bumps `gameId`. The board is locked while the AI thinks.
- Acceptance checks (`web/test/M17.test.js`, with a fake worker and a stub session):
  - `SearchClient` drops a `result` for an old `gameId` or `ply`; `cancel()` resolves the pending promise with `null`; two quick searches → only the second resolves with a result.
  - `createWorkerHandler` with a stub session: a `search` posts `progress` then `result` with a legal action; a `cancel` mid-search makes it stop early (no `result`, or a result marked stopped that the client ignores); an error in the session posts `{type: "error"}`.
  - The worker's chosen action is legal for the position, for both colours and with swap available.
  - By hand: play a game vs the dev model in a browser; New game mid-think never shows an old move on the new board.
- Depends on: M12, M16

### M18: Heatmap, swap share and win estimate · impl: junior · tests: junior
- Build: in `ui.js`, following M16/M17's patterns:
  - Helpers: `visitShares(visits, n) -> {cells: number[n*n], swap: number}` (each visit / total; all zeros if total is 0; cells + swap sum to 1); `heatOpacity(share, maxShare) -> number` in [0, 0.85] (`0.85 * share / maxShare`, 0 if `maxShare` is 0); `aiWinPercent(q, aiIsRootMover) -> integer` = `round(100 * (1 + qAi) / 2)` with `qAi = aiIsRootMover ? q : -q`; `winText(percent, label="AI's chance to win") -> string` like `"AI's chance to win: 63%"`.
  - Rendering: on every `progress`/`result` for the current position, draw a heat layer over empty cells using `--heat` with `heatOpacity`, write the percentage on the top 3 cells, show the Swap share on the Swap button (`Swap 12%`) when swap is legal, and update the win estimate line. Clear the heatmap when the position changes.
- Acceptance checks (`web/test/M18.test.js`):
  - `visitShares` sums to 1 (within 1e-9) whenever total > 0, puts swap visits only in `swap`, and gives all zeros for all-zero visits.
  - `aiWinPercent(0.5, true) == 75`, `aiWinPercent(0.5, false) == 25`, `aiWinPercent(-1, true) == 0`; `heatOpacity` stays in range.
  - By hand: the heatmap follows the search live; the swap share shows on White's first move with swap on; the win estimate doesn't flip between turns.
- Depends on: M17

### M19: Exhibit flow: self-play demo, Play Against AI, levels · impl: claude · tests: claude
- Build: in `ui.js` (and `index.html`/`style.css` as needed):
  - **Demo on load:** the AI plays itself on 7x7 using the strongest level in the manifest (both sides), with the heatmap, a "Black's chance to win" line, about 400 ms between moves, and a new game 3 s after each finish. Visible header button **Play Against AI**.
  - **Play Against AI:** stops the demo (cancel), starts a game with the human as Black vs **Beginner**, with swap off by default for 7x7 (on for 9x9+).
  - **Escalation:** when the human wins, a prompt: "You beat <Level>! Try <Next level>?" with Yes (new game at the next level) and Not now. After beating Max: "You beat the strongest AI!". When the AI wins: "Rematch" and "Easier" (if not Beginner).
  - **Pickers:** difficulty picker (the manifest's levels, in order), size picker (sizes in the manifest only), swap toggle. Changing any of them during a game asks for confirmation, then starts a new game (cancelling any search); nothing changes mid-game. A "Watch AI vs AI" link returns to the demo.
  - Level settings (`sims`, `temperature`) come from the manifest entry.
  - A pure, exported state machine `nextUiState(state, event) -> state` holds the mode/level/prompt logic (modes `demo`, `play`, `prompt`; events `start_play`, `human_won`, `ai_won`, `accept_next`, `decline`, `pick_level`, `pick_size`, `toggle_swap`, `confirm`, `cancel_change`, `watch_demo`); the DOM code only renders it.
- Acceptance checks:
  - Automated (`web/test/M19.test.js`, `nextUiState` only): load → `demo`; `start_play` → `play` at `beginner`; `human_won` at `casual` → prompt offering `strong`; `accept_next` → `play` at `strong` with a new `gameId`; `human_won` at `max` → final message, no next level; `pick_level` mid-game → confirmation pending, then `confirm` → new game at that level, or `cancel_change` → unchanged; `ai_won` at `beginner` offers no "Easier"; swap defaults off for 7 and on for 9.
  - By hand: the full flow on desktop and phone (demo → play → win → escalate; pick a level; toggle swap mid-game with confirm).
- Depends on: M18

### M20: Level selection and manifest · impl: junior · tests: junior
- Build:
  - `configs/levels_hex7.toml`: one table per level id (`beginner`, `casual`, `strong`, `max`) with `run`, `step`, `sims`, `temperature`, filled with the M15 candidates (Beginner uses low sims, e.g. 8, and temperature ≥ 0.5).
  - `scripts/pick_levels.py --levels configs/levels_hex7.toml --out web/models [--openings 16] [--allow-fail]`: for each adjacent pair of levels, and each swap mode the levels ship with, runs `run_match` with the exact shipped settings (`make_player("ckpt:<step>:sims=<k>:temp=<t>")`). The gap check passes if the stronger level's win rate is ≥ 0.60. Also runs each level vs `baseline`. Prints a table; exits 1 if any gap check fails, unless `--allow-fail`. On success it exports each level with `export_onnx` + `parity_check` to `web/models/hex7_<level>.onnx`, deletes `hex*_dev.onnx` files and their entries, and writes the manifest (`ort_version` from `web/vendor/ort/VERSION`; `eval` = `{"vs_baseline": {mode: winrate}, "vs_prev": {mode: winrate}}`; `swap_modes` = modes evaluated).
- Acceptance checks (with tiny 4x4 checkpoints made in the test via `save_checkpoint` and `levels` written to a temp file):
  - The manifest matches §2.6, with levels in order and every `file` existing; `eval` contains the measured numbers.
  - A forced gap failure (two identical checkpoints for adjacent levels) exits 1 and writes nothing to `--out`; with `--allow-fail` it writes the manifest.
  - Exported files pass parity < 1e-4.
- Depends on: M14, M11, M15 (for the real level picks; the script itself only needs M11 and M14)

### M21: Ship 7x7 · impl: junior · tests: junior
- Build:
  - `vercel.json` at the repo root: static output from `web/` (`"outputDirectory": "web"`, no build command, no framework), `Content-Type: application/wasm` for `*.wasm`, and long cache headers for `vendor/ort/*` and `models/*.onnx`. Remove `web/spike/` from the shipped folder (delete it; the numbers stay in `docs/SPIKE.md`).
  - `docs/DEPLOY.md`: how to deploy (Vercel from the repo), how the AI Playground links to it (UNSURE until the user says whether it's a link, an iframe or a subpath rewrite; ask in STATUS.md), and how to update the models.
  - Run the real `pick_levels.py` (from M20) if not already done, and commit `web/models/`.
- Acceptance checks:
  - Automated (`tests/milestones/test_M21.py`): every file listed in `manifest.json` exists and is < 2 MB; `ort_version` equals `web/vendor/ort/VERSION`; the manifest has exactly the 4 levels for size 7; no `*_dev.onnx` remains; no `web/` HTML/JS/CSS file contains an absolute URL path (`src="/`, `href="/`, `fetch("/`, `import ... from "/`); `vercel.json` parses and sets `outputDirectory` to `web`.
  - By hand: the deployed page on a phone meets the budgets from M12 (cold load < 5 s, AI move < 2 s at Max), and the full M19 flow works on the deployed URL.
- Depends on: M19, M20
