"""Unit tests for hexaz.game (Hex rules, SPEC §2.3 / M1).

The milestone acceptance checks live in tests/milestones/test_M1.py; this file
covers the API surface around them.
"""

import numpy as np
import pytest

from hexaz.game import (
    BLACK,
    EMPTY,
    NEIGHBOR_OFFSETS,
    WHITE,
    HexState,
    augment_rot180,
    rot180_action,
    swap_action,
)


def test_constants():
    assert (BLACK, WHITE, EMPTY) == (1, -1, 0)
    # Fixed order from SPEC §2.2/§2.3 — JS must mirror it exactly.
    assert NEIGHBOR_OFFSETS == ((-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0))


@pytest.mark.parametrize("n", range(2, 14))
def test_swap_action(n):
    assert swap_action(n) == n * n


@pytest.mark.parametrize("bad", [1, 0, -3, 14, 100, True, False, 2.5, 3.0, "3", None])
def test_init_rejects_bad_n(bad):
    with pytest.raises(ValueError):
        HexState(bad)


@pytest.mark.parametrize("n", [2, 7, 13])
def test_init_fields(n):
    s = HexState(n)
    assert s.n == n
    assert s.swap_rule is False
    assert isinstance(s.board, np.ndarray)
    assert s.board.shape == (n, n)
    assert s.board.dtype == np.int8
    assert not s.board.any()
    assert s.to_move == BLACK
    assert s.moves == []
    assert s.winner == EMPTY
    assert not s.is_terminal()
    assert s.terminal_value() is None
    assert s.swap_available() is False
    assert s.legal_actions() == list(range(n * n))


def test_to_move_and_moves_grow():
    s = HexState(3)
    s1 = s.play(4)
    assert s1.to_move == WHITE
    assert s1.moves == [4]
    assert s1.board[1, 1] == BLACK
    s2 = s1.play(0)
    assert s2.to_move == BLACK
    assert s2.moves == [4, 0]
    assert s2.board[0, 0] == WHITE


def test_play_does_not_mutate_original():
    s = HexState(3)
    snap_board = s.board.copy()
    s1 = s.play(4)
    s2 = s1.play(0)
    s3 = s2.play(8)
    assert s is not s1 and s1 is not s2 and s2 is not s3
    # The original and every intermediate state are untouched.
    assert s.board.tolist() == snap_board.tolist()
    assert s.moves == [] and s.to_move == BLACK and s.winner == EMPTY
    assert s1.moves == [4] and s1.to_move == WHITE
    assert s2.moves == [4, 0] and s2.to_move == BLACK
    # Mutating a returned state's board cannot reach any other state.
    s3.board[0, 0] = 99
    assert s.board[0, 0] == EMPTY
    assert s1.board[0, 0] == EMPTY
    assert s2.board[0, 0] == WHITE


@pytest.mark.parametrize("a", [-1, 9, 10, 100])
def test_play_rejects_out_of_range(a):
    with pytest.raises(ValueError):
        HexState(3).play(a)


@pytest.mark.parametrize("a", [1.0, "2", True, None, np.int64(2)])
def test_play_rejects_non_int(a):
    with pytest.raises(ValueError):
        HexState(3).play(a)


def test_play_rejects_occupied_cell():
    s = HexState(3).play(4)
    with pytest.raises(ValueError):
        s.play(4)


def test_legal_actions_ascending_with_swap_last():
    s = HexState(4, swap_rule=True)
    s = s.play(5)  # Black
    la = s.legal_actions()
    assert la[-1] == swap_action(4)  # SWAP available for White now
    cells = la[:-1]
    assert cells == sorted(cells)
    assert len(cells) == 4 * 4 - 1
    s = s.play(swap_action(4))  # White swaps
    la = s.legal_actions()
    assert swap_action(4) not in la  # no longer available
    assert la == sorted(la)
    # The swap moved the single stone, so exactly one cell is occupied again.
    assert len(la) == 4 * 4 - 1


def test_copy_is_independent():
    s = HexState.from_moves(3, True, [0, 5])
    c = s.copy()
    assert c.n == s.n and c.swap_rule == s.swap_rule
    assert c.board.tolist() == s.board.tolist()
    assert c.to_move == s.to_move and c.moves == s.moves and c.winner == s.winner
    c.board[0, 0] = WHITE
    c.moves.append(1)
    assert s.board[0, 0] == BLACK
    assert s.moves == [0, 5]


def test_from_moves_equals_sequential_play():
    seq = [0, 3, 1, 4, 8]
    step = HexState(3)
    finals = [step]
    for a in seq:
        step = step.play(a)
        finals.append(step)
    fm = HexState.from_moves(3, False, seq)
    assert fm.board.tolist() == finals[-1].board.tolist()
    assert fm.to_move == finals[-1].to_move
    assert fm.moves == seq
    assert fm.winner == finals[-1].winner
    # Earlier snapshots stay frozen while later states are built.
    assert finals[0].moves == [] and not finals[0].board.any()
    assert finals[2].moves == [0, 3]


def test_from_moves_with_swap():
    fm = HexState.from_moves(3, True, [2, 9])
    assert fm.moves == [2, 9]
    assert fm.board[0, 2] == EMPTY
    assert fm.board[2, 0] == WHITE
    assert fm.to_move == BLACK


def test_from_moves_rejects_illegal_sequence():
    with pytest.raises(ValueError):
        HexState.from_moves(3, False, [0, 0])  # cell already taken
    with pytest.raises(ValueError):
        HexState.from_moves(3, False, [9])  # swap without the rule
    with pytest.raises(ValueError):
        HexState.from_moves(3, True, [9])  # swap before any move


def test_to_text_format():
    s = HexState.from_moves(2, False, [0, 3])
    # Row 0: "B ." ; row 1 indented by one space: " . W"
    assert s.to_text() == "B .\n . W"
    empty3 = HexState(3)
    assert empty3.to_text() == ". . .\n . . .\n  . . ."
    s3 = HexState(3)
    s3.board[2, 2] = WHITE  # formatting probe: row 2 carries a W, indented 2
    assert s3.to_text() == ". . .\n . . .\n  . . W"


def test_terminal_value_only_when_over():
    # B(0,0) W(2,2) B(1,0) W(0,2): Black holds two cells of column 0, White far away.
    s = HexState.from_moves(3, False, [0, 8, 3, 2])
    assert s.to_move == BLACK
    assert s.terminal_value() is None
    # Black completes column 0 on the next move.
    w = s.play(6)
    assert w.winner == BLACK
    assert w.terminal_value() == -1.0
    assert w.is_terminal()
    assert w.legal_actions() == []
    with pytest.raises(ValueError):
        w.play(6)
    with pytest.raises(ValueError):
        w.play(8)
    with pytest.raises(ValueError):
        w.play(swap_action(3))


# --- M2 API surface: canonical view and augmentation -------------------------

def test_canonical_action_rejects_bad_actions():
    s = HexState(3)
    for bad in (-1, 10, True, 1.0, "1", None):
        with pytest.raises(ValueError):
            s.to_canonical_action(bad)
        with pytest.raises(ValueError):
            s.from_canonical_action(bad)
    with pytest.raises(ValueError):
        rot180_action(3, 10)
    with pytest.raises(ValueError):
        rot180_action(3, -1)


def test_encode_and_mask_dtypes_and_fresh_arrays():
    s = HexState(4, True).play(5)
    p = s.encode()
    m = s.legal_mask()
    assert p.dtype == np.float32 and p.shape == (4, 4, 4)
    assert m.dtype == np.uint8 and m.shape == (17,)
    # Callers may mutate the results without touching the state.
    p[:] = 7
    m[:] = 0
    assert s.encode()[0].sum() == 0 and s.encode()[1].sum() == 1
    assert s.legal_mask().sum() == 16  # 15 empty cells + SWAP
    board_before = s.board.copy()
    s.encode()
    s.legal_mask()
    assert np.array_equal(s.board, board_before)


def test_decode_policy_shape_dtype_and_no_aliasing():
    s = HexState(3).play(1)  # White to move
    canon = np.arange(10, dtype=np.float64)
    real = s.decode_policy(canon)
    assert real.dtype == np.float64 and real.shape == (10,)
    assert real is not canon
    assert canon.tolist() == list(range(10))
    # real[a] = canon[(c, r)]: real (0,1)=a1 <- canon (1,0)=3, real (1,2)=a5 <- canon 7.
    assert real.tolist() == [0, 3, 6, 1, 4, 7, 2, 5, 8, 9]
    with pytest.raises(ValueError):
        s.decode_policy(np.zeros(9))


def test_augment_rejects_bad_shapes_and_leaves_inputs():
    planes = np.zeros((4, 3, 3), dtype=np.float32)
    planes[0, 0, 0] = 1
    pi = np.arange(10, dtype=np.float32)
    mask = np.ones(10, dtype=np.uint8)
    rp, rpi, rm = augment_rot180(planes, pi, mask)
    assert rp[0, 2, 2] == 1 and planes[0, 0, 0] == 1 and planes[0, 2, 2] == 0
    assert pi.tolist() == list(range(10))
    with pytest.raises(ValueError):
        augment_rot180(np.zeros((3, 3, 3)), pi, mask)
    with pytest.raises(ValueError):
        augment_rot180(planes, np.zeros(9), mask)
    with pytest.raises(ValueError):
        augment_rot180(planes, pi, np.zeros(11))
