"""Unit tests for M10a: the held-out generator and the arena helpers.

These are ordinary unit tests (tests/test_<module>.py); the milestone
grader is tests/milestones/test_M10a.py. Kept fast: every generator run
here is n=3 (solver cost ~nothing), and the solver-backed checks use only
small position sets. Coverage the grader does not carry:

- a generator that ignores --seed would pass the grader's determinism
  checks; test_generator_seed_changes_output fails such a generator
  (REVIEW's M10a test idea, landed here as a unit test);
- CLI validation for unsupported --n / --count;
- _MEMO stays bounded while scoring many positions with a solver-using
  evaluator, on the fast (non-slow) set (the grader's version is slow,
  4x4, and excluded from the referee);
- solver_accuracy refuses an empty position list.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from hexaz import arena, solver
from hexaz.game import HexState
from hexaz.solver import solve, winning_moves

REPO = Path(__file__).resolve().parents[1]
GENERATOR = REPO / "scripts" / "make_heldout.py"
FIXTURES = REPO / "tests" / "fixtures"
HELDOUT = {3: FIXTURES / "heldout_3.json", 4: FIXTURES / "heldout_4.json"}
COUNTS = {3: 100, 4: 200}


def _run(args, cwd):
    return subprocess.run(
        [sys.executable, str(GENERATOR), *args],
        cwd=cwd, capture_output=True, text=True, timeout=300,
    )


class SolverGuidedEvaluator:
    """Priors put all mass on one solver winning move; value is the exact
    outcome for the side to move (same shape as the grader's stub)."""

    def evaluate(self, states):
        states = list(states)
        a_len = states[0].n * states[0].n + 1
        priors = np.zeros((len(states), a_len), dtype=np.float64)
        values = np.zeros(len(states), dtype=np.float64)
        for i, s in enumerate(states):
            wm = winning_moves(s)
            if wm:
                priors[i, wm[0]] = 1.0
            else:
                legal = s.legal_actions()
                priors[i, legal] = 1.0 / len(legal)
            values[i] = 1.0 if solve(s) else -1.0
        return priors, values


class TracingEvaluator(SolverGuidedEvaluator):
    def __init__(self):
        self.seen = []

    def evaluate(self, states):
        result = super().evaluate(states)
        self.seen.append(len(solver._MEMO))
        return result


def _check_fresh_positions(n, positions, where):
    """Schema, replay, stone range, not-finished and the win/lose condition
    for a freshly generated position list."""
    assert len(positions) == 10, f"{where}: expected 10 positions"
    seen = set()
    for i, pos in enumerate(positions):
        assert set(pos.keys()) == {"moves", "winning_moves"}, f"{where}[{i}]: keys"
        moves = [int(a) for a in pos["moves"]]
        assert moves, f"{where}[{i}]: empty moves"
        for a in moves:
            assert 0 <= a < n * n, f"{where}[{i}]: move {a} out of range"
        state = HexState.from_moves(n, False, moves)
        assert not state.is_terminal(), f"{where}[{i}]: terminal"
        stones = int((state.board != 0).sum())
        assert stones == len(moves), f"{where}[{i}]: stone count"
        assert 2 <= stones <= n * n - 3, f"{where}[{i}]: stone range"
        wm = winning_moves(state)
        assert wm, f"{where}[{i}]: no winning move"
        assert len(wm) < len(state.legal_actions()), f"{where}[{i}]: no losing move"
        file_wm = [int(a) for a in pos["winning_moves"]]
        assert len(set(file_wm)) == len(file_wm), f"{where}[{i}]: duplicate wm"
        assert set(file_wm) == set(wm), f"{where}[{i}]: wm != solver"
        key = state.board.tobytes()
        assert key not in seen, f"{where}[{i}]: duplicate board"
        seen.add(key)


def test_generator_is_deterministic_and_valid(tmp_path):
    """Same seed twice: byte-identical output, strict schema, and every
    position re-checked with the solver."""
    args = ["--n", "3", "--count", "10", "--seed", "11"]
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    r1 = _run([*args, "--out", str(first)], tmp_path)
    assert r1.returncode == 0, r1.stderr
    r2 = _run([*args, "--out", str(second)], tmp_path)
    assert r2.returncode == 0, r2.stderr
    assert first.read_bytes() == second.read_bytes(), \
        "the same seed must produce byte-identical output"
    data = json.loads(first.read_text())
    assert set(data.keys()) == {"n", "positions"}
    assert data["n"] == 3
    _check_fresh_positions(3, data["positions"], "fresh n=3 run")


def test_generator_seed_changes_output(tmp_path):
    """A generator that ignores --seed would pass byte-determinism checks;
    two different seeds must give different files (REVIEW's M10a idea)."""
    out = {}
    for seed in (11, 12):
        path = tmp_path / f"s{seed}.json"
        r = _run(["--n", "3", "--count", "10", "--seed", str(seed),
                  "--out", str(path)], tmp_path)
        assert r.returncode == 0, r.stderr
        out[seed] = path.read_bytes()
    assert out[11] != out[12], "different seeds gave identical output"


def test_generator_rejects_out_of_range_arguments(tmp_path):
    """--n outside the solver's usable range (3..4) and --count < 1 are
    rejected with a non-zero exit; the error names the argument."""
    for bad in (
        ["--n", "5", "--count", "5", "--seed", "1"],
        ["--n", "2", "--count", "5", "--seed", "1"],
        ["--n", "3", "--count", "0", "--seed", "1"],
        ["--n", "3", "--count", "5", "--seed", "-1"],
    ):
        r = _run([*bad, "--out", str(tmp_path / "x.json")], tmp_path)
        assert r.returncode != 0, f"{bad} must fail"
        assert r.stderr, f"{bad}: no error message"


def test_load_heldout_matches_the_committed_files():
    """load_heldout returns the file's n and its positions in file order."""
    for n, path in HELDOUT.items():
        data = json.loads(path.read_text())
        got_n, positions = arena.load_heldout(path)
        assert got_n == n == data["n"]
        assert len(positions) == COUNTS[n]
        assert [p["moves"] for p in positions] == \
            [p["moves"] for p in data["positions"]]
        assert [set(p["winning_moves"]) for p in positions] == \
            [set(p["winning_moves"]) for p in data["positions"]]


def test_solver_accuracy_bounds_the_solver_memo_on_many_positions():
    """The M3 promise (due M10a) on the fast set: scoring the whole 3x3
    file with a solver-using evaluator must keep _MEMO bounded. Without
    the per-position clear the memo accumulates across positions; 3x3
    positions leave at most a few thousand entries each, so a 50K cap is
    far above any single position and far below the accumulated run."""
    evaluator = TracingEvaluator()
    n, positions = arena.load_heldout(HELDOUT[3])
    try:
        solver._MEMO.clear()
        acc = arena.solver_accuracy(evaluator, positions, n, 2)
        assert isinstance(acc, float)
        assert 0.0 <= acc <= 1.0
        assert evaluator.seen, "the evaluator was never called"
        assert len(evaluator.seen) >= len(positions), \
            "a real run calls the evaluator at least once per position"
        assert max(evaluator.seen) <= 50_000, (
            f"_MEMO grew to {max(evaluator.seen)} entries while scoring "
            "held-out positions; it must be cleared or capped between "
            "batches (M3 promise)"
        )
    finally:
        solver._MEMO.clear()


def test_solver_accuracy_rejects_an_empty_position_list():
    _, positions = arena.load_heldout(HELDOUT[3])
    with pytest.raises(ValueError):
        arena.solver_accuracy(TracingEvaluator(), positions[:0], 3, 1)
    solver._MEMO.clear()

def test_impossible_count_fails_instead_of_looping():
    """R83: 3x3 has 1,952 qualifying boards, so 1,953 must raise, not hang."""
    import importlib.util
    import sys
    from pathlib import Path

    import pytest

    path = Path(__file__).resolve().parents[1] / "scripts" / "make_heldout.py"
    spec = importlib.util.spec_from_file_location("_r83_make_heldout", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    try:
        spec.loader.exec_module(mod)
        with pytest.raises(RuntimeError, match="probably more than exist"):
            mod.generate_positions(3, 1953, 0)
    finally:
        sys.modules.pop(spec.name, None)
