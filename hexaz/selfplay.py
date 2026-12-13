"""Self-play and shards, single box (BRIEF M8).

`play_game` plays one game from the empty board with noise-added MCTS and
records one training sample per position: canonical `encode()` planes,
canonical legal mask, the root visits converted to a canonical policy target
(`visits_to_canonical_pi`), and z = +1 when the position's side to move is
the winner, else -1 (so z alternates every ply, the piece swap included).

`write_shard` / `read_shard` persist a batch of games as
`games/<worker>_<uuid4hex>.npz` in the §2.5 format (planes uint8, pi
float32, mask uint8, z float32, and a 0-d str `meta` holding JSON), written
atomically through `runio.atomic_write_bytes`.

`worker_main` drives a worker against a local or HTTP transport: it first
re-pushes anything left in the
outbox, then loops — wait for a checkpoint (poll every 10 s, checking STOP),
fetch and load it when its step differs from the loaded one (pinned for the
whole game), play games (`swap_rule = rng.random() < cfg["swap_mix"]`), and
after `games_per_shard` games write a shard to the outbox, push it, and
delete it from the outbox after "accepted"/"duplicate". It stops after
`max_shards` shards or when `stop_path` exists, checked between games and
during waits: every wait (retry backoff and the checkpoint poll) is
STOP-aware and aborts on STOP (R65), and a STOP during a push retry leaves
the shard in the outbox for the next start.

Error routing (BRIEF M8, checked in this order):
- `HubForbidden` anywhere → raise (the worker exits non-zero; the shard
  stays in the outbox, it is never moved to rejected/);
- `HubError` or `ChecksumError` → keep the shard / do not switch the
  checkpoint, sleep `retry_wait`, retry; a retried `fetch_checkpoint`
  re-reads `latest()` first, so a newer commit supersedes a permanently
  bad one (R70);
- any other `HubRejected` (incl. `ShardConflict`) on a push → move the
  shard to `outbox/rejected/`, log, continue;
- any other `HubRejected` on `latest`/`fetch` → raise.

CLI (local form): `python -m hexaz.selfplay runs/<run> --worker NAME
[--shards K] [--device cpu] [--seed S]`.
CLI (remote form): `python -m hexaz.selfplay --hub URL --run RUN
--token-file F --worker NAME --home DIR [--device cpu] [--seed S]`.
"""

from __future__ import annotations

import argparse
import fcntl
import io
import json
import logging
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from hexaz import runio
from hexaz.config import RUN_NAME_RE, load_config, validate_config
from hexaz.farm import (
    ChecksumError,
    HubClient,
    HubError,
    HubForbidden,
    HubRejected,
    LocalTransport,
)
from hexaz.game import HexState
from hexaz.mcts import MCTS, NetEvaluator, select_action
from hexaz.model import load_net

_log = logging.getLogger(__name__)

# Worker names match this (BRIEF M8: new_shard_id); shard ids are
# <worker>_<uuid4 hex>, so the file name stays [A-Za-z0-9-]+_<32 hex>.npz.
WORKER_NAME_RE = r"[A-Za-z0-9-]+"

_SHARD_KEYS = ("planes", "pi", "mask", "z")

_POLL_WAIT = 10.0  # worker_main: seconds between latest() polls (BRIEF M8)
_CONFIG_POLL = 1.0  # CLI: seconds between config.toml existence checks (BRIEF M8)
# Longest single sleep inside a STOP-aware wait, in seconds (R65). The waits
# check STOP between slices, so a stop request is noticed within one slice.
_STOP_CHECK_SLICE = 0.05


class _Stopped(Exception):
    """Internal: STOP appeared during a wait; unwinds worker_main to return."""


# --- one game ----------------------------------------------------------------


def play_game(evaluator, n, swap_rule, cfg, rng):
    """Play one game from the empty board; return (samples, record).

    MCTS runs with the cfg's c_puct/dirichlet/leaf_batch, `add_noise=True`
    and `sims = cfg["sims_selfplay"]`. Before each move the position's
    `encode()`, `legal_mask()` and `visits_to_canonical_pi(state, visits)`
    are recorded; the move is picked with `select_action`, temperature 1 for
    plies < `cfg["temp_moves"]`, else 0.

    samples: {"planes" uint8 [T,4,n,n], "pi" float32 [T,n*n+1] (canonical),
    "mask" uint8 [T,n*n+1] (canonical), "z" float32 [T]}, with z = +1 for
    positions whose side to move is the winner, else -1.
    record: {"moves", "winner", "swap_rule"}.
    """
    mcts = MCTS(
        evaluator,
        c_puct=cfg["c_puct"],
        dirichlet_alpha=cfg["dirichlet_alpha"],
        dirichlet_frac=cfg["dirichlet_frac"],
        leaf_batch=cfg["leaf_batch"],
    )
    sims = int(cfg["sims_selfplay"])
    temp_moves = int(cfg["temp_moves"])

    state = HexState(n, bool(swap_rule))
    positions = []  # (state before the move, that move's root visits)
    moves = []
    ply = 0
    while not state.is_terminal():
        result = mcts.search(state, sims, add_noise=True, rng=rng)
        positions.append((state, result.visits))
        temperature = 1.0 if ply < temp_moves else 0.0
        action = select_action(result.visits, temperature, rng)
        state = state.play(action)
        moves.append(action)
        ply += 1
    winner = state.winner

    planes = np.stack([s.encode().astype(np.uint8) for s, _ in positions])
    mask = np.stack([s.legal_mask() for s, _ in positions])
    pi = np.stack([visits_to_canonical_pi(s, v) for s, v in positions])
    # The side to move flips every ply (the swap included), so z alternates.
    z = np.array([1.0 if s.to_move == winner else -1.0 for s, _ in positions], dtype=np.float32)
    samples = {"planes": planes, "pi": pi, "mask": mask, "z": z}
    record = {"moves": moves, "winner": winner, "swap_rule": bool(swap_rule)}
    return samples, record


def visits_to_canonical_pi(state, visits):
    """Root visits in REAL order → the policy target in CANONICAL order.

    `pi[state.to_canonical_action(a)] = visits[a] / sum(visits)` for every
    real action a (SWAP maps to itself). Returns float32 [n*n+1].
    """
    v = np.asarray(visits, dtype=np.float64)
    n = state.n
    if v.shape != (n * n + 1,):
        raise ValueError(f"visits must have shape [{n * n + 1}], got {v.shape}")
    total = float(v.sum())
    if not total > 0:
        raise ValueError("visits must sum to more than 0")
    pi = np.zeros(n * n + 1, dtype=np.float32)
    for a in range(n * n + 1):
        pi[state.to_canonical_action(a)] = v[a] / total
    return pi


# --- shards -------------------------------------------------------------------


def new_shard_id(worker):
    """A unique shard id: `<worker>_<uuid4 hex>`; worker matches [A-Za-z0-9-]+."""
    if not isinstance(worker, str) or re.fullmatch(WORKER_NAME_RE, worker) is None:
        raise ValueError(f"worker name must match {WORKER_NAME_RE}, got {worker!r}")
    return f"{worker}_{uuid.uuid4().hex}"


def write_shard(out_dir, worker, samples_list, meta):
    """Concatenate games into one shard and write `<out_dir>/<id>.npz` atomically.

    `meta` carries the caller's §2.5 fields (`run`, `swap_mix`, `ckpt_steps`,
    one entry per game); this function fills the ones it can compute
    (`shard_id`, `worker`, `board_size`, `n_games`, `n_positions`, `created`)
    from the data. Returns `(shard_id, path)`.
    """
    if not samples_list:
        raise ValueError("samples_list must contain at least one game")
    for i, g in enumerate(samples_list):
        if set(g) != set(_SHARD_KEYS):
            raise ValueError(f"game {i} must have keys {sorted(_SHARD_KEYS)}, got {sorted(g)}")
        planes = np.asarray(g["planes"])
        if planes.ndim != 4 or planes.shape[1] != 4:
            raise ValueError(f"game {i} planes must have shape [T, 4, n, n], got {planes.shape}")
    n = int(np.asarray(samples_list[0]["planes"]).shape[2])

    shard_id = new_shard_id(worker)
    full_meta = dict(meta)
    full_meta.update(
        {
            "shard_id": shard_id,
            "worker": worker,
            "board_size": n,
            "n_games": len(samples_list),
            "n_positions": int(sum(np.asarray(g["z"]).shape[0] for g in samples_list)),
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    full_meta["ckpt_steps"] = list(full_meta.get("ckpt_steps", []))

    buf = io.BytesIO()
    np.savez_compressed(
        buf,
        planes=np.concatenate([np.asarray(g["planes"], dtype=np.uint8) for g in samples_list]),
        pi=np.concatenate([np.asarray(g["pi"], dtype=np.float32) for g in samples_list]),
        mask=np.concatenate([np.asarray(g["mask"], dtype=np.uint8) for g in samples_list]),
        z=np.concatenate([np.asarray(g["z"], dtype=np.float32) for g in samples_list]),
        meta=np.array(json.dumps(full_meta)),
    )
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{shard_id}.npz"
    runio.atomic_write_bytes(path, buf.getvalue())
    return shard_id, path


def read_shard(path):
    """Read a shard written by `write_shard`; returns (arrays, meta).

    `arrays`: planes float32 [T,4,n,n], pi float32 [T,n*n+1], mask bool
    [T,n*n+1], z float32 [T] (§2.5); `meta`: the §2.5 dict from the JSON.
    """
    with np.load(path, allow_pickle=False) as data:
        arrays = {
            "planes": data["planes"].astype(np.float32),
            "pi": data["pi"].astype(np.float32),
            "mask": data["mask"].astype(bool),
            "z": data["z"].astype(np.float32),
        }
        meta = json.loads(str(data["meta"]))
    return arrays, meta


# --- the worker ----------------------------------------------------------------


def worker_main(
    transport,
    run,
    worker,
    cfg,
    device="cpu",
    max_shards=None,
    outbox=None,
    seed=None,
    stop_path=None,
    retry_wait=15,
):
    """Run one self-play worker against `transport` until STOP / max_shards.

    `run` is the run directory; its basename must equal `cfg["run"]` (run
    identity, §2.5), else ValueError. `outbox` defaults to
    `<run>/workers/<worker>/outbox`. See the module docstring for the loop
    and the error routing.
    """
    run_dir = Path(run)
    if run_dir.name != cfg["run"]:
        raise ValueError(f"run dir {run_dir.name!r} != config run {cfg['run']!r}")
    if not isinstance(worker, str) or re.fullmatch(WORKER_NAME_RE, worker) is None:
        raise ValueError(f"worker name must match {WORKER_NAME_RE}, got {worker!r}")
    if outbox is None:
        outbox = run_dir / "workers" / worker / "outbox"
    outbox = Path(outbox)
    outbox.mkdir(parents=True, exist_ok=True)
    stop_path = Path(stop_path) if stop_path is not None else None
    n = int(cfg["board_size"])
    games_per_shard = int(cfg["games_per_shard"])
    rng = np.random.default_rng(seed)

    def stopped():
        return stop_path is not None and stop_path.exists()

    def _wait(seconds):
        """Sleep up to `seconds`, checking STOP between slices (R65).

        Raises `_Stopped` as soon as the stop file appears, so no retry loop
        or checkpoint poll runs through a shutdown. With no stop_path this is
        a plain sleep."""
        if stop_path is None:
            time.sleep(seconds)
            return
        deadline = time.monotonic() + seconds
        while True:
            if stop_path.exists():
                raise _Stopped
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(remaining, _STOP_CHECK_SLICE))

    def _latest():
        while True:
            try:
                return transport.latest()
            except HubForbidden:
                raise
            except (HubError, ChecksumError) as exc:
                _log.warning("latest() failed (%s); retrying in %ss", exc, retry_wait)
                _wait(retry_wait)
            except HubRejected:
                raise

    def _fetch(info):
        """Fetch the checkpoint named by `info`, retrying retriable failures.

        Returns ``(path, info)`` with the info actually fetched: after a
        retriable failure the worker re-reads ``latest()`` before the next
        attempt, so a permanently bad checkpoint cannot block a newer commit
        (R70). The caller keeps its loaded evaluator until this returns.
        """
        while True:
            try:
                return transport.fetch_checkpoint(info), info
            except HubForbidden:
                raise
            except (HubError, ChecksumError) as exc:
                # Keep the current checkpoint; retry after the wait.
                _log.warning("fetch_checkpoint failed (%s); retrying in %ss", exc, retry_wait)
                _wait(retry_wait)
                try:
                    newer = transport.latest()
                except HubForbidden:
                    raise
                except (HubError, ChecksumError):
                    newer = None  # the re-read failed too: retry the same info
                if newer is not None and newer.get("step") != info.get("step"):
                    info = newer
            except HubRejected:
                raise

    def _push(local, shard_id):
        """Push one outbox shard; returns "accepted"/"duplicate", or None
        when it was moved to outbox/rejected/. HubForbidden propagates. A
        `_Stopped` from the retry wait propagates too, leaving the shard in
        the outbox for the next start (R65)."""
        while True:
            try:
                result = transport.push_shard(local, shard_id)
            except HubForbidden:
                raise
            except (HubError, ChecksumError) as exc:
                # Keep the shard; retry after the wait.
                _log.warning("push_shard failed (%s); retrying in %ss", exc, retry_wait)
                _wait(retry_wait)
                continue
            except HubRejected:
                rejected = outbox / "rejected"
                rejected.mkdir(parents=True, exist_ok=True)
                dest = rejected / local.name
                local.replace(dest)
                _log.warning("shard %s rejected (%s); moved to %s", shard_id, dest.name, dest)
                return None
            if result in ("accepted", "duplicate"):
                local.unlink()
                return result
            raise RuntimeError(f"push_shard returned an unexpected result: {result!r}")

    # STOP during any retry backoff or checkpoint poll raises `_Stopped`
    # (_wait), which unwinds the whole loop body below: the worker returns,
    # leaving an in-flight shard in the outbox for the next start (R65).
    try:
        # 1. Re-push anything left in the outbox. STOP is deliberately not
        #    checked here: a stop request must not strand shards in the outbox.
        for local in sorted(p for p in outbox.glob("*.npz") if not runio.is_tmp(p)):
            _push(local, local.stem)

        # 2. The game loop.
        evaluator = None
        loaded_step = None
        shards_done = 0
        games = []
        ckpt_steps = []
        while True:
            if stopped():
                return
            info = _latest()
            if info is None:
                # No checkpoint yet: wait for one, polling and checking STOP.
                while True:
                    if stopped():
                        return
                    _wait(_POLL_WAIT)
                    info = _latest()
                    if info is not None:
                        break
            if loaded_step is None or loaded_step != info["step"]:
                # Before each game: fetch and load the new checkpoint, pinned
                # for the whole game (a failed fetch keeps the old one).
                # _fetch returns the info it actually fetched (R70), so a
                # retry that picked up a newer commit records that step.
                path, info = _fetch(info)
                net, _ckpt = load_net(path, device=device)
                evaluator = NetEvaluator(net, device=device)
                loaded_step = info["step"]
                _log.info("worker %s loaded checkpoint at step %s", worker, loaded_step)
            if stopped():
                return
            swap_rule = bool(rng.random() < cfg["swap_mix"])
            samples, _record = play_game(evaluator, n, swap_rule, cfg, rng)
            games.append(samples)
            ckpt_steps.append(loaded_step)
            if len(games) >= games_per_shard:
                shard_id, shard_path = write_shard(
                    outbox,
                    worker,
                    games,
                    {"run": cfg["run"], "swap_mix": cfg["swap_mix"], "ckpt_steps": ckpt_steps},
                )
                _push(shard_path, shard_id)
                games = []
                ckpt_steps = []
                shards_done += 1
                _log.info("worker %s pushed shard %s (%d so far)", worker, shard_id, shards_done)
                if max_shards is not None and shards_done >= max_shards:
                    return
    except _Stopped:
        _log.info("worker %s: STOP during a wait; returning", worker)
        return


# --- CLI ---------------------------------------------------------------------


def main(argv=None):
    """Run a local or remote self-play worker."""
    parser = argparse.ArgumentParser(
        prog="python -m hexaz.selfplay",
        description="Local or remote self-play worker.",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("run_dir", nargs="?", help="the local runs/<run> directory")
    mode.add_argument("--hub", help="remote hub URL")
    parser.add_argument("--run", help="remote run name")
    parser.add_argument("--token-file", type=Path, help="file containing the hub token")
    parser.add_argument("--home", type=Path, help="remote worker home directory")
    parser.add_argument("--worker", required=True, help=f"worker name, matching {WORKER_NAME_RE}")
    parser.add_argument("--shards", type=int, default=None, help="stop after this many shards")
    parser.add_argument("--device", default="cpu", help="torch device for the net (default cpu)")
    parser.add_argument("--seed", type=int, default=None, help="rng seed (default: entropy)")
    args = parser.parse_args(argv)
    if re.fullmatch(WORKER_NAME_RE, args.worker) is None:
        parser.error(f"--worker must match {WORKER_NAME_RE}, got {args.worker!r}")

    pid_path = None
    lock_fd = None
    if args.hub is not None:
        if args.run is None or args.token_file is None or args.home is None:
            parser.error("--hub requires --run, --token-file and --home")
        if re.fullmatch(RUN_NAME_RE, args.run) is None:
            parser.error(f"--run must match {RUN_NAME_RE}, got {args.run!r}")
        print(f"run={args.run} worker={args.worker} hub={args.hub}", flush=True)
        run_dir = args.home / args.run
        worker_dir = run_dir / args.worker
        try:
            token = args.token_file.read_text(encoding="utf-8").strip()
            transport = HubClient(args.hub, token, worker_dir / "cache")
            response = transport.config()
            if response["run"] != args.run:
                raise ValueError(f"hub run {response['run']!r} differs from --run {args.run!r}")
            cfg = validate_config(response["config"])
            if cfg["run"] != args.run:
                raise ValueError(f"hub config run {cfg['run']!r} differs from --run {args.run!r}")
        except (OSError, HubError, HubRejected, KeyError, TypeError, ValueError) as exc:
            # No retry (R114): a worker that can't get its config at startup
            # exits 1, and the launcher reports it as failed.
            print(f"remote worker startup: {exc}", file=sys.stderr)
            return 1
        # One remote worker per <home>/<run>/<worker> (R109/R110/R113): hold a
        # non-blocking exclusive flock on worker.lock for the life of the
        # process (the kernel drops it even on SIGKILL), and only then write
        # worker.pid. A second start loses, exits 1 and touches nothing else.
        lock_path = worker_dir / "worker.lock"
        try:
            worker_dir.mkdir(parents=True, exist_ok=True)
            lock_fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
        except OSError as exc:
            print(f"remote worker startup: {exc}", file=sys.stderr)
            return 1
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(lock_fd)
            print(
                f"remote worker startup: {lock_path} is held by another worker "
                f"({exc.strerror}); exiting",
                file=sys.stderr,
            )
            return 1
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        pid_path = worker_dir / "worker.pid"
    else:
        if any(value is not None for value in (args.run, args.token_file, args.home)):
            parser.error("--run, --token-file and --home require --hub")
        run_dir = Path(args.run_dir)
        config_path = run_dir / "config.toml"
        # The local launcher may create the run dir after starting the worker.
        while not config_path.exists():
            if (run_dir / "STOP").exists():
                _log.info("STOP present before the run config appeared; exiting")
                return 0
            time.sleep(_CONFIG_POLL)
        cfg = load_config(config_path)
        if cfg["run"] != run_dir.name:
            print(
                f"run identity: config.toml run {cfg['run']!r} != directory {run_dir.name!r}",
                file=sys.stderr,
            )
            return 1
        transport = LocalTransport(run_dir)
        worker_dir = run_dir / "workers" / args.worker
    # One CPU worker = one core (R92, measured in M11): with PyTorch's default
    # intra-op threads, K workers on K cores oversubscribe and run >10x slower.
    import torch

    threads_before = torch.get_num_threads()
    if _uses_cpu(args.device):
        torch.set_num_threads(WORKER_CPU_THREADS)
    pid_written = False
    try:
        if pid_path is not None:
            pid_path.parent.mkdir(parents=True, exist_ok=True)
            runio.atomic_write_bytes(pid_path, f"{os.getpid()}\n".encode("ascii"))
            pid_written = True
        worker_main(
            transport,
            run_dir,
            args.worker,
            cfg,
            device=args.device,
            max_shards=args.shards,
            outbox=worker_dir / "outbox",
            seed=args.seed,
            stop_path=run_dir / "STOP",
        )
    finally:
        if pid_written:
            pid_path.unlink(missing_ok=True)
        if lock_fd is not None:
            os.close(lock_fd)  # releases the flock
        torch.set_num_threads(threads_before)
    return 0


WORKER_CPU_THREADS = 1


def _uses_cpu(device) -> bool:
    """True if the worker's net runs on the CPU (`cpu`, `cpu:0`, ...)."""
    return str(device).split(":", 1)[0].strip().lower() == "cpu"


if __name__ == "__main__":
    raise SystemExit(main())
