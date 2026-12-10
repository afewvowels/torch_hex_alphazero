"""M2 acceptance checks: canonical encoding and augmentation (SPEC §2.3 / M2).

Black-box against the public API in hexaz.game. The canonical-connectivity
check uses its own BFS (not game.py's) over the SPEC neighbour offsets.
"""

import random

import numpy as np
import pytest

from hexaz.game import (
    BLACK,
    EMPTY,
    WHITE,
    HexState,
    augment_rot180,
    rot180_action,
    swap_action,
)

_OFFSETS = [(-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0)]


def _top_bottom(plane):
    """Own BFS: do the 1-cells of `plane` connect row 0 to row n-1?"""
    n = plane.shape[0]
    seeds = [(0, c) for c in range(n) if plane[0, c] == 1]
    seen = set(seeds)
    stack = list(seeds)
    while stack:
        r, c = stack.pop()
        if r == n - 1:
            return True
        for dr, dc in _OFFSETS:
            rr, cc = r + dr, c + dc
            if 0 <= rr < n and 0 <= cc < n and (rr, cc) not in seen and plane[rr, cc] == 1:
                seen.add((rr, cc))
                stack.append((rr, cc))
    return False


def _random_game(rng, n, swap_rule, force_swap=False):
    """Play random legal moves to the end; optionally force SWAP on ply 2.
    Returns (terminal state, every state from the empty board on)."""
    s = HexState(n, swap_rule)
    states = [s]
    while not s.is_terminal():
        if force_swap and s.swap_available():
            a = swap_action(n)
        else:
            a = rng.choice(s.legal_actions())
        s = s.play(a)
        states.append(s)
    return s, states


def _sample_states(seed=7, count=30):
    """Non-terminal and terminal states over sizes 2-7, both modes, swaps included."""
    rng = random.Random(seed)
    out = []
    for i in range(count):
        n = rng.randint(2, 7)
        swap_rule = i % 2 == 1
        _, states = _random_game(rng, n, swap_rule, force_swap=swap_rule and i % 4 == 1)
        out.extend(states)
    return out


# --- Acceptance 1: planes 0/1 for each side to move ---------------------------

def test_encode_planes_match_board_for_both_colours():
    seen_colours = set()
    for s in _sample_states():
        planes = s.encode()
        n = s.n
        assert planes.dtype == np.float32
        assert planes.shape == (4, n, n)
        black = (s.board == BLACK).astype(np.float32)
        white = (s.board == WHITE).astype(np.float32)
        if s.to_move == BLACK:
            assert np.array_equal(planes[0], black)
            assert np.array_equal(planes[1], white)
        else:
            assert np.array_equal(planes[0], white.T)
            assert np.array_equal(planes[1], black.T)
        seen_colours.add(s.to_move)
    assert seen_colours == {BLACK, WHITE}


def test_encode_handmade_white_to_move():
    # 3x3: Black (0,1), White to move. Canonical: Black's stone at (1,0), on plane 1.
    s = HexState(3).play(1)
    assert s.to_move == WHITE
    planes = s.encode()
    expected_opp = np.zeros((3, 3), dtype=np.float32)
    expected_opp[1, 0] = 1
    assert np.array_equal(planes[0], np.zeros((3, 3), dtype=np.float32))
    assert np.array_equal(planes[1], expected_opp)


# --- Acceptance 2: in canonical view the winner connects top<->bottom ---------

def test_terminal_winner_connects_top_bottom_in_canonical_view():
    rng = random.Random(2026)
    covered = set()
    swaps = 0
    games = 0
    while games < 50:
        n = 3 + games % 5  # sizes 3..7
        swap_rule = (games // 5) % 2 == 1
        force_swap = swap_rule and games % 3 == 0
        s, states = _random_game(rng, n, swap_rule, force_swap=force_swap)
        assert s.is_terminal()
        if swap_action(n) in s.moves:
            swaps += 1
        # The side to move is the loser; the winner's stones are plane 1.
        assert s.to_move == -s.winner
        planes = s.encode()
        # SPEC §2.3: the canonical view is the SIDE TO MOVE's frame (it connects
        # top<->bottom). At a terminal state that is the loser, so in this frame
        # the winner (plane 1) connects left<->right, i.e. top<->bottom of the
        # transpose; the loser (plane 0) does not connect top<->bottom.
        assert _top_bottom(planes[1].T), f"n={n} moves={s.moves}"
        assert not _top_bottom(planes[0]), f"n={n} moves={s.moves}"
        # In the winner's own canonical view (the position before the winning
        # move, winner to move), playing the winning move at its canonical
        # cell completes a top<->bottom chain on plane 0.
        prev = states[-2]
        assert prev.to_move == s.winner
        own = prev.encode()[0].copy()
        ca = prev.to_canonical_action(s.moves[-1])
        own[ca // n, ca % n] = 1
        assert _top_bottom(own), f"n={n} moves={s.moves}"
        # Both frames show the same winning stones (they differ by a transpose).
        assert np.array_equal(own, planes[1].T)
        covered.add((n, swap_rule, s.winner))
        games += 1
    assert swaps >= 5
    # Both winners occur in both rule modes.
    assert {w for (_, _, w) in covered} == {BLACK, WHITE}
    assert {sr for (_, sr, _) in covered} == {False, True}
    assert {n for (n, _, _) in covered} == {3, 4, 5, 6, 7}


# --- Acceptance 3: planes 2/3 in the four rule cases ---------------------------

@pytest.mark.parametrize(
    "swap_rule, moves, p2, p3",
    [
        (False, [2], 0.0, 0.0),        # rule off (even after one move)
        (True, [], 1.0, 0.0),          # rule on, move 0
        (True, [2], 1.0, 1.0),         # rule on, move 1: swap available
        (True, [2, 9], 1.0, 0.0),      # rule on, after the swap
    ],
)
def test_rule_planes(swap_rule, moves, p2, p3):
    s = HexState.from_moves(3, swap_rule, moves)
    planes = s.encode()
    assert np.all(planes[2] == p2)
    assert np.all(planes[3] == p3)


def test_rule_off_move_zero_planes_are_zero():
    planes = HexState(4, False).encode()
    assert not planes.any()


# --- Acceptance 4: legal mask and action maps ---------------------------------

def test_legal_mask_matches_legal_actions():
    seen = set()
    for s in _sample_states(seed=11):
        n = s.n
        mask = s.legal_mask()
        assert mask.shape == (n * n + 1,)
        if s.is_terminal():
            assert not mask.any()
            continue
        legal = set(s.legal_actions())
        expected = np.zeros(n * n + 1, dtype=np.uint8)
        for a in legal:
            expected[s.to_canonical_action(a)] = 1
        assert np.array_equal(mask, expected)
        # Exactly the legal actions: nothing else set.
        assert int(mask.sum()) == len(legal)
        assert bool(mask[n * n]) == (swap_action(n) in legal)
        seen.add((s.to_move, s.swap_available()))
    assert (WHITE, True) in seen and (BLACK, False) in seen and (WHITE, False) in seen


@pytest.mark.parametrize("n", [2, 3, 5, 7])
def test_action_maps_are_inverses_for_both_colours(n):
    black_state = HexState(n)                 # Black to move
    white_state = HexState(n).play(0)         # White to move
    assert black_state.to_move == BLACK and white_state.to_move == WHITE
    for s in (black_state, white_state):
        images = set()
        for a in range(n * n + 1):
            ca = s.to_canonical_action(a)
            assert s.from_canonical_action(ca) == a
            assert s.to_canonical_action(s.from_canonical_action(a)) == a
            images.add(ca)
        assert images == set(range(n * n + 1))  # a permutation
        assert s.to_canonical_action(swap_action(n)) == swap_action(n)
        assert s.from_canonical_action(swap_action(n)) == swap_action(n)
    for a in range(n * n):
        r, c = divmod(a, n)
        assert black_state.to_canonical_action(a) == a
        assert white_state.to_canonical_action(a) == c * n + r


# --- Acceptance 5: decode_policy of a one-hot ----------------------------------

@pytest.mark.parametrize("moves", [[], [1], [1, 5], [7]])
def test_decode_policy_one_hot(moves):
    n = 4
    s = HexState.from_moves(n, True, moves)
    for a in range(n * n + 1):
        canon = np.zeros(n * n + 1, dtype=np.float32)
        canon[s.to_canonical_action(a)] = 1.0
        real = s.decode_policy(canon)
        expected = np.zeros(n * n + 1, dtype=np.float32)
        expected[a] = 1.0
        assert np.array_equal(real, expected), (moves, a)


def test_decode_policy_inverts_legal_mask():
    # Decoding the canonical legal mask gives the real-order legal set.
    for s in _sample_states(seed=5, count=10):
        if s.is_terminal():
            continue
        real = s.decode_policy(s.legal_mask())
        assert set(np.nonzero(real)[0].tolist()) == set(s.legal_actions())


# --- Acceptance 6: rot180 augmentation -----------------------------------------

def _sample_of(s):
    # A non-symmetric policy, so a missed or wrong reversal shows up.
    pi = (np.arange(s.n * s.n + 1, dtype=np.float32) + len(s.moves)) / 7.0
    return s.encode(), pi, s.legal_mask()


def test_augment_twice_is_identity_and_keeps_swap():
    for s in _sample_states(seed=3, count=12):
        planes, pi, mask = _sample_of(s)
        n = s.n
        p1, q1, m1 = augment_rot180(planes, pi, mask)
        # New arrays, inputs untouched.
        assert p1 is not planes and q1 is not pi and m1 is not mask
        assert np.array_equal(planes, s.encode())
        assert q1[n * n] == pi[n * n]
        assert m1[n * n] == mask[n * n]
        p2, q2, m2 = augment_rot180(p1, q1, m1)
        assert np.array_equal(p2, planes)
        assert np.array_equal(q2, pi)
        assert np.array_equal(m2, mask)
        assert p1.dtype == planes.dtype and q1.dtype == pi.dtype and m1.dtype == mask.dtype


def test_rot180_action():
    for n in (2, 3, 7):
        for a in range(n * n):
            r, c = divmod(a, n)
            assert rot180_action(n, a) == (n - 1 - r) * n + (n - 1 - c)
            assert rot180_action(n, rot180_action(n, a)) == a
        assert rot180_action(n, swap_action(n)) == swap_action(n)


def test_augment_agrees_with_encoding_rotated_game():
    rng = random.Random(99)
    checked = 0
    for i in range(40):
        n = rng.randint(2, 7)
        swap_rule = i % 2 == 0
        s = HexState(n, swap_rule)
        rs = HexState(n, swap_rule)
        while not s.is_terminal():
            legal = [a for a in s.legal_actions() if a != swap_action(n)]  # no swap here
            a = rng.choice(legal)
            # Compare the sample of this position (with a fake policy that is
            # one-hot at the chosen move) against the rotated game's sample.
            pi = np.zeros(n * n + 1, dtype=np.float32)
            pi[s.to_canonical_action(a)] = 1.0
            planes, pi_r, mask = augment_rot180(s.encode(), pi, s.legal_mask())
            assert np.array_equal(planes, rs.encode())
            assert np.array_equal(mask, rs.legal_mask())
            ra = rot180_action(n, a)
            expected_pi = np.zeros(n * n + 1, dtype=np.float32)
            expected_pi[rs.to_canonical_action(ra)] = 1.0
            assert np.array_equal(pi_r, expected_pi)
            s = s.play(a)
            rs = rs.play(ra)
            checked += 1
        assert rs.is_terminal() and rs.winner == s.winner
        assert np.array_equal(augment_rot180(s.encode(), np.zeros(n * n + 1), s.legal_mask())[0],
                              rs.encode())
    assert checked > 100


def test_augment_off_diagonal_swap_hand_computed():
    # 3x3, swap rule on. Black opens at (0,1) (a=1); White swaps -> White stone at
    # (1,0), Black to move. Black to move => canonical view is the real board.
    s = HexState.from_moves(3, True, [1, 9])
    assert s.to_move == BLACK
    assert s.board.tolist() == [[EMPTY, EMPTY, EMPTY], [WHITE, EMPTY, EMPTY], [EMPTY, EMPTY, EMPTY]]
    planes = s.encode()
    mask = s.legal_mask()
    expected = np.zeros((4, 3, 3), dtype=np.float32)
    expected[1, 1, 0] = 1.0     # opponent (White) at (1,0)
    expected[2] = 1.0           # rule on; plane 3 = 0 (swap no longer available)
    assert np.array_equal(planes, expected)
    assert mask.tolist() == [1, 1, 1, 0, 1, 1, 1, 1, 1, 0]

    pi = np.arange(10, dtype=np.float32)
    rp, rpi, rmask = augment_rot180(planes, pi, mask)
    # Rotated by hand: (1,0) -> (1,2).
    expected_rot = np.zeros((4, 3, 3), dtype=np.float32)
    expected_rot[1, 1, 2] = 1.0
    expected_rot[2] = 1.0
    assert np.array_equal(rp, expected_rot)
    assert rmask.tolist() == [1, 1, 1, 1, 1, 0, 1, 1, 1, 0]
    assert rpi.tolist() == [8, 7, 6, 5, 4, 3, 2, 1, 0, 9]

    # The same position, one ply later (White to move, transposed view):
    # Black plays (2,2) -> White to move; check the rotated sample by hand too.
    t = s.play(8)
    assert t.to_move == WHITE
    tp = t.encode()
    exp_t = np.zeros((4, 3, 3), dtype=np.float32)
    exp_t[0, 0, 1] = 1.0        # own (White) stone (1,0) transposed -> (0,1)
    exp_t[1, 2, 2] = 1.0        # opponent (Black) (2,2) transposed -> (2,2)
    exp_t[2] = 1.0
    assert np.array_equal(tp, exp_t)
    rtp, _, rtm = augment_rot180(tp, np.zeros(10, dtype=np.float32), t.legal_mask())
    exp_rt = np.zeros((4, 3, 3), dtype=np.float32)
    exp_rt[0, 2, 1] = 1.0       # (0,1) -> (2,1)
    exp_rt[1, 0, 0] = 1.0       # (2,2) -> (0,0)
    exp_rt[2] = 1.0
    assert np.array_equal(rtp, exp_rt)
    assert rtm.tolist() == [0, 1, 1, 1, 1, 1, 1, 0, 1, 0]
