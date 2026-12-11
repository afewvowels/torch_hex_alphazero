"""Unit tests for hexaz.mcts beyond the M5 milestone checks (expected values
are hand-derived, not taken from the implementation)."""

import numpy as np
import pytest

from hexaz.game import HexState
from hexaz.mcts import MCTS, StubEvaluator, UniformEvaluator, select_action


def test_forced_last_cell_every_sim_is_terminal_any_batch():
    # 2x2, Black (0,0),(0,1), White (1,0): White's only move (1,1) wins.
    state = HexState.from_moves(2, False, [0, 2, 1])
    assert state.legal_actions() == [3]
    for lb in (1, 3, 8):
        res = MCTS(StubEvaluator(), leaf_batch=lb).search(state, 64)
        assert res.visits.tolist() == [0.0, 0.0, 0.0, 64.0, 0.0]
        assert res.q == 1.0


def test_sims_below_leaf_batch_and_zero_sims():
    state = HexState(3, False)
    res = MCTS(UniformEvaluator(), leaf_batch=8).search(state, 3)
    assert res.visits.sum() == 3
    res0 = MCTS(UniformEvaluator()).search(state, 0)
    assert res0.visits.sum() == 0 and res0.q == 0.0


def test_empty_2x2_eight_sims_hand_trace():
    # Hand trace (STATUS.md, M5): passes two exact PUCT ties at node [2].
    res = MCTS(StubEvaluator()).search(HexState(2, False), 8)
    assert res.visits.tolist() == [0.0, 3.0, 4.0, 1.0, 0.0]
    assert res.q == 0.25


def test_leaf_batch_must_be_positive():
    with pytest.raises(ValueError):
        MCTS(StubEvaluator(), leaf_batch=0)


def test_select_action_small_temperature_does_not_overflow():
    rng = np.random.default_rng(0)
    visits = np.array([0.0, 400.0, 800.0])
    assert select_action(visits, 0.01, rng) == 2


def test_select_action_rejects_empty_visits_when_sampling():
    with pytest.raises(ValueError):
        select_action(np.zeros(4), 1.0, np.random.default_rng(0))
