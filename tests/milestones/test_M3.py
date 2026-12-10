"""M3 acceptance checks: exact solver for boards <= 4x4 (SPEC / BRIEF M3).

The cross-checks use an independent exhaustive minimax written here (own
neighbour table, own BFS win check, own legality incl. the piece swap); it
shares no code with hexaz.solver or hexaz.game beyond the fixed §2.3 rules.
Per the BRIEF, if the independent minimax ever disagrees with a SPEC literal,
the minimax is the truth and the implementer reports it in STATUS.md UNSURE
instead of editing this file.
"""

import random
import time

import pytest

from hexaz.game import HexState, swap_action
from hexaz.solver import solve, winning_moves

_BLACK, _WHITE = 1, -1

# SPEC §2.3 neighbour offsets, restated independently of hexaz.game.
_OFFSETS = ((-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0))


def _connects(board, n, color):
    """Own BFS: does `color` connect its two edges?

    `board` is a flat tuple of length n*n (0 empty, 1 Black, -1 White).
    Black connects row 0 to row n-1; White connects column 0 to column n-1.
    """
    if color == _BLACK:
        seeds = [(0, c) for c in range(n) if board[c] == color]
        reached_far = lambda r, c: r == n - 1
    else:
        seeds = [(r, 0) for r in range(n) if board[r * n] == color]
        reached_far = lambda r, c: c == n - 1
    seen = set(seeds)
    stack = list(seeds)
    while stack:
        r, c = stack.pop()
        if reached_far(r, c):
            return True
        for dr, dc in _OFFSETS:
            rr, cc = r + dr, c + dc
            if not (0 <= rr < n and 0 <= cc < n):
                continue
            if (rr, cc) in seen or board[rr * n + cc] != color:
                continue
            seen.add((rr, cc))
            stack.append((rr, cc))
    return False


def _mm(board, n, to_move, swap_from, memo):
    """Exhaustive minimax: True iff `to_move` wins with perfect play.

    `swap_from` is None, or the index of Black's lone stone when the
    piece swap is available (only ever true at the root of a call tree:
    after any further move the swap is gone). Mirrors the §2.3 rules:
    a move that connects wins at once; otherwise the mover wins iff some
    move leaves the opponent losing. SWAP removes Black's stone at (r, c),
    places White at (c, r) and hands the move to Black.
    """
    key = (board, to_move, swap_from)
    if key in memo:
        return memo[key]
    result = False
    for a in range(n * n):
        if board[a] != 0:
            continue
        child = board[:a] + (to_move,) + board[a + 1:]
        if _connects(child, n, to_move):
            result = True
            break
        if not _mm(child, n, -to_move, None, memo):
            result = True
            break
    if not result and swap_from is not None:
        r, c = divmod(swap_from, n)
        swapped = list(board)
        swapped[swap_from] = 0
        swapped[c * n + r] = _WHITE
        if not _mm(tuple(swapped), n, _BLACK, None, memo):
            result = True
    memo[key] = result
    return result


def _position(state):
    """(flat board tuple, swap_from) of a state, for the independent code."""
    board = tuple(int(v) for v in state.board.reshape(-1))
    swap_from = state.moves[0] if state.swap_available() else None
    return board, swap_from


def _independent_value(state):
    """Independent minimax verdict for `state` (False when terminal)."""
    if state.is_terminal():
        return False
    board, swap_from = _position(state)
    return _mm(board, state.n, state.to_move, swap_from, {})


def _independent_winning_moves(state):
    """Independent winning-move list: ascending cells, SWAP last."""
    if state.is_terminal():
        return []
    n = state.n
    board, swap_from = _position(state)
    memo = {}
    out = []
    for a in range(n * n):
        if board[a] != 0:
            continue
        child = board[:a] + (state.to_move,) + board[a + 1:]
        if _connects(child, n, state.to_move) or not _mm(
            child, n, -state.to_move, None, memo
        ):
            out.append(a)
    if swap_from is not None:
        r, c = divmod(swap_from, n)
        swapped = list(board)
        swapped[swap_from] = 0
        swapped[c * n + r] = _WHITE
        if not _mm(tuple(swapped), n, _BLACK, None, memo):
            out.append(swap_action(n))
    return out


# --- acceptance checks ------------------------------------------------------


def test_empty_boards_n2_n3_first_player_wins():
    # Unmarked per the BRIEF: the referee always runs these.
    for n in (2, 3):
        s = HexState(n)
        assert solve(s) is True
        assert _independent_value(s) is True


def test_winning_moves_2x2_empty():
    literal = [1, 2]
    oracle = _independent_winning_moves(HexState(2))
    assert oracle == literal, "independent minimax disagrees with the literal"
    assert winning_moves(HexState(2)) == literal


def test_winning_moves_3x3_empty_swap_off():
    # Middle row (3, 4, 5) plus the obtuse corners (0, 2) and (2, 0).
    literal = [2, 3, 4, 5, 6]
    oracle = _independent_winning_moves(HexState(3))
    assert oracle == literal, "independent minimax disagrees with the literal"
    assert winning_moves(HexState(3)) == literal


def test_100_random_3x3_positions_match_independent_minimax():
    rng = random.Random(30303)
    modes = set()
    saw_swap_available = False
    for i in range(100):
        swap_rule = i % 2 == 1  # both rule modes, 50 each
        modes.add(swap_rule)
        s = HexState(3, swap_rule)
        while not s.is_terminal():
            if s.swap_available():
                saw_swap_available = True
                if rng.random() < 0.5:
                    s = s.play(swap_action(3))
                    continue
            s = s.play(rng.choice(s.legal_actions()))
        assert solve(s) == _independent_value(s), f"n=3 moves={s.moves}"
    assert modes == {True, False}
    assert saw_swap_available


def test_swap_rule_3x3_after_every_black_opening():
    # With the rule on, after any Black opening White is to move with the
    # swap offered: solve must work, and SWAP appears in winning_moves
    # exactly when swapping wins (verified with the independent minimax).
    sw = swap_action(3)
    for a0 in range(9):
        s = HexState.from_moves(3, True, [a0])
        assert s.to_move == _WHITE and s.swap_available()
        value = solve(s)  # must compute without error
        assert isinstance(value, bool)
        wm = winning_moves(s)
        assert wm == sorted(wm)  # ascending, SWAP last
        assert wm == _independent_winning_moves(s), f"opening {a0}"
        after_swap = s.play(sw)
        swap_wins = not _independent_value(after_swap)
        assert (sw in wm) == swap_wins, f"opening {a0}"


def test_4x4_positions_with_four_or_more_stones_solve_under_10s():
    rng = random.Random(40404)
    for trial in range(8):
        swap_rule = trial % 2 == 1
        s = None
        for _ in range(50):  # redraw until non-terminal with >= 4 stones
            cand = HexState(4, swap_rule)
            while not cand.is_terminal() and int((cand.board != 0).sum()) < 4:
                cand = cand.play(rng.choice(cand.legal_actions()))
            if not cand.is_terminal():
                s = cand
                break
        assert s is not None, "could not build a non-terminal 4x4 position"
        assert int((s.board != 0).sum()) >= 4
        t0 = time.perf_counter()
        result = solve(s)
        elapsed = time.perf_counter() - t0
        assert isinstance(result, bool)
        assert elapsed < 10.0, f"trial {trial}: solve took {elapsed:.1f}s"


@pytest.mark.slow
def test_empty_4x4_first_player_wins():
    # Separate and marked slow per the BRIEF (takes ~1 minute unaided).
    assert solve(HexState(4)) is True