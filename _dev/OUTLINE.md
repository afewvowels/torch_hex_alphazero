# OUTLINE.md: torch_hex_alphazero

Big picture for IDEA.md (issue #1), written before milestones. Nothing here is final until the user signs off.

> **Note on project type:** the pipeline calls this a "Factorio mod", but the idea is a Python/PyTorch training project plus a static JS web page. Nothing goes into Factorio, so `ftest.py` and `api.py` don't apply. The referees should be **pytest** (Python) and **`node --test`** (JS). See Q1.

## 1. Goal
An AlphaZero-style Hex player shown as an exhibit in the AI Playground on keithbsmith.com. Visitors play Hex in the browser against a network trained by self-play on the home mini PC farm. A difficulty setting picks an earlier or later training snapshot. The page shows the AI's "thinking" as a heatmap of the moves it is considering, plus its win estimate. It runs entirely client-side: no server, no account. It's for site visitors who are curious about game AI, and it doubles as a portfolio piece.

## 2. Scope
**In**
- Hex rules in pure Python: any board size N (3–13), optional swap (pie) rule using the piece-swap convention, win detection. Fully covered by pytest.
- A small exact solver for boards up to 4x4, used as ground truth in tests.
- PUCT MCTS plus a small residual policy/value network in PyTorch.
- Self-play workers running on CPU across the mini PC farm, and one trainer on a GPU box (ncore1 or old-tower-01).
- Immutable snapshots, an arena (snapshot vs snapshot and vs a fixed baseline), and a curriculum of 7x7 → 9x9 → 11x11.
- Export of the chosen snapshots to ONNX, with a manifest listing the difficulty levels.
- An early throwaway browser spike (phase 2) that proves the Worker + WASM path on a real phone before the farm is scaled.
- A static web page: board UI, the same rules in JS, browser MCTS on top of onnxruntime-web, heatmap, win estimate, difficulty and board-size pickers, swap toggle.

**Non-goals (deliberately out)**
- Any server, multiplayer, accounts, leaderboards or storage of visitors' games.
- Matching state-of-the-art strength (KataHex/MoHex level). See §6a for the actual release bar.
- Other games, and a general-purpose game framework (see Q2).
- Native or C++ speedups, unless phase 2 measurements show Python self-play is too slow (see Risks).
- Kubernetes/Ray/cloud training. The farm uses plain processes plus a shared directory.
- Mobile apps. The page just needs to work in a mobile browser.
- Training in the browser, or letting the user upload their own models.

## 3. Approach and architecture
```
 farm (CPU)                       GPU box                          web (static)
 selfplay worker ×N  --shards-->  trainer  --ckpt-->  export  -->  models/*.onnx + manifest.json
   ^  reads latest.json -> ckpt <--'          arena picks levels       |
                                                                    index.html + JS (rules, MCTS, ORT-web)
```
- **Rules (`hexaz/game.py`)**: N×N int8 board; cell index `r*N+c`; action `N*N` = swap. Union-find or BFS from edges for wins. `HexState` is immutable-ish (copy on play) to keep MCTS simple.
- **Swap (piece-swap convention)**: when the swap rule is on, White's first turn may be `SWAP`. It removes Black's opening stone at `(r,c)` and places a White stone at `(c,r)`; Black moves next. Swap is legal only on that one turn. (Matches [HexWiki's swap rule](https://trmph.com/hexwiki/Rules.html#swap_rule).)
- **Canonical view**: the network always sees the board from the side to move, as the player connecting top↔bottom. White's positions are transposed with colours flipped. One network serves both colours. The exact mapping is the shared contract in §3a.
- **Network (`hexaz/model.py`)**: fully convolutional ResNet, about 6 blocks × 64 channels to start. The policy head is conv → per-cell logits plus one swap logit. The value head is global average pool → tanh. Being size-agnostic lets 7x7 weights warm-start 9x9 and 11x11.
- **Rule mode in the input**: the network gets a persistent `swap_rule` plane (whole game) and a `swap_available` plane (only White's first turn). Both are needed: "one opponent stone, rule on" looks identical before and after a swap, and only `swap_available` tells them apart. Self-play mixes swap-on and swap-off games (default 50/50), so one model serves both page modes, and the arena evaluates each mode separately (§6a).
- **MCTS (`hexaz/mcts.py`)**: PUCT, Dirichlet noise at the root during self-play, batched leaf evaluation with virtual loss so CPU workers aren't bottlenecked on batch-size-1 inference. Hex's 180° rotational symmetry is used for data augmentation (the `SWAP` index is unchanged by it). MCTS only uses `legal_actions`, `play`, `terminal_value`, `encode`, `decode_policy`, so it stays game-agnostic (Q2).
- **Distribution**: see §3b for the handoff protocol. Transport is a shared directory (NFS or rsync'd; Q4). This reuses the farm launcher/sync pieces from python_ctf_league where they fit. I haven't been able to read that repo from here, so that's **UNSURE** and gets checked at the start of phase 3.
- **Evaluation (`hexaz/arena.py`)**: see §6a.
- **Export (`hexaz/export.py`)**: `torch.onnx.export` with a fixed batch of 1, because the browser search is serial (one leaf at a time). Dynamic batching is added only if the phase 2 spike shows batched leaves help in WASM. Then the exporter's dynamic-shape API is used, and every batch size actually used (including 1) is tested in WASM. One file per (size, level), then `manifest.json`. Before anything is published, a parity check confirms ONNX outputs match PyTorch within 1e-4.
- **Web (`web/`)**: plain ES modules with no build step, plus `onnxruntime-web` (WASM backend, single-threaded baseline, so no COOP/COEP headers are needed) from a vendored copy pinned to an exact version, with its `.wasm` files served from a known relative path. `hex.js` mirrors `game.py`, and `mcts.js` mirrors `mcts.py`, with the visit budget set from phase 2 measurements. Inference runs in a Web Worker so the UI stays responsive. Lifecycle and display rules are in §3c.
- **Data lives**: training data and checkpoints go in `runs/` on the shared dir (git-ignored). Shipped models go in `web/models/` (committed or published as release assets; Q5). Config lives in `configs/*.toml`.

### 3a. Shared Python/JS contract
Python is the reference. JS must match it exactly, and fixtures check this.
- **Coordinates**: `board[r][c]`, `r` = row from the top, `c` = column from the left. Action `a = r*N + c`, `SWAP = N*N`.
- **To canonical** (side to move = White): cell `(r,c)` ↦ `(c,r)`, colours flipped. For Black, it's the identity. **From canonical**: the same transpose (it's its own inverse). `SWAP` maps to `SWAP` in both directions and under every augmentation.
- **Legal mask**: length `N*N+1`, in canonical action order, `SWAP` last. Illegal logits are masked before softmax, in both languages.
- **Value**: the net's `value` is from the side to move's perspective. Terminal value in MCTS is from the perspective of the player to move at that node (who has just lost, so −1). Backup negates at each ply. A swap is an ordinary ply for backup: after it, Black is to move facing one White stone, and the value still negates across it. This is tested explicitly.
- **Fixtures (`tests/fixtures/`)**, written by Python and replayed by `node --test`:
  - `games.json`: move lists with the expected winner after each move, including off-diagonal swaps (e.g. Black opens at `(0,2)`, White swaps to `(2,0)`).
  - `encode.json`: for positions with each colour to move, swap available and not, rule on and off: the exact input planes, the legal mask, and canonical↔real index maps.
  - `search.json`: MCTS with a deterministic stub evaluator (fixed priors and values, no noise) on small positions, including ones with terminal leaves. Gives the expected root visit counts and Q. This catches value-sign and backup bugs on both sides.

### 3b. Farm handoff protocol
- **Checkpoints are immutable**: `ckpt/ckpt_<step:07d>.pt` is never overwritten. The trainer writes it to a temp name on the receiving filesystem and then renames it. `latest.json` (`{step, file, sha256, board_size}`) is published the same way, after the checkpoint is in place. Workers read `latest.json`, check the hash, and pin one checkpoint for a whole game. They only switch between games.
- **Shards have stable IDs**: `games/<shard_id>.npz` with `shard_id = <worker>_<uuid>`, written as temp then renamed. Each shard carries metadata: `run`, `ckpt_step`, `board_size`, `swap_rule` mix, `n_positions`. A re-sent shard has the same ID, so it's a no-op.
- **Trainer resume**: the trainer keeps `ingested.json` (the shard IDs it has used, plus its last step) next to its checkpoints. On restart it loads the latest checkpoint, optimizer state and this ledger, and ingests each shard exactly once. Shards with the wrong `board_size` or `run` are rejected.
- **Size change**: warm-starting a new size starts a new run dir with a fresh replay window. Old-size shards are never mixed in.
- **Proof (phase 3)**: in a small farm run, kill an rsync mid-transfer, retry it, and restart the trainer. Check that no shard is double-counted, no worker loads a partial checkpoint, and training continues.

### 3c. Browser search lifecycle and display
- **Settings changes**: changing size, difficulty or swap starts a new game, after a confirmation if a game is in progress. Nothing changes mid-game.
- **Stale results**: every search request carries `{gameId, ply}`. The UI drops any result or heatmap update whose IDs don't match the current position. Reset or model switch sends a cancel. If the worker is mid-inference, its later result is simply discarded.
- **Swap display**: when swap is legal, a visible "Swap" button shows its own visit share next to the board heatmap. The heatmap and the Swap share together add up to 100%.
- **Win estimate**: always shown as "AI's chance to win", from the root Q converted to the AI's perspective (`(1 + Q_ai) / 2`). It is not shown as "side to move", so it doesn't flip between turns.

## 4. Fixed names
| Thing | Name |
|---|---|
| Python package | `hexaz/` (`game.py`, `solver.py`, `mcts.py`, `model.py`, `selfplay.py`, `train.py`, `arena.py`, `export.py`, `farm.py`) |
| Core classes | `HexState`, `HexNet`, `MCTS`, `ReplayBuffer` |
| Players | `BLACK = 1` moves first and connects top↔bottom; `WHITE = -1` connects left↔right; empty `0` |
| Actions | `r*N + c`; `SWAP = N*N`; policy vector length `N*N + 1` |
| Net input | `float32 [B, 4, N, N]`: own stones, opponent stones, `swap_rule` plane, `swap_available` plane (canonical view) |
| ONNX I/O names | input `board` (`[1, 4, N, N]` unless the spike justifies dynamic batch); outputs `policy_logits [B, N*N+1]`, `value [B, 1]` (from the side to move, in [-1, 1]) |
| Config | `configs/<run>.toml`: `board_size`, `swap_mix`, `blocks`, `channels`, `sims_selfplay`, `batch_size`, `lr`, `window_games`, `ckpt_every` |
| Run layout | `runs/<run>/{config.toml, latest.json, ingested.json, ckpt/ckpt_<step:07d>.pt, games/<worker>_<uuid>.npz, arena/results.json}` |
| Shipped models | `web/models/hex<N>_<level>.onnx`, `web/models/manifest.json` = `{ort_version, sizes: {"7": [{level, name, file, sims, temperature, swap_modes, eval}]}}` |
| Web files | `web/index.html`, `web/hex.js`, `web/mcts.js`, `web/worker.js`, `web/ui.js`, `web/style.css` |
| Tests | `tests/test_game.py`, `test_solver.py`, `test_mcts.py`, `test_export.py`, `web/test/*.test.js`, `tests/fixtures/{games,encode,search}.json` |

## 5. Phases
1. **Rules and ground truth**: `game.py` with piece-swap, the ≤4x4 solver, pytest, the JS rules port, and the §3a contract with all three fixture files (the search fixture uses a stub evaluator, so it doesn't need a trained net).
2. **Single-machine AlphaZero loop, plus browser spike**: net, MCTS, self-play, trainer. Prove it learns on ≤4x4 using held-out solver-labelled positions (§6a), then run 7x7 on one box and measure games per hour. **Spike:** export a throwaway 7x7 checkpoint (untrained is fine), serve it from a static subpath with the pinned ORT assets, and make a legal move through the real Worker + WASM path on a laptop and a representative phone. Measure cold load and whole-move time at a few visit counts, and compare browser outputs with Python. These numbers set the shipped visit budget and which sizes are feasible (Q3) before the farm is scaled.
3. **Farm**: read python_ctf_league, then distribute self-play with the §3b protocol, including the interrupt/restart proof. Add the arena and baseline evaluation. Train 7x7 to the agreed budget/threshold (Q8).
4. **Export and web page**: ONNX export plus parity checks, browser MCTS in a worker with the §3c lifecycle, heatmap with swap indicator, AI win estimate, difficulty/size pickers. Playable 7x7 exhibit.
5. **Scale and ship**: warm-start 9x9 (and 11x11 if Q3 allows) in fresh runs, pick the levels by §6a, run the small playtest, check performance on mobile, and deploy to the AI Playground.

## 6. Risks (and how to find out early)
- **Pipeline mismatch (highest)**: the orchestrator expects Factorio milestones verified by ftest. If it can't run pytest/node as the referee, every milestone stalls. *Check before phase 1:* run one trivial pytest through the orchestrator.
- **Self-play throughput in Python**: MCTS in pure Python with per-leaf torch calls can be ~100× too slow at 9x9 and above. *Phase 2 measures games per hour per core.* Fixes, in order: batched leaves across parallel games, numpy-vectorised tree, then (only if needed) a small C/numba core.
- **Training not converging, or silently wrong**: AlphaZero bugs (sign flips in value backup, transposition mistakes in the canonical view, swap handling) look like "it's just weak". *Mitigation:* the §3a fixtures (stub-evaluator search, encode/mask round-trips), and the held-out solver test in §6a. A frontier model is worth using for the MCTS/value-sign/swap code review.
- **Swap rule subtleties**: covered by the §3a contract and its off-diagonal swap fixtures, tested on both sides.
- **Browser feasibility**: cold load, WASM asset paths, host headers and per-move latency on a phone. *Found out in the phase 2 spike*, before the farm is scaled, not in phase 4.
- **Farm handoff bugs**: partial transfers, double ingestion, mixed sizes. *Covered by §3b and its phase 3 interrupt/restart proof.*
- **python_ctf_league reuse**: unknown fit, and not visible from this workspace. *Phase 3 starts by reading it.* The fallback is a ~100-line `farm.py` using ssh plus rsync.
- **Difficulty curve**: early snapshots may be uselessly random and late ones unbeatable. Handled by §6a.

### 6a. Evidence of learning and difficulty
- **Learning (≤4x4)**: a held-out set of solver-labelled positions (not used in training). The trained net and an untrained net search at the same visit budget. The trained one must pick a solver-winning move on clearly more positions (threshold set in the milestone). 5x5 is a smoke test only, with no oracle claim.
- **Fixed baseline (7x7 and up)**: uniform-prior MCTS with random rollouts at a fixed visit count. It never changes, so results across sizes and runs are comparable. Each size has an agreed training budget and a release threshold against this baseline (Q8).
- **Level evaluation**: candidate levels are evaluated with the exact shipped settings (sims, temperature, move selection), on a fixed set of paired openings where each side plays both colours, in each swap mode that ships. Results go in `arena/results.json` and into the manifest's `eval`.
- **Picking levels**: early and late checkpoints are kept (immutable, so this is free). Adjacent levels must have a measurable strength gap (a win rate clearly above 50% for the stronger one over the paired openings). Levels that fail are merged or dropped.
- **Human check**: "beats casual humans at the top level" is checked by a small informal playtest (Q9).

## 7. Open questions for the user (with recommendations)
- **Q1. Referee for this project?** It isn't a Factorio mod. *Recommend:* pytest + `node --test` as the referee, with milestone tests in `tests/` written by the test-writer as usual. This needs the orchestrator's ftest step swapped for a command per project.
- **Q2. Shared library with Tilt Four, or a copy?** *Recommend:* copy for now. Keep MCTS/training game-agnostic behind a small `Game` interface (`legal_actions`, `play`, `terminal_value`, `encode`, `decode_policy`), and extract a shared package only once both projects work. Two users isn't enough to know what the right abstraction is.
- **Q3. Which board sizes ship?** *Recommend:* 7x7 and 9x9 at launch, confirmed by the phase 2 browser spike. Add 11x11 later only if training reaches the release threshold and the spike's numbers say it fits the move-time budget.
- **Q4. How do the farm machines share files?** Options are NFS, rsync over ssh, or whatever python_ctf_league already does. *Recommend:* whatever ctf_league uses. Otherwise rsync to the GPU box. Either way, §3b's temp-then-rename rule applies on the receiving side.
- **Q5. Where do the ONNX files and page get hosted, and how big can they be?** *Recommend:* keep each model under ~2 MB (64-ch × 6-block is ~0.5 MB fp32) and commit them to `web/models/`. Deploy by copying `web/` into the AI Playground's static folder, under a subpath. The phase 2 spike is served the same way to check paths and headers. Please tell me how that site is deployed. Budgets I'd propose: cold load under ~5 s on a phone over decent wifi, AI move under ~2 s.
- **Q6. Swap rule on by default on the site?** *Recommend:* one model per size handles both modes (§3 rule-mode planes). Show swap as a toggle, default on for 9x9 and above, off for 7x7, where casual visitors find it confusing. If mixed training costs too much strength, fall back to swap-on only and drop the toggle.
- **Q7. How many difficulty levels?** *Recommend:* up to 4 (Beginner, Casual, Strong, Max), kept only if they pass the §6a gap check. Beginner uses low sims plus temperature.
- **Q8. Training budget and release threshold per size?** *Recommend:* 7x7: at most ~3 days of farm time, released when the top level wins ≥90% vs the fixed baseline over the paired openings. 9x9: at most ~1 week, same ≥90% bar. If the budget runs out first, we ship the best snapshot and note it.
- **Q9. Playtest?** *Recommend:* 3–5 people who know the rules but aren't Hex players each play ~3 games against the top level on 7x7. "Beats casual humans" means the AI wins most of them. You'd recruit the players; I'll write a one-page instruction sheet.
