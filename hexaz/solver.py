"""Exact solver for small boards (n <= 4), used as ground truth (SPEC M3).

`solve(state)` answers whether the side to move wins with perfect play, by
exhaustive negamax over `HexState.legal_actions()`, stopping at the first
winning move. Every distinct position is searched once per process: results
are memoised in the module-level `_MEMO` dict keyed by
`(n, swap_rule, board.tobytes(), to_move, swap_available)`. A terminal state
returns `False`: under the SPEC §2.3 convention the side to move at a
terminal state is the loser (`terminal_value() == -1.0`).

`winning_moves(state)` returns every legal action after which the mover
still wins (or wins immediately), ascending; SWAP sorts last because its
index n*n is the largest. Boards with n > 4 raise ValueError.
"""

from __future__ import annotations

_MAX_N = 4  # exact solving is only defined for boards up to 4x4 here

_MEMO: dict = {}


def _key(state):
    """Memo key fixed by the M3 spec: everything that decides the outcome."""
    return (
        state.n,
        state.swap_rule,
        state.board.tobytes(),
        state.to_move,
        state.swap_available(),
    )


def _search(state) -> bool:
    """Negamax body; `solve` wraps it with the size guard."""
    key = _key(state)
    cached = _MEMO.get(key)
    if cached is not None:
        return cached
    result = False
    for a in state.legal_actions():
        child = state.play(a)
        if child.is_terminal():
            result = True  # this move won for the side to move
            break
        if not _search(child):
            result = True  # the opponent (now to move) loses with perfect play
            break
    _MEMO[key] = result
    return result


def solve(state) -> bool:
    """True iff `state.to_move` wins with perfect play, else False.

    Terminal states are False (the side to move has lost). Raises ValueError
    when `state.n > 4`. Results are memoised in `hexaz.solver._MEMO`.
    """
    if state.n > _MAX_N:
        raise ValueError(f"solver supports n <= {_MAX_N}, got n={state.n}")
    return _search(state)


def winning_moves(state) -> list[int]:
    """Every legal action that wins (immediately or later), ascending.

    An action qualifies when `state.play(a)` is terminal or the resulting
    position loses for the opponent, i.e. `not solve(state.play(a))`. SWAP,
    when available, is tested like any other action and sorts last. Terminal
    states have no legal moves and give []. Raises ValueError when
    `state.n > 4`.
    """
    if state.n > _MAX_N:
        raise ValueError(f"solver supports n <= {_MAX_N}, got n={state.n}")
    out = []
    for a in state.legal_actions():
        child = state.play(a)
        if child.is_terminal() or not solve(child):
            out.append(a)
    return out