"""Unit tests for hexaz.solver (M3): the API contract around solve/winning_moves.

The acceptance checks against an independent minimax live in
tests/milestones/test_M3.py; this file covers the edges: the size guard,
terminal states, the memo key, purity and return types.
"""

import numpy as np
import pytest

from hexaz import solver
from hexaz.game import BLACK, HexState


def test_size_guard_raises_for_n_above_4():
    for n in (5, 6, 7, 13):
        state = HexState(n)
        with pytest.raises(ValueError):
            solver.solve(state)
        with pytest.raises(ValueError):
            solver.winning_moves(state)


def test_terminal_state_is_losing_and_has_no_moves():
    # Black plays (0, 1), White (1, 0), Black (1, 1): the vertical chain
    # (0, 1)-(1, 1) connects row 0 to row 1 on the 2x2 board.
    s = HexState.from_moves(2, False, [1, 2, 3])
    assert s.is_terminal() and s.winner == BLACK
    assert solver.solve(s) is False
    assert solver.winning_moves(s) == []


def test_memo_key_is_the_spec_tuple():
    solver._MEMO.clear()
    s = HexState(2)
    assert solver.solve(s) is True
    key = (2, False, s.board.tobytes(), s.to_move, s.swap_available())
    assert key in solver._MEMO
    assert solver._MEMO[key] is True
    # A second call on an equal position hits the memo and agrees.
    assert solver.solve(HexState(2)) is True


def test_solve_does_not_mutate_the_state():
    s = HexState(3, True).play(4)  # Black middle; White to move, swap offered
    board_before = s.board.copy()
    moves_before = list(s.moves)
    tm, winner = s.to_move, s.winner
    solver.solve(s)
    solver.winning_moves(s)
    assert np.array_equal(board_before, s.board)
    assert s.moves == moves_before
    assert (s.to_move, s.winner) == (tm, winner)


def test_return_types_are_plain_bools():
    assert type(solver.solve(HexState(2))) is bool
    assert type(solver.solve(HexState.from_moves(2, False, [1]))) is bool


def test_winning_moves_matches_the_definition_on_a_small_position():
    # Check the defining property directly on a concrete position: every
    # listed move wins at once or leaves the opponent losing, and no
    # unlisted legal move has that property.
    s = HexState.from_moves(3, True, [4])  # Black centre, White to move
    wm = solver.winning_moves(s)
    assert wm  # non-trivial: at least one move keeps the win
    for a in wm:
        child = s.play(a)
        assert child.is_terminal() or not solver.solve(child)
    # And no unlisted legal move has that property.
    for a in s.legal_actions():
        if a in wm:
            continue
        child = s.play(a)
        assert not child.is_terminal() and solver.solve(child)