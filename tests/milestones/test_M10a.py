"""M10a acceptance checks: held-out solver positions and solver accuracy.

Covers the BRIEF M10a section:
- ``scripts/make_heldout.py`` and the committed ``tests/fixtures/heldout_3.json``
  / ``heldout_4.json``: the fixed raw JSON schema (exactly {"n", "positions"};
  every position exactly {"moves", "winning_moves"}; ints, not bools), the
  committed counts, determinism for the given seed (byte-identical reruns of
  the documented commands, plus fresh same-seed runs), every position meeting
  the win/lose condition when re-checked with the solver, and no duplicate
  boards.
- ``hexaz.arena.load_heldout`` / ``hexaz.arena.solver_accuracy``: a perfect
  stub scores exactly 1.0; the score equals, exactly, the fraction of
  positions where the SPEC pipeline ``select_action(MCTS(evaluator,
  leaf_batch=1).search(state, sims).visits, 0, None)`` lands on a solver
  winning move — checked with the deterministic ``StubEvaluator`` at two sim
  counts whose expected shares differ and lie strictly inside (0, 1);
  ``UniformEvaluator`` at ``sims=1`` scores the hand-derived share of
  positions whose lowest legal move wins (well below 1.0) and is
  deterministic across calls.
Plus the M3 promise due at M10a (PROMISES.md): ``hexaz.solver._MEMO`` must be
cleared or capped between batches while scoring many held-out positions — the
run's high-water mark must stay under the cap.

Nothing here exists yet (M10a is unbuilt), so every test fails until then.
Independent expectations are recomputed inside the tests from ``hexaz.game``
and ``hexaz.solver`` ground truth and from the SPEC's own MCTS pipeline,
never read back from the implementation.

Speed layout (measured during test-writing on this repo, docs venv):
- The default (non-slow) set is seconds: the n=3 generator reruns, the n=3
  solver re-checks, the 4x4 structural checks, the 4x4 densest-20 solver
  sample (~1 s cold) and the StubEvaluator oracle runs (~1.5 s).
- The tests marked ``@pytest.mark.slow`` (the full 4x4 solver passes, the 4x4
  generator runs and the _MEMO scoring pass) are excluded from the referee
  (``-m "not slow"``), but they must also pass before the milestone is
  accepted: ``pytest -m slow tests/milestones/test_M10a.py``. The n=4
  solver-backed checks share one module-scoped fixture so the cold pass is
  paid once per session.

ORACLE_SIMS was picked from surrogate calibration (three 100-position 3x3
files of the documented construction, seeds 7/99/123): the StubEvaluator
shares at sims 1 and 32 were 0.26/0.52, 0.26/0.56 and 0.21/0.53 — differing
and strictly inside (0, 1) on every surrogate, which is what the test's
structural assertions demand of the committed file.

Subprocess note: tests/conftest.py puts the repo root on PYTHONPATH for every
child process (the docs venv has no editable install), so _run_generator
adds no path hacks of its own — the generator runs as a plain
``sys.executable`` invocation, as SPEC §2.1 intends.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from hexaz.game import HexState
from hexaz.mcts import MCTS, StubEvaluator, UniformEvaluator, select_action
from hexaz.solver import solve, winning_moves

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures"
GENERATOR = REPO / "scripts" / "make_heldout.py"
HELDOUT = {3: FIXTURES / "heldout_3.json", 4: FIXTURES / "heldout_4.json"}
COUNTS = {3: 100, 4: 200}

# The perfect stub scores exactly 1.0 at ANY sims >= 1: at the root its
# priors put all mass on one solver winning move, and every other root edge
# has prior 0 and q 0, so every simulation descends that edge (argmax of the
# PUCT score). The sim values below only affect runtime; they are the values
# calibrated during test-writing.
PERFECT_SIMS = {3: 16, 4: 8}

# Sim counts for the oracle test: deterministic StubEvaluator shares that
# differ and lie strictly inside (0, 1) on surrogate files of the documented
# construction (see module docstring).
ORACLE_SIMS = (1, 32)


# --- position accessors ------------------------------------------------------
# SPEC fixes the file schema ({"n", "positions": [{"moves", "winning_moves"}]})
# but not the Python shape load_heldout returns, so accept dict, attribute or
# pair forms uniformly.


def _field(pos, name):
    if isinstance(pos, dict):
        return pos[name]
    if hasattr(pos, name):
        return getattr(pos, name)
    return pos[{"moves": 0, "winning_moves": 1}[name]]


def _moves_of(pos):
    return [int(a) for a in _field(pos, "moves")]


def _winning_of(pos):
    return [int(a) for a in _field(pos, "winning_moves")]


def _state(n, pos):
    # Held-out positions were reached by random legal play without swap, and
    # carry at least 2 stones, so swap is never available however the flag is
    # set; False is the documented mode.
    return HexState.from_moves(n, False, _moves_of(pos))


def _committed(n):
    return json.loads(HELDOUT[n].read_text())


def _run_generator(args, cwd):
    return subprocess.run(
        [sys.executable, str(GENERATOR), *args],
        cwd=cwd, capture_output=True, text=True, timeout=900,
    )


# --- strict schema and position validity --------------------------------------


def _check_strict_schema(data, n, count, source):
    """The BRIEF M10a raw JSON schema, checked on the parsed JSON itself.

    The top level has exactly the keys {"n", "positions"}; "n" is an int;
    every position is a dict with exactly {"moves", "winning_moves"}; both
    values are lists of int (bool is not an int here). Returns the positions
    list. SPEC fixes no order for winning_moves, so order is never checked.
    """
    assert isinstance(data, dict), f"{source}: top level must be an object"
    assert set(data.keys()) == {"n", "positions"}, (
        f"{source}: top-level keys must be exactly n and positions, "
        f"got {sorted(data.keys())}"
    )
    assert isinstance(data["n"], int) and not isinstance(data["n"], bool), (
        f"{source}: 'n' must be an int, got {data['n']!r}"
    )
    assert data["n"] == n, f"{source}: 'n' is {data['n']!r}, expected {n}"
    positions = data["positions"]
    assert isinstance(positions, list), f"{source}: 'positions' must be a list"
    assert len(positions) == count, (
        f"{source}: expected {count} positions, got {len(positions)}"
    )
    for i, pos in enumerate(positions):
        assert isinstance(pos, dict), f"{source}[{i}]: position must be an object"
        assert set(pos.keys()) == {"moves", "winning_moves"}, (
            f"{source}[{i}]: keys must be exactly moves and winning_moves, "
            f"got {sorted(pos.keys())}"
        )
        for key in ("moves", "winning_moves"):
            value = pos[key]
            assert isinstance(value, list), f"{source}[{i}].{key}: must be a list"
            for a in value:
                assert isinstance(a, int) and not isinstance(a, bool), (
                    f"{source}[{i}].{key}: every entry must be an int, got {a!r}"
                )
    return positions


def _check_position_with_solver(n, pos, where):
    """One position against the solver: replay, stone counts, not finished,
    the win/lose condition, and winning_moves compared as a set (SPEC fixes
    no order) with no duplicates."""
    moves = _moves_of(pos)
    assert moves, f"{where}: empty moves"
    for a in moves:
        assert 0 <= a < n * n, f"{where}: move {a} out of range (swap is off)"
    state = _state(n, pos)
    assert not state.is_terminal(), f"{where}: position is terminal"
    stones = int((state.board != 0).sum())
    assert stones == len(moves), (
        f"{where}: replay places {stones} stones but the moves list has "
        f"{len(moves)}"
    )
    assert 2 <= stones <= n * n - 3, (
        f"{where}: {stones} stones is outside 2..{n * n - 3}"
    )
    wm = winning_moves(state)  # independent solver ground truth
    assert wm, f"{where}: side to move must have at least one winning move"
    assert len(wm) < len(state.legal_actions()), (
        f"{where}: at least one losing move must exist"
    )
    file_wm = _winning_of(pos)
    assert len(set(file_wm)) == len(file_wm), f"{where}: winning_moves has duplicates"
    assert set(file_wm) == set(wm), (
        f"{where}: winning_moves {file_wm} != the solver's {wm}"
    )


# --- evaluators ----------------------------------------------------------------


class SolverGuidedEvaluator:
    """The BRIEF's perfect stub: priors put all mass on a solver winning
    move; the value is the exact outcome for the side to move (+/-1).

    Leaves with no winning move (side to move lost but game not finished)
    get uniform priors; the value still marks them as losses.
    """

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


# --- acceptance check 1: the fixture files -------------------------------------


def test_committed_heldout_files_exist_with_fixed_schema_and_counts():
    for n, count in COUNTS.items():
        path = HELDOUT[n]
        assert path.is_file(), f"{path} was not committed"
        data = json.loads(path.read_text())
        positions = _check_strict_schema(data, n, count, path.name)
        for i, pos in enumerate(positions):
            for a in _moves_of(pos):
                # Swap off everywhere: no SWAP index, cells only.
                assert 0 <= a < n * n, f"{path.name}[{i}]: action {a} out of range"


@pytest.mark.parametrize("n", [3, 4])
def test_heldout_positions_are_deduplicated_by_board(n):
    seen = set()
    for pos in _committed(n)["positions"]:
        key = _state(n, pos).board.tobytes()
        assert key not in seen, f"heldout_{n}.json contains a duplicate board"
        seen.add(key)


@pytest.mark.parametrize("n", [3, 4])
def test_load_heldout_returns_the_board_size_and_every_position_in_order(n):
    from hexaz import arena

    data = _committed(n)
    got_n, positions = arena.load_heldout(HELDOUT[n])
    assert got_n == n
    assert len(positions) == len(data["positions"]) == COUNTS[n]
    # The moves replay in file order; winning_moves has no fixed order.
    assert [_moves_of(p) for p in positions] == \
        [_moves_of(p) for p in data["positions"]]
    assert [set(_winning_of(p)) for p in positions] == \
        [set(_winning_of(p)) for p in data["positions"]]


def test_heldout_3x3_positions_all_have_a_winning_and_a_losing_move():
    for pos in _committed(3)["positions"]:
        _check_position_with_solver(3, pos, "heldout_3.json")


def test_heldout_4x4_positions_have_valid_structure():
    """Cheap structural checks over all 200 committed 4x4 positions with no
    solver call: replay, stone counts, not finished, and every claimed
    winning move on an empty cell. The solver-backed 4x4 checks are separate
    (a dense sample runs fast; the full file is slow)."""
    positions = _committed(4)["positions"]
    assert len(positions) == COUNTS[4]
    for i, pos in enumerate(positions):
        moves = _moves_of(pos)
        assert moves, f"heldout_4.json[{i}]: empty moves"
        state = _state(4, pos)
        stones = int((state.board != 0).sum())
        assert stones == len(moves), (
            f"heldout_4.json[{i}]: replay places {stones} stones but the "
            f"moves list has {len(moves)}"
        )
        assert 2 <= stones <= 4 * 4 - 3, (
            f"heldout_4.json[{i}]: {stones} stones is outside 2..13"
        )
        assert not state.is_terminal(), f"heldout_4.json[{i}]: position is terminal"
        for a in _winning_of(pos):
            assert 0 <= a < 16, f"heldout_4.json[{i}]: winning move {a} out of range"
            assert state.board[a // 4, a % 4] == 0, (
                f"heldout_4.json[{i}]: winning move {a} is not an empty cell"
            )


def test_heldout_4x4_densest_sample_matches_the_solver():
    """A fixed, deterministic sample — the 20 positions with the most stones,
    which solve fastest — re-checked with the solver. Measured during
    test-writing: the cold pass over such a sample takes ~1 s."""
    positions = _committed(4)["positions"]
    order = sorted(
        range(len(positions)),
        key=lambda i: (-len(_moves_of(positions[i])), i),
    )[:20]
    assert len(order) == 20
    for rank, i in enumerate(order):
        _check_position_with_solver(
            4, positions[i], f"heldout_4.json[{i}] (densest sample, rank {rank})"
        )


@pytest.fixture(scope="module")
def heldout_4_facts():
    """Cold solver pass over heldout_4.json, shared by the slow 4x4 checks."""
    facts = []
    for pos in _committed(4)["positions"]:
        state = _state(4, pos)
        facts.append({
            "moves": _moves_of(pos),
            "state": state,
            "wm": winning_moves(state),
            "wm_file": _winning_of(pos),
            "first": min(state.legal_actions()),
        })
    return facts


@pytest.mark.slow
def test_heldout_4x4_positions_all_have_a_winning_and_a_losing_move(heldout_4_facts):
    for fact in heldout_4_facts:
        state = fact["state"]
        assert not state.is_terminal()
        stones = int((state.board != 0).sum())
        assert stones == len(fact["moves"]), \
            "replay must place exactly the recorded stones"
        assert 2 <= stones <= 4 * 4 - 3
        assert fact["wm"], "side to move must have at least one winning move"
        assert len(fact["wm"]) < len(state.legal_actions()), \
            "at least one losing move must exist"
        file_wm = fact["wm_file"]
        assert len(set(file_wm)) == len(file_wm), "winning_moves has duplicates"
        assert set(file_wm) == set(fact["wm"]), \
            "committed winning_moves must match the solver"


# --- acceptance check 1b: the generator is deterministic ------------------------


def test_make_heldout_n3_seed7_reproduces_the_committed_file(tmp_path):
    """The documented command rerun in a temp dir, byte for byte (fast: the
    n=3 generator and solver cost almost nothing)."""
    out = tmp_path / "heldout_3.json"
    result = _run_generator(
        ["--n", "3", "--count", "100", "--seed", "7", "--out", str(out)], tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert out.read_bytes() == HELDOUT[3].read_bytes(), \
        "rerunning the documented command must reproduce the committed file"


def test_make_heldout_fresh_n3_run_is_deterministic_and_valid(tmp_path):
    """A fresh same-seed run twice: byte-identical, exactly 20 positions,
    strict schema, and every position passes the win/lose, stone-count,
    not-finished and no-duplicate checks re-checked with the solver."""
    args = ["--n", "3", "--count", "20", "--seed", "99"]
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    r1 = _run_generator([*args, "--out", str(first)], tmp_path)
    assert r1.returncode == 0, r1.stderr
    r2 = _run_generator([*args, "--out", str(second)], tmp_path)
    assert r2.returncode == 0, r2.stderr
    assert first.read_bytes() == second.read_bytes(), \
        "the same seed must produce byte-identical output"
    data = json.loads(first.read_text())
    positions = _check_strict_schema(data, 3, 20, "fresh n=3 run")
    seen = set()
    for i, pos in enumerate(positions):
        _check_position_with_solver(3, pos, f"fresh n=3 run[{i}]")
        key = _state(3, pos).board.tobytes()
        assert key not in seen, "fresh run contains a duplicate board"
        seen.add(key)


@pytest.mark.slow
def test_make_heldout_n4_seed7_reproduces_the_committed_file_byte_for_byte(tmp_path):
    out = tmp_path / "heldout_4.json"
    result = _run_generator(
        ["--n", "4", "--count", "200", "--seed", "7", "--out", str(out)], tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert out.read_bytes() == HELDOUT[4].read_bytes(), \
        "rerunning the documented command must reproduce the committed file"


@pytest.mark.slow
def test_make_heldout_fresh_n4_run_is_deterministic(tmp_path):
    args = ["--n", "4", "--count", "20", "--seed", "99"]
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    r1 = _run_generator([*args, "--out", str(first)], tmp_path)
    assert r1.returncode == 0, r1.stderr
    r2 = _run_generator([*args, "--out", str(second)], tmp_path)
    assert r2.returncode == 0, r2.stderr
    assert first.read_bytes() == second.read_bytes(), \
        "the same seed must produce byte-identical output"
    _check_strict_schema(json.loads(first.read_text()), 4, 20, "fresh n=4 run")


# --- acceptance check 2: solver_accuracy ---------------------------------------


def test_solver_accuracy_with_a_perfect_stub_is_exactly_one_on_3x3():
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[3])
    acc = arena.solver_accuracy(SolverGuidedEvaluator(), positions, 3, PERFECT_SIMS[3])
    assert isinstance(acc, float)
    assert acc == 1.0


@pytest.mark.slow
def test_solver_accuracy_with_a_perfect_stub_is_exactly_one_on_4x4():
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[4])
    acc = arena.solver_accuracy(SolverGuidedEvaluator(), positions, 4, PERFECT_SIMS[4])
    assert isinstance(acc, float)
    assert acc == 1.0


def test_solver_accuracy_matches_direct_mcts_with_the_stub_evaluator():
    """The SPEC pipeline, checked position by position.

    ``solver_accuracy`` must equal, exactly, the mean over positions of
    ``select_action(MCTS(StubEvaluator(), leaf_batch=1).search(state, sims).visits,
    0, None) in winning_moves`` — the definition BRIEF M10a gives — for two
    sim counts whose expected shares differ and lie strictly inside (0, 1).
    StubEvaluator is deterministic and its priors are not the solver's
    answer, so this catches an implementation that ignores ``sims``, leaves
    root noise on, uses the wrong ``leaf_batch``, or selects by priors
    instead of visits.
    """
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[3])
    truth = {i: set(winning_moves(_state(3, pos))) for i, pos in enumerate(positions)}
    expected = {}
    for sims in ORACLE_SIMS:
        searcher = MCTS(StubEvaluator(), leaf_batch=1)
        hits = 0
        for i, pos in enumerate(positions):
            result = searcher.search(_state(3, pos), sims)
            hits += select_action(result.visits, 0, None) in truth[i]
        expected[sims] = hits / len(positions)
    for sims in ORACLE_SIMS:
        got = arena.solver_accuracy(StubEvaluator(), positions, 3, sims)
        assert isinstance(got, float)
        assert got == expected[sims], (
            f"solver_accuracy at sims={sims} returned {got!r}; the SPEC "
            f"pipeline scores {expected[sims]!r} on this file"
        )
    first = expected[ORACLE_SIMS[0]]
    last = expected[ORACLE_SIMS[-1]]
    assert first != last, (
        f"the two sim counts score the same ({first!r}); pick sim counts "
        "whose shares differ"
    )
    assert 0.0 < first < 1.0 and 0.0 < last < 1.0, (
        f"expected shares strictly inside (0, 1), got {first!r} and {last!r}"
    )


def _first_legal_move_share(n, positions=None, facts=None):
    """Hand-derived expectation for UniformEvaluator at sims=1.

    Uniform priors tie every root edge, and np.argmax breaks ties toward the
    first (lowest) legal action, so the single simulation always lands on
    min(legal_actions); with sims=1 the search stops right after backing it
    up, visits concentrate there, and select_action(visits, 0) returns it.
    A position is therefore a hit exactly when its lowest-index legal move is
    a solver winning move. (Verified against live MCTS behaviour on surrogate
    files while writing this test: hand share == live share on seeds 7, 99
    and 123.)
    """
    if facts is None:
        if positions is None:
            positions = _committed(n)["positions"]
        facts = []
        for pos in positions:
            state = _state(n, pos)
            facts.append({"wm": winning_moves(state),
                          "first": min(state.legal_actions())})
    hits = sum(1 for f in facts if f["first"] in f["wm"])
    return hits / len(facts)


@pytest.mark.parametrize("n", [3, 4])
def test_solver_accuracy_uniform_sims1_is_well_below_one(n):
    """The 'well below 1.0' clause, checked with a bound that cannot pass on
    a degenerate all-hits file, plus determinism of repeated calls."""
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[n])
    first = arena.solver_accuracy(UniformEvaluator(), positions, n, 1)
    second = arena.solver_accuracy(UniformEvaluator(), positions, n, 1)
    assert isinstance(first, float)
    assert first == second, "UniformEvaluator at sims=1 must be deterministic"
    assert first < 0.9, f"expected the uniform share to sit well below 1.0, got {first}"


def test_solver_accuracy_uniform_sims1_equals_the_hand_computed_share_on_3x3():
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[3])
    expected = _first_legal_move_share(3, positions=positions)
    acc = arena.solver_accuracy(UniformEvaluator(), positions, 3, 1)
    assert acc == pytest.approx(expected, abs=1e-12)


@pytest.mark.slow
def test_solver_accuracy_uniform_sims1_equals_the_hand_computed_share_on_4x4(
        heldout_4_facts):
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[4])
    expected = _first_legal_move_share(4, facts=heldout_4_facts)
    acc = arena.solver_accuracy(UniformEvaluator(), positions, 4, 1)
    assert acc == pytest.approx(expected, abs=1e-12)


def test_solver_accuracy_is_deterministic_across_repeated_calls():
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[3])
    runs = [(UniformEvaluator(), 1), (SolverGuidedEvaluator(), PERFECT_SIMS[3])]
    for evaluator, sims in runs:
        first = arena.solver_accuracy(evaluator, positions, 3, sims)
        second = arena.solver_accuracy(evaluator, positions, 3, sims)
        assert first == second, "solver_accuracy must not vary between identical calls"


# --- PROMISES.md due at M10a: solver _MEMO hygiene ------------------------------

# Observed in M3: one empty-4x4 solve left ~1.27M _MEMO entries (~261 MiB
# peak RSS), and calibration measured ~3.3M entries after scoring heldout_4
# with a solver-guided evaluator when nothing is cleared. The worst single
# position measured ~162K entries, so anything that clears or caps between
# batches keeps the whole run under the cap; 500K separates the two.
_MEMO_CAP = 500_000


@pytest.mark.slow
def test_solver_memo_does_not_grow_unboundedly_while_scoring_many_positions():
    from hexaz import arena, solver

    class TracingEvaluator(SolverGuidedEvaluator):
        def __init__(self):
            self.seen = []

        def evaluate(self, states):
            result = super().evaluate(states)
            self.seen.append(len(solver._MEMO))
            return result

    evaluator = TracingEvaluator()
    _, positions = arena.load_heldout(HELDOUT[4])
    try:
        try:
            solver._MEMO.clear()
        except AttributeError:  # implementer replaced it with something else
            pass
        acc = arena.solver_accuracy(evaluator, positions, 4, PERFECT_SIMS[4])
        assert isinstance(acc, float)

        trace = evaluator.seen
        assert trace, "the evaluator was never called; nothing was scored"
        # Every scored position expands its root through one evaluator call, so a
        # real run over the whole file traces at least one call per position.
        assert len(trace) >= len(positions), \
            f"only {len(trace)} evaluator calls for {len(positions)} positions"
        # The high-water mark over the WHOLE run must stay under the cap: a
        # single clear followed by unbounded growth reaches ~3.3M entries and
        # fails here, while clearing or capping between batches stays under
        # ~162K (the worst single position measured).
        assert max(trace) <= _MEMO_CAP, (
            "hexaz.solver._MEMO grew unboundedly while scoring held-out "
            "positions: its high-water mark over the whole run was "
            f"{max(trace)} entries, above the {_MEMO_CAP}-entry cap. Clear "
            "or cap _MEMO between batches."
        )
    finally:
        # Later tests in this process must not inherit the memory.
        try:
            solver._MEMO.clear()
        except AttributeError:
            pass