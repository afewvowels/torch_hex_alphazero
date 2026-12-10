"""M1 acceptance checks: Hex rules (hexaz/game.py), SPEC §2.3 / M1.

Everything here is black-box against the public HexState API, except the
random-games check, which re-implements win connectivity independently (its own
BFS over the SPEC neighbour offsets) rather than trusting game.py.
"""

import random

import pytest

from hexaz.game import BLACK, EMPTY, NEIGHBOR_OFFSETS, WHITE, HexState, swap_action


# --- Independent connectivity oracle (deliberately NOT imported from game.py) --

_OFFSETS = [(-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0)]


def _connects(board, n, color):
    """True iff `color`'s stones join its two edges (own BFS, SPEC offsets)."""
    if color == BLACK:  # row 0 -> row n-1
        seeds = [(0, c) for c in range(n) if board[0][c] == color]
        reached_far = lambda r, c: r == n - 1
    else:  # WHITE: column 0 -> column n-1
        seeds = [(r, 0) for r in range(n) if board[r][0] == color]
        reached_far = lambda r, c: c == n - 1
    seen = set(seeds)
    stack = list(seeds)
    for r, c in seeds:
        if reached_far(r, c):
            return True
    while stack:
        r, c = stack.pop()
        for dr, dc in _OFFSETS:
            rr, cc = r + dr, c + dc
            if 0 <= rr < n and 0 <= cc < n and (rr, cc) not in seen and board[rr][cc] == color:
                seen.add((rr, cc))
                if reached_far(rr, cc):
                    return True
                stack.append((rr, cc))
    return False


def _play_all(n, swap_rule, moves):
    s = HexState(n, swap_rule)
    for a in moves:
        s = s.play(a)
    return s


# --- Acceptance 1: Black fills column 0 top-to-bottom on 3x3 -------------------

def test_black_column0_win():
    # Black (0,0),(1,0),(2,0); White plays elsewhere (column 2), never blocking.
    s = _play_all(3, False, [0, 2, 3, 5, 6])
    assert s.winner == BLACK
    assert s.is_terminal()
    assert s.legal_actions() == []
    assert s.terminal_value() == -1.0
    with pytest.raises(ValueError):
        s.play(8)  # any further move raises once the game is over


# --- Acceptance 2: White fills row 0 left-to-right -----------------------------

def test_white_row0_win():
    # White (0,0),(0,1),(0,2); Black scatters in rows 1-2 without connecting.
    s = _play_all(3, False, [8, 0, 6, 1, 4, 2])
    assert s.winner == WHITE
    assert s.is_terminal()
    assert s.legal_actions() == []
    assert s.terminal_value() == -1.0


# --- Acceptance 3: connectivity geometry (neighbour relations) ------------------

def test_black_connected_column_wins_but_acute_diagonal_does_not():
    # (0,1),(1,1),(2,1) are connected top-to-bottom -> Black wins.
    win = _play_all(3, False, [1, 8, 4, 6, 7])  # B(0,1) W(2,2) B(1,1) W(2,0) B(2,1)
    assert win.winner == BLACK
    assert _connects(win.board, 3, BLACK)

    # (0,0),(1,1),(2,2): (0,0)-(1,1) are NOT neighbours under NEIGHBOR_OFFSETS,
    # so this acute diagonal does not connect and the game is not over.
    loss = _play_all(3, False, [0, 2, 4, 6, 8])  # B(0,0) W(0,2) B(1,1) W(2,0) B(2,2)
    assert loss.winner == EMPTY
    assert not loss.is_terminal()
    assert not _connects(loss.board, 3, BLACK)
    # Make the neighbour fact explicit: the in-range neighbour cells of (0, 0)
    # under NEIGHBOR_OFFSETS do not include (1, 1).
    cell_nbrs = {
        (dr, dc)
        for dr, dc in NEIGHBOR_OFFSETS
        if 0 <= 0 + dr < 3 and 0 <= 0 + dc < 3
    }
    assert (1, 1) not in cell_nbrs
    assert (0, 1) in cell_nbrs and (1, 0) in cell_nbrs


def test_white_short_diagonal_wins():
    # (2,0),(1,1),(0,2) are connected (each step is a (-1,+1) offset) and span
    # column 0 to column 2 -> White wins.
    s = _play_all(3, False, [1, 6, 3, 4, 8, 2])  # B(0,1) W(2,0) B(1,0) W(1,1) B(2,2) W(0,2)
    assert s.winner == WHITE
    assert _connects(s.board, 3, WHITE)


# --- Acceptance 4: the piece-swap rule -----------------------------------------

def test_swap_after_one_move():
    s = HexState(3, swap_rule=True)
    s = s.play(2)  # Black plays (0,2)
    assert s.swap_available()
    la = s.legal_actions()
    assert la[-1] == swap_action(3) == 9  # SWAP is offered, last
    assert 9 in la

    t = s.play(9)  # White swaps
    assert t.board[0, 2] == EMPTY      # Black's stone removed
    assert t.board[2, 0] == WHITE      # White stone placed at (c, r)
    assert t.to_move == BLACK
    assert t.moves == [2, 9]
    assert not t.swap_available()
    assert 9 not in t.legal_actions()  # no longer legal


def test_swap_on_diagonal_keeps_cell_changes_colour():
    s = HexState(3, swap_rule=True).play(4)  # Black plays the centre (1,1)
    assert s.swap_available()
    t = s.play(9)
    assert t.board[1, 1] == WHITE  # same cell (r == c), colour flipped
    assert t.moves == [4, 9]
    assert t.to_move == BLACK


def test_swap_illegal_cases():
    # Rule off: never available, even after one move.
    off = HexState(3, swap_rule=False).play(0)
    assert not off.swap_available()
    assert 9 not in off.legal_actions()
    with pytest.raises(ValueError):
        off.play(9)

    # Move 1 (zero moves played): not available.
    start = HexState(3, swap_rule=True)
    assert not start.swap_available()
    assert 9 not in start.legal_actions()
    with pytest.raises(ValueError):
        start.play(9)

    # Move 3+ (two moves played): not available.
    third = HexState(3, swap_rule=True).play(0).play(1)
    assert not third.swap_available()
    assert 9 not in third.legal_actions()
    with pytest.raises(ValueError):
        third.play(9)


# --- Acceptance: play is non-mutating; from_moves == sequential play ------------

def test_play_does_not_mutate_and_from_moves_matches():
    seq = [0, 2, 3, 5, 6]
    base = HexState(3, False)
    snapshot_board = base.board.copy()
    snapshot_moves = list(base.moves)

    # Play one at a time, keeping every intermediate immutable.
    states = [base]
    for a in seq:
        states.append(states[-1].play(a))
    seq_result = states[-1]

    assert base.board.tolist() == snapshot_board.tolist()
    assert base.moves == snapshot_moves
    assert base.to_move == BLACK and base.winner == EMPTY

    fm = HexState.from_moves(3, False, seq)
    assert fm.board.tolist() == seq_result.board.tolist()
    assert fm.to_move == seq_result.to_move
    assert fm.moves == seq_result.moves
    assert fm.winner == seq_result.winner


# --- Acceptance 5: 200 random seeded games, sizes 2-9, both rule modes ---------

def test_random_games_end_with_one_connected_winner():
    rng = random.Random(20261210)
    seen = set()
    n_games = 200
    for _ in range(n_games):
        n = rng.randint(2, 9)
        swap_rule = rng.random() < 0.5
        seen.add((n, swap_rule))

        s = HexState(n, swap_rule)
        guard = 0
        limit = 4 * n * n + 10
        while not s.is_terminal():
            actions = s.legal_actions()
            assert actions, f"non-terminal state with no legal actions (n={n})"
            s = s.play(rng.choice(actions))
            guard += 1
            assert guard <= limit, "game did not terminate"

        # Exactly one winner: the game stopped on a definite colour, not EMPTY.
        assert s.winner in (BLACK, WHITE)
        # The winner really is connected (independent BFS).
        assert _connects(s.board, n, s.winner), f"winner not connected (n={n}, moves={s.moves})"
        # And the loser never got a connection (the game would have ended sooner).
        loser = -s.winner
        assert not _connects(s.board, n, loser)

    # Coverage: every size 2..9 in both rule modes actually occurred.
    assert seen == {(n, sr) for n in range(2, 10) for sr in (False, True)}
