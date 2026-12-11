"""Ordinary unit tests for hexaz/farm.py (M8), beyond the milestone grader.

The exception hierarchy is fixed by BRIEF M8; the module-style runio call
(§2.5, so tests can patch hexaz.runio) is proven here with a spy instead of
the real filesystem publish.
"""

import pytest

from hexaz import runio
from hexaz.farm import (
    ChecksumError,
    HubError,
    HubForbidden,
    HubRejected,
    LocalTransport,
    ShardConflict,
)


def test_exception_hierarchy_is_the_brief_one():
    # HubRejected is the permanent class; ShardConflict and HubForbidden are
    # its subclasses; HubError (retriable) and ChecksumError are separate.
    assert issubclass(ShardConflict, HubRejected)
    assert issubclass(HubForbidden, HubRejected)
    assert not issubclass(HubError, HubRejected)
    assert not issubclass(ChecksumError, HubRejected)
    assert not issubclass(ChecksumError, HubError)
    for cls in (ChecksumError, HubError, HubRejected, ShardConflict, HubForbidden):
        assert issubclass(cls, Exception)


def test_push_shard_goes_through_runio_publish_no_replace(tmp_path, monkeypatch):
    # §2.5: callers use runio through the module, so a patch of
    # hexaz.runio.publish_no_replace is seen by push_shard.
    run_dir = tmp_path / "run"
    (run_dir / "games").mkdir(parents=True)
    transport = LocalTransport(run_dir)
    local = tmp_path / "shard.npz"
    local.write_bytes(b"payload")

    seen = {}

    def spy(path, data):
        seen["path"] = path
        seen["data"] = data
        return "created"

    monkeypatch.setattr(runio, "publish_no_replace", spy)
    assert transport.push_shard(local, "w1_" + "ee" * 16) == "accepted"
    assert seen["path"] == run_dir / "games" / f"w1_{'ee' * 16}.npz"
    assert seen["data"] == b"payload"

    # "same" surfaces as "duplicate"; "conflict" as ShardConflict.
    monkeypatch.setattr(runio, "publish_no_replace", lambda path, data: "same")
    assert transport.push_shard(local, "w1_" + "ee" * 16) == "duplicate"
    monkeypatch.setattr(runio, "publish_no_replace", lambda path, data: "conflict")
    with pytest.raises(ShardConflict):
        transport.push_shard(local, "w1_" + "ee" * 16)


def test_push_shard_creates_games_dir_when_missing(tmp_path):
    # R71: an outbox shard re-pushed before the trainer has created the run
    # layout must not crash the worker with FileNotFoundError; push_shard
    # creates games/ itself and publishes into it.
    run_dir = tmp_path / "run"
    run_dir.mkdir()  # deliberately no games/ directory
    transport = LocalTransport(run_dir)
    local = tmp_path / "shard.npz"
    local.write_bytes(b"payload")
    shard_id = "w1_" + "ff" * 16
    assert transport.push_shard(local, shard_id) == "accepted"
    assert (run_dir / "games" / f"{shard_id}.npz").read_bytes() == b"payload"
    # The directory is now a normal one: same bytes again are a duplicate.
    assert transport.push_shard(local, shard_id) == "duplicate"


def test_fetch_checkpoint_missing_file_raises_file_not_found(tmp_path):
    run_dir = tmp_path / "run"
    (run_dir / "ckpt").mkdir(parents=True)
    transport = LocalTransport(run_dir)
    info = {"step": 1, "file": "ckpt_0000001.pt", "sha256": "0" * 64, "board_size": 3}
    with pytest.raises(FileNotFoundError):
        transport.fetch_checkpoint(info)


def test_latest_reads_latest_json_or_none(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    transport = LocalTransport(run_dir)
    assert transport.latest() is None
    latest = {"step": 4, "file": "ckpt_0000004.pt", "sha256": "ab" * 32, "board_size": 5}
    runio.atomic_write_json(run_dir / "latest.json", latest)
    assert transport.latest() == latest