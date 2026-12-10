"""Failure-injection tests deferred from M0 (PROMISES: R5, R10).

They patch hexaz.runio.os.{fsync, link} — the module attribute lookups runio
actually uses — to pin the durability contract of atomic_write_bytes and
publish_no_replace (SPEC §2.5).
"""

import os
from pathlib import Path

import pytest

from hexaz import runio


def _tmp_leftovers(d: Path):
    return [p.name for p in d.iterdir() if runio.is_tmp(p.name)]


# --- R5: fsync-failure injection ------------------------------------------------


def test_atomic_write_bytes_fsync_failure_keeps_old_file(tmp_path, monkeypatch):
    p = tmp_path / "a.bin"
    runio.atomic_write_bytes(p, b"old")

    def boom(fd):
        raise OSError("fsync injected")

    monkeypatch.setattr(runio.os, "fsync", boom)
    with pytest.raises(OSError, match="fsync injected"):
        runio.atomic_write_bytes(p, b"new")
    monkeypatch.undo()
    # The old content survives and no temp file is left behind.
    assert p.read_bytes() == b"old"
    assert _tmp_leftovers(tmp_path) == []
    assert [x.name for x in tmp_path.iterdir()] == ["a.bin"]


def test_publish_no_replace_fsync_failure_creates_nothing(tmp_path, monkeypatch):
    p = tmp_path / "shard.npz"

    def boom(fd):
        raise OSError("fsync injected")

    monkeypatch.setattr(runio.os, "fsync", boom)
    with pytest.raises(OSError, match="fsync injected"):
        runio.publish_no_replace(p, b"payload")
    monkeypatch.undo()
    assert not p.exists()
    assert _tmp_leftovers(tmp_path) == []
    assert list(tmp_path.iterdir()) == []


def test_dir_fsync_is_best_effort(tmp_path, monkeypatch):
    # _fsync_dir swallows OSError by design ("best effort"): a failure on the
    # DIRECTORY fsync (the second os.fsync call of an atomic write) must not
    # fail the write; the data-file fsync (first call) still must succeed.
    p = tmp_path / "a.bin"
    calls = []

    def flaky(fd):
        calls.append(fd)
        if len(calls) >= 2:
            raise OSError("dir fsync injected")

    monkeypatch.setattr(runio.os, "fsync", flaky)
    runio.atomic_write_bytes(p, b"data")  # must not raise
    monkeypatch.undo()
    assert p.read_bytes() == b"data"
    assert len(calls) == 2  # data file, then directory
    assert _tmp_leftovers(tmp_path) == []


# --- R10: os.link boundary -------------------------------------------------------


def test_os_link_sees_full_payload_in_tmp_before_linking(tmp_path, monkeypatch):
    p = tmp_path / "shard.npz"
    payload = b"x" * 4096
    real_link = os.link
    observed = {}

    def spy(src, dst, *args, **kwargs):
        src, dst = Path(src), Path(dst)
        # At link time: the target must not exist yet, and the tmp file must
        # sit next to it, carry the .tmp_ prefix, and hold the full payload.
        observed["target_absent"] = not dst.exists()
        observed["same_dir"] = src.parent == dst.parent
        observed["tmp_prefix"] = src.name.startswith(runio.TMP_PREFIX)
        observed["payload"] = src.read_bytes()
        return real_link(src, dst, *args, **kwargs)

    monkeypatch.setattr(runio.os, "link", spy)
    assert runio.publish_no_replace(p, payload) == "created"
    monkeypatch.undo()
    assert observed == {
        "target_absent": True,
        "same_dir": True,
        "tmp_prefix": True,
        "payload": payload,
    }
    assert p.read_bytes() == payload
    assert _tmp_leftovers(tmp_path) == []


def test_os_link_failure_leaves_no_target_no_tmp(tmp_path, monkeypatch):
    p = tmp_path / "shard.npz"

    def boom(src, dst, *args, **kwargs):
        raise OSError("link injected")

    monkeypatch.setattr(runio.os, "link", boom)
    with pytest.raises(OSError, match="link injected"):
        runio.publish_no_replace(p, b"payload")
    monkeypatch.undo()
    assert not p.exists()
    assert _tmp_leftovers(tmp_path) == []
    assert list(tmp_path.iterdir()) == []
