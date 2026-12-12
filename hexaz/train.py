"""Train a policy/value network on self-play shards."""

from __future__ import annotations

import argparse
import csv
import logging
import re
import time
from bisect import bisect_right
from itertools import accumulate

import numpy as np
import torch
from torch.nn import functional as F

from hexaz import runio
from hexaz.config import load_config, save_config
from hexaz.game import augment_rot180
from hexaz.model import load_net, make_net, save_checkpoint
from hexaz.selfplay import read_shard

_LOG = logging.getLogger(__name__)
_LOG_FIELDS = ("step", "policy_loss", "value_loss", "games_ingested", "unix_time")
_CHECKPOINT_NAME = re.compile(r"ckpt_(\d+)\.pt")


class ReplayBuffer:
    """A game-bounded window of whole shards with position-uniform sampling."""

    def __init__(self, window_games):
        self.window_games = window_games
        self.n_games = 0
        self.n_positions = 0
        self._shards = []

    def add_shard(self, shard_id, arrays, n_games):
        self._shards.append((shard_id, arrays, n_games))
        self.n_games += n_games
        self.n_positions += len(arrays["z"])
        while self.n_games > self.window_games and len(self._shards) > 1:
            _, evicted, games = self._shards.pop(0)
            self.n_games -= games
            self.n_positions -= len(evicted["z"])

    def sample(self, batch_size, rng):
        ends = list(accumulate(len(arrays["z"]) for _, arrays, _ in self._shards))
        positions = rng.integers(self.n_positions, size=batch_size)
        rotations = rng.random(batch_size) < 0.5
        samples = []
        for position, rotate in zip(positions, rotations, strict=True):
            shard_index = bisect_right(ends, position)
            offset = ends[shard_index - 1] if shard_index else 0
            _, arrays, _ = self._shards[shard_index]
            index = position - offset
            planes, pi, mask = (arrays[key][index] for key in ("planes", "pi", "mask"))
            if rotate:
                planes, pi, mask = augment_rot180(planes, pi, mask)
            samples.append((planes, pi, mask, arrays["z"][index]))
        return tuple(np.stack(column) for column in zip(*samples, strict=True))


def policy_value_loss(logits, value, pi, mask, z):
    masked_logits = logits.masked_fill(~mask, -1e9)
    policy_loss = -(pi * F.log_softmax(masked_logits, dim=1)).sum(1).mean()
    value_loss = F.mse_loss(value.squeeze(1), z)
    return policy_loss + value_loss, policy_loss, value_loss


class Trainer:
    """Own the model, optimizer and shard ledger for a single training run."""

    def __init__(self, run_dir, device="cpu"):
        self.paths = runio.run_paths(run_dir)
        self.cfg = load_config(self.paths.config)
        if self.paths.root.name != self.cfg["run"]:
            raise ValueError("run directory basename must match config run")

        self.paths.ensure()
        self.device = device
        self.buffer = ReplayBuffer(self.cfg["window_games"])
        latest = runio.read_json(self.paths.latest)
        self.committed_step = -1
        if latest is None:
            self.step = 0
            self.ledger = {"shards": [], "rejected": [], "games_ingested": 0}
            torch.manual_seed(self.cfg["seed"])
            self.net = make_net(self.cfg)
            # The two-channel policy projection needs sufficient initial
            # weight variance for its gradients to reach the trunk.
            torch.nn.init.xavier_uniform_(self.net.policy_conv[-1].weight)
            self.net.to(device)
        else:
            self.committed_step = latest["step"]
            if latest["file"] != runio.ckpt_name(self.committed_step):
                raise RuntimeError("latest.json has an invalid checkpoint filename")
            checkpoint = self.paths.ckpt_dir / latest["file"]
            if runio.sha256_file(checkpoint) != latest["sha256"]:
                raise RuntimeError(f"checkpoint checksum mismatch for {checkpoint}")
            self.net, payload = load_net(checkpoint, device=device)
            self.step = payload["step"]
            if self.step != self.committed_step:
                raise RuntimeError("checkpoint step does not match latest.json")
            self.ledger = payload["ledger"]

        # R79: the sampling RNG depends on the resume step, so a restart does
        # not replay the index/rotation sequence from the beginning.
        self.rng = np.random.default_rng([self.cfg["seed"], self.step])
        self.net.train()
        self.optimizer = torch.optim.Adam(
            self.net.parameters(), lr=self.cfg["lr"], weight_decay=self.cfg["weight_decay"]
        )
        if latest is not None:
            self.optimizer.load_state_dict(payload["optimizer"])

        self._remove_orphans(fresh=latest is None)
        self._truncate_log()
        if latest is None:
            self.save()
        else:
            runio.atomic_write_json(self.paths.ingested, self.ledger)
            self._restore_replay()

    def _remove_orphans(self, *, fresh):
        for path in self.paths.ckpt_dir.glob("*.pt"):
            if runio.is_tmp(path.name) or not path.is_file():
                continue
            match = _CHECKPOINT_NAME.fullmatch(path.name)
            if fresh or (match and int(match[1]) > self.committed_step):
                path.unlink()

    def _truncate_log(self):
        path = self.paths.train_log
        if not path.exists():
            return
        with path.open(encoding="utf-8", newline="") as stream:
            header = stream.readline()
            rows = stream.readlines()
        keep = [
            row for row in rows
            if row.partition(",")[0].isdigit()
            and int(row.partition(",")[0]) <= self.committed_step
        ]
        if len(keep) != len(rows):
            runio.atomic_write_bytes(path, "".join([header, *keep]).encode("utf-8"))

    def _restore_replay(self):
        recent = []
        games = 0
        for shard_id in reversed(self.ledger["shards"]):
            path = self.paths.games_dir / f"{shard_id}.npz"
            if not path.is_file():
                raise RuntimeError(f"committed shard is missing: {path}")
            if games < self.buffer.window_games:
                arrays, meta = read_shard(path)
                recent.append((shard_id, arrays, meta["n_games"]))
                games += meta["n_games"]
        for shard in reversed(recent):
            self.buffer.add_shard(*shard)

    def ingest(self):
        seen = set(self.ledger["shards"]) | set(self.ledger["rejected"])
        pending = [
            (path.stat().st_mtime_ns, path.stem, path)
            for path in self.paths.games_dir.glob("*.npz")
            if not runio.is_tmp(path.name) and path.stem not in seen and path.is_file()
        ]
        games = 0
        for _, shard_id, path in sorted(pending):
            arrays, meta = read_shard(path)
            if meta["run"] != self.cfg["run"] or meta["board_size"] != self.cfg["board_size"]:
                self.ledger["rejected"].append(shard_id)
                _LOG.warning("Rejected shard %s for run %r and board size %r",
                             shard_id, meta["run"], meta["board_size"])
                continue
            n_games = meta["n_games"]
            self.buffer.add_shard(shard_id, arrays, n_games)
            self.ledger["shards"].append(shard_id)
            self.ledger["games_ingested"] += n_games
            games += n_games
        return games

    def train_steps(self, k):
        games = self.ledger["games_ingested"]
        cap = self.cfg["steps_per_game"] * games
        count = min(k, cap - self.step)
        if count <= 0 or self.buffer.n_games < self.cfg["min_buffer_games"]:
            return 0

        with self.paths.train_log.open("a", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            if stream.tell() == 0:
                writer.writerow(_LOG_FIELDS)
            for _ in range(count):
                batch = self.buffer.sample(self.cfg["batch_size"], self.rng)
                planes, pi, mask, z = (torch.as_tensor(array, device=self.device) for array in batch)
                self.optimizer.zero_grad()
                logits, value = self.net(planes)
                loss, policy_loss, value_loss = policy_value_loss(logits, value, pi, mask, z)
                loss.backward()
                self.optimizer.step()
                self.step += 1
                writer.writerow((self.step, policy_loss.item(), value_loss.item(), games, time.time()))
                stream.flush()
        return count

    def save(self):
        if self.step == self.committed_step:
            return
        path = self.paths.ckpt_dir / runio.ckpt_name(self.step)
        save_checkpoint(path, self.net, self.optimizer, self.step, self.cfg, ledger=self.ledger)
        runio.atomic_write_json(self.paths.latest, {
            "step": self.step,
            "file": path.name,
            "sha256": runio.sha256_file(path),
            "board_size": self.cfg["board_size"],
        })
        self.committed_step = self.step
        runio.atomic_write_json(self.paths.ingested, self.ledger)


TRAIN_CHUNK = 16


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir")
    parser.add_argument("--init")
    parser.add_argument("--device", choices=("cpu", "cuda"))
    parser.add_argument("--max-steps", type=int)
    parser.add_argument("--poll", type=float, default=5.0)
    args = parser.parse_args(argv)
    if args.max_steps is not None and args.max_steps < 0:
        parser.error("--max-steps must be non-negative")
    if not 0 <= args.poll < float("inf"):
        parser.error("--poll must be finite and non-negative")

    paths = runio.run_paths(args.run_dir)
    try:
        if args.init is not None:
            cfg = load_config(args.init)
            if paths.root.name != cfg["run"]:
                raise ValueError("run directory basename must match config run")
            if paths.config.exists():
                if load_config(paths.config) != cfg:
                    raise ValueError("existing config.toml differs from --init config")
            else:
                paths.root.mkdir(parents=True, exist_ok=True)
                save_config(cfg, paths.config)
        device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
        trainer = Trainer(paths.root, device=device)
    except (OSError, ValueError, RuntimeError) as exc:
        _LOG.error("%s", exc)
        return 1

    max_steps = args.max_steps
    interval = trainer.cfg["ckpt_every"]
    while True:
        if paths.stop.exists() or (max_steps is not None and trainer.step >= max_steps):
            trainer.save()
            return 0
        trainer.ingest()
        # At most TRAIN_CHUNK steps between STOP checks (M11: a full
        # ckpt_every interval could outlast the launcher's STOP grace on a
        # busy CPU). Saves still land on ckpt_every boundaries.
        count = min(interval - trainer.step % interval, TRAIN_CHUNK)
        if max_steps is not None:
            count = min(count, max_steps - trainer.step)
        done = trainer.train_steps(count)
        if done and (trainer.step % interval == 0 or trainer.step == max_steps):
            trainer.save()
        if not done:
            deadline = time.monotonic() + args.poll
            while not paths.stop.exists():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                time.sleep(min(remaining, 0.5))


if __name__ == "__main__":
    raise SystemExit(main())
