"""Transport errors and the local transport (BRIEF M8, SPEC §2.5).

Exception hierarchy (BRIEF M8):
- ``ChecksumError``: a checkpoint file's sha256 does not match ``latest.json``.
- ``HubError``: a retriable transport/hub failure (sleep, then retry).
- ``HubRejected``: a permanent rejection; never retried as-is. Two subclasses:
  - ``ShardConflict``: the shard id is already published with different bytes.
  - ``HubForbidden``: a bad or missing token (403); fatal everywhere.

``LocalTransport`` speaks the §2.5 run-directory layout directly (single
box): ``latest()`` reads ``latest.json``, ``fetch_checkpoint`` verifies and
returns ``ckpt/<file>``, and ``push_shard`` publishes ``games/<id>.npz``
through ``runio.publish_no_replace`` (never replacing an existing file).

All storage goes through the ``hexaz.runio`` module (module-style import),
so tests can patch ``hexaz.runio`` to inject failures (§2.5). M13b adds the
remote (HTTP hub) transport alongside this one.
"""

from __future__ import annotations

from pathlib import Path

from hexaz import runio


class ChecksumError(Exception):
    """A checkpoint file does not match the sha256 in ``latest.json``."""


class HubError(Exception):
    """Retriable transport/hub failure: sleep ``retry_wait`` and retry."""


class HubRejected(Exception):
    """Permanent rejection by the hub: do not retry the same request."""


class ShardConflict(HubRejected):
    """The shard id is already published in ``games/`` with different bytes."""


class HubForbidden(HubRejected):
    """403: bad or missing token. Fatal everywhere (the worker exits)."""


class LocalTransport:
    """The §2.5 run-directory layout as a transport (single box)."""

    def __init__(self, run_dir):
        self.run_dir = Path(run_dir)

    def latest(self):
        """The committed ``latest.json`` dict, or None when it is absent."""
        return runio.read_json(self.run_dir / "latest.json")

    def fetch_checkpoint(self, info):
        """Verify ``ckpt/<info["file"]>`` against ``info["sha256"]``.

        Returns the path; raises ``ChecksumError`` when the file's sha256
        differs (a ``FileNotFoundError`` propagates when the file is absent).
        """
        path = self.run_dir / "ckpt" / info["file"]
        actual = runio.sha256_file(path)
        if actual != info["sha256"]:
            raise ChecksumError(
                f"{path.name}: sha256 {actual} != latest.json sha256 {info['sha256']}"
            )
        return path

    def push_shard(self, local_path, shard_id):
        """Publish a shard into ``games/`` without ever replacing.

        Returns "accepted" when this call created the file and "duplicate"
        when it already existed with identical bytes; raises
        ``ShardConflict`` when it existed with different bytes (the stored
        file is left untouched either way). A missing ``games/`` is created
        (R71): an outbox shard re-pushed before the trainer has laid out the
        run directory must not crash the worker with ``FileNotFoundError``.
        """
        data = Path(local_path).read_bytes()
        games_dir = self.run_dir / "games"
        games_dir.mkdir(parents=True, exist_ok=True)
        result = runio.publish_no_replace(games_dir / f"{shard_id}.npz", data)
        if result == "created":
            return "accepted"
        if result == "same":
            return "duplicate"
        raise ShardConflict(
            f"shard {shard_id} is already in games/ with different bytes"
        )