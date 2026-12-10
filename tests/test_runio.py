import dataclasses
import hashlib
import threading
from pathlib import Path

import pytest

from hexaz import runio


def _tmp_leftovers(d: Path):
    return [p.name for p in d.iterdir() if runio.is_tmp(p.name)]


def test_atomic_write_json_roundtrip(tmp_path):
    obj = {"step": 1500, "file": "ckpt_0001500.pt", "sha256": "ab" * 32, "board_size": 7, "x": [1, 2.5, None]}
    p = tmp_path / "latest.json"
    runio.atomic_write_json(p, obj)
    assert runio.read_json(p) == obj
    runio.atomic_write_json(p, {"step": 2})
    assert runio.read_json(p) == {"step": 2}
    assert _tmp_leftovers(tmp_path) == []
    assert [x.name for x in tmp_path.iterdir()] == ["latest.json"]


def test_atomic_write_bytes(tmp_path):
    p = tmp_path / "a.bin"
    runio.atomic_write_bytes(p, b"one")
    runio.atomic_write_bytes(p, b"two")
    assert p.read_bytes() == b"two"
    assert _tmp_leftovers(tmp_path) == []


def test_atomic_write_failure_leaves_old_file_and_no_tmp(tmp_path, monkeypatch):
    p = tmp_path / "a.json"
    runio.atomic_write_json(p, {"v": 1})

    def boom(src, dst):
        raise OSError("injected")

    monkeypatch.setattr(runio.os, "replace", boom)
    with pytest.raises(OSError, match="injected"):
        runio.atomic_write_json(p, {"v": 2})
    monkeypatch.undo()
    assert runio.read_json(p) == {"v": 1}
    assert _tmp_leftovers(tmp_path) == []


def test_read_json_missing_returns_default(tmp_path):
    assert runio.read_json(tmp_path / "nope.json") is None
    assert runio.read_json(tmp_path / "nope.json", default={"a": 1}) == {"a": 1}
    assert runio.read_json(tmp_path / "nope.json", []) == []


def test_is_tmp():
    assert runio.is_tmp(".tmp_x.json.ab12")
    assert not runio.is_tmp("x.json")
    assert runio.is_tmp("some/dir/.tmp_shard.npz.ff")
    assert not runio.is_tmp("tmp_x")


def test_publish_no_replace(tmp_path):
    p = tmp_path / "w_abc.npz"
    assert runio.publish_no_replace(p, b"hello") == "created"
    assert runio.publish_no_replace(p, b"hello") == "same"
    assert runio.publish_no_replace(p, b"other") == "conflict"
    assert p.read_bytes() == b"hello"
    assert _tmp_leftovers(tmp_path) == []
    assert [x.name for x in tmp_path.iterdir()] == ["w_abc.npz"]


def test_publish_no_replace_concurrent(tmp_path):
    p = tmp_path / "shard.npz"
    n = 8
    payloads = [f"payload-{i}".encode() * 1000 for i in range(n)]
    results = [None] * n
    barrier = threading.Barrier(n)

    def worker(i):
        barrier.wait()
        results[i] = runio.publish_no_replace(p, payloads[i])

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results.count("created") == 1
    assert results.count("conflict") == n - 1
    winner = results.index("created")
    assert p.read_bytes() == payloads[winner]
    assert [x.name for x in tmp_path.iterdir()] == ["shard.npz"]


def test_ckpt_name():
    assert runio.ckpt_name(1500) == "ckpt_0001500.pt"
    assert runio.ckpt_name(0) == "ckpt_0000000.pt"
    for bad in (-1, 1.5, True, "3"):
        with pytest.raises(ValueError):
            runio.ckpt_name(bad)


def test_sha256_file(tmp_path):
    data = bytes(range(256)) * 9000  # > 1 chunk
    p = tmp_path / "f.bin"
    p.write_bytes(data)
    assert runio.sha256_file(p) == hashlib.sha256(data).hexdigest()
    e = tmp_path / "empty"
    e.write_bytes(b"")
    assert runio.sha256_file(e) == hashlib.sha256(b"").hexdigest()


def test_run_paths_layout(tmp_path):
    root = tmp_path / "runs" / "r1"
    rp = runio.run_paths(root)
    fields = [f.name for f in dataclasses.fields(runio.RunPaths)]
    assert fields == [
        "root", "config", "token", "latest", "ingested", "train_log", "stop", "run_local_lock",
        "logs_dir", "ckpt_dir", "games_dir", "workers_dir", "arena_dir", "arena_results",
    ]
    assert rp.root == root
    assert rp.config == root / "config.toml"
    assert rp.token == root / "token.txt"
    assert rp.latest == root / "latest.json"
    assert rp.ingested == root / "ingested.json"
    assert rp.train_log == root / "train_log.csv"
    assert rp.stop == root / "STOP"
    assert rp.run_local_lock == root / "run_local.lock"
    assert rp.logs_dir == root / "logs"
    assert rp.ckpt_dir == root / "ckpt"
    assert rp.games_dir == root / "games"
    assert rp.workers_dir == root / "workers"
    assert rp.arena_dir == root / "arena"
    assert rp.arena_results == root / "arena" / "results.json"
    # run_paths creates nothing
    assert not root.exists()


def test_run_paths_ensure(tmp_path):
    rp = runio.run_paths(str(tmp_path / "r2"))
    rp.ensure()
    for d in (rp.ckpt_dir, rp.games_dir, rp.workers_dir, rp.arena_dir, rp.logs_dir):
        assert d.is_dir()
    assert not rp.latest.exists()
    rp.ensure()  # idempotent
