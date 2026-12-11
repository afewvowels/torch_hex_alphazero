"""M6 test-owner carry-over from the M2 through M5 reviews."""

import json
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

from hexaz import mcts
from hexaz.game import BLACK, WHITE, HexState, augment_rot180
from hexaz.solver import solve, winning_moves
from test_M3 import _independent_value
from test_M4a import ENCODE_JSON, FIXTURES, GAMES_JSON, SCRIPT
from test_M5 import _Recording, _edges_from_leaves, _ref_batched, _stub_ref


def test_declining_swap_leaves_rule_plane_on_and_availability_plane_off():
    state = HexState.from_moves(3, True, [2, 0])
    assert state.encode()[2:].tolist() == [[[1.0] * 3] * 3, [[0.0] * 3] * 3]


def test_first_rotation_preserves_asymmetric_inputs_without_memory_aliases():
    state = HexState.from_moves(3, True, [2])
    inputs = (state.encode(), np.array(list(range(10))), state.legal_mask())
    before = [array.tolist() for array in inputs]

    rotated = augment_rot180(*inputs)

    assert [array.tolist() for array in inputs] == before
    assert all(not np.shares_memory(out, source) for out in rotated for source in inputs)
    planes, policy, mask = before
    assert rotated[0].tolist() == [[row[::-1] for row in plane[::-1]] for plane in planes]
    assert rotated[1].tolist() == policy[:-1][::-1] + policy[-1:]
    assert rotated[2].tolist() == mask[:-1][::-1] + mask[-1:]


def test_100_seeded_nonterminal_3x3_positions_match_minimax():
    rng = random.Random(30303)
    outcomes = set()
    second_moves = set()
    for trial in range(100):
        swap_rule = trial % 2 == 1
        state = HexState(3, swap_rule)
        live = [] if swap_rule else [state]  # The M3 oracle omits swap at ply zero.
        while True:
            state = state.play(rng.choice(state.legal_actions()))
            if state.is_terminal():
                break
            live.append(state)
        state = rng.choice(live)
        assert not state.is_terminal()
        if swap_rule and len(state.moves) >= 2:
            second_moves.add(state.moves[1] == 9)
        expected = _independent_value(state)
        outcomes.add(expected)
        assert solve(state) is expected, (swap_rule, state.moves)

    assert outcomes == {True, False}
    assert second_moves == {True, False}


def test_timed_4x4_solves_match_minimax_outside_the_timed_interval():
    rng = random.Random(40404)
    for trial in range(8):
        swap_rule = trial % 2 == 1
        state = HexState(4, swap_rule)
        stones = 0
        while stones < 4:
            move = rng.choice(state.legal_actions())
            state = state.play(move)
            stones += move != 16
        assert not state.is_terminal()

        start = time.perf_counter()
        result = solve(state)
        elapsed = time.perf_counter() - start
        assert elapsed < 10.0, (state.moves, elapsed)
        assert result is _independent_value(state), (swap_rule, state.moves)


def test_fixed_4x4_forced_loss_has_no_winning_moves():
    state = HexState.from_moves(4, False, [0, 4, 1, 5, 2, 6])
    assert not state.is_terminal()
    assert _independent_value(state) is False
    assert solve(state) is False
    assert winning_moves(state) == []


def test_rules_fixtures_are_created_from_scratch_and_match_committed(tmp_path):
    committed = {name: (FIXTURES / name).read_bytes() for name in ("games.json", "encode.json")}
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    for run in range(3):
        tree = tmp_path / f"repo-{run}"
        script = tree / "scripts" / SCRIPT.name
        script.parent.mkdir(parents=True)
        shutil.copyfile(SCRIPT, script)
        output = tree / "tests" / "fixtures"
        assert not output.exists()

        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=foreign if run == 2 else tree,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert proc.returncode == 0, proc.stderr
        for name, expected in committed.items():
            path = output / name
            assert path.is_file(), f"run {run} did not create {name}"
            assert path.read_bytes() == expected, f"run {run} produced different {name}"


def test_named_rule_games_meet_their_independent_size_swap_and_winner_requirements():
    games = {entry["name"]: entry for entry in json.loads(GAMES_JSON.read_text())}
    for name, winner in (("black_wins_3", BLACK), ("white_wins_3", WHITE)):
        assert games[name]["n"] == 3
        assert games[name]["winners"][-1] == winner

    offdiag = games["swap_offdiag_3"]
    assert offdiag["n"] == 3 and offdiag["swap_rule"] is True
    assert offdiag["moves"][:2] == [2, 9]

    diagonal = games["swap_diag_5"]
    assert diagonal["n"] == 5 and diagonal["swap_rule"] is True
    opening, reply = diagonal["moves"][:2]
    assert 0 <= opening < 25 and opening // 5 == opening % 5
    assert reply == 25

    swapped_win = games["swap_wins_4"]
    assert swapped_win["n"] == 4 and swapped_win["swap_rule"] is True
    assert swapped_win["moves"][1] == 16
    assert swapped_win["winners"][-1] == WHITE


def test_encode_fixtures_have_asymmetric_live_white_mask_and_both_swap_decisions():
    entries = json.loads(ENCODE_JSON.read_text())
    assert any(
        entry["to_move"] == WHITE
        and any(entry["legal_mask"][r * entry["n"] + c] !=
                entry["legal_mask"][c * entry["n"] + r]
                for r in range(entry["n"]) for c in range(r))
        for entry in entries
    )
    assert any(
        e["swap_rule"] and not e["moves"] and e["legal_mask"][-1] == 0 for e in entries
    )
    assert any(
        e["swap_rule"] and len(e["moves"]) >= 2
        and 0 <= e["moves"][1] < e["n"] ** 2 and e["legal_mask"][-1] == 0
        for e in entries
    )


@pytest.mark.parametrize(("n", "sims"), [(2, 5), (4, 64)])
def test_leaf_batch_8_live_edges_match_leaf_backups_and_clear_virtual_loss(monkeypatch, n, sims):
    state = HexState(n, False)
    calls, _, _, _, _, terminal_count = _ref_batched(state, sims, _stub_ref)
    leaves = [moves for call in calls for moves in call]
    assert terminal_count == 0 and len(leaves) == sims
    expected = _edges_from_leaves(n, False, leaves)

    original_node = mcts._Node
    nodes = []

    def capture_node(*args, **kwargs):
        node = original_node(*args, **kwargs)
        nodes.append(node)
        return node

    monkeypatch.setattr(mcts, "_Node", capture_node)
    mcts.MCTS(_Recording(), leaf_batch=8).search(state, sims)

    assert nodes and not nodes[0].state.moves
    visited = set()
    for node in nodes:
        assert not node.pending, node.state.moves
        if not node.expanded:
            continue
        for action, count, value, loss in zip(node.actions, node.N, node.W, node.VL, strict=True):
            edge = (*node.state.moves, action)
            expected_count, expected_value = expected.get(edge, (0, 0.0))
            assert loss == 0, edge
            assert count == expected_count, edge
            assert value == pytest.approx(expected_value, abs=1e-12, rel=0), edge
            if count:
                visited.add(edge)
    assert visited == expected.keys()
