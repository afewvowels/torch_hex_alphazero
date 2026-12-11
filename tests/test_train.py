"""Additional trainer recovery checks."""

import json
from datetime import datetime, timezone

import numpy as np
import pytest

from hexaz import runio
from hexaz.config import save_config
from hexaz.model import save_checkpoint
from hexaz.selfplay import write_shard
from hexaz.train import Trainer


@pytest.fixture
def run(tmp_path):
    paths = runio.run_paths(tmp_path / "trainer").ensure()
    save_config({"run": "trainer", "blocks": 1, "channels": 4, "window_games": 1,
                 "min_buffer_games": 1}, paths.config)
    return paths


def test_resume_checks_digest_before_loading_checkpoint(run):
    Trainer(run.root)
    (run.ckpt_dir / runio.ckpt_name(0)).write_bytes(b"corrupted checkpoint")

    with pytest.raises(RuntimeError, match="checkpoint checksum mismatch"):
        Trainer(run.root)


def test_resume_requires_committed_shards_even_outside_replay_window(run, monkeypatch):
    trainer = Trainer(run.root)
    ledger = {"shards": ["missing", "newest"], "rejected": [], "games_ingested": 2}
    checkpoint = run.ckpt_dir / runio.ckpt_name(1)
    save_checkpoint(checkpoint, trainer.net, trainer.optimizer, 1, trainer.cfg, ledger=ledger)
    runio.atomic_write_json(run.latest, {
        "step": 1,
        "file": checkpoint.name,
        "sha256": runio.sha256_file(checkpoint),
        "board_size": trainer.cfg["board_size"],
    })
    (run.games_dir / "newest.npz").touch()

    def read_shard(path):
        assert path.name == "newest.npz"
        return {"z": [1]}, {"n_games": 1}

    monkeypatch.setattr("hexaz.train.read_shard", read_shard)
    with pytest.raises(RuntimeError, match=r"committed shard is missing: .*missing\.npz"):
        Trainer(run.root)


def test_shard_metadata_is_written_to_disk(tmp_path, monkeypatch):
    created = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)

    class FixedClock:
        @staticmethod
        def now(tz):
            assert tz == timezone.utc
            return created

    monkeypatch.setattr("hexaz.selfplay.datetime", FixedClock)
    game = {
        "planes": np.zeros((2, 4, 3, 3), dtype=np.uint8),
        "pi": np.zeros((2, 10), dtype=np.float32),
        "mask": np.ones((2, 10), dtype=np.uint8),
        "z": np.ones(2, dtype=np.float32),
    }
    metadata = {"run": "training", "swap_mix": 0.5, "ckpt_steps": [7, 13]}
    shard_id, path = write_shard(tmp_path, "worker", [game, game], metadata)
    with np.load(path, allow_pickle=False) as archive:
        stored = json.loads(str(archive["meta"]))
    assert stored == {
        "run": "training", "swap_mix": 0.5, "ckpt_steps": [7, 13],
        "shard_id": shard_id, "worker": "worker", "board_size": 3,
        "n_games": 2, "n_positions": 4, "created": "2026-12-11T09:00:00+00:00",
    }
