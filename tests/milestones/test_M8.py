"""M8 acceptance checks: self-play and shards (BRIEF M8, hexaz/selfplay.py and
hexaz/farm.py), plus the test promises due by M8 (_dev/PROMISES.md, from
R60-R62 / M7).

The M8 tests import hexaz.selfplay and hexaz.farm INSIDE the test functions:
the milestone is not built yet, and the file must stay collectible so the
promise tests (which cover earlier milestones' code and must pass on correct
code) can run. Until M8 lands, every M8 test fails.

Expected values are worked out by hand (the canonical-target swap turn, the
push_shard accepted/duplicate/conflict sequence, the fetch_checkpoint sha) or
computed by an independent method written inside this file (the canonical legal
mask, the replay of a recorded game), never read back from the implementation's
own output.

The swap turn is exercised deterministically with OnehotSwap, an evaluator that
puts all prior mass on SWAP whenever it is available, plus dirichlet_frac = 0
(no root noise): MCTS then concentrates every simulation on SWAP and the piece
swap is taken on White's first turn for every seed.

Every worker_main call runs in a daemon thread with join(timeout=60) and the
thread's exception is re-raised, so a broken STOP / max_shards / HubForbidden
handling fails one test instead of hanging the referee. One test
(test_worker_main_returns_when_stop_appears_during_the_run) creates STOP while
the worker is already running: its push_shard creates the stop file and returns
"accepted", with max_shards=None, so only the between-games STOP check can end
the run.
"""

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest
import torch

from hexaz import runio
from hexaz.config import validate_config
from hexaz.game import BLACK, EMPTY, WHITE, HexState, swap_action

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures"
# §2.5 / BRIEF M8: shard_id = <worker>_<uuid4 hex>, file <shard_id>.npz.
SHARD_NAME_RE = r"[A-Za-z0-9-]+_[0-9a-f]{32}\.npz"
META_KEYS = {
    "shard_id",
    "run",
    "worker",
    "board_size",
    "swap_mix",
    "ckpt_steps",
    "n_games",
    "n_positions",
    "created",
}


# --- helpers ----------------------------------------------------------------


def _cfg(run="m8_t", board_size=3, **overrides):
    """A tiny validated config. dirichlet_frac defaults to 0 so root noise is
    a no-op and a swap-forcing evaluator's prior is not diluted."""
    base = {
        "run": run,
        "board_size": board_size,
        "blocks": 1,
        "channels": 8,
        "sims_selfplay": 8,
        "temp_moves": 2,
        "games_per_shard": 1,
        "leaf_batch": 1,
        "dirichlet_frac": 0.0,
        "swap_mix": 0.0,
    }
    base.update(overrides)
    return validate_config(base)


class OnehotSwap:
    """Evaluator that puts all prior mass on SWAP when it is available (so the
    piece swap is taken deterministically), else uniform over the legal cells.
    Values are 0. Priors are in real action order, masked and normalised, per
    the M5 evaluator contract."""

    def evaluate(self, states):
        states = list(states)
        n = states[0].n
        length = n * n + 1
        priors = np.zeros((len(states), length), dtype=np.float64)
        values = np.zeros(len(states), dtype=np.float64)
        for i, s in enumerate(states):
            legal = s.legal_actions()
            if swap_action(n) in legal:
                priors[i, swap_action(n)] = 1.0
            else:
                cells = [a for a in legal if a != swap_action(n)]
                priors[i, cells] = 1.0 / len(cells)
        return priors, values


def _expected_canonical_mask(state):
    """Legal mask in canonical order, computed independently from the board.

    For Black to move canonical == real; for White to move the canonical view
    is the transpose, so canonical cell (rr, cc) is real cell (cc, rr). SWAP is
    set iff the swap is available now. All zeros when the game is over (§2.3).
    """
    n = state.n
    mask = np.zeros(n * n + 1, dtype=np.uint8)
    if state.is_terminal():
        return mask
    board = state.board
    if state.to_move == BLACK:
        for a in range(n * n):
            r, c = divmod(a, n)
            if board[r, c] == EMPTY:
                mask[a] = 1
    else:
        for a_can in range(n * n):
            rr, cc = divmod(a_can, n)
            if board[cc, rr] == EMPTY:  # canonical (rr, cc) == real (cc, rr)
                mask[a_can] = 1
    if state.swap_available():
        mask[n * n] = 1
    return mask


class FakeTransport:
    """Stands in for LocalTransport in the worker_main tests. It records every
    push and raises `push_error` (if given) instead of returning a result.
    `on_push` (if given) runs after each recorded push, before the result —
    used to create the STOP file mid-run."""

    def __init__(self, latest_info=None, push_error=None, ckpt_path=None, on_push=None):
        self._latest_info = latest_info
        self._push_error = push_error
        self._ckpt_path = ckpt_path
        self._on_push = on_push
        self.pushes = []

    def latest(self):
        return self._latest_info

    def fetch_checkpoint(self, info):
        return self._ckpt_path

    def push_shard(self, local_path, shard_id):
        self.pushes.append((str(local_path), shard_id))
        if self._on_push is not None:
            self._on_push(local_path, shard_id)
        if self._push_error is not None:
            raise self._push_error
        return "accepted"


def _run_worker_in_thread(fn, *args, **kwargs):
    """Run a blocking worker_main call in a daemon thread.

    join(timeout=60); assert the thread finished; re-raise whatever it caught
    (so `pytest.raises` still works around this). Without this, a broken STOP
    check, max_shards handling or HubForbidden handling hangs the referee
    forever instead of failing one test.
    """
    result = {}

    def target():
        try:
            result["value"] = fn(*args, **kwargs)
        except BaseException as exc:  # re-raised below, on the main thread
            result["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(timeout=60)
    assert not thread.is_alive(), (
        "worker_main did not return within 60 s — broken STOP / max_shards / "
        "error handling (the call runs in a daemon thread so the referee "
        "itself is not hung)"
    )
    if "error" in result:
        raise result["error"]
    return result.get("value")


def _run_tree(tmp_path, run="m8_wm", board_size=3):
    """A run dir with ckpt/, games/ and workers/<worker>/outbox/ present."""
    run_dir = tmp_path / run
    (run_dir / "ckpt").mkdir(parents=True)
    (run_dir / "games").mkdir(parents=True)
    (run_dir / "workers" / "w1" / "outbox").mkdir(parents=True)
    return run_dir


# --- M8 acceptance check 1: play_game sample shapes/dtypes, pi, mask, z ----


def test_play_game_shapes_dtypes_pi_mask_z_and_swap_alternation():
    from hexaz.selfplay import play_game

    n = 3
    cfg = _cfg(run="m8_pg", board_size=n, sims_selfplay=8, temp_moves=2)
    samples, record = play_game(OnehotSwap(), n, True, cfg, np.random.default_rng(0))

    moves = record["moves"]
    assert record["swap_rule"] is True
    assert record["winner"] in (BLACK, WHITE)
    # The piece swap is taken on White's first turn (OnehotSwap + no noise).
    assert swap_action(n) in moves, "the recorded game must contain the swap"
    T = len(moves)
    assert T > 0

    planes, pi, mask, z = samples["planes"], samples["pi"], samples["mask"], samples["z"]
    # Shapes and dtypes per §2.5.
    assert planes.shape == (T, 4, n, n) and planes.dtype == np.uint8
    assert pi.shape == (T, n * n + 1) and pi.dtype == np.float32
    assert mask.shape == (T, n * n + 1) and mask.dtype == np.uint8
    assert z.shape == (T,) and z.dtype == np.float32
    assert set(samples) == {"planes", "pi", "mask", "z"}

    # Each pi row sums to 1 and is 0 wherever mask is 0.
    for t in range(T):
        assert float(pi[t].sum()) == pytest.approx(1.0, abs=1e-5), t
        assert np.all(pi[t][mask[t] == 0] == 0.0), t

    # The mask of every recorded position equals an independently computed
    # canonical legal mask (replaying the moves from the empty board).
    state = HexState(n, True)
    for t, a in enumerate(moves):
        assert np.array_equal(mask[t], _expected_canonical_mask(state)), t
        state = state.play(a)

    # z is ±1 and alternates sign between consecutive plies, including across
    # the swap (the side to move flips Black->White->Black... every ply).
    assert set(np.unique(z)) <= {1.0, -1.0}
    for t in range(T - 1):
        assert z[t + 1] == -z[t], f"z must alternate at ply {t}: {z[t]} -> {z[t + 1]}"


# --- M8 acceptance check 2: exact canonical target on White's swap turn ----


def test_visits_to_canonical_pi_white_swap_turn_is_exact():
    from hexaz.selfplay import visits_to_canonical_pi

    # 3x3, swap_rule on, moves [1]: Black at (0, 1), White to move, swap legal.
    state = HexState.from_moves(3, True, [1])
    assert state.to_move == WHITE
    assert state.swap_available()

    # Visits in REAL order: cell (1, 0)=6, cell (1, 2)=1, SWAP=3, others 0.
    visits = np.zeros(3 * 3 + 1, dtype=np.float64)
    visits[3] = 6  # (1, 0)
    visits[5] = 1  # (1, 2)
    visits[9] = 3  # SWAP

    pi = visits_to_canonical_pi(state, visits)
    assert pi.shape == (10,)
    # (1, 0) transposes to (0, 1) = action 1; (1, 2) -> (2, 1) = action 7;
    # SWAP stays SWAP. Sum is 10, so pi = [0.6, 0.1, 0.3] at 1, 7, 9.
    # Per-element: the three known entries, the sum, and exact zeros for the
    # rest of the row. A uniform-over-legal pi (0.125 on all 8 legal cells)
    # fails the per-element checks below.
    assert float(pi[1]) == pytest.approx(0.6, abs=1e-6)
    assert float(pi[7]) == pytest.approx(0.1, abs=1e-6)
    assert float(pi[9]) == pytest.approx(0.3, abs=1e-6)
    assert float(pi.sum()) == pytest.approx(1.0, abs=1e-6)
    for a in range(10):
        if a not in (1, 7, 9):
            assert float(pi[a]) == 0.0, f"pi[{a}] must be exactly 0"


# --- M8 acceptance check 3: a recorded game replays legally, winner vs z ---


def test_recorded_game_replays_legally_and_winner_matches_first_z():
    from hexaz.mcts import StubEvaluator
    from hexaz.selfplay import play_game

    n = 3
    cases = (
        (False, StubEvaluator(), 1),  # no swap
        (True, OnehotSwap(), 2),  # the swap is taken
    )
    for swap_rule, evaluator, seed in cases:
        cfg = _cfg(run="m8_pg", board_size=n, sims_selfplay=8, temp_moves=2)
        samples, record = play_game(evaluator, n, swap_rule, cfg, np.random.default_rng(seed))
        assert record["swap_rule"] is swap_rule
        assert set(record) == {"moves", "winner", "swap_rule"}
        if swap_rule:
            # OnehotSwap + no noise takes the piece swap, so the replay below
            # exercises a SWAP move, not just cell moves.
            assert swap_action(n) in record["moves"]

        # Replay every recorded move from the empty board; play() raises on an
        # illegal move, so a clean replay proves the game is legal.
        state = HexState(n, swap_rule)
        for a in record["moves"]:
            state = state.play(a)
        assert state.is_terminal(), "a recorded game must be a full game"
        assert state.winner == record["winner"]
        assert record["winner"] in (BLACK, WHITE)

        # z of the first position (Black to move) is +1 iff Black won, -1
        # iff White won. z[0] = 0 must NOT pass for either winner.
        z0 = float(samples["z"][0])
        expected_z0 = 1.0 if record["winner"] == BLACK else -1.0
        assert z0 == expected_z0, (
            f"swap_rule={swap_rule}: winner={record['winner']} but z[0]={z0}"
        )


# --- M8 acceptance check 4: write_shard -> read_shard round-trip + meta ----


def test_write_shard_read_shard_roundtrip_meta_and_filename(tmp_path):
    from hexaz.mcts import StubEvaluator
    from hexaz.selfplay import play_game, read_shard, write_shard

    n = 3
    cfg = _cfg(run="m8_shard", board_size=n, sims_selfplay=8, temp_moves=2, swap_mix=0.5)
    games = []
    for seed in (10, 11):
        samples, _record = play_game(StubEvaluator(), n, False, cfg, np.random.default_rng(seed))
        games.append(samples)

    out_dir = tmp_path / "shards"
    out_dir.mkdir()
    meta_in = {"run": "m8_shard", "swap_mix": 0.5, "ckpt_steps": [10, 20]}
    shard_id, path = write_shard(out_dir, "w1", games, meta_in)

    # The file name is <worker>_<uuid4 hex>.npz and lives in out_dir.
    assert re.fullmatch(SHARD_NAME_RE, path.name), path.name
    assert path == out_dir / f"{shard_id}.npz"
    assert path.is_file()
    # Exactly one file in out_dir: no .tmp_ leftovers.
    assert [p.name for p in out_dir.iterdir()] == [path.name]

    arrays, meta = read_shard(path)

    # The on-disk format is the contract the M9 trainer and the M13 hub read,
    # so a writer and a reader that agree on the wrong format must not pass:
    # planes uint8, pi float32, mask uint8, z float32, and meta a 0-d str
    # (Unicode) array holding JSON (§2.5).
    with np.load(path, allow_pickle=False) as raw:
        assert raw["planes"].dtype == np.uint8, raw["planes"].dtype
        assert raw["pi"].dtype == np.float32, raw["pi"].dtype
        assert raw["mask"].dtype == np.uint8, raw["mask"].dtype
        assert raw["z"].dtype == np.float32, raw["z"].dtype
        assert raw["meta"].shape == (), raw["meta"].shape
        assert raw["meta"].dtype.kind == "U", raw["meta"].dtype
        on_disk_meta = json.loads(str(raw["meta"]))
    assert isinstance(on_disk_meta, dict), on_disk_meta

    # The meta has every §2.5 field with the expected values.
    assert set(meta) == META_KEYS, set(meta)
    assert meta["shard_id"] == shard_id
    assert meta["run"] == "m8_shard"
    assert meta["worker"] == "w1"
    assert meta["board_size"] == n
    assert meta["swap_mix"] == 0.5
    assert meta["ckpt_steps"] == [10, 20]
    assert meta["n_games"] == 2
    n_positions = int(sum(g["z"].shape[0] for g in games))
    assert meta["n_positions"] == n_positions

    # The arrays round-trip; read_shard returns planes float32 and mask bool
    # (§2.5). assert_array_equal ignores dtype, so check dtypes explicitly.
    T = n_positions
    exp_planes = np.concatenate([g["planes"] for g in games]).astype(np.float32)
    exp_pi = np.concatenate([g["pi"] for g in games]).astype(np.float32)
    exp_mask = np.concatenate([g["mask"] for g in games]).astype(bool)
    exp_z = np.concatenate([g["z"] for g in games]).astype(np.float32)
    assert arrays["planes"].shape == (T, 4, n, n)
    assert arrays["pi"].shape == (T, n * n + 1)
    assert arrays["mask"].shape == (T, n * n + 1)
    assert arrays["z"].shape == (T,)
    assert arrays["planes"].dtype == np.float32, arrays["planes"].dtype
    assert arrays["pi"].dtype == np.float32, arrays["pi"].dtype
    assert arrays["z"].dtype == np.float32, arrays["z"].dtype
    np.testing.assert_array_equal(arrays["planes"], exp_planes)
    np.testing.assert_array_equal(arrays["pi"], exp_pi)
    assert arrays["mask"].dtype == np.bool_
    np.testing.assert_array_equal(arrays["mask"], exp_mask)
    np.testing.assert_array_equal(arrays["z"], exp_z)


def test_new_shard_id_format_and_uniqueness():
    from hexaz.selfplay import new_shard_id

    id1 = new_shard_id("w1")
    id2 = new_shard_id("w1")
    assert re.fullmatch(r"[A-Za-z0-9-]+_[0-9a-f]{32}", id1), id1
    assert id1.startswith("w1_")
    assert id1 != id2, "new_shard_id must be unique per call"
    # A worker name with digits and hyphens is accepted by the pattern.
    assert re.fullmatch(r"[A-Za-z0-9-]+_[0-9a-f]{32}", new_shard_id("worker-2"))


# --- M8 acceptance check 5: push_shard accepted / duplicate / conflict -----


def test_push_shard_accepted_then_duplicate_then_conflict(tmp_path):
    from hexaz.farm import LocalTransport, ShardConflict

    run_dir = tmp_path / "run"
    (run_dir / "games").mkdir(parents=True)
    transport = LocalTransport(run_dir)

    local = tmp_path / "local_shard.npz"
    data_a = b"AAA-shard-bytes"
    local.write_bytes(data_a)
    shard_id = "w1_" + "cd" * 16  # 32 hex chars
    stored = run_dir / "games" / f"{shard_id}.npz"

    # First push of these bytes: accepted, one file on disk.
    assert transport.push_shard(local, shard_id) == "accepted"
    assert stored.read_bytes() == data_a
    # Same id and same bytes again: duplicate, still one file, bytes unchanged.
    assert transport.push_shard(local, shard_id) == "duplicate"
    assert stored.read_bytes() == data_a
    assert [p.name for p in (run_dir / "games").iterdir()] == [stored.name]

    # Same id, different bytes: ShardConflict, and the stored file is unchanged.
    local.write_bytes(b"BBB-different-bytes")
    with pytest.raises(ShardConflict):
        transport.push_shard(local, shard_id)
    assert stored.read_bytes() == data_a, "the stored file must not be replaced"
    assert [p.name for p in (run_dir / "games").iterdir()] == [stored.name]


# --- M8 acceptance check 6: fetch_checkpoint verifies sha256 ---------------


def test_fetch_checkpoint_returns_path_and_raises_checksum_error(tmp_path):
    from hexaz.farm import ChecksumError, LocalTransport

    run_dir = tmp_path / "run"
    (run_dir / "ckpt").mkdir(parents=True)
    ckpt_path = run_dir / "ckpt" / "ckpt_0000001.pt"
    ckpt_path.write_bytes(b"checkpoint-bytes")
    transport = LocalTransport(run_dir)

    good = {"step": 1, "file": "ckpt_0000001.pt", "sha256": runio.sha256_file(ckpt_path), "board_size": 3}
    got = transport.fetch_checkpoint(good)
    assert Path(got) == ckpt_path, got

    # A wrong sha256 for the same file must raise ChecksumError.
    bad = dict(good, sha256="0" * 64)
    with pytest.raises(ChecksumError):
        transport.fetch_checkpoint(bad)

    # latest() reads latest.json, and returns None when it is absent.
    assert transport.latest() is None
    latest = {"step": 1, "file": "ckpt_0000001.pt", "sha256": good["sha256"], "board_size": 3}
    runio.atomic_write_json(run_dir / "latest.json", latest)
    assert transport.latest() == latest


# --- M8 acceptance check 7: worker_main error routing ---------------------


def test_worker_main_hubforbidden_raises_and_shard_stays_in_outbox(tmp_path):
    from hexaz.farm import HubForbidden
    from hexaz.selfplay import worker_main

    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    shard_id = "w1_" + "ab" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"stale shard")

    transport = FakeTransport(push_error=HubForbidden("bad token"))
    cfg = _cfg(run="m8_wm", board_size=3)
    # In a daemon thread with a bounded join: a worker that ignores
    # HubForbidden (instead of raising) must fail this test, not hang it.
    with pytest.raises(HubForbidden):
        _run_worker_in_thread(
            worker_main,
            transport, run_dir, "w1", cfg,
            outbox=outbox, seed=0, retry_wait=0.01,
        )

    # A forbidden push is fatal: the worker raises and the shard stays in the
    # outbox (it is NOT moved to rejected/).
    assert (outbox / f"{shard_id}.npz").is_file(), "the shard must stay in the outbox"
    rejected = outbox / "rejected"
    assert not rejected.exists() or not list(rejected.glob("*.npz")), (
        "HubForbidden must not move the shard to rejected/"
    )


def test_worker_main_hubrejected_moves_shard_to_rejected(tmp_path):
    from hexaz.farm import HubRejected
    from hexaz.selfplay import worker_main

    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    shard_id = "w1_" + "cd" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"stale shard")

    # A permanent rejection moves the shard out of the outbox and the worker
    # keeps going; stop_path makes it return after the re-push phase.
    stop_path = run_dir / "STOP"
    stop_path.write_text("stop", encoding="utf-8")
    transport = FakeTransport(latest_info=None, push_error=HubRejected("permanent"))
    cfg = _cfg(run="m8_wm", board_size=3)
    _run_worker_in_thread(
        worker_main,
        transport, run_dir, "w1", cfg,
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=0.01,
    )

    assert (outbox / "rejected" / f"{shard_id}.npz").is_file(), (
        "a HubRejected shard must be moved to outbox/rejected/"
    )
    assert not (outbox / f"{shard_id}.npz").exists(), (
        "the rejected shard must be moved out of the outbox root"
    )


# --- M8 acceptance check 8: worker_main shard production + outbox/stop -----


def test_worker_main_max_shards_one_produces_one_shard_and_empty_outbox(tmp_path):
    from hexaz.farm import LocalTransport
    from hexaz.model import make_net, save_checkpoint
    from hexaz.selfplay import worker_main

    run_name = "m8_wm"
    run_dir = _run_tree(tmp_path, run=run_name)
    outbox = run_dir / "workers" / "w1" / "outbox"
    cfg = _cfg(
        run=run_name, board_size=3, blocks=1, channels=8,
        sims_selfplay=8, games_per_shard=1, swap_mix=0.0,
    )

    # A hand-made latest.json pointing at a real tiny checkpoint.
    torch.manual_seed(0)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(net.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"])
    ckpt_path = run_dir / "ckpt" / "ckpt_0000001.pt"
    save_checkpoint(ckpt_path, net, optimizer, 1, cfg)
    latest = {
        "step": 1,
        "file": "ckpt_0000001.pt",
        "sha256": runio.sha256_file(ckpt_path),
        "board_size": 3,
    }
    runio.atomic_write_json(run_dir / "latest.json", latest)

    transport = LocalTransport(run_dir)
    _run_worker_in_thread(
        worker_main,
        transport, run_dir, "w1", cfg,
        outbox=outbox, seed=0, max_shards=1, retry_wait=0.01,
    )

    shards = sorted((run_dir / "games").glob("*.npz"))
    assert len(shards) == 1, f"expected exactly one shard in games/, got {[p.name for p in shards]}"
    assert re.fullmatch(SHARD_NAME_RE, shards[0].name), shards[0].name
    assert not list(outbox.glob("*.npz")), "the outbox must be empty after an accepted push"

    # Inspect the one shard: an empty or wrongly-labelled file with a
    # matching name must not pass. The game was played under the step-1
    # checkpoint, so ckpt_steps is [1] (one entry per game, §2.5).
    from hexaz.selfplay import read_shard

    arrays, meta = read_shard(shards[0])
    assert meta["run"] == "m8_wm", meta
    assert meta["worker"] == "w1", meta
    assert meta["board_size"] == 3, meta
    assert meta["n_games"] == 1, meta
    assert meta["ckpt_steps"] == [1], meta
    assert meta["n_positions"] == len(arrays["z"]) > 0, meta


def test_worker_main_returns_when_stop_appears_during_the_run(tmp_path):
    """STOP created while the worker is already running (item 5a).

    Every other STOP test creates the file BEFORE worker_main starts, so a
    build that checks STOP only once at start passes those. Here the STOP
    file does not exist when the worker starts: the fake transport's
    push_shard creates it (after the first game's shard push) and returns
    "accepted". The worker must notice it between games and return — with
    max_shards=None it would otherwise loop forever.
    """
    from hexaz.model import make_net, save_checkpoint
    from hexaz.selfplay import worker_main

    run_name = "m8_wm"
    run_dir = _run_tree(tmp_path, run=run_name)
    outbox = run_dir / "workers" / "w1" / "outbox"
    cfg = _cfg(
        run=run_name, board_size=3, blocks=1, channels=8,
        sims_selfplay=8, games_per_shard=1, swap_mix=0.0,
    )

    # A hand-made latest.json and a real tiny checkpoint, as in the
    # max_shards test, so the worker can actually fetch and load one.
    torch.manual_seed(0)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(net.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"])
    ckpt_path = run_dir / "ckpt" / "ckpt_0000001.pt"
    save_checkpoint(ckpt_path, net, optimizer, 1, cfg)
    latest = {
        "step": 1,
        "file": "ckpt_0000001.pt",
        "sha256": runio.sha256_file(ckpt_path),
        "board_size": 3,
    }
    runio.atomic_write_json(run_dir / "latest.json", latest)

    stop_path = run_dir / "STOP"
    assert not stop_path.exists()

    def create_stop(_local_path, _shard_id):
        stop_path.write_text("stop", encoding="utf-8")

    transport = FakeTransport(
        latest_info=latest, ckpt_path=ckpt_path, on_push=create_stop,
    )
    # max_shards=None: only the STOP file can end the run. games_per_shard=1
    # keeps each game (and therefore the run) tiny.
    _run_worker_in_thread(
        worker_main,
        transport, run_dir, "w1", cfg,
        outbox=outbox, seed=0, max_shards=None, stop_path=stop_path, retry_wait=0.01,
    )

    # The worker returned (bounded join above), and it pushed exactly one
    # shard: the one whose push created the STOP file. No second game.
    assert len(transport.pushes) == 1, transport.pushes
    assert stop_path.is_file()


def test_worker_main_pushes_a_shard_left_in_the_outbox_on_start(tmp_path):
    from hexaz.selfplay import worker_main

    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    shard_id = "w1_" + "ef" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"pre-existing shard")

    # stop_path makes worker_main return after the re-push phase; latest() is
    # None so the worker never starts a new game.
    stop_path = run_dir / "STOP"
    stop_path.write_text("stop", encoding="utf-8")
    transport = FakeTransport(latest_info=None)  # pushes return "accepted"
    cfg = _cfg(run="m8_wm", board_size=3)
    _run_worker_in_thread(
        worker_main,
        transport, run_dir, "w1", cfg,
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=0.01,
    )

    # The shard that was left in the outbox was pushed on start ...
    assert any(sid == shard_id for _, sid in transport.pushes), transport.pushes
    # ... and removed from the outbox after the accepted push.
    assert not (outbox / f"{shard_id}.npz").exists()
    assert not list(outbox.glob("*.npz"))


def test_worker_main_conflicting_outbox_shard_ends_up_in_rejected(tmp_path):
    from hexaz.farm import LocalTransport
    from hexaz.selfplay import worker_main

    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    games_dir = run_dir / "games"
    shard_id = "w1_" + "12" * 16
    # games/ already holds this shard id with different bytes, so re-pushing
    # the outbox copy of the same id is a publish_no_replace conflict.
    (games_dir / f"{shard_id}.npz").write_bytes(b"bytes-already-in-games")
    (outbox / f"{shard_id}.npz").write_bytes(b"bytes-in-outbox")

    stop_path = run_dir / "STOP"
    stop_path.write_text("stop", encoding="utf-8")
    transport = LocalTransport(run_dir)  # no latest.json: latest() is None
    cfg = _cfg(run="m8_wm", board_size=3)
    _run_worker_in_thread(
        worker_main,
        transport, run_dir, "w1", cfg,
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=0.01,
    )

    rejected = outbox / "rejected" / f"{shard_id}.npz"
    assert rejected.is_file(), "the conflicting outbox shard must move to outbox/rejected/"
    assert rejected.read_bytes() == b"bytes-in-outbox"
    assert (games_dir / f"{shard_id}.npz").read_bytes() == b"bytes-already-in-games", (
        "the already-stored file must be left unchanged"
    )
    assert not (outbox / f"{shard_id}.npz").exists()


# --- promise R60 / M7: HexNet.forward policy action order ------------------


@pytest.mark.parametrize("n", (2, 4))
def test_promise_r60_policy_action_order_cells_row_major_swap_last(n):
    from hexaz.model import HexNet

    # Deterministic weights that make the cell logits an asymmetric function of
    # position (the strict-upper-triangular plane) and give a distinct swap
    # scalar (the mean of that plane), so a transposed flatten or a SWAP-first
    # layout cannot produce the expected vector.
    net = HexNet(blocks=1, channels=4)
    net.eval()
    for module in net.modules():
        if isinstance(module, torch.nn.BatchNorm2d):
            module.eps = 0.0  # eval + default running stats + eps 0 => identity
    with torch.no_grad():
        net.stem[0].weight.zero_()
        net.stem[0].bias.zero_()
        net.stem[0].weight[0, 0, 1, 1] = 1.0  # plane 0 centre tap -> channel 0
        block = net.blocks[0]
        block.conv1.weight.zero_()
        block.conv1.bias.zero_()
        block.conv2.weight.zero_()
        block.conv2.bias.zero_()
        net.policy_conv[0].weight.zero_()
        net.policy_conv[0].bias.zero_()
        net.policy_conv[0].weight[0, 0, 0, 0] = 1.0
        net.policy_conv[0].weight[1, 0, 0, 0] = 1.0
        net.policy_conv[3].weight.zero_()
        net.policy_conv[3].bias.zero_()
        net.policy_conv[3].weight[0, 0, 0, 0] = 1.0
        net.swap_logit.weight.zero_()
        net.swap_logit.bias.zero_()
        net.swap_logit.weight[0, 0] = 1.0

    x = torch.zeros(1, 4, n, n)
    for r in range(n):
        for c in range(n):
            if r < c:
                x[0, 0, r, c] = 1.0  # plane 0: strict upper triangle
    with torch.no_grad():
        policy, _value = net(x)

    cells = [1.0 if r < c else 0.0 for r in range(n) for c in range(n)]
    swap = float(sum(cells)) / (n * n)
    expected = torch.tensor(cells + [swap])
    assert tuple(policy.shape) == (1, n * n + 1)
    # Each cell logit lands at r*n+c (row-major) and the swap scalar at n*n.
    assert torch.allclose(policy[0], expected, rtol=0.0, atol=1e-9), (
        n, policy[0].tolist(), expected.tolist()
    )
    # The pattern is asymmetric, so a transposed flatten would differ ...
    transposed = torch.tensor([cells[c * n + r] for r in range(n) for c in range(n)] + [swap])
    assert not torch.allclose(policy[0], transposed, rtol=0.0, atol=1e-9), (
        "a transposed flatten must not match"
    )
    # ... and a SWAP-first layout would differ.
    swap_first = torch.tensor([swap] + cells)
    assert not torch.allclose(policy[0], swap_first, rtol=0.0, atol=1e-9), (
        "a SWAP-first layout must not match"
    )
    # The swap scalar is distinct from every cell logit.
    assert all(abs(swap - v) > 1e-6 for v in cells)


# --- promise R61 / M7: checkpoint optimizer fidelity -----------------------


def test_promise_r61_checkpoint_optimizer_fidelity(tmp_path):
    from hexaz.model import load_net, make_net, save_checkpoint

    cfg = validate_config({"run": "m8_optim", "board_size": 4, "blocks": 1, "channels": 8})
    torch.manual_seed(5)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(net.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"])

    # A few training steps so the optimizer state (step, exp_avg, exp_avg_sq)
    # is populated and non-trivial before we save.
    x = torch.full((2, 4, 4, 4), 0.3)
    for _ in range(3):
        optimizer.zero_grad()
        policy, value = net(x)
        (policy.sum() + value.sum()).backward()
        optimizer.step()

    before = copy.deepcopy(optimizer.state_dict())
    assert before["state"], "the optimizer state must be populated before saving"
    assert any(
        bool(torch.any(s["exp_avg"] != 0)) for s in before["state"].values()
    ), "the Adam moments must be non-zero"

    ckpt_path = tmp_path / "ckpt_0000123.pt"
    save_checkpoint(ckpt_path, net, optimizer, 123, cfg)
    _loaded, ckpt = load_net(ckpt_path)
    stored = ckpt["optimizer"]

    # param_groups: lr, weight_decay, betas and the parameter ids.
    assert len(stored["param_groups"]) == len(before["param_groups"])
    for new_group, old_group in zip(stored["param_groups"], before["param_groups"], strict=True):
        assert new_group["lr"] == old_group["lr"]
        assert new_group["weight_decay"] == old_group["weight_decay"]
        assert tuple(new_group["betas"]) == tuple(old_group["betas"])
        assert list(new_group["params"]) == list(old_group["params"])

    # Per-param state: the same keys, and step / exp_avg / exp_avg_sq equal.
    assert set(stored["state"]) == set(before["state"])
    for pid, old_state in before["state"].items():
        new_state = stored["state"][pid]
        assert set(new_state) == set(old_state), pid
        for key, old_val in old_state.items():
            new_val = new_state[key]
            if isinstance(old_val, torch.Tensor):
                assert torch.equal(new_val, old_val), (pid, key)
            else:
                assert new_val == old_val, (pid, key)
    # The named fields the promise calls out are present.
    for pid, state in stored["state"].items():
        assert "step" in state and "exp_avg" in state and "exp_avg_sq" in state, pid


# --- promise R62 / M7: the fixture generator never writes into the checkout -


def test_promise_r62_make_fixtures_temp_tree_leaves_checkout_untouched(tmp_path):
    names = ("games.json", "encode.json", "search.json")
    committed_bytes = {name: (FIXTURES / name).read_bytes() for name in names}
    committed_mtimes = {name: (FIXTURES / name).stat().st_mtime_ns for name in names}

    # A foreign cwd that must stay empty.
    foreign = tmp_path / "foreign"
    foreign.mkdir()

    # Run the generator only from fresh temp-tree copies of the script. The
    # script resolves its output paths from its own location, so its copies
    # write into the tree, never into the checkout.
    for run in (1, 2):
        tree = tmp_path / f"tree{run}"
        script = tree / "scripts" / "make_fixtures.py"
        script.parent.mkdir(parents=True)
        shutil.copyfile(REPO / "scripts" / "make_fixtures.py", script)
        env = dict(os.environ)
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = str(REPO) + (os.pathsep + existing if existing else "")
        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(tree if run == 1 else foreign),
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert proc.returncode == 0, f"run {run}: {proc.stderr}"
        for name in names:
            out = tree / "tests" / "fixtures" / name
            assert out.is_file(), f"run {run}: {name} was not created"
            assert out.read_bytes() == committed_bytes[name], (
                f"run {run}: {name} differs from the committed fixture"
            )
        assert list(foreign.iterdir()) == [], f"run {run}: the foreign cwd was written to"

    # The checkout itself: bytes and mtimes of all three fixtures unchanged.
    for name in names:
        path = FIXTURES / name
        assert path.read_bytes() == committed_bytes[name], f"{name} changed in the checkout"
        assert path.stat().st_mtime_ns == committed_mtimes[name], (
            f"{name} mtime changed in the checkout"
        )
