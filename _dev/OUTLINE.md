# OUTLINE.md: torch_hex_alphazero

Big picture for IDEA.md (issue #1), written before milestones. Nothing here is final until the user signs off.

> **Note on project type:** the pipeline calls this a "Factorio mod", but the idea is a Python/PyTorch training project plus a static JS web page. Nothing goes into Factorio, so `ftest.py` and `api.py` don't apply. The referees should be **pytest** (Python) and **`node --test`** (JS). See Q1.

## 1. Goal
An AlphaZero-style Hex player shown as an exhibit in the AI Playground on keithbsmith.com. Visitors play Hex in the browser against a network trained by self-play on the home mini PC farm. A difficulty setting picks an earlier or later training snapshot. The page shows the AI's "thinking" as a heatmap of the moves it is considering, plus its win estimate. It runs entirely client-side: no server, no account. It's for site visitors who are curious about game AI, and it doubles as a portfolio piece.

## 2. Scope
**In**
- Hex rules in pure Python: any board size N (3–13), optional swap (pie) rule, win detection. Fully covered by pytest.
- A small exact solver for boards up to 4x4, used as ground truth in tests.
- PUCT MCTS plus a small residual policy/value network in PyTorch.
- Self-play workers running on CPU across the mini PC farm, and one trainer on a GPU box (ncore1 or old-tower-01).
- Periodic snapshots, an arena (snapshot vs snapshot plus Elo), and a curriculum of 7x7 → 9x9 → 11x11.
- Export of the chosen snapshots to ONNX, with a manifest listing the difficulty levels.
- A static web page: board UI, the same rules in JS, browser MCTS on top of onnxruntime-web, heatmap, win estimate, difficulty and board-size pickers, swap toggle.

**Non-goals (deliberately out)**
- Any server, multiplayer, accounts, leaderboards or storage of visitors' games.
- Matching state-of-the-art strength (KataHex/MoHex level). "Beats casual humans at the top level" is enough.
- Other games, and a general-purpose game framework (see Q2).
- Native or C++ speedups, unless phase 2 measurements show Python self-play is too slow (see Risks).
- Kubernetes/Ray/cloud training. The farm uses plain processes plus a shared directory.
- Mobile apps. The page just needs to work in a mobile browser.
- Training in the browser, or letting the user upload their own models.

## 3. Approach and architecture
```
 farm (CPU)                       GPU box                          web (static)
 selfplay worker ×N  --games-->   trainer  --ckpt-->  export  -->  models/*.onnx + manifest.json
   ^  pulls latest.pt  <------------'          arena/Elo picks levels    |
                                                                    index.html + JS (rules, MCTS, ORT-web)
```
- **Rules (`hexaz/game.py`)**: N×N int8 board; cell index `r*N+c`; action `N*N` = swap. Union-find or BFS from edges for wins. `HexState` is immutable-ish (copy on play) to keep MCTS simple.
- **Canonical view**: the network always sees the board from the side to move, as the player connecting top↔bottom. White's positions are transposed with colours flipped. One network serves both colours, and this halves what it has to learn.
- **Network (`hexaz/model.py`)**: fully convolutional ResNet, about 6 blocks × 64 channels to start. The policy head is conv → per-cell logits plus one swap logit. The value head is global average pool → tanh. Being size-agnostic lets 7x7 weights warm-start 9x9 and 11x11.
- **MCTS (`hexaz/mcts.py`)**: PUCT, Dirichlet noise at the root during self-play, batched leaf evaluation with virtual loss so CPU workers aren't bottlenecked on batch-size-1 inference. Hex's 180° rotational symmetry is used for data augmentation.
- **Distribution**: a shared directory (NFS or rsync'd; Q4) holds `runs/<run>/`. Workers poll `latest.pt`, play games and write `.npz` shards. The trainer reads a sliding window of recent shards and writes checkpoints. This reuses the farm launcher/sync pieces from python_ctf_league where they fit. I haven't been able to read that repo from here, so that's **UNSURE** and gets checked in phase 3.
- **Evaluation (`hexaz/arena.py`)**: snapshots play each other and are rated by Elo. Difficulty levels are snapshots picked at roughly even Elo gaps, plus the visit count.
- **Export (`hexaz/export.py`)**: `torch.onnx.export` with a dynamic batch dimension, one file per (size, level). Then `manifest.json` is written. Before anything is published, a parity check confirms ONNX outputs match PyTorch within 1e-4.
- **Web (`web/`)**: plain ES modules with no build step, plus `onnxruntime-web` (WASM backend) loaded from a vendored copy. `hex.js` mirrors `game.py`, and `mcts.js` mirrors `mcts.py` (with a small visit budget, ~200–800). Inference runs in a Web Worker so the UI stays responsive. The heatmap shows root visit share (with the policy prior while searching). The win estimate is the root Q mapped to a percentage.
- **Rule parity**: Python generates `tests/fixtures/games.json` (move lists plus the expected winner after each move), and the JS tests replay it. This is the one place Python and JS must agree exactly.
- **Data lives**: training data and checkpoints go in `runs/` on the shared dir (git-ignored). Shipped models go in `web/models/` (committed or published as release assets; Q5). Config lives in `configs/*.toml`.

## 4. Fixed names
| Thing | Name |
|---|---|
| Python package | `hexaz/` (`game.py`, `solver.py`, `mcts.py`, `model.py`, `selfplay.py`, `train.py`, `arena.py`, `export.py`, `farm.py`) |
| Core classes | `HexState`, `HexNet`, `MCTS`, `ReplayBuffer` |
| Players | `BLACK = 1` moves first and connects top↔bottom; `WHITE = -1` connects left↔right; empty `0` |
| Actions | `r*N + c`; `SWAP = N*N`; policy vector length `N*N + 1` |
| Net input | `float32 [B, 3, N, N]`: own stones, opponent stones, swap-available plane (canonical view) |
| ONNX I/O names | input `board`; outputs `policy_logits [B, N*N+1]`, `value [B, 1]` (from the side to move, in [-1, 1]) |
| Config | `configs/<run>.toml`: `board_size`, `swap_rule`, `blocks`, `channels`, `sims_selfplay`, `batch_size`, `lr`, `window_games`, `ckpt_every` |
| Run layout | `runs/<run>/{config.toml, latest.pt, ckpt/ckpt_<step:07d>.pt, games/<worker>_<ts>.npz, arena/elo.json}` |
| Shipped models | `web/models/hex<N>_<level>.onnx`, `web/models/manifest.json` = `{sizes: {"7": [{level, name, file, elo, sims}]}}` |
| Web files | `web/index.html`, `web/hex.js`, `web/mcts.js`, `web/worker.js`, `web/ui.js`, `web/style.css` |
| Tests | `tests/test_game.py`, `test_solver.py`, `test_mcts.py`, `test_export.py`, `web/test/*.test.js`, `tests/fixtures/games.json` |

## 5. Phases
1. **Rules and ground truth**: `game.py`, swap rule, the ≤4x4 solver, pytest, the JS rules port, and the parity fixture.
2. **Single-machine AlphaZero loop**: net, MCTS, self-play, trainer. Prove it learns on 4x4/5x5, where it should find the solver's winning moves, then 7x7 on one box. Measure games per hour.
3. **Farm**: distribute self-play across the mini PCs with the shared run dir, then add snapshots, the arena and Elo. Train 7x7 to convergence.
4. **Export and web page**: ONNX export plus parity checks, browser MCTS in a worker, heatmap, win estimate, difficulty/size pickers. Playable 7x7 exhibit.
5. **Scale and ship**: warm-start 9x9 (and 11x11 if time allows), pick the levels, check performance on mobile, and deploy to the AI Playground.

## 6. Risks (and how to find out early)
- **Pipeline mismatch (highest)**: the orchestrator expects Factorio milestones verified by ftest. If it can't run pytest/node as the referee, every milestone stalls. *Check before phase 1:* run one trivial pytest through the orchestrator.
- **Self-play throughput in Python**: MCTS in pure Python with per-leaf torch calls can be ~100× too slow at 9x9 and above. *Phase 2 measures games per hour per core.* Fixes, in order: batched leaves across parallel games, numpy-vectorised tree, then (only if needed) a small C/numba core.
- **Training not converging, or silently wrong**: AlphaZero bugs (sign flips in value backup, transposition mistakes in the canonical view, swap handling) look like "it's just weak". *Mitigation:* solver-based tests on 4x4 (the net plus search must pick solver-winning moves), and a test that the canonical view round-trips. A frontier model is worth using for the MCTS/value-sign/swap code review.
- **Swap rule subtleties**: swapping is formally "the second player takes over the first stone, reflected into their own colour". Getting this wrong breaks both the rules and the canonical view. Test it explicitly on both sides.
- **Browser performance**: 11x11 with hundreds of sims per move on a phone may be slow. *Phase 4 measures ms per inference* on a laptop and a phone. Levels can trade sims for snapshot strength.
- **python_ctf_league reuse**: unknown fit, and not visible from this workspace. *Phase 3 starts by reading it.* The fallback is a ~100-line `farm.py` using ssh plus rsync.
- **Difficulty curve**: early snapshots may be uselessly random and late ones unbeatable. Pick levels by Elo, not by step number, and include a "beginner" level with low sims plus temperature.

## 7. Open questions for the user (with recommendations)
- **Q1. Referee for this project?** It isn't a Factorio mod. *Recommend:* pytest + `node --test` as the referee, with milestone tests in `tests/` written by the test-writer as usual. This needs the orchestrator's ftest step swapped for a command per project.
- **Q2. Shared library with Tilt Four, or a copy?** *Recommend:* copy for now. Keep MCTS/training game-agnostic behind a small `Game` interface (`legal_actions`, `play`, `terminal_value`, `encode`), and extract a shared package only once both projects work. Two users isn't enough to know what the right abstraction is.
- **Q3. Which board sizes ship?** *Recommend:* 7x7 and 9x9 at launch. Add 11x11 later only if training reaches a decent strength and browser performance holds up.
- **Q4. How do the farm machines share files?** Options are NFS, rsync over ssh, or whatever python_ctf_league already does. *Recommend:* whatever ctf_league uses. Otherwise rsync to the GPU box.
- **Q5. Where do the ONNX files and page get hosted, and how big can they be?** *Recommend:* keep each model under ~2 MB (64-ch × 6-block is ~0.5 MB fp32) and commit them to `web/models/`. Deploy by copying `web/` into the AI Playground's static folder. Please tell me how that site is deployed.
- **Q6. Swap rule on by default on the site?** *Recommend:* train with swap on, show it as a toggle on the page, default on for 9x9 and above, off for 7x7, where casual visitors find it confusing.
- **Q7. How many difficulty levels?** *Recommend:* 4 (Beginner, Casual, Strong, Max), chosen by Elo gaps from the arena.
