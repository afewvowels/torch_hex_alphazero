"""Generate held-out solver positions (BRIEF M10a).

Random positions reached by random legal play without the swap rule, from
`hexaz.game.HexState`, filtered through the `hexaz.solver` ground truth:
between 2 and n*n-3 stones, not terminal, and the side to move has at least
one winning move AND at least one losing move (`winning_moves` is non-empty
and not all legal moves). Boards are deduplicated. Writes

    {"n": int, "positions": [{"moves": [...], "winning_moves": [...]}]}

(sorted keys, indent 1, one trailing newline — the same serialization as
`make_fixtures.py`). Generation is fully deterministic for a given `--seed`:
every random move is drawn from `numpy.random.default_rng(seed)` (PCG64,
stream-compatible across versions), the generator is the only consumer of
randomness, and the move/check order is fixed.

Run as (the documented M10a commands):

    python scripts/make_heldout.py --n 4 --count 200 --seed 7 \
        --out tests/fixtures/heldout_4.json
    python scripts/make_heldout.py --n 3 --count 100 --seed 7 \
        --out tests/fixtures/heldout_3.json

`hexaz` must be importable for the running interpreter (the §2.1 editable
install); this script has no sys.path logic. The output path is given on the
command line, so the working directory does not matter.

Solver memo hygiene (the M3 promise, due at M10a): the generator solves many
positions in one process, and `hexaz.solver._MEMO` grows unboundedly, so it
is cleared between games (never within one — a game's positions are chained,
and the first solve of a game memoises every subtree its later checks need).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from hexaz import runio, solver
from hexaz.game import HexState
from hexaz.solver import winning_moves

# The exact solver is defined up to 4x4 (BRIEF M3). n = 2 has no valid
# position at all (2 <= stones <= n*n-3 is empty), so the usable range is
# 3..4.
_MIN_N = 3
_MAX_N = 4
# R83: a request larger than the finite set of qualifying boards (1,952 for
# 3x3) would loop forever. Give up after this many games in a row that add
# nothing new. The counter consumes no randomness, so output is unchanged.
_MAX_STALLED_GAMES = 2000


def generate_positions(n: int, count: int, seed: int) -> list[dict]:
    """`count` held-out positions for board size `n` from `seed`.

    Plays full random games (uniform legal cell moves, swap rule off) and
    checks every position along the way from 2 stones up to n*n-3 stones;
    a game stops early once it is terminal or past the stone cap. Qualifying
    positions are deduplicated by board bytes. Raises ValueError for an
    out-of-range `n` or `count`; loops until `count` positions are found, or
    raises RuntimeError after `_MAX_STALLED_GAMES` games in a row that found
    nothing new (the request exceeds what exists).
    """
    if isinstance(n, bool) or not isinstance(n, int) or not (_MIN_N <= n <= _MAX_N):
        raise ValueError(f"n must be an int in [{_MIN_N}, {_MAX_N}], got {n!r}")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError(f"count must be a positive int, got {count!r}")
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError(f"seed must be a non-negative int, got {seed!r}")

    rng = np.random.default_rng(seed)
    max_stones = n * n - 3
    positions: list[dict] = []
    seen: set[bytes] = set()
    stalled = 0  # consecutive games that added no new position (R83)
    while len(positions) < count:
        if stalled >= _MAX_STALLED_GAMES:
            raise RuntimeError(
                f"only {len(positions)} distinct qualifying {n}x{n} positions found after "
                f"{_MAX_STALLED_GAMES} games in a row without a new one; "
                f"count={count} is probably more than exist"
            )
        found_before = len(positions)
        state = HexState(n, swap_rule=False)
        while not state.is_terminal():
            legal = state.legal_actions()
            a = int(legal[int(rng.integers(len(legal)))])
            state = state.play(a)
            stones = len(state.moves)
            if stones > max_stones:
                break  # no later position of this game can qualify
            if stones < 2 or state.is_terminal():
                continue
            wm = winning_moves(state)
            if not wm or len(wm) == len(state.legal_actions()):
                continue  # needs a winning move AND a losing move
            key = state.board.tobytes()
            if key in seen:
                continue
            seen.add(key)
            positions.append(
                {"moves": list(state.moves), "winning_moves": list(wm)}
            )
            if len(positions) == count:
                break
        # M3 promise (due M10a): drop the memo between games so it cannot
        # grow across the whole run. Within a game it stays: the positions
        # are chained, so the first solve caches every subtree the later
        # checks of the same game need.
        solver._MEMO.clear()
        stalled = 0 if len(positions) > found_before else stalled + 1
    return positions


def build_document(n: int, count: int, seed: int) -> dict:
    """The full JSON document: {"n", "positions"} with the fixed schema."""
    return {"n": n, "positions": generate_positions(n, count, seed)}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Generate held-out solver positions (BRIEF M10a)."
    )
    ap.add_argument("--n", type=int, required=True, help="board size (3 or 4)")
    ap.add_argument("--count", type=int, required=True, help="positions to write")
    ap.add_argument("--seed", type=int, required=True, help="generation seed")
    ap.add_argument("--out", type=Path, required=True, help="output JSON path")
    args = ap.parse_args(argv)

    data = build_document(args.n, args.count, args.seed)
    text = json.dumps(data, sort_keys=True, indent=1) + "\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    runio.atomic_write_bytes(args.out, text.encode("utf-8"))
    print(f"wrote {args.out}: {len(data['positions'])} positions")


if __name__ == "__main__":
    main()