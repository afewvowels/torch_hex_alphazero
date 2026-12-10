"""Fixture-contract tests beyond the milestone checks (REVIEW R40/R41).

R40 found that every live White-to-move encode fixture opened on the main
diagonal (centre stone), which is symmetric under transpose: a JS port that
forgot the White transpose in `legal_mask`/`encode` would still match every
fixture byte. The fixtures now open off-diagonal (`white_to_move_3_off`
[2], `white_to_move_7_on` [23]). These tests pin that property so a future
switch back to a diagonal opening fails here, and they hand-derive the
canonical planes for the 3x3 case so the plane side of the contract is
checked against hand computation, not just against the reference again.

The milestone-test half of R41 (the same assertion inside
tests/milestones/test_M4a.py) is deferred to M5 — see PROMISES.md.
"""

import json
from pathlib import Path

import numpy as np

from hexaz.game import BLACK, WHITE

REPO = Path(__file__).resolve().parents[1]
ENCODE_JSON = REPO / "tests" / "fixtures" / "encode.json"


def _entries():
    return json.loads(ENCODE_JSON.read_text(encoding="utf-8"))


def _live_white(entries):
    """White-to-move entries whose cell mask is not the terminal all-zero one."""
    return [
        e
        for e in entries
        if e["to_move"] == int(WHITE) and any(e["legal_mask"][: e["n"] * e["n"]])
    ]


def test_a_live_white_fixture_is_asymmetric_under_transpose():
    """R40: at least one live White-to-move entry whose canonical cell mask
    differs from its own transpose — i.e. the position is NOT symmetric, so
    a port that skipped the White transpose cannot match it."""
    entries = _entries()
    live = _live_white(entries)
    assert live, "no live White-to-move encode entry at all"
    asymmetric = []
    for e in live:
        n = e["n"]
        m = np.array(e["legal_mask"][: n * n], dtype=np.int8).reshape(n, n)
        if not np.array_equal(m, m.T):
            asymmetric.append(e["name"])
    assert asymmetric, "every live White-to-move mask is transpose-symmetric (R40)"
    # The two off-diagonal openings added for R40 must be among them, so the
    # coverage cannot silently regress to centre stones.
    for name in ("white_to_move_3_off", "white_to_move_7_on"):
        assert name in asymmetric, f"{name} regressed to a symmetric opening"


def test_white_3_off_canonical_planes_hand_computed():
    """R40 (planes side), hand-derived: black_wins position reversed.

    `white_to_move_3_off` is 3x3, rule off, moves [2]: Black's only stone is
    at real (0, 2), White to move. Canonical view transposes for White and
    swaps roles: plane 0 = White stones (none, so all zeros), plane 1 =
    Black stones transposed -> a single 1.0 at canonical (2, 0) and 0.0 at
    real (0, 2). A port that stored real-order planes would put the stone at
    (0, 2) and fail this.
    """
    by_name = {e["name"]: e for e in _entries()}
    e = by_name["white_to_move_3_off"]
    assert (e["n"], e["swap_rule"], e["moves"]) == (3, False, [2])
    planes = np.array(e["planes"], dtype=np.float32).reshape(4, 3, 3)
    assert np.array_equal(planes[0], np.zeros((3, 3), dtype=np.float32))
    assert planes[1, 2, 0] == 1.0
    assert planes[1, 0, 2] == 0.0
    assert np.array_equal(planes[2], np.zeros((3, 3), dtype=np.float32))  # rule off
    assert np.array_equal(planes[3], np.zeros((3, 3), dtype=np.float32))  # no swap
    # The mask agrees with the planes: the only occupied canonical cell is
    # (2, 0), everything else is legal. (Rule off: no SWAP entry, mask[9] = 0.)
    mask = np.array(e["legal_mask"][: 3 * 3], dtype=np.int8).reshape(3, 3)
    assert mask[2, 0] == 0
    assert mask.sum() == 8
    assert e["legal_mask"][9] == 0


def test_white_7_on_offers_swap_and_is_asymmetric():
    """R40 (rule-on side): after Black's off-diagonal opening 23 = (3, 2) on
    7x7 with the rule on, White is to move with the swap offered, and the
    canonical mask is asymmetric."""
    by_name = {e["name"]: e for e in _entries()}
    e = by_name["white_to_move_7_on"]
    assert (e["n"], e["swap_rule"], e["moves"]) == (7, True, [23])
    assert e["to_move"] == int(WHITE)
    n = e["n"]
    assert e["legal_mask"][-1] == 1  # SWAP offered after exactly one move
    m = np.array(e["legal_mask"][: n * n], dtype=np.int8).reshape(n, n)
    assert not np.array_equal(m, m.T)
    # Real stone (3, 2) -> canonical (2, 3) is the only occupied cell.
    assert m[2, 3] == 0
    assert m[3, 2] == 1


def test_all_white_entries_replay_and_match_reference_shape():
    """Every White-to-move entry replays legally through HexState (guards the
    fixture file against hand edits). Note the finished game is one of them:
    play flips to_move even on the winning move, so a terminal state's side
    to move is the loser and its mask is all zeros (§2.3 Values)."""
    from hexaz.game import HexState

    for e in _entries():
        if e["to_move"] != int(WHITE):
            continue
        state = HexState.from_moves(e["n"], e["swap_rule"], e["moves"])
        assert state.to_move == WHITE, e["name"]
        zero_mask = e["legal_mask"] == [0] * (e["n"] * e["n"] + 1)
        assert state.is_terminal() == zero_mask, e["name"]
        assert len(e["legal_mask"]) == e["n"] * e["n"] + 1
        assert len(e["planes"]) == 4 * e["n"] * e["n"]