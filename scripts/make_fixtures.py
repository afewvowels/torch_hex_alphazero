"""Generate the shared rules fixtures (BRIEF M4a, SPEC §2.3).

Writes `tests/fixtures/games.json`, `tests/fixtures/encode.json` and (M5)
`tests/fixtures/search.json` (sorted keys, indent 1, one trailing newline;
search.json holds StubEvaluator MCTS results). Generation is fully
deterministic: the 20 random games come from `random.Random(1234)`,
everything else is a fixed move list replayed through `hexaz.game.HexState`,
the reference implementation. The Python and JavaScript rule ports are
checked against these same files (M4b), so the JS side must mirror the
values stored here exactly.

Run as:  python scripts/make_fixtures.py

Output paths are resolved from this file's location, so the working
directory does not matter. `hexaz` must be importable for the running
interpreter (the §2.1 editable install); this script has no sys.path logic.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from hexaz import runio
from hexaz.game import BLACK, WHITE, HexState, swap_action
from hexaz.mcts import MCTS, StubEvaluator

REPO = Path(__file__).resolve().parent.parent
FIXTURE_DIR = REPO / "tests" / "fixtures"

SEED = 1234

# The fixed named games (BRIEF M4a): (name, n, swap_rule, moves, expected
# winner). The continuation moves were found during development — with the
# M3 exact solver for the <= 4x4 lines and a seeded random continuation
# (seed 555) for the 5x5 one — and are stored here so generation never
# needs the solver. Each replay must end terminal with the expected winner
# (checked in make_games). Note that an off-diagonal swap frees Black's
# opening cell, so some lines play a cell twice (swap_offdiag_3 plays 2,
# swap_wins_4 plays 3 again after the swap removed the stone).
NAMED_GAMES = [
    # Black connects column 0 top to bottom; White never connects.
    ("black_wins_3", 3, False, [0, 7, 3, 8, 6], BLACK),
    # White connects row 1 left to right; Black holds the bottom row only.
    ("white_wins_3", 3, False, [6, 3, 7, 4, 8, 5], WHITE),
    # Black 2 (off-diagonal), White takes the piece swap (White stone at
    # (2, 0), Black to move); solver-driven play on: the swapper wins.
    ("swap_offdiag_3", 3, True, [2, 9, 0, 1, 2, 5, 3, 4], WHITE),
    # Black centre (2, 2), White takes the diagonal swap (same cell);
    # seeded random play on: the swapper wins.
    (
        "swap_diag_5",
        5,
        True,
        [12, 25, 6, 9, 5, 4, 22, 3, 8, 15, 21, 7, 17, 23, 11, 20, 18, 0, 10, 16],
        WHITE,
    ),
    # Black opening 3, White takes the swap; the first 4x4 opening for
    # which the swap wins (exact solver), then solver-driven play on.
    ("swap_wins_4", 4, True, [3, 16, 0, 1, 2, 3, 4, 5, 6, 10, 7, 11, 8, 9], WHITE),
]

# The fixed encode positions (BRIEF M4a): (name, n, swap_rule, moves).
# Coverage: n = 3, 4, 5, 7; both colours to move; rule off; rule on before,
# at and after the swap turn (declined and taken); after an off-diagonal
# swap; and a finished game (all-zero mask).
# The live White-to-move cases open off the main diagonal (3x3 at cell 2,
# 7x7 at cell 23), so their canonical planes and cell masks are NOT
# symmetric under transpose (REVIEW R40): a port that forgot the White
# transpose would fail these fixtures. tests/test_fixtures.py pins that.
ENCODE_CASES = [
    ("empty_3_off", 3, False, []),
    ("white_to_move_3_off", 3, False, [2]),
    ("black_to_move_4_off", 4, False, [0, 5]),
    ("swap_diag_4", 4, True, [5, 16]),
    ("rule_on_before_swap_5", 5, True, []),
    ("rule_on_at_swap_5", 5, True, [12]),
    ("rule_on_after_decline_5", 5, True, [12, 7]),
    ("swap_offdiag_3", 3, True, [2, 9]),
    ("black_to_move_7_off", 7, False, [0, 48, 14, 15]),
    ("white_to_move_7_on", 7, True, [23]),
    ("finished_3_black_wins", 3, False, [0, 7, 3, 8, 6]),
]


def _replay(n: int, swap_rule: bool, moves) -> tuple[HexState, list[int]]:
    """Replay `moves` through HexState; returns (final state, winners per move).

    winners[i] is state.winner after move i (0 until someone wins). Raises
    whatever HexState.play raises on an illegal move.
    """
    state = HexState(n, swap_rule)
    winners = []
    for a in moves:
        state = state.play(a)
        winners.append(int(state.winner))
    return state, winners


def _random_game(rng: random.Random, n: int, swap_rule: bool, take_swap: bool):
    """One full random game; returns (final state, moves, winners per move).

    With the rule on and `take_swap`, White takes the piece swap on the
    first turn; otherwise White always plays a cell (SWAP is excluded from
    the choice list even while it is offered).
    """
    state = HexState(n, swap_rule)
    moves = []
    winners = []
    swap = swap_action(n)
    while not state.is_terminal():
        if take_swap and state.swap_available():
            state = state.play(swap)
            moves.append(swap)
            winners.append(int(state.winner))
            continue
        a = rng.choice([a for a in state.legal_actions() if a != swap])
        state = state.play(a)
        moves.append(a)
        winners.append(int(state.winner))
    return state, moves, winners


def make_games() -> list[dict]:
    """The games.json list: the 5 named cases, then 20 seeded random full
    games at n = 7. The first 10 have the swap rule off; the next 10 have
    it on, and White swaps in exactly 5 of those (the swapping game indices
    are drawn once from the seeded RNG — with this seed a plain 50/50 draw
    per game lands on 0-4 swaps, which the BRIEF's "about half" does not
    fit, so the half is drawn as a fixed-size sample instead)."""
    games = []
    for name, n, swap_rule, moves, expected in NAMED_GAMES:
        state, winners = _replay(n, swap_rule, moves)
        if not state.is_terminal() or state.winner != expected:
            raise ValueError(
                f"named game {name!r}: replay ends winner={state.winner}, "
                f"expected {expected}"
            )
        games.append(
            {
                "name": name,
                "n": n,
                "swap_rule": swap_rule,
                "moves": list(moves),
                "winners": winners,
                "final_board": [int(v) for v in state.board.reshape(-1)],
            }
        )
    rng = random.Random(SEED)
    swapping = set(rng.sample(range(10), 5))  # White swaps in exactly half
    for i in range(20):
        swap_on = i >= 10
        take_swap = swap_on and (i - 10) in swapping
        state, moves, winners = _random_game(rng, 7, swap_on, take_swap)
        mode = "on" if swap_on else "off"
        games.append(
            {
                "name": f"random7_{mode}_{i % 10:02d}",
                "n": 7,
                "swap_rule": swap_on,
                "moves": moves,
                "winners": winners,
                "final_board": [int(v) for v in state.board.reshape(-1)],
            }
        )
    return games


def make_encode() -> list[dict]:
    """The encode.json list: one entry per ENCODE_CASES position, with the
    canonical planes, legal mask and both action maps of the position."""
    cases = []
    for name, n, swap_rule, moves in ENCODE_CASES:
        state, _winners = _replay(n, swap_rule, moves)
        cases.append(
            {
                "name": name,
                "n": n,
                "swap_rule": swap_rule,
                "moves": list(moves),
                "to_move": int(state.to_move),
                "planes": [float(v) for v in state.encode().reshape(-1)],
                "legal_mask": [int(v) for v in state.legal_mask()],
                "to_canonical": [
                    state.to_canonical_action(a) for a in range(n * n + 1)
                ],
                "from_canonical": [
                    state.from_canonical_action(a) for a in range(n * n + 1)
                ],
            }
        )
    return cases


# The fixed search positions (BRIEF M5): (name, n, swap_rule, moves, sims,
# c_puct). Searched with StubEvaluator, no noise, leaf_batch = 1. Coverage:
# n = 2, 3, 4; sims 1, 8, 64; positions one move from a win (so searches
# meet terminal leaves); a swap-available position; a position just after a
# swap; both colours to move; a non-default c_puct.
# The expected results were also derived by hand, simulation by simulation
# (see STATUS.md, M5): empty_2_s8 passes two exact PUCT ties (first maximum
# wins), black_wins_in_one_3_s8 meets terminal leaves twice, and
# last_cell_2_s64 is White's forced winning last cell (every simulation is a
# terminal leaf, q = 1).
# The last six entries are the M6 promise (from M5, REVIEW R51): deeper
# searches (64 sims on 3x3 and 4x4) and the swap-available / post-swap
# positions at 8 and 64 sims. swap_avail_3_s8 visits SWAP a nonzero number
# of times, so the JS fixture parity (web/test/M6.test.js) exercises
# descending the SWAP edge and backing up its value.
SEARCH_CASES = [
    ("empty_2_s8", 2, False, [], 8, 1.5),
    ("last_cell_2_s64", 2, False, [0, 2, 1], 64, 1.5),
    ("empty_3_s1", 3, False, [], 1, 1.5),
    ("black_wins_in_one_3_s1", 3, False, [0, 1, 3, 4], 1, 1.5),
    ("black_wins_in_one_3_s8", 3, False, [0, 1, 3, 4], 8, 1.5),
    ("swap_avail_3_s1", 3, True, [2], 1, 1.5),
    ("after_swap_3_s1", 3, True, [2, 9], 1, 1.5),
    ("empty_4_s1", 4, False, [], 1, 1.5),
    ("swap_avail_4_s1", 4, True, [5], 1, 2.5),
    ("empty_3_s64", 3, False, [], 64, 1.5),
    ("empty_4_s64", 4, False, [], 64, 1.5),
    ("swap_avail_3_s8", 3, True, [2], 8, 1.5),
    ("swap_avail_4_s64", 4, True, [5], 64, 2.5),
    ("after_swap_3_s64", 3, True, [2, 9], 64, 1.5),
    ("after_swap_4_s8", 4, True, [5, 16], 8, 1.5),
]


def make_search() -> list[dict]:
    """The search.json list: root visits and q of a StubEvaluator search
    (no noise, leaf_batch = 1) for every SEARCH_CASES position."""
    entries = []
    for name, n, swap_rule, moves, sims, c_puct in SEARCH_CASES:
        state, _winners = _replay(n, swap_rule, moves)
        if state.is_terminal():
            raise ValueError(f"search case {name!r} is terminal")
        res = MCTS(StubEvaluator(), c_puct=c_puct, leaf_batch=1).search(state, sims)
        entries.append(
            {
                "name": name,
                "n": n,
                "swap_rule": swap_rule,
                "moves": list(moves),
                "sims": sims,
                "c_puct": c_puct,
                "visits": [int(v) for v in res.visits],
                "q": float(res.q),
            }
        )
    return entries


def main() -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for filename, data in (
        ("games.json", make_games()),
        ("encode.json", make_encode()),
        ("search.json", make_search()),
    ):
        text = json.dumps(data, sort_keys=True, indent=1) + "\n"
        # Atomic write (R42): an interrupted run cannot leave a truncated
        # fixture in the checkout.
        runio.atomic_write_bytes(FIXTURE_DIR / filename, text.encode("utf-8"))
        print(f"wrote tests/fixtures/{filename}: {len(data)} entries")


if __name__ == "__main__":
    main()
