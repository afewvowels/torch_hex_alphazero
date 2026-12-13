"""ONNX export, PyTorch/onnxruntime parity, the web manifest and the dev fixture (M11).

- `export_onnx(net, n, out_path)`: TorchScript-based `torch.onnx.export` (opset
  17, fixed batch 1) with input `board` [1, 4, n, n] and outputs
  `policy_logits` [1, n*n+1] and `value` [1, 1]. Written to a temp file in the
  target directory, then `os.replace`d.
- `parity_check(net, onnx_path, n, count=50, seed=0) -> float`: max absolute
  difference between PyTorch and onnxruntime (CPU) over both outputs, on
  `count` seeded random positions (both colours, both rule modes,
  swap-available ones included).
- `write_manifest(out_dir, sizes, ort_version)`: `manifest.json` (SPEC §2.6),
  atomic, sorted keys, indent 1.
- `export_dev(n, seed, out_onnx, fixture_json)`: the untrained default net as
  ONNX plus the browser parity fixture (raw onnxruntime CPU outputs).

CLI:
    python -m hexaz.export runs/<run>/ckpt/ckpt_XXXXXXX.pt <out>.onnx
    python -m hexaz.export dev --n N --seed S --out web/models/hex<N>_dev.onnx \
        --fixture web/spike/fixture_<N>.json

`onnx` and `onnxruntime` are imported lazily, so importing this module (and
the rest of `hexaz`) never needs them.
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import os
import sys
import uuid
from pathlib import Path

import numpy as np
import torch

from hexaz import runio
from hexaz.config import validate_config
from hexaz.game import HexState, swap_action
from hexaz.model import load_net, make_net

INPUT_NAME = "board"
OUTPUT_NAMES = ("policy_logits", "value")
OPSET = 17
PARITY_TOLERANCE = 1e-4

LEVEL_IDS = ("beginner", "casual", "strong", "max", "dev")
MANIFEST_ENTRY_KEYS = frozenset(
    ("level", "name", "file", "sims", "temperature", "swap_modes", "eval")
)
SWAP_MODES = ("off", "on")

# Browser parity fixture cases (SPEC M11). Moves are (row, col) literals; they
# fit any board with n >= DEV_MIN_N and are converted to actions r*n + c.
# black_mid: 6 moves, Black to move; white_mid: its first 5, White to move.
# Neither is terminal: Black has no stone in the last row and White none in
# the last column.
_MID_MOVES = ((1, 1), (1, 2), (2, 2), (2, 1), (0, 3), (3, 0))
_SWAP_OPENING = (0, 2)  # off-diagonal (row != col), so SWAP moves the stone
DEV_CASES = (
    # name, swap_rule, moves ((row, col) or "SWAP")
    ("empty_off", False, ()),
    ("black_mid", False, _MID_MOVES),
    ("white_mid", False, _MID_MOVES[:5]),
    ("white_swap_turn", True, (_SWAP_OPENING,)),
    ("after_swap", True, (_SWAP_OPENING, "SWAP")),
)
DEV_MIN_N = 4


# --------------------------------------------------------------------- export


def _tmp_path(path: Path) -> Path:
    """A `.tmp_` sibling of `path` (ignored by every directory scan, §2.5)."""
    return path.with_name(f".tmp_{path.name}.{uuid.uuid4().hex}")


def _net_device(net) -> torch.device:
    for p in net.parameters():
        return p.device
    return torch.device("cpu")


def export_onnx(net, n, out_path) -> None:
    """Export `net` for an n x n board to `out_path` (atomic replace).

    Puts `net` in eval mode (BatchNorm uses its running stats, as at
    inference). Uses the TorchScript-based exporter (`dynamo=False`) when the
    installed torch accepts that argument, so the graph's input/output names
    are exactly `board`, `policy_logits`, `value`.
    """
    n = int(n)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    net.eval()
    dummy = torch.zeros(1, 4, n, n, dtype=torch.float32, device=_net_device(net))
    kwargs = {
        "input_names": [INPUT_NAME],
        "output_names": list(OUTPUT_NAMES),
        "opset_version": OPSET,
    }
    if "dynamo" in inspect.signature(torch.onnx.export).parameters:
        kwargs["dynamo"] = False
    tmp = _tmp_path(out_path)
    try:
        with torch.no_grad():
            torch.onnx.export(net, (dummy,), str(tmp), **kwargs)
        os.replace(tmp, out_path)
    except BaseException:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass
        raise


def _export_checked(net, n, out_onnx) -> float:
    """Export to a `.tmp_` sibling, check parity on it, then `os.replace` it.

    Only a file that passed parity ever lands at `out_onnx`. On a failure
    (difference > PARITY_TOLERANCE, a non-finite difference, or any
    exception) the temp file is removed and an existing `out_onnx` is left
    untouched. Returns the parity difference.
    """
    out_onnx = Path(out_onnx)
    out_onnx.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_path(out_onnx)
    try:
        export_onnx(net, n, tmp)
        diff = parity_check(net, tmp, n)
        if not math.isfinite(diff) or diff > PARITY_TOLERANCE:
            raise RuntimeError(
                f"ONNX parity failed: max abs diff {diff:.3g} > {PARITY_TOLERANCE}"
            )
        os.replace(tmp, out_onnx)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return diff


def _ort_session(onnx_path):
    """A single-threaded CPU onnxruntime session (deterministic outputs)."""
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    return ort.InferenceSession(
        str(onnx_path), options, providers=["CPUExecutionProvider"]
    )


def _ort_run(session, board: np.ndarray):
    """Raw (policy_logits [n*n+1], value float) for one encoded [4, n, n] board."""
    x = np.ascontiguousarray(board, dtype=np.float32)[None]
    logits, value = session.run(list(OUTPUT_NAMES), {INPUT_NAME: x})
    return np.asarray(logits, dtype=np.float32)[0], float(np.asarray(value)[0, 0])


def _random_position(n, swap_rule, rng, *, swap_turn=False) -> HexState:
    """A seeded random non-terminal position.

    `swap_turn`: exactly one move played (White to move; with the rule on,
    swap is available). Otherwise a random number of random legal moves,
    stopping early rather than reaching a terminal position.
    """
    state = HexState(n, swap_rule)
    plies = 1 if swap_turn else int(rng.integers(0, n * n))
    for _ in range(plies):
        actions = state.legal_actions()
        a = int(actions[int(rng.integers(len(actions)))])
        nxt = state.play(a)
        if nxt.is_terminal():
            break
        state = nxt
    return state


def parity_positions(n, count=50, seed=0) -> list:
    """The `count` positions `parity_check` uses (seeded, reproducible).

    Odd indices use the swap rule, even ones don't; every index i with
    i % 4 == 1 is a rule-on swap-available position (one move played). The
    others have random lengths, so both colours are to move.
    """
    rng = np.random.default_rng(seed)
    out = []
    for i in range(int(count)):
        swap_rule = i % 2 == 1
        out.append(_random_position(n, swap_rule, rng, swap_turn=(i % 4 == 1)))
    return out


def parity_check(net, onnx_path, n, count=50, seed=0) -> float:
    """Max absolute difference between `net` and the ONNX file (CPU onnxruntime).

    Covers both outputs (every policy logit and the value) over `count`
    random positions. PyTorch sees all positions in one eval-mode batch; the
    batch-1 ONNX graph sees them one at a time.
    """
    count = int(count)
    if count < 1:
        raise ValueError("count must be >= 1")
    states = parity_positions(int(n), count, seed)
    boards = np.stack([s.encode() for s in states]).astype(np.float32)
    net.eval()
    with torch.no_grad():
        policy, value = net(torch.from_numpy(boards).to(_net_device(net)))
    policy = policy.detach().cpu().numpy().astype(np.float64)
    value = value.detach().cpu().numpy().astype(np.float64).reshape(-1)
    session = _ort_session(onnx_path)
    worst = 0.0
    for i, board in enumerate(boards):
        logits, v = _ort_run(session, board)
        diffs = np.append(np.abs(logits.astype(np.float64) - policy[i]), abs(v - value[i]))
        if not np.all(np.isfinite(diffs)):
            # A NaN/inf output never passes (Python's max() would hide a NaN).
            return math.inf
        worst = max(worst, float(np.max(diffs)))
    return worst


# ------------------------------------------------------------------- manifest


def _check_manifest(out_dir: Path, sizes, ort_version) -> dict:
    """Validate the §2.6 manifest shape; returns `sizes` with str keys."""
    if not isinstance(ort_version, str) or not ort_version:
        raise ValueError("ort_version must be a non-empty string")
    if not isinstance(sizes, dict) or not sizes:
        raise ValueError("sizes must be a non-empty dict")
    out = {}
    for key, levels in sizes.items():
        size = str(key)
        if not size.isdigit() or not 2 <= int(size) <= 13:
            raise ValueError(f"sizes: bad board size {key!r}")
        if size in out:
            raise ValueError(f"sizes: duplicate board size {key!r}")
        if not isinstance(levels, list) or not levels:
            raise ValueError(f"sizes[{size}]: must be a non-empty list")
        modes = None
        for entry in levels:
            if not isinstance(entry, dict) or set(entry) != MANIFEST_ENTRY_KEYS:
                raise ValueError(
                    f"sizes[{size}]: each entry needs exactly {sorted(MANIFEST_ENTRY_KEYS)}"
                )
            if entry["level"] not in LEVEL_IDS:
                raise ValueError(f"sizes[{size}]: unknown level {entry['level']!r}")
            file = entry["file"]
            if not isinstance(file, str) or not file or Path(file).name != file:
                raise ValueError(f"sizes[{size}]: file must be a basename, got {file!r}")
            if not (out_dir / file).is_file():
                # The manifest is written last, after every model it names.
                raise FileNotFoundError(f"manifest names a missing model: {out_dir / file}")
            swap_modes = entry["swap_modes"]
            if (
                not isinstance(swap_modes, list)
                or not swap_modes
                or len(set(swap_modes)) != len(swap_modes)
                or not set(swap_modes) <= set(SWAP_MODES)
            ):
                raise ValueError(f"sizes[{size}]: swap_modes must be a subset of {list(SWAP_MODES)}")
            if modes is None:
                modes = swap_modes
            elif swap_modes != modes:
                raise ValueError(f"sizes[{size}]: swap_modes differ between levels")
            if not isinstance(entry["eval"], dict):
                raise ValueError(f"sizes[{size}]: eval must be a dict")
        out[size] = levels
    return out


def write_manifest(out_dir, sizes, ort_version) -> None:
    """Write `<out_dir>/manifest.json` (§2.6) atomically, sorted keys, indent 1.

    `sizes` maps board size -> list of level entries
    {level, name, file, sims, temperature, swap_modes, eval}. Every named
    model file must already exist in `out_dir` (the manifest goes last).
    """
    out_dir = Path(out_dir)
    checked = _check_manifest(out_dir, sizes, ort_version)
    manifest = {"ort_version": ort_version, "sizes": checked}
    text = json.dumps(manifest, sort_keys=True, indent=1) + "\n"
    runio.atomic_write_bytes(out_dir / "manifest.json", text.encode("utf-8"))


# ------------------------------------------------------------------ dev model


def dev_case_moves(n, moves) -> list:
    """Turn a DEV_CASES move list into actions for an n x n board."""
    return [swap_action(n) if m == "SWAP" else m[0] * n + m[1] for m in moves]


def export_dev(n, seed, out_onnx, fixture_json) -> None:
    """Export the untrained default net and write the browser parity fixture.

    `torch.manual_seed(seed)` then `make_net(validate_config({"run": "dev"}))`.
    The fixture's logits/value are the raw onnxruntime (CPU) outputs on the
    written ONNX file for each case's `encode()`, before any masking, softmax
    or canonical-to-real mapping.
    """
    n = int(n)
    if not DEV_MIN_N <= n <= 13:
        raise ValueError(f"export_dev needs {DEV_MIN_N} <= n <= 13, got {n}")
    out_onnx = Path(out_onnx)
    fixture_json = Path(fixture_json)
    torch.manual_seed(int(seed))
    net = make_net(validate_config({"run": "dev"}))
    _export_checked(net, n, out_onnx)

    session = _ort_session(out_onnx)
    cases = []
    for name, swap_rule, moves in DEV_CASES:
        actions = dev_case_moves(n, moves)
        state = HexState.from_moves(n, swap_rule, actions)
        logits, value = _ort_run(session, state.encode())
        cases.append({
            "name": name,
            "swap_rule": swap_rule,
            "moves": actions,
            "logits": [float(x) for x in logits],
            "value": value,
        })
    fixture = {
        "model_file": out_onnx.name,
        "model_sha256": runio.sha256_file(out_onnx),
        "n": n,
        "cases": cases,
    }
    fixture_json.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(fixture, sort_keys=True, indent=1) + "\n"
    runio.atomic_write_bytes(fixture_json, text.encode("utf-8"))


# ------------------------------------------------------------------------ CLI


def export_checkpoint(ckpt_path, out_onnx) -> float:
    """Export a checkpoint at its own board size; returns the parity error.

    Raises RuntimeError if parity > 1e-4 (or is not finite); `out_onnx` is
    then left exactly as it was.
    """
    net, ckpt = load_net(ckpt_path, device="cpu")
    n = int(ckpt["board_size"])
    return _export_checked(net, n, out_onnx)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "dev":
        parser = argparse.ArgumentParser(
            prog="python -m hexaz.export dev",
            description="Export the untrained default net and its browser parity fixture.",
        )
        parser.add_argument("--n", type=int, required=True, help="board size")
        parser.add_argument("--seed", type=int, required=True, help="torch init seed")
        parser.add_argument("--out", required=True, help="output .onnx path")
        parser.add_argument("--fixture", required=True, help="output fixture .json path")
        args = parser.parse_args(argv[1:])
        try:
            export_dev(args.n, args.seed, args.out, args.fixture)
        except (ValueError, RuntimeError) as e:
            print(f"export failed: {e}", file=sys.stderr)
            return 1
        print(f"wrote {args.out} and {args.fixture}")
        return 0

    parser = argparse.ArgumentParser(
        prog="python -m hexaz.export",
        description="Export a checkpoint to ONNX and check parity (also: 'dev ...').",
    )
    parser.add_argument("checkpoint", help="runs/<run>/ckpt/ckpt_XXXXXXX.pt")
    parser.add_argument("out", help="output .onnx path")
    args = parser.parse_args(argv)
    try:
        diff = export_checkpoint(args.checkpoint, args.out)
    except RuntimeError as e:
        print(f"export failed: {e}", file=sys.stderr)
        return 1
    print(f"wrote {args.out} (parity max abs diff {diff:.3g})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
