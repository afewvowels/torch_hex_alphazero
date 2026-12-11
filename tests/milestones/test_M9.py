"""M9 trainer acceptance checks and the outstanding R66–R69 promises."""

import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from collections import Counter
from threading import Thread
from pathlib import Path

import numpy as np
import pytest
import torch

from hexaz import runio
from hexaz.config import load_config, save_config, validate_config
from hexaz.game import HexState
from hexaz.model import HexNet
from hexaz.selfplay import write_shard

REPO = Path(__file__).resolve().parents[2]
TINY = REPO / "configs" / "hex4_tiny.toml"


@pytest.fixture
def single_cpu_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    try:
        yield
    finally:
        torch.set_num_threads(previous)


def _run_dir(tmp_path, **overrides):
    cfg = validate_config({
        "run": "trainer", "board_size": 4, "blocks": 1, "channels": 4,
        "batch_size": 8, "min_buffer_games": 1, "window_games": 8,
        **overrides,
    })
    run = tmp_path / cfg["run"]
    (run / "games").mkdir(parents=True)
    (run / "ckpt").mkdir()
    save_config(cfg, run / "config.toml")
    return run


def _game(n):
    """Black connects the first column while White plays across the top."""
    state = HexState(n, False)
    moves = [action for row in range(n - 1) for action in (row * n, row + 1)]
    moves.append((n - 1) * n)
    planes, pi, masks, z = [], [], [], []
    for ply, action in enumerate(moves):
        planes.append(state.encode())
        masks.append(state.legal_mask())
        policy = np.zeros(n * n + 1, dtype=np.float32)
        policy[state.to_canonical_action(action)] = 1
        pi.append(policy)
        z.append(1 if ply % 2 == 0 else -1)
        state = state.play(action)
    return {
        "planes": np.array(planes, dtype=np.uint8),
        "pi": np.array(pi, dtype=np.float32),
        "mask": np.array(masks, dtype=np.uint8),
        "z": np.array(z, dtype=np.float32),
    }


def _shard(run, worker, games, *, mtime=100, n=4, run_name=None):
    shard_id, path = write_shard(run / "games", worker, [_game(n)] * games, {
        "run": run_name or run.name, "swap_mix": 0.0, "ckpt_steps": [0] * games,
    })
    os.utime(path, (mtime, mtime))
    return shard_id


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path):
    return json.loads(path.read_text())


def _checkpoint(run, step):
    return run / "ckpt" / f"ckpt_{step:07d}.pt"


def _payload(path):
    return torch.load(path, map_location="cpu", weights_only=True)


def _ledger(shards=(), games=0, rejected=()):
    return {"shards": list(shards), "rejected": list(rejected), "games_ingested": games}


def _assert_latest(run, step, ledger):
    path = _checkpoint(run, step)
    assert _json(run / "latest.json") == {
        "step": step, "file": path.name, "sha256": _digest(path), "board_size": 4,
    }
    payload = _payload(path)
    assert payload["step"] == step
    assert payload["ledger"] == ledger
    return payload


def _rows(run):
    with (run / "train_log.csv").open(newline="") as stream:
        rows = csv.DictReader(stream)
        assert rows.fieldnames == [
            "step", "policy_loss", "value_loss", "games_ingested", "unix_time",
        ]
        return list(rows)


def _steps(run):
    return [int(row["step"]) for row in _rows(run)]


class SimulatedCrash(Exception):
    pass


def _fail_json_write(monkeypatch, ordinal, filename):
    original = runio.atomic_write_json
    calls = []

    def write(path, obj):
        calls.append(Path(path).name)
        if len(calls) == ordinal:
            assert calls[-1] == filename
            raise SimulatedCrash(filename)
        return original(path, obj)

    monkeypatch.setattr(runio, "atomic_write_json", write)


@pytest.mark.parametrize("interrupted", [False, True], ids=["fresh", "orphan-restart"])
def test_step_zero_publication_and_recovery(tmp_path, monkeypatch, interrupted):
    from hexaz.train import Trainer

    run = _run_dir(tmp_path)
    if interrupted:
        with monkeypatch.context() as patch:
            _fail_json_write(patch, 1, "latest.json")
            with pytest.raises(SimulatedCrash, match="latest.json"):
                Trainer(run)
        assert _payload(_checkpoint(run, 0))["ledger"] == _ledger()
        assert not (run / "latest.json").exists()
        # Make accidental reuse of the step-zero orphan observable.
        _checkpoint(run, 0).write_bytes(b"orphan")
        _checkpoint(run, 7).write_bytes(b"another orphan")
        atomic_bytes = runio.atomic_write_bytes

        def check_orphan_removed(path, data):
            if Path(path) == _checkpoint(run, 0):
                assert not _checkpoint(run, 0).exists()
            return atomic_bytes(path, data)

        monkeypatch.setattr(runio, "atomic_write_bytes", check_orphan_removed)

    assert Trainer(run).committed_step == 0
    _assert_latest(run, 0, _ledger())
    assert _json(run / "ingested.json") == _ledger()
    assert sorted(p.name for p in (run / "ckpt").iterdir()) == ["ckpt_0000000.pt"]


def test_ingest_counts_games_orders_shards_and_skips_rejected(tmp_path, monkeypatch):
    from hexaz.train import Trainer

    run = _run_dir(tmp_path)
    trainer = Trainer(run)
    late = _shard(run, "a", 3, mtime=200)
    tie_second = _shard(run, "m", 2)
    tie_first = _shard(run, "b", 1)
    wrong_board = _shard(run, "n", 1, n=3)
    wrong_run = _shard(run, "o", 1, run_name="another")
    tmp_id = _shard(run, "p", 4)
    (run / "games" / f"{tmp_id}.npz").rename(run / "games" / f".tmp_{tmp_id}.npz")

    expected = _ledger([tie_first, tie_second, late], 6, [wrong_board, wrong_run])
    assert trainer.ingest() == 6
    assert trainer.ledger == expected
    assert trainer.ingest() == 0
    assert trainer.ledger == expected

    # Correct the contents under the rejected IDs. A scanner that keeps
    # retrying those IDs would now count the replacements as new games.
    for shard_id, worker in ((wrong_board, "n"), (wrong_run, "o")):
        with monkeypatch.context() as patch:
            patch.setattr("hexaz.selfplay.new_shard_id", lambda worker: shard_id)
            assert _shard(run, worker, 1) == shard_id
    assert trainer.ingest() == 0
    assert trainer.ledger == expected
    assert _json(run / "ingested.json") == _ledger()


def _before_interrupted_save(tmp_path):
    from hexaz.train import Trainer

    run = _run_dir(tmp_path)
    trainer = Trainer(run)
    a = _shard(run, "a", 1)
    b = _shard(run, "b", 2)
    assert trainer.ingest() == 3
    assert trainer.train_steps(2) == 2
    trainer.save()
    old_ledger = _ledger([a, b], 3)
    _assert_latest(run, 2, old_ledger)
    d = _shard(run, "d", 1, mtime=200)
    c = _shard(run, "c", 2, mtime=200)
    assert trainer.ingest() == 3
    assert trainer.train_steps(3) == 3
    assert _steps(run) == [1, 2, 3, 4, 5]
    return run, trainer, old_ledger, _ledger([a, b, c, d], 6)


def test_crash_before_commit_rolls_back_weights_log_and_ingestion(
    tmp_path, monkeypatch, single_cpu_thread,
):
    from hexaz.train import Trainer

    run, trainer, old_ledger, new_ledger = _before_interrupted_save(tmp_path)
    with monkeypatch.context() as patch:
        _fail_json_write(patch, 1, "latest.json")
        with pytest.raises(SimulatedCrash, match="latest.json"):
            trainer.save()

    expected = _assert_latest(run, 2, old_ledger)["model"]
    orphan = _checkpoint(run, 5)
    assert orphan.is_file()
    newer = _payload(orphan)["model"]
    assert any(not torch.equal(newer[name], weights) for name, weights in expected.items())

    loaded = []
    original = HexNet.load_state_dict

    def record_load(net, *args, **kwargs):
        result = original(net, *args, **kwargs)
        loaded.append(net)
        return result

    monkeypatch.setattr(HexNet, "load_state_dict", record_load)
    restarted = Trainer(run)
    assert restarted.committed_step == 2
    assert restarted.ledger == old_ledger
    assert _steps(run) == [1, 2]
    assert not orphan.exists()
    assert loaded
    actual = loaded[-1].state_dict()
    assert actual.keys() == expected.keys()
    for name, weights in expected.items():
        assert torch.equal(actual[name], weights), name

    assert restarted.ingest() == 3
    assert restarted.ledger == new_ledger
    assert restarted.ingest() == 0


def test_crash_after_commit_recovers_ledger_and_repairs_stale_mirror(
    tmp_path, monkeypatch, single_cpu_thread,
):
    from hexaz.train import Trainer

    run, trainer, old_ledger, new_ledger = _before_interrupted_save(tmp_path)
    with monkeypatch.context() as patch:
        _fail_json_write(patch, 2, "ingested.json")
        with pytest.raises(SimulatedCrash, match="ingested.json"):
            trainer.save()

    committed = _assert_latest(run, 5, new_ledger)
    assert _json(run / "ingested.json") == old_ledger
    restarted = Trainer(run)
    assert restarted.committed_step == 5
    assert restarted.ledger == new_ledger
    assert _json(run / "ingested.json") == new_ledger
    assert _steps(run) == [1, 2, 3, 4, 5]
    assert restarted.ingest() == 0
    assert restarted.ledger == new_ledger

    assert restarted.train_steps(1) == 1
    restarted.save()
    continued = _assert_latest(run, 6, new_ledger)
    previous_state = committed["optimizer"]["state"]
    next_state = continued["optimizer"]["state"]
    assert previous_state
    for name, state in previous_state.items():
        assert state["step"].item() == 5
        assert next_state[name]["step"].item() == 6


def test_replay_restore_readds_only_the_window_in_ingest_order(
    tmp_path, monkeypatch, single_cpu_thread,
):
    from hexaz.train import ReplayBuffer, Trainer

    run = _run_dir(tmp_path, window_games=3, min_buffer_games=3)
    trainer = Trainer(run)
    a = _shard(run, "a", 2)
    b = _shard(run, "b", 2)
    c = _shard(run, "c", 1)
    d = _shard(run, "d", 2)
    assert trainer.ingest() == 7
    assert trainer.train_steps(1) == 1
    trainer.save()

    additions = []
    original = ReplayBuffer.add_shard

    def record_add(buffer, shard_id, arrays, n_games):
        result = original(buffer, shard_id, arrays, n_games)
        additions.append((shard_id, buffer.n_games, buffer.n_positions))
        return result

    monkeypatch.setattr(ReplayBuffer, "add_shard", record_add)
    restarted = Trainer(run)
    assert additions == [(c, 1, 7), (d, 3, 21)]
    assert restarted.ledger == _ledger([a, b, c, d], 7)
    assert restarted.ingest() == 0
    assert restarted.train_steps(1) == 1


def _subprocess(args, cwd, *, import_root=REPO):
    env = dict(os.environ, OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    # The referee's interpreter may lack the editable install.
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(import_root), env.get("PYTHONPATH"))))
    return subprocess.run(
        [sys.executable, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=15,
    )


def _snapshot(run):
    return {path.relative_to(run): _digest(path) for path in run.rglob("*") if path.is_file()}


@pytest.mark.parametrize("step", [0, 1], ids=["fresh-publication", "later-save"])
def test_stop_at_committed_step_does_not_publish_again(tmp_path, step):
    run = _run_dir(tmp_path, ckpt_every=1)
    shard = _shard(run, "a", 1)
    # Issue STOP after the target save's final write, within the same CLI
    # invocation. A fresh construction cannot mask writes made by STOP.
    script = """
import runpy
import sys
from pathlib import Path
from hexaz import runio

run, target = Path(sys.argv[1]), int(sys.argv[2])
write_json = runio.atomic_write_json
write_bytes = runio.atomic_write_bytes
mirrors = 0
stopped = False

def observe_json(path, obj):
    global mirrors, stopped
    assert not stopped, f"unexpected JSON write after STOP: {path}"
    write_json(path, obj)
    if Path(path).name == "ingested.json":
        mirrors += 1
        if mirrors == target + 1:
            (run / "STOP").touch()
            stopped = True

def observe_bytes(path, data):
    assert not stopped or Path(path).suffix != ".pt", path
    return write_bytes(path, data)

runio.atomic_write_json = observe_json
runio.atomic_write_bytes = observe_bytes
sys.argv = ["hexaz.train", str(run), "--poll", "0.1"]
runpy.run_module("hexaz.train", run_name="__main__")
"""
    result = _subprocess(["-c", script, str(run), str(step)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert (run / "STOP").is_file()
    _assert_latest(run, step, _ledger([shard], 1) if step else _ledger())
    assert sorted(p.name for p in (run / "ckpt").iterdir()) == [
        f"ckpt_{number:07d}.pt" for number in range(step + 1)
    ]
    if step:
        assert _steps(run) == [1]
    else:
        assert not (run / "train_log.csv").exists() or not _rows(run)


def test_cli_absolute_max_steps_and_config_identity(tmp_path):
    import hexaz.train

    source = tmp_path / "capt.toml"
    shutil.copyfile(TINY, source)
    run = tmp_path / "runs" / "capt"
    (run / "games").mkdir(parents=True)
    shard = _shard(run, "cli", 20)
    args = ["-m", "hexaz.train", str(run), "--poll", "0.1"]

    result = _subprocess([*args, "--init", str(source), "--max-steps", "3"], tmp_path)
    assert result.returncode == 0, result.stderr
    assert load_config(run / "config.toml") == load_config(source)
    _assert_latest(run, 3, _ledger([shard], 20))
    assert sorted(p.name for p in (run / "ckpt").iterdir()) == [
        "ckpt_0000000.pt", "ckpt_0000003.pt",
    ]
    assert _steps(run) == [1, 2, 3]

    before = _snapshot(run)
    result = _subprocess([*args, "--max-steps", "3"], tmp_path)
    assert result.returncode == 0, result.stderr
    assert _snapshot(run) == before

    result = _subprocess([*args, "--max-steps", "5"], tmp_path)
    assert result.returncode == 0, result.stderr
    _assert_latest(run, 5, _ledger([shard], 20))
    assert _steps(run) == [1, 2, 3, 4, 5]
    assert sorted(p.name for p in (run / "ckpt").iterdir()) == [
        "ckpt_0000000.pt", "ckpt_0000003.pt", "ckpt_0000005.pt",
    ]

    result = _subprocess([
        "-m", "hexaz.train", str(run.with_name("wrong")), "--init", str(source),
        "--max-steps", "0", "--poll", "0.1",
    ], tmp_path)
    assert result.returncode == 1, result.stderr


def test_training_waits_for_minimum_and_caps_steps_across_resume(tmp_path, single_cpu_thread):
    from hexaz.train import Trainer

    run = _run_dir(tmp_path, min_buffer_games=3, window_games=3, steps_per_game=2)
    trainer = Trainer(run)
    _shard(run, "a", 2)
    assert trainer.ingest() == 2
    assert trainer.train_steps(9) == 0
    _shard(run, "b", 1)
    assert trainer.ingest() == 1
    assert trainer.train_steps(2) == 2
    assert trainer.train_steps(9) == 4
    assert trainer.train_steps(1) == 0
    assert _steps(run) == list(range(1, 7))
    trainer.save()

    restarted = Trainer(run)
    assert restarted.train_steps(9) == 0
    _shard(run, "c", 2)
    assert restarted.ingest() == 2
    # There are three games in replay and five lifetime ingested games.
    assert restarted.train_steps(9) == 4
    assert restarted.train_steps(1) == 0
    rows = _rows(run)
    assert [int(row["step"]) for row in rows] == list(range(1, 11))
    assert [int(row["games_ingested"]) for row in rows] == [3] * 6 + [5] * 4


def test_save_publishes_checkpoint_then_pointer_then_mirror_and_preserves_history(
    tmp_path, monkeypatch, single_cpu_thread,
):
    from hexaz.train import Trainer

    run = _run_dir(tmp_path)
    trainer = Trainer(run)
    shard = _shard(run, "a", 2)
    assert trainer.ingest() == 2
    assert trainer.train_steps(1) == 1
    trainer.save()
    previous = {step: _digest(_checkpoint(run, step)) for step in (0, 1)}
    assert trainer.train_steps(2) == 2

    events = []
    atomic_bytes = runio.atomic_write_bytes
    atomic_json = runio.atomic_write_json

    def record_bytes(path, data):
        path = Path(path)
        if path.suffix == ".pt":
            assert _json(run / "latest.json")["step"] == 1
            events.append(path.name)
        return atomic_bytes(path, data)

    def record_json(path, obj):
        name = Path(path).name
        events.append(name)
        if name == "latest.json":
            assert obj["sha256"] == _digest(_checkpoint(run, 3))
        elif name == "ingested.json":
            assert _json(run / "latest.json")["step"] == 3
        return atomic_json(path, obj)

    monkeypatch.setattr(runio, "atomic_write_bytes", record_bytes)
    monkeypatch.setattr(runio, "atomic_write_json", record_json)
    trainer.save()
    trainer.save()
    assert events == ["ckpt_0000003.pt", "latest.json", "ingested.json"]
    assert trainer.committed_step == 3
    assert previous == {step: _digest(_checkpoint(run, step)) for step in (0, 1)}
    _assert_latest(run, 3, _ledger([shard], 2))


def test_masked_loss_matches_hand_calculation_and_training_overfits_hex4_tiny(
    tmp_path, single_cpu_thread,
):
    from hexaz.train import policy_value_loss, Trainer

    # Legal weights are (1, 3) and (4, 1). Illegal logits would dominate
    # both rows without masking. Value errors are 1.5 and -0.75.
    total, policy, value = policy_value_loss(
        torch.tensor([[0.0, 100.0, math.log(3)], [math.log(4), 0.0, 100.0]]),
        torch.tensor([[0.5], [-0.25]]),
        torch.tensor([[0.25, 0.0, 0.75], [0.0, 1.0, 0.0]]),
        torch.tensor([[True, False, True], [True, True, False]]),
        torch.tensor([-1.0, 0.5]),
    )
    expected_policy = (-0.25 * math.log(0.25) - 0.75 * math.log(0.75) + math.log(5)) / 2
    expected_value = (1.5**2 + 0.75**2) / 2
    assert policy.item() == pytest.approx(expected_policy)
    assert value.item() == pytest.approx(expected_value)
    assert total.item() == pytest.approx(expected_policy + expected_value)

    run = tmp_path / "hex4_tiny"
    (run / "games").mkdir(parents=True)
    save_config(load_config(TINY), run / "config.toml")
    _shard(run, "fixed", 50)
    trainer = Trainer(run)
    assert trainer.ingest() == 50
    assert trainer.train_steps(200) == 200
    rows = _rows(run)
    assert [int(row["step"]) for row in rows] == list(range(1, 201))

    def mean_loss(batch):
        return sum(float(row["policy_loss"]) + float(row["value_loss"]) for row in batch) / len(batch)

    initial = mean_loss(rows[:10])
    final = mean_loss(rows[-10:])
    assert math.isfinite(initial) and 0 <= final < 0.5 * initial


def test_window_evicts_whole_oldest_shards_and_retains_oversize_newest():
    from hexaz.train import ReplayBuffer

    buffer = ReplayBuffer(4)

    def add(label, games, values):
        positions = len(values)
        planes = np.zeros((positions, 4, 2, 2), dtype=np.float32)
        pi = np.zeros((positions, 5), dtype=np.float32)
        mask = np.zeros((positions, 5), dtype=np.bool_)
        planes[:, 1, 0, 0] = 1
        pi[:, 1] = 0.75
        pi[:, 4] = 0.25
        mask[:, [1, 2, 3, 4]] = True
        buffer.add_shard(label, {"planes": planes, "pi": pi, "mask": mask,
                                 "z": np.array(values, dtype=np.float32)}, games)

    add("a", 2, [-1, -1, -1])
    add("b", 2, [0.25, 0.5])
    assert (buffer.n_games, buffer.n_positions) == (4, 5)
    add("c", 1, [0.75, 1, 1, 1, 1, 1])
    assert (buffer.n_games, buffer.n_positions) == (3, 8)
    planes, pi, mask, z = buffer.sample(1200, np.random.default_rng(91))
    assert planes.shape == (1200, 4, 2, 2)
    assert pi.shape == mask.shape == (1200, 5)
    assert z.shape == (1200,)
    counts = Counter(z.tolist())
    assert set(counts) == {0.25, 0.5, 0.75, 1}
    for value, expected in [(0.25, 150), (0.5, 150), (0.75, 150), (1, 750)]:
        assert abs(counts[value] - expected) <= 75
    rotations = Counter()
    for board, policy, legal in zip(planes, pi, mask, strict=True):
        assert board[1].tolist() in ([[1, 0], [0, 0]], [[0, 0], [0, 1]])
        rotated = bool(board[1, 1, 1])
        rotations[rotated] += 1
        assert policy.tolist() == ([0, 0, 0.75, 0, 0.25] if rotated else [0, 0.75, 0, 0, 0.25])
        assert legal.tolist() == ([True, True, True, False, True] if rotated
                                  else [False, True, True, True, True])
    assert 510 <= rotations[True] <= 690

    add("large", 5, [-0.5] * 5)
    assert (buffer.n_games, buffer.n_positions) == (5, 5)
    assert buffer.sample(16, np.random.default_rng(11))[3].tolist() == [-0.5] * 16
    add("d", 1, [0])
    assert (buffer.n_games, buffer.n_positions) == (1, 1)
    assert buffer.sample(16, np.random.default_rng(12))[3].tolist() == [0] * 16


@pytest.fixture
def scripted_selfplay(monkeypatch):
    from hexaz import selfplay
    from hexaz.mcts import SearchResult

    # A legal 3x3 Black win. At ply 1 the real visit mass on 3 and 5
    # maps to cells 1 and 7 in White's canonical view.
    moves = [1, 3, 4, 2, 7]
    weights = [{1: 6, 8: 2}, {3: 6, 5: 1, 9: 3},
               {4: 5, 8: 3}, {2: 2, 6: 6}, {7: 7, 8: 1}]
    constructors, searches, selections = [], [], []

    class RecordingMCTS:
        def __init__(self, evaluator, c_puct, dirichlet_alpha, dirichlet_frac, leaf_batch):
            constructors.append((evaluator, c_puct, dirichlet_alpha, dirichlet_frac, leaf_batch))

        def search(self, state, sims, add_noise=False, rng=None):
            searches.append((list(state.moves), sims, add_noise, rng))
            visits = np.zeros(10, dtype=np.float64)
            for action, count in weights[len(searches) - 1].items():
                visits[action] = count
            return SearchResult(visits=visits, q=0.0, priors=visits)

    def select(visits, temperature, rng):
        ply = len(selections)
        selections.append((visits.tolist(), temperature, rng))
        return moves[ply]

    monkeypatch.setattr(selfplay, "MCTS", RecordingMCTS)
    monkeypatch.setattr(selfplay, "select_action", select)
    evaluator = object()
    rng = np.random.default_rng(10)
    cfg = validate_config({
        "run": "controlled", "board_size": 3, "sims_selfplay": 17, "temp_moves": 2,
        "c_puct": 2.1, "dirichlet_alpha": 0.7, "dirichlet_frac": 0.4, "leaf_batch": 3,
    })
    samples, record = selfplay.play_game(evaluator, 3, True, cfg, rng)
    return samples, record, moves, weights, evaluator, rng, constructors, searches, selections


def test_play_game_records_each_pre_move_plane_and_canonical_visit_distribution(scripted_selfplay):
    samples, record, moves, *_ = scripted_selfplay
    assert record["moves"] == moves
    expected_planes = [HexState.from_moves(3, True, moves[:ply]).encode()
                       for ply in range(len(moves))]
    np.testing.assert_array_equal(samples["planes"], expected_planes)
    expected_pi = np.zeros((5, 10), dtype=np.float32)
    expected_pi[0, [1, 8]] = [0.75, 0.25]
    expected_pi[1, [1, 7, 9]] = [0.6, 0.1, 0.3]
    expected_pi[2, [4, 8]] = [0.625, 0.375]
    expected_pi[3, [6, 2]] = [0.25, 0.75]
    expected_pi[4, [7, 8]] = [0.875, 0.125]
    np.testing.assert_array_equal(samples["pi"], expected_pi)


def test_play_game_forwards_search_settings_rng_and_temperature_schedule(scripted_selfplay):
    _, _, moves, weights, evaluator, rng, constructors, searches, selections = scripted_selfplay
    assert constructors
    assert all(args == (evaluator, 2.1, 0.7, 0.4, 3) for args in constructors)
    assert searches == [(moves[:ply], 17, True, rng) for ply in range(5)]
    assert selections == [
        ([weights[ply].get(action, 0) for action in range(10)], temperature, rng)
        for ply, temperature in enumerate([1, 1, 0, 0, 0])
    ]


def test_worker_pins_checkpoints_per_game_and_reuses_unchanged_evaluator(tmp_path, monkeypatch):
    from hexaz import selfplay

    run = tmp_path / "worker_pin"
    run.mkdir()
    stop = run / "STOP"
    cfg = validate_config({
        "run": run.name, "board_size": 4, "games_per_shard": 3, "swap_mix": 0.5,
    })
    current_step = 4
    fetches, loads, evaluators, games, uploads, errors = [], [], [], [], [], []

    class Transport:
        def latest(self):
            return {"step": current_step, "file": f"ckpt_{current_step:07d}.pt",
                    "sha256": "0" * 64, "board_size": 4}

        def fetch_checkpoint(self, info):
            fetches.append(info["step"])
            return run / info["file"]

        def push_shard(self, path, shard_id):
            _, meta = selfplay.read_shard(path)
            assert meta["shard_id"] == shard_id
            uploads.append(meta)
            return "accepted"

    def load(path, device="cpu"):
        step = {run / "ckpt_0000004.pt": 4, run / "ckpt_0000009.pt": 9}[path]
        loads.append(step)
        return step, {"step": step}

    class Evaluator:
        def __init__(self, net, device="cpu"):
            self.step = net
            evaluators.append(self)

    def play(evaluator, n, swap_rule, cfg, rng):
        nonlocal current_step
        if not games:
            assert evaluator.step == 4
            current_step = 9
            assert fetches == loads == [4]
            assert evaluator.step == 4
        games.append((evaluator, swap_rule))
        return _game(n), {}

    monkeypatch.setattr(selfplay, "load_net", load)
    monkeypatch.setattr(selfplay, "NetEvaluator", Evaluator)
    monkeypatch.setattr(selfplay, "play_game", play)

    def work():
        try:
            selfplay.worker_main(
                Transport(), run, "worker", cfg, max_shards=1, seed=0, stop_path=stop,
            )
        except BaseException as exc:
            errors.append(exc)

    thread = Thread(target=work, daemon=True)
    thread.start()
    thread.join(timeout=5)
    if thread.is_alive():
        stop.touch()
        pytest.fail("worker failed to finish one shard")
    if errors:
        raise errors[0]

    assert fetches == loads == [4, 9]
    assert [evaluator.step for evaluator in evaluators] == [4, 9]
    # Seed 0 draws approximately 0.637, 0.270 and 0.041 from NumPy's PCG64.
    assert games == [(evaluators[0], False), (evaluators[1], True), (evaluators[1], True)]
    assert len(uploads) == 1
    assert uploads[0]["n_games"] == 3
    assert uploads[0]["ckpt_steps"] == [4, 9, 9]


def test_fixture_generator_runs_only_in_fresh_copies_and_preserves_checkout(tmp_path):
    names = ("games.json", "encode.json", "search.json")
    fixtures = Path("tests") / "fixtures"
    paths = [fixtures / name for name in names]
    committed = {
        path: ((REPO / path).read_bytes(), (REPO / path).stat().st_mtime_ns) for path in paths
    }
    for index in range(3):
        tree = tmp_path / f"tree-{index}"
        script = tree / "scripts" / "make_fixtures.py"
        script.parent.mkdir(parents=True)
        shutil.copyfile(REPO / "scripts" / script.name, script)
        shutil.copytree(REPO / "hexaz", tree / "hexaz", ignore=shutil.ignore_patterns("__pycache__"))
        (tree / fixtures).mkdir(parents=True)
        foreign = tmp_path / f"foreign-{index}"
        foreign.mkdir()
        cwd = foreign if index == 2 else tree
        assert list((tree / fixtures).iterdir()) == []
        result = _subprocess([str(script)], cwd, import_root=tree)
        assert result.returncode == 0, result.stderr
        for path, (expected, _) in committed.items():
            assert (tree / path).read_bytes() == expected
        assert list(foreign.iterdir()) == []

    for path, (expected, mtime_ns) in committed.items():
        assert (REPO / path).read_bytes() == expected
        assert (REPO / path).stat().st_mtime_ns == mtime_ns
