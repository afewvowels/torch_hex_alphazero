"""Hex rules (SPEC §2.3). Python is the reference; the JS port mirrors this.

Board `board[r][c]`: r = row from the top, c = column from the left, np.int8
shape (n, n). Cell action a = r*n + c; SWAP = n*n (so policy/mask vectors have
length n*n + 1 with SWAP last). BLACK = 1 moves first and connects row 0 to row
n-1; WHITE = -1 connects column 0 to column n-1. Encoding and the canonical
views come in M2; this file holds the rules only.
"""

from __future__ import annotations

import numpy as np

BLACK = 1
WHITE = -1
EMPTY = 0

# Offsets (dr, dc) in the fixed SPEC order. With these, (0, 0) and (n-1, n-1)
# are the acute corners: (0, 0)-(1, 1) and (n-1, n-2)-(n-2, n-1) are NOT
# neighbours (there is no (1, 1) offset), but (0, 1)-(1, 0) and friends are.
NEIGHBOR_OFFSETS = ((-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0))


def swap_action(n: int) -> int:
    """The action index of the SWAP move for board size n."""
    return n * n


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
