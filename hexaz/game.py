"""Hex rules (SPEC §2.3). Python is the reference; the JS port mirrors this.

Board `board[r][c]`: r = row from the top, c = column from the left, np.int8
shape (n, n). Cell action a = r*n + c; SWAP = n*n (so policy/mask vectors have
length n*n + 1 with SWAP last). BLACK = 1 moves first and connects row 0 to row
n-1; WHITE = -1 connects column 0 to column n-1.

Canonical view (M2, what the net sees): for Black to move it is the real
board; for White to move it is the transpose with the colours' roles swapped,
so the side to move always connects top<->bottom. Cell actions map
(r, c) -> (c, r) for White and identically for Black; SWAP maps to itself.
Augmentation is the 180-degree rotation a -> n*n-1-a (SWAP unchanged), which
commutes with the transpose, so it can be applied directly to canonical data.
"""

from __future__ import annotations

import numpy as np

BLACK = 1
WHITE = -1
EMPTY = 0

# Offsets (dr, dc) in the fixed SPEC order. With these, (0, 0) and (n-1, n-1)
# are the acute corners: (0, 0)-(1, 1) and (n-2, n-2)-(n-1, n-1) are NOT
# neighbours (there is no (1, 1) offset), but (0, 1)-(1, 0) and friends are.
NEIGHBOR_OFFSETS = ((-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0))


def swap_action(n: int) -> int:
    """The action index of the SWAP move for board size n."""
    return n * n


def _check_action(n: int, a) -> int:
    """Validate an action index in [0, n*n] (SWAP included); returns it."""
    if isinstance(a, bool) or not isinstance(a, (int, np.integer)):
        raise ValueError(f"action must be an int, got {a!r}")
    a = int(a)
    if not (0 <= a <= n * n):
        raise ValueError(f"action out of range for n={n}: {a}")
    return a


def rot180_action(n: int, a) -> int:
    """180-degree rotation (r, c) -> (n-1-r, n-1-c), i.e. a -> n*n-1-a; SWAP fixed."""
    a = _check_action(n, a)
    if a == n * n:
        return a
    return n * n - 1 - a


def augment_rot180(planes, pi, mask):
    """Rotate one sample by 180 degrees; returns NEW arrays (inputs untouched).

    `planes` is [4, n, n] (every plane rotated), `pi` and `mask` are [n*n+1]
    (cell entries reversed, the trailing SWAP entry kept in place). Dtypes are
    preserved. Works on canonical data because the rotation commutes with the
    canonical transpose.
    """
    planes = np.asarray(planes)
    pi = np.asarray(pi)
    mask = np.asarray(mask)
    if planes.ndim != 3 or planes.shape[0] != 4 or planes.shape[1] != planes.shape[2]:
        raise ValueError(f"planes must have shape [4, n, n], got {planes.shape}")
    n = planes.shape[1]
    for name, vec in (("pi", pi), ("mask", mask)):
        if vec.shape != (n * n + 1,):
            raise ValueError(f"{name} must have shape [{n * n + 1}], got {vec.shape}")
    new_planes = planes[:, ::-1, ::-1].copy()
    new_pi = pi.copy()
    new_pi[: n * n] = pi[: n * n][::-1]
    new_mask = mask.copy()
    new_mask[: n * n] = mask[: n * n][::-1]
    return new_planes, new_pi, new_mask


def _has_won(board: np.ndarray, color: int) -> bool:
    """True iff `color`'s stones connect its two edges (SPEC §2.3).

    BFS/DFS over NEIGHBOR_OFFSETS from every stone on the colour's start edge
    (row 0 for Black, column 0 for White); won if any reachable stone touches
    the far edge (row n-1 for Black, column n-1 for White).
    """
    n = board.shape[0]
    if color == BLACK:
        seeds = [(0, c) for c in range(n) if board[0, c] == color]
        reached_far = lambda r, c: r == n - 1
    else:
        seeds = [(r, 0) for r in range(n) if board[r, 0] == color]
        reached_far = lambda r, c: c == n - 1
    seen = set()
    stack = []
    for rc in seeds:
        if rc not in seen:
            seen.add(rc)
            stack.append(rc)
            if reached_far(*rc):
                return True
    while stack:
        r, c = stack.pop()
        for dr, dc in NEIGHBOR_OFFSETS:
            rr, cc = r + dr, c + dc
            if not (0 <= rr < n and 0 <= cc < n):
                continue
            if (rr, cc) in seen or board[rr, cc] != color:
                continue
            seen.add((rr, cc))
            if reached_far(rr, cc):
                return True
            stack.append((rr, cc))
    return False


class HexState:
    """One position in a Hex game. Immutable under `play`: it returns a new state."""

    def __init__(self, n: int, swap_rule: bool = False):
        if isinstance(n, bool) or not isinstance(n, int) or not (2 <= n <= 13):
            raise ValueError(f"n must be an int in [2, 13], got {n!r}")
        self.n = n
        self.swap_rule = bool(swap_rule)
        self.board = np.zeros((n, n), dtype=np.int8)
        self.to_move = BLACK
        self.moves: list[int] = []
        self.winner = EMPTY  # 0 until someone wins

    def swap_available(self) -> bool:
        """Piece-swap is legal only with the rule on, after exactly one move."""
        return self.swap_rule and len(self.moves) == 1 and self.winner == EMPTY

    def legal_actions(self) -> list[int]:
        """Ascending empty-cell actions, plus SWAP last when available; [] if over."""
        if self.is_terminal():
            return []
        n = self.n
        actions = [a for a in range(n * n) if self.board[a // n, a % n] == EMPTY]
        if self.swap_available():
            actions.append(swap_action(n))
        return actions

    def play(self, a) -> "HexState":
        """Play action `a`; returns a new state, leaving this one unchanged.

        Raises ValueError for a finished game or an illegal action. A cell move
        places the mover's stone and checks only the mover for a win. SWAP
        removes Black's single stone at (r, c) and places a White stone at
        (c, r) (the same cell when r == c); Black is then to move.
        """
        if self.is_terminal():
            raise ValueError("game is over")
        if isinstance(a, bool) or not isinstance(a, int):
            raise ValueError(f"action must be an int, got {a!r}")
        n = self.n
        swap = swap_action(n)
        if a == swap:
            if not self.swap_available():
                raise ValueError("swap is not available")
            new = self.copy()
            r, c = divmod(self.moves[0], n)  # Black's single stone
            new.board[r, c] = EMPTY
            new.board[c, r] = WHITE
            new.moves.append(swap)
            new.to_move = BLACK
            # No win check: after a swap White has exactly one stone, which
            # cannot span column 0 to column n-1 for n >= 2.
            return new
        if not (0 <= a < n * n):
            raise ValueError(f"action out of range: {a!r}")
        if self.board[a // n, a % n] != EMPTY:
            raise ValueError(f"cell {a} is not empty")
        new = self.copy()
        mover = self.to_move
        new.board[a // n, a % n] = mover
        new.moves.append(a)
        if _has_won(new.board, mover):
            new.winner = mover
        new.to_move = -mover  # flipped even on the winning move: terminal_value
        # is -1.0 for the side to move, i.e. the loser (SPEC §2.3).
        return new

    def is_terminal(self) -> bool:
        return self.winner != EMPTY

    def terminal_value(self):
        """-1.0 when the game is over (side to move has lost), else None (§2.3)."""
        return -1.0 if self.is_terminal() else None

    def copy(self) -> "HexState":
        new = HexState(self.n, self.swap_rule)
        new.board = self.board.copy()
        new.to_move = self.to_move
        new.moves = list(self.moves)
        new.winner = self.winner
        return new

    @classmethod
    def from_moves(cls, n: int, swap_rule: bool, moves) -> "HexState":
        """Replay `moves` from the empty board (each must be legal)."""
        state = cls(n, swap_rule)
        for a in moves:
            state = state.play(a)
        return state

    def to_text(self) -> str:
        """One line per row, row r indented by r spaces; cells '.', 'B', 'W'."""
        glyph = {EMPTY: ".", BLACK: "B", WHITE: "W"}
        lines = []
        for r in range(self.n):
            row = " ".join(glyph[int(self.board[r, c])] for c in range(self.n))
            lines.append(" " * r + row)
        return "\n".join(lines)

    # --- Canonical view (M2, SPEC §2.3) --------------------------------------

    def to_canonical_action(self, a) -> int:
        """Real action -> canonical: (r, c) -> (c, r) for White, identity for Black."""
        a = _check_action(self.n, a)
        n = self.n
        if a == n * n or self.to_move == BLACK:
            return a
        r, c = divmod(a, n)
        return c * n + r

    def from_canonical_action(self, a) -> int:
        """Canonical action -> real. The transpose is its own inverse."""
        return self.to_canonical_action(a)

    def encode(self) -> np.ndarray:
        """float32 [4, n, n]: own stones, opponent stones (both canonical),
        all-ones if the swap rule is on, all-ones if swap is available now."""
        n = self.n
        me = self.to_move
        own = self.board == me
        opp = self.board == -me
        if me == WHITE:
            own = own.T
            opp = opp.T
        planes = np.zeros((4, n, n), dtype=np.float32)
        planes[0] = own
        planes[1] = opp
        if self.swap_rule:
            planes[2] = 1.0
        if self.swap_available():
            planes[3] = 1.0
        return planes

    def legal_mask(self) -> np.ndarray:
        """uint8 [n*n+1] in canonical order: empty cells, plus SWAP iff
        available. All zeros when the game is over."""
        n = self.n
        mask = np.zeros(n * n + 1, dtype=np.uint8)
        if self.is_terminal():
            return mask
        empty = self.board == EMPTY
        if self.to_move == WHITE:
            empty = empty.T
        mask[: n * n] = empty.reshape(n * n)
        if self.swap_available():
            mask[n * n] = 1
        return mask

    def decode_policy(self, canonical_vec) -> np.ndarray:
        """Canonical [n*n+1] vector -> real order, as a NEW array of the same
        dtype: real[a] = canonical[to_canonical_action(a)]."""
        vec = np.asarray(canonical_vec)
        n = self.n
        if vec.shape != (n * n + 1,):
            raise ValueError(f"policy must have shape [{n * n + 1}], got {vec.shape}")
        real = vec.copy()
        if self.to_move == WHITE:
            real[: n * n] = vec[: n * n].reshape(n, n).T.reshape(n * n)
        return real
