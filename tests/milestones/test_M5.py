"""M5 acceptance checks: Python MCTS and the search fixture (BRIEF M5).

The test carries its own serial PUCT oracle (`_ref_search`), written straight
from the BRIEF's rules, plus its own StubEvaluator/UniformEvaluator formulas.
Expected values come from that oracle or from hand derivations, never from
`hexaz.mcts` itself, so a wrong search and its own generated fixture cannot
certify each other.

Checks:
1. Evaluators: StubEvaluator / UniformEvaluator formulas; NetEvaluator does one
   no-grad forward on the stacked encode() batch, masks illegal canonical
   logits, softmaxes and maps to real order.
2. search.json regenerates byte-identical (copy of scripts/ in a fresh temp
   tree, foreign cwd) and replays exactly; it agrees with the oracle and has
   the BRIEF's coverage.
3. Value sign: UniformEvaluator, 800 sims, the most-visited move is a solver
   winning move (empty 2x2 and 10 frozen 3x3 positions).
4. Win in one: most visits and q > 0.9. Every move loses: q < 0.
5. Swap backup and terminal backup (exact).
6. leaf_batch = 1 equals serial; leaf_batch = 8 batching (2x2 collision
   trace, empty 4x4 at 64 sims and beyond: exact evaluator-call trace vs an
   independent virtual-loss oracle `_ref_batched`, per-edge N/W accounting
   from recorded backups, still finds the win in one).

Evaluators are reached only through their public `evaluate(states)` method;
the test doubles define nothing else.
7. Root Dirichlet noise; SearchResult fields; terminal root ValueError.
8. select_action at temperature 0 and by sampling.
"""

import importlib.util
import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

from hexaz.game import WHITE, HexState, swap_action
from hexaz.mcts import (
    MCTS,
    NetEvaluator,
    SearchResult,
    StubEvaluator,
    UniformEvaluator,
    select_action,
)
from hexaz.solver import solve, winning_moves

REPO = Path(__file__).resolve().parents[2]
SEARCH_JSON = REPO / "tests" / "fixtures" / "search.json"
SCRIPTS = REPO / "scripts"
SEARCH_KEYS = {"name", "n", "swap_rule", "moves", "sims", "c_puct", "visits", "q"}


# --- independent reference: evaluators and serial PUCT ----------------------


def _stub_ref(state):
    """BRIEF formula: w[a] = 1 + ((a*7 + len(moves)) % 5) over legal actions."""
    n = state.n
    L = len(state.moves)
    pri = np.zeros(n * n + 1, dtype=np.float64)
    for a in state.legal_actions():
        pri[a] = 1 + ((a * 7 + L) % 5)
    pri = pri / pri.sum()
    v = ((sum((i + 1) * m for i, m in enumerate(state.moves)) % 9) - 4) / 4
    return pri, float(v)


def _uniform_ref(state):
    n = state.n
    pri = np.zeros(n * n + 1, dtype=np.float64)
    legal = state.legal_actions()
    for a in legal:
        pri[a] = 1.0 / len(legal)
    return pri, 0.0


class _Node:
    __slots__ = ("state", "expanded", "edges")

    def __init__(self, state):
        self.state = state
        self.expanded = False
        self.edges = {}  # action -> [N, W, P, child or None], ascending actions


def _expand(node, priors):
    node.expanded = True
    for a in node.state.legal_actions():  # ascending, SWAP last
        node.edges[a] = [0, 0.0, float(priors[a]), None]


def _ref_search(state, sims, ev, c_puct=1.5, stats=None, root_priors=None):
    """Plain serial PUCT exactly as the BRIEF states it. Returns (visits, q).

    `root_priors`, if given, replaces the evaluator's root priors (used to
    replay a noisy search from the noised priors it reports)."""
    root = _Node(state)
    pri, _ = ev(state)
    if root_priors is not None:
        pri = root_priors
    _expand(root, pri)  # not a simulation
    for _ in range(sims):
        node = root
        path = []
        while node.expanded:
            total = sum(e[0] for e in node.edges.values())
            best, best_score = None, None
            for a, e in node.edges.items():
                N, W, P, _child = e
                q = W / N if N else 0.0
                score = q + c_puct * P * math.sqrt(total + 1) / (1 + N)
                if best_score is None or score > best_score:
                    best, best_score = a, score
            e = node.edges[best]
            if e[3] is None:
                e[3] = _Node(node.state.play(best))
            path.append(e)
            node = e[3]
        if node.state.is_terminal():
            v = node.state.terminal_value()
            if stats is not None:
                stats["terminal"] = stats.get("terminal", 0) + 1
        else:
            p, v = ev(node.state)
            _expand(node, p)
        for e in reversed(path):
            v = -v
            e[0] += 1
            e[1] += v
    n = state.n
    visits = np.zeros(n * n + 1, dtype=np.float64)
    for a, e in root.edges.items():
        visits[a] = e[0]
    q = sum(e[1] for e in root.edges.values()) / sum(e[0] for e in root.edges.values())
    return visits, q


def _immediate_wins(state):
    swap = swap_action(state.n)
    return [a for a in state.legal_actions() if a != swap and state.play(a).is_terminal()]


def _call_eval(ev, states):
    """The BRIEF's evaluator interface: the public `evaluate(states)` method,
    called directly (a callable-only evaluator does not satisfy it)."""
    return ev.evaluate(list(states))


def _check_raw(pri, val, batch, n_actions):
    """Raw evaluator output: NumPy float64 arrays [B, A] and [B], unconverted."""
    assert isinstance(pri, np.ndarray), type(pri)
    assert isinstance(val, np.ndarray), type(val)
    assert pri.dtype == np.float64, pri.dtype
    assert val.dtype == np.float64, val.dtype
    assert pri.shape == (batch, n_actions), pri.shape
    assert val.shape == (batch,), val.shape


class _FnEvaluator:
    """Test evaluator built from a per-state function; records each call."""

    def __init__(self, fn):
        self.fn = fn
        self.calls = []

    def evaluate(self, states):
        states = list(states)
        self.calls.append([list(s.moves) for s in states])
        pri = np.stack([self.fn(s)[0] for s in states]).astype(np.float64)
        val = np.array([self.fn(s)[1] for s in states], dtype=np.float64)
        return pri, val


class _Recording:
    """Wraps the project's StubEvaluator, recording each call's states."""

    def __init__(self):
        self.inner = StubEvaluator()
        self.calls = []  # per call: list of (moves, is_terminal)

    def evaluate(self, states):
        states = list(states)
        self.calls.append([(list(s.moves), s.is_terminal()) for s in states])
        return _call_eval(self.inner, states)


def _search(ev, state, sims, **kw):
    add_noise = kw.pop("add_noise", False)
    rng = kw.pop("rng", None)
    return MCTS(ev, **kw).search(state, sims, add_noise=add_noise, rng=rng)


def _best_is_winning(visits, wins):
    """Strictly more visits on some winning move than on any other move."""
    others = [visits[a] for a in range(len(visits)) if a not in wins]
    return max(visits[a] for a in wins) > (max(others) if others else -1)


def _leaf_accounting(n, swap_rule, leaves):
    """Root visits per action and summed root W implied by recorded leaves.

    A leaf at depth d (plies below the root) with value v from its own side
    to move contributes (-1)**d * v to its root edge (sign flips every ply).
    """
    counts = np.zeros(n * n + 1)
    w_total = 0.0
    for moves in leaves:
        st = HexState.from_moves(n, swap_rule, moves)
        _, v = _stub_ref(st)
        counts[moves[0]] += 1
        w_total += ((-1) ** len(moves)) * v
    return counts, w_total


def _select_path(root, c_puct):
    """One PUCT descent (ascending scan, first strict maximum). Returns the
    list of edges walked and the node reached (created if new)."""
    node = root
    path = []
    while node.expanded:
        total = sum(e[0] for e in node.edges.values())
        best, best_score = None, None
        for a, e in node.edges.items():
            N, W, P, _child = e
            q = W / N if N else 0.0
            score = q + c_puct * P * math.sqrt(total + 1) / (1 + N)
            if best_score is None or score > best_score:
                best, best_score = a, score
        e = node.edges[best]
        if e[3] is None:
            e[3] = _Node(node.state.play(best))
        path.append(e)
        node = e[3]
    return path, node


def _ref_batched(state, sims, fn, c_puct=1.5, leaf_batch=8):
    """Independent leaf-batched PUCT with virtual loss, as the BRIEF states it.

    Collect up to min(leaf_batch, sims left) leaves; each pending path gets
    N += 1, W -= 1 per edge; a selection that lands on a pending leaf reverts
    its own virtual loss and ends the batch. Then one evaluator call, then per
    leaf: revert virtual loss, expand, back up. Returns the evaluator calls
    after the root (each a list of move tuples, in collection order), root
    visits, q, the per-root-edge W, every edge's (N, W) keyed by path, and the
    number of terminal leaves met (the caller asserts 0, so this oracle need
    not settle how terminal leaves interact with batching)."""
    root = _Node(state)
    p0, _ = fn(state)
    _expand(root, p0)
    calls = []
    terminal = 0
    done = 0
    while done < sims:
        pending = []  # (leaf node, path)
        limit = min(leaf_batch, sims - done)
        while len(pending) < limit:
            path, leaf = _select_path(root, c_puct)
            if leaf.state.is_terminal():
                terminal += 1
                break
            if any(leaf is p for p, _ in pending):
                break  # collision: its virtual loss was never kept
            for e in path:
                e[0] += 1
                e[1] -= 1.0
            pending.append((leaf, path))
        if terminal:
            break
        calls.append([tuple(leaf.state.moves) for leaf, _ in pending])
        results = [fn(leaf.state) for leaf, _ in pending]
        for (leaf, path), (p, v) in zip(pending, results):
            for e in path:
                e[0] -= 1
                e[1] += 1.0
            _expand(leaf, p)
            for e in reversed(path):
                v = -v
                e[0] += 1
                e[1] += v
        done += len(pending)
    n = state.n
    visits = np.zeros(n * n + 1, dtype=np.float64)
    root_w = np.zeros(n * n + 1, dtype=np.float64)
    for a, e in root.edges.items():
        visits[a] = e[0]
        root_w[a] = e[1]
    q = root_w.sum() / visits.sum() if visits.sum() else 0.0
    edges = {}
    stack = [((), root)]
    while stack:
        key, node = stack.pop()
        for a, e in node.edges.items():
            if e[0] or e[3] is not None:
                edges[key + (a,)] = (e[0], e[1])
            if e[3] is not None:
                stack.append((key + (a,), e[3]))
    return calls, visits, q, root_w, edges, terminal


def _edges_from_leaves(n, swap_rule, leaves):
    """Every edge's (N, W) recomputed from a record of backed-up leaves: an
    edge at depth k (its move is leaf move k) gets one visit per leaf below it
    and W += (-1)**(d - k) * v, where d = len(leaf) - len(root), v = the leaf's
    stub value from its own side to move."""
    edges = {}
    for moves in leaves:
        _, v = _stub_ref(HexState.from_moves(n, swap_rule, moves))
        d = len(moves)
        for k in range(1, d + 1):
            key = tuple(moves[:k])
            N, W = edges.get(key, (0, 0.0))
            edges[key] = (N + 1, W + ((-1) ** (d - k + 1)) * v)
    return edges


# --- 1. evaluators -------------------------------------------------------------


def test_stub_and_uniform_evaluators_match_formulas():
    # StubEvaluator, hand values. Empty 2x2: w = [1, 3, 5, 2], value -1.
    pri, val = _call_eval(StubEvaluator(), [HexState(2, False)])
    _check_raw(pri, val, 1, 5)
    np.testing.assert_allclose(pri[0], np.array([1, 3, 5, 2, 0]) / 11, rtol=0, atol=1e-15)
    assert val[0] == -1.0
    # 3x3 White to move with SWAP offered, and right after SWAP, in one batch.
    pri, val = _call_eval(StubEvaluator(), [HexState.from_moves(3, True, [2]), HexState.from_moves(3, True, [2, 9])])
    _check_raw(pri, val, 2, 10)
    np.testing.assert_allclose(pri[0], np.array([2, 4, 0, 3, 5, 2, 4, 1, 3, 5]) / 29, rtol=0, atol=1e-15)
    np.testing.assert_allclose(pri[1], np.array([3, 5, 2, 4, 1, 3, 0, 2, 4, 0]) / 24, rtol=0, atol=1e-15)
    assert list(val) == [-0.5, -0.5]
    # General formula on seeded random positions (both colours, both rules).
    rng = random.Random(5)
    for _ in range(40):
        n = rng.choice([3, 4, 5])
        st = HexState(n, rng.random() < 0.5)
        for _ in range(rng.randint(0, n)):
            if not st.is_terminal():
                st = st.play(rng.choice(st.legal_actions()))
        if st.is_terminal():
            continue
        pri, val = _call_eval(StubEvaluator(), [st])
        _check_raw(pri, val, 1, st.n * st.n + 1)
        ep, ev = _stub_ref(st)
        np.testing.assert_allclose(pri[0], ep, rtol=0, atol=1e-15)
        assert val[0] == ev, st.moves
    # UniformEvaluator: uniform over legal (SWAP included), value 0.
    states = [HexState(3, True), HexState.from_moves(3, True, [4]), HexState.from_moves(4, False, [0, 5, 6])]
    for st in states:
        pri, val = _call_eval(UniformEvaluator(), [st])
        _check_raw(pri, val, 1, st.n * st.n + 1)
        np.testing.assert_allclose(pri[0], _uniform_ref(st)[0], rtol=0, atol=1e-15)
        assert val[0] == 0.0
    pri, val = _call_eval(UniformEvaluator(), states[:2])
    _check_raw(pri, val, 2, 10)
    np.testing.assert_allclose(pri[0], _uniform_ref(states[0])[0], rtol=0, atol=1e-15)
    np.testing.assert_allclose(pri[1], _uniform_ref(states[1])[0], rtol=0, atol=1e-15)
    assert list(val) == [0.0, 0.0]
    assert pri[1][9] == pytest.approx(1 / 9, abs=1e-15) and pri[0][9] == 0.0


class _DummyNet(torch.nn.Module):
    """Returns fixed canonical logits [B, n*n+1] and values [B, 1]."""

    def __init__(self, logits, values):
        super().__init__()
        self.register_buffer("fixed_logits", torch.tensor(logits, dtype=torch.float32))
        self.register_buffer("fixed_values", torch.tensor(values, dtype=torch.float32))
        self.calls = []
        self.devices = []

    def forward(self, x):
        self.devices.append(x.device.type)
        self.calls.append((x.detach().cpu().clone(), torch.is_grad_enabled()))
        assert x.shape[0] == self.fixed_logits.shape[0]
        return self.fixed_logits.clone(), self.fixed_values.clone()


def _masked_softmax(logits, legal):
    z = np.asarray(logits, dtype=np.float32).astype(np.float64)
    z = np.where(legal, z, -np.inf)
    e = np.exp(z - z[legal].max())
    return e / e.sum()


def test_net_evaluator_one_no_grad_pass_masked_softmax_real_order():
    n = 3
    s_black = HexState.from_moves(n, True, [2, 9])  # after SWAP: White on 6, Black to move
    s_white = HexState.from_moves(n, True, [2])  # White to move, SWAP available
    assert s_black.to_move != WHITE and s_white.to_move == WHITE
    # Canonical legal sets by hand. Black to move: real = canonical, cell 6
    # occupied, no SWAP. White to move: transpose, Black's (0,2) -> canon 6,
    # SWAP legal.
    legal_b = np.array([True] * 6 + [False] + [True] * 2 + [False])
    legal_w = np.array([True] * 6 + [False] + [True] * 2 + [True])
    assert np.array_equal(s_black.legal_mask().astype(bool), legal_b)
    assert np.array_equal(s_white.legal_mask().astype(bool), legal_w)
    # Illegal actions get large logits; legal off-diagonal cells unequal.
    logits = [
        [0.0, 0.5, -0.25, 1.0, 0.75, -0.5, 30.0, 0.25, 1.25, 20.0],
        [0.375, -0.25, 1.125, 0.625, 0.0, 0.875, 40.0, -0.75, 0.5, 0.8125],
    ]
    values = [[0.25], [-0.625]]
    net = _DummyNet(logits, values)
    ev = NetEvaluator(net, device="cpu")
    pri, val = _call_eval(ev, [s_black, s_white])

    # One forward pass, gradients off, float32 input = stacked encode().
    assert len(net.calls) == 1
    x, grad_on = net.calls[0]
    assert grad_on is False
    assert x.dtype == torch.float32
    expected_x = np.stack([s_black.encode(), s_white.encode()])
    assert tuple(x.shape) == (2, 4, n, n)
    assert np.array_equal(x.numpy(), expected_x)

    # Hand-computed real-order softmax.
    canon_b = _masked_softmax(logits[0], legal_b)
    canon_w = _masked_softmax(logits[1], legal_w)
    real_b = canon_b.copy()  # Black to move: identity
    real_w = np.zeros(n * n + 1)
    for r in range(n):
        for c in range(n):
            real_w[r * n + c] = canon_w[c * n + r]  # White: (r,c) <- canon (c,r)
    real_w[n * n] = canon_w[n * n]  # SWAP -> SWAP

    # Raw outputs must already be NumPy float64 arrays (not lists, not tensors).
    _check_raw(pri, val, 2, n * n + 1)
    np.testing.assert_allclose(pri[0], real_b, rtol=0, atol=1e-6)
    np.testing.assert_allclose(pri[1], real_w, rtol=0, atol=1e-6)
    # Exact zeros on illegal real actions; positive mass on legal SWAP.
    assert pri[0][6] == 0.0 and pri[0][9] == 0.0
    assert pri[1][2] == 0.0  # Black's real stone (0,2) = canon 6
    assert pri[1][9] > 0.0
    assert abs(pri[0].sum() - 1) < 1e-6 and abs(pri[1].sum() - 1) < 1e-6
    # Values unchanged (side to move's perspective, not negated or squashed).
    assert val.tolist() == [0.25, -0.625]

    # SPEC's default device is CPU: the same evaluation without device=.
    net2 = _DummyNet(logits, values)
    pri2, val2 = _call_eval(NetEvaluator(net2), [s_black, s_white])
    assert len(net2.calls) == 1 and net2.devices == ["cpu"]
    _check_raw(pri2, val2, 2, n * n + 1)
    np.testing.assert_allclose(pri2[0], real_b, rtol=0, atol=1e-6)
    np.testing.assert_allclose(pri2[1], real_w, rtol=0, atol=1e-6)
    assert val2.tolist() == [0.25, -0.625]


# --- 2. search.json regenerates and replays -----------------------------------


def test_search_fixture_regenerates_byte_identical(tmp_path):
    committed = SEARCH_JSON.read_bytes()
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    for src in SCRIPTS.glob("*.py"):
        shutil.copy2(src, tree / "scripts" / src.name)
    foreign = tmp_path / "elsewhere"
    foreign.mkdir()
    out = tree / "tests" / "fixtures" / "search.json"
    assert not out.exists()
    # hexaz comes from the documented editable install, nothing else.
    proc = subprocess.run(
        [sys.executable, str(tree / "scripts" / "make_fixtures.py")],
        cwd=str(foreign),
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.exists(), "make_fixtures.py did not write tests/fixtures/search.json"
    assert out.read_bytes() == committed, "regenerated search.json differs from the committed one"
    # SPEC names make_search(); check it exists in the (temp-tree) script
    # without calling it, so nothing is written.
    spec = importlib.util.spec_from_file_location("_m5_make_fixtures", tree / "scripts" / "make_fixtures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert callable(getattr(mod, "make_search", None)), "scripts/make_fixtures.py has no make_search()"


def test_search_fixture_replays_matches_oracle_and_covers():
    entries = json.loads(SEARCH_JSON.read_text(encoding="utf-8"))
    assert isinstance(entries, list) and entries
    swap_avail = after_swap = one_from_win = terminal_hits = 0
    for e in entries:
        assert set(e) == SEARCH_KEYS, e.get("name")
        state = HexState.from_moves(e["n"], e["swap_rule"], e["moves"])
        assert not state.is_terminal(), e["name"]
        assert len(e["visits"]) == e["n"] * e["n"] + 1, e["name"]
        expected = np.array(e["visits"], dtype=np.float64)
        assert expected.sum() == e["sims"], e["name"]
        # Replays exactly through MCTS.
        res = MCTS(StubEvaluator(), c_puct=e["c_puct"], leaf_batch=1).search(state, e["sims"])
        assert np.array_equal(np.asarray(res.visits, dtype=np.float64), expected), e["name"]
        assert abs(float(res.q) - e["q"]) <= 1e-12, e["name"]
        # Agrees with the independent serial oracle.
        stats = {}
        visits, q = _ref_search(state, e["sims"], _stub_ref, c_puct=e["c_puct"], stats=stats)
        assert np.array_equal(visits, expected), e["name"]
        assert abs(q - e["q"]) <= 1e-12, e["name"]
        swap_avail += state.swap_available()
        after_swap += bool(e["moves"]) and e["moves"][-1] == swap_action(e["n"])
        one_from_win += bool(_immediate_wins(state))
        terminal_hits += stats.get("terminal", 0)
    assert {2, 3, 4} <= {e["n"] for e in entries}
    assert {1, 8, 64} <= {e["sims"] for e in entries}
    assert swap_avail >= 1, "no swap-available position"
    assert after_swap >= 1, "no position just after a swap"
    assert one_from_win >= 1, "no position one move from a win"
    assert terminal_hits >= 1, "no search in the fixture reaches a terminal leaf"


# --- 3. value sign ---------------------------------------------------------------

# Ten fixed 3x3 positions (swap off, >= 3 stones). In each, the opponent has
# exactly one immediate winning cell t, the side to move has none, and taking
# t gives the side to move two or more immediate winning cells while the
# opponent has none: so t wins and every other move loses at once. Pairs are
# 180-degree rotations (a -> 8 - a) of each other. The winning sets come from
# the solver during the test.
SIGN_POSITIONS = [
    [5, 0, 6, 1],  # Black to move; must take 2
    [3, 8, 2, 7],  # rotation; must take 6
    [5, 3, 6, 1],  # Black to move; must take 2
    [3, 5, 2, 7],  # rotation; must take 6
    [0, 2, 3, 7, 8],  # White to move; must take 6
    [8, 6, 5, 1, 0],  # rotation; must take 2
    [0, 4, 3],  # White to move; must take 6
    [8, 4, 5],  # rotation; must take 2
    [0, 7, 3],  # White to move; must take 6
    [8, 1, 5],  # rotation; must take 2
]


def test_value_sign_most_visited_is_solver_win():
    state = HexState(2, False)
    wins = winning_moves(state)
    assert sorted(wins) == [1, 2]  # the obtuse corners
    res = _search(UniformEvaluator(), state, 800)
    assert _best_is_winning(np.asarray(res.visits), wins), res.visits

    assert len({tuple(m) for m in SIGN_POSITIONS}) == 10
    failures = []
    for moves in SIGN_POSITIONS:
        state = HexState.from_moves(3, False, moves)
        assert len(state.moves) >= 3 and not state.is_terminal()
        assert solve(state) is True, moves
        wins = winning_moves(state)
        assert wins and len(wins) < len(state.legal_actions()), moves
        res = _search(UniformEvaluator(), state, 800)
        visits = np.asarray(res.visits, dtype=np.float64)
        assert visits.sum() == 800
        if not _best_is_winning(visits, wins):
            failures.append((moves, wins, visits.tolist()))
    assert not failures, failures


# --- 4. win in one / every move loses -------------------------------------------

# (n, swap_rule, moves, the single immediate winning cell). Black to move in
# the first (column 0 needs (2,0)); White to move in the second (row 0 needs
# (0,2)).
WIN_IN_ONE = [
    (3, False, [0, 1, 3, 4], 6),
    (3, False, [3, 0, 4, 1, 8], 2),
]

# Every move loses: 2x2 after Black's obtuse corner (Black threatens both
# bottom cells); 3x3 where Black's (0,1)-(1,1) threatens (2,0) and (2,1).
ALL_LOSE = [
    (2, False, [1]),
    (3, False, [1, 2, 4]),
]


def test_win_in_one_and_every_move_loses():
    for n, swap_rule, moves, win in WIN_IN_ONE:
        state = HexState.from_moves(n, swap_rule, moves)
        assert _immediate_wins(state) == [win]
        res = _search(UniformEvaluator(), state, 800)
        visits = np.asarray(res.visits)
        assert visits[win] > max(v for a, v in enumerate(visits) if a != win), moves
        assert float(res.q) > 0.9, moves
    for n, swap_rule, moves in ALL_LOSE:
        state = HexState.from_moves(n, swap_rule, moves)
        assert solve(state) is False and winning_moves(state) == []
        res = _search(UniformEvaluator(), state, 800)
        assert float(res.q) < 0, moves
        assert _ref_search(state, 800, _uniform_ref)[1] < 0


# --- 5. swap and terminal backup (exact) -------------------------------------------


def _swap_eval_fn(state):
    if state.moves == [2]:  # the root: all prior on SWAP
        p = np.zeros(10)
        p[9] = 1.0
        return p, 0.75  # the root value is never backed up
    pri, _ = _uniform_ref(state)
    return pri, 0.5


def test_swap_backup_exact():
    state = HexState.from_moves(3, True, [2])
    assert state.to_move == WHITE and state.swap_available()
    ev = _FnEvaluator(_swap_eval_fn)
    res = _search(ev, state, 1)
    expected = np.zeros(10)
    expected[9] = 1
    assert np.array_equal(np.asarray(res.visits, dtype=np.float64), expected)
    assert float(res.q) == -0.5
    assert ev.calls == [[[2]], [[2, 9]]]  # the leaf was the post-swap state
    # A second simulation goes SWAP again, then Black's first legal cell (0):
    # leaf value +0.5 for White to move -> Black's edge -0.5 -> White's +0.5.
    res2 = _search(_FnEvaluator(_swap_eval_fn), state, 2)
    expected[9] = 2
    assert np.array_equal(np.asarray(res2.visits, dtype=np.float64), expected)
    assert float(res2.q) == 0.0


@pytest.mark.parametrize("lb", [1, 8])
def test_terminal_backup_exact(lb):
    # With leaf_batch 8 the outcome is the same: under virtual loss the forced
    # move still scores -1 + 1.5*sqrt(2)/2 > 0 for the zero-prior moves, so
    # every visit lands on the winning cell with q = 1 either way.
    for n, swap_rule, moves, win in WIN_IN_ONE:
        state = HexState.from_moves(n, swap_rule, moves)
        assert _immediate_wins(state) == [win]

        def fn(s, root_moves=list(moves), win=win, n=n):
            if s.moves == root_moves:
                p = np.zeros(n * n + 1)
                p[win] = 1.0
                return p, 0.0
            return _uniform_ref(s)[0], 0.0

        for sims in (1, 4):
            ev = _FnEvaluator(fn)
            res = MCTS(ev, leaf_batch=lb).search(state, sims)
            expected = np.zeros(n * n + 1)
            expected[win] = sims
            assert np.array_equal(np.asarray(res.visits, dtype=np.float64), expected), (moves, sims)
            assert float(res.q) == 1.0
            # Terminal leaves need no evaluator call: only the root was evaluated.
            assert ev.calls == [[list(moves)]], (moves, sims)


# --- 6. leaf batching -----------------------------------------------------------------

SERIAL_CASES = [
    (4, False, [], 40, 1.5),
    (3, True, [2], 40, 1.5),
    (3, True, [2, 9], 30, 0.7),
    (4, True, [5], 50, 2.5),
    (3, False, [0, 1, 3, 4], 25, 1.5),
]


@pytest.mark.parametrize("n,swap_rule,moves,sims,c_puct", SERIAL_CASES)
def test_leaf_batch_1_identical_to_serial(n, swap_rule, moves, sims, c_puct):
    state = HexState.from_moves(n, swap_rule, moves)
    rec = _Recording()
    r1 = MCTS(rec, c_puct=c_puct, leaf_batch=1).search(state, sims)
    r_default = MCTS(StubEvaluator(), c_puct=c_puct).search(state, sims)
    visits_ref, q_ref = _ref_search(state, sims, _stub_ref, c_puct=c_puct)
    assert np.array_equal(np.asarray(r1.visits, dtype=np.float64), visits_ref)
    assert np.array_equal(np.asarray(r_default.visits, dtype=np.float64), visits_ref)
    assert abs(float(r1.q) - q_ref) <= 1e-12
    assert float(r1.q) == float(r_default.q)
    assert all(len(call) == 1 for call in rec.calls)


def test_leaf_batch_8_collision_accounting_and_win_in_one():
    # (a) Empty 2x2, stub priors [1, 3, 5, 2]/11, default c_puct, sims 5.
    # With virtual loss the first four selections take root children 2, 1, 3,
    # 0 (hand-computed PUCT scores); the fifth picks 2 again (every edge then
    # has N=1, W=-1, highest prior wins), which is pending: collision, batch
    # ends with 4 leaves. Their stub values [-1, -0.75, -0.5, -0.25] (for
    # [0], [1], [2], [3]) give root W = [1, 0.75, 0.5, 0.25]; the next sim
    # scores q + 1.5*p*sqrt(5)/2 -> child 2 (1.262 beats 1.207), then that
    # node's stub priors [2, 4, _, 3]/9 -> leaf [2, 1], value 0.
    state = HexState(2, False)
    rec = _Recording()
    res = MCTS(rec, leaf_batch=8).search(state, 5)
    assert len(rec.calls) == 3, [[m for m, _ in c] for c in rec.calls]
    assert [m for m, _ in rec.calls[0]] == [[]]
    first = [tuple(m) for m, _ in rec.calls[1]]
    assert len(first) == 4 and set(first) == {(0,), (1,), (2,), (3,)}
    assert [m for m, _ in rec.calls[2]] == [[2, 1]]
    visits = np.asarray(res.visits, dtype=np.float64)
    assert visits.tolist() == [1.0, 1.0, 2.0, 1.0, 0.0]
    assert abs(float(res.q) - 0.5) <= 1e-12
    leaves = [m for call in rec.calls[1:] for m, _ in call]
    counts, w_total = _leaf_accounting(2, False, leaves)
    assert np.array_equal(visits, counts)
    assert abs(float(res.q) * 5 - w_total) <= 1e-12

    # The same 2x2 run agrees with the independent batched oracle.
    o_calls, o_visits, o_q, _, _, o_term = _ref_batched(HexState(2, False), 5, _stub_ref)
    assert o_term == 0
    assert [set(c) for c in o_calls] == [set(first), {(2, 1)}]
    assert np.array_equal(o_visits, visits) and abs(o_q - 0.5) <= 1e-12

    # (b) Empty 4x4, leaf_batch 8, sims 64 (the BRIEF's scenario), and the
    # same search run longer (up to 128 sims). SearchResult exposes only root
    # visits and q, so per-edge N and W are checked through their effects:
    # every later selection reads every edge's N and W on its path, so the
    # exact batch-by-batch evaluator trace must match an independent batched
    # oracle. A leftover virtual loss, a miscounted N anywhere in the tree, or
    # opposite W errors on two root edges (which cancel in q) all change some
    # later selection and so the trace. The oracle's own per-edge N and W are
    # checked against a recomputation from its record of backups.
    state = HexState(4, False)
    # The extension must stay clear of terminal leaves (how they mix with
    # batching is not fixed by the BRIEF): take the longest candidate the
    # oracle runs without meeting one (a 4x4 win needs at least 7 plies).
    ext = next((s for s in (128, 112, 96, 80, 72, 65) if _ref_batched(state, s, _stub_ref)[5] == 0), 64)
    for sims in (64, ext):
        rec = _Recording()
        res = MCTS(rec, leaf_batch=8).search(state, sims)
        visits = np.asarray(res.visits, dtype=np.float64)
        assert [m for m, _ in rec.calls[0]] == [[]]
        later = rec.calls[1:]
        assert any(len(call) >= 2 for call in later), [len(c) for c in rec.calls]
        for call in rec.calls:
            assert len(call) <= 8
            keys = [tuple(m) for m, _ in call]
            assert len(keys) == len(set(keys)), keys
            assert not any(term for _, term in call), "evaluator called on a terminal state"
        leaves = [m for call in later for m, _ in call]
        assert len({tuple(m) for m in leaves}) == len(leaves), "a leaf was evaluated twice"
        assert visits.sum() == sims

        o_calls, o_visits, o_q, o_root_w, o_edges, o_term = _ref_batched(state, sims, _stub_ref)
        # These searches are too shallow to reach a terminal state, so every
        # simulation ends at exactly one evaluated leaf.
        assert o_term == 0
        o_leaves = [list(m) for c in o_calls for m in c]
        assert len(o_leaves) == sims
        # Oracle self-check: its per-edge N/W equal the recomputation from
        # its backups (no virtual loss left anywhere), and every node's
        # children's N sum to the node's own visits minus 1 (its expansion).
        assert o_edges == _edges_from_leaves(4, False, o_leaves)
        for key, (N, _W) in o_edges.items():
            kids = sum(n_ for k, (n_, _) in o_edges.items() if len(k) == len(key) + 1 and k[:-1] == key)
            assert kids in (0, N - 1), (key, N, kids)

        # The implementation's trace equals the oracle's, call for call.
        got = [set(tuple(m) for m, _ in call) for call in later]
        want = [set(c) for c in o_calls]
        assert [len(c) for c in got] == [len(c) for c in want], ([len(c) for c in got], [len(c) for c in want])
        assert got == want, sims
        assert len(leaves) == sims, len(leaves)

        # Per-root-edge accounting from the implementation's own recorded
        # leaves: N per root edge equals the visits it reports, and the
        # per-edge W those backups imply equals the oracle's per-edge W.
        counts, w_total = _leaf_accounting(4, False, leaves)
        assert np.array_equal(visits, counts), (visits, counts)
        assert np.array_equal(visits, o_visits)
        implied = _edges_from_leaves(4, False, leaves)
        for a in range(17):
            if o_visits[a]:
                assert implied[(a,)] == (o_visits[a], o_root_w[a]), (a, implied[(a,)], o_root_w[a])
        assert implied == o_edges
        assert abs(float(res.q) * sims - w_total) <= 1e-9, (float(res.q) * sims, w_total)
        assert abs(float(res.q) - o_q) <= 1e-12

    # (c) leaf_batch 8 still finds the win in one.
    for n, swap_rule, moves, win in WIN_IN_ONE:
        st = HexState.from_moves(n, swap_rule, moves)
        res = MCTS(UniformEvaluator(), leaf_batch=8).search(st, 800)
        v = np.asarray(res.visits)
        assert v.sum() == 800
        assert v[win] > max(x for a, x in enumerate(v) if a != win), moves
        assert float(res.q) > 0.9, moves


# --- 7. root noise, SearchResult, terminal root -------------------------------------


def test_root_noise_is_seeded_dirichlet_mix():
    state = HexState.from_moves(3, True, [2])
    P, _ = _stub_ref(state)
    legal = np.array([a in state.legal_actions() for a in range(10)])
    k = int(legal.sum())
    assert k == 9
    alpha, frac, seed = 0.7, 0.4, 7
    res = MCTS(StubEvaluator(), dirichlet_alpha=alpha, dirichlet_frac=frac).search(
        state, 16, add_noise=True, rng=np.random.default_rng(seed)
    )
    pa = np.asarray(res.priors, dtype=np.float64)
    assert pa.shape == (10,)
    assert np.all(pa[~legal] == 0)
    assert pa.sum() == pytest.approx(1.0, abs=1e-12)
    eta = (pa - (1 - frac) * P) / frac  # the recovered noise vector
    # SPEC says only "Dirichlet(alpha) (numpy rng)": accept Generator.dirichlet
    # or the gamma-normalised draw from the same seeded generator.
    draw = np.random.default_rng(seed).dirichlet(np.full(k, alpha))
    g = np.random.default_rng(seed).gamma(alpha, size=k)
    got = np.sort(eta[legal])
    assert any(
        np.allclose(got, np.sort(d), rtol=0, atol=1e-9) for d in (draw, g / g.sum())
    ), (eta[legal], draw, g / g.sum())
    # The search itself used the noised priors: replay with the oracle from
    # res.priors at the root and stub priors below.
    v_noisy, q_noisy = _ref_search(state, 16, _stub_ref, root_priors=pa)
    assert np.array_equal(np.asarray(res.visits, dtype=np.float64), v_noisy), (res.visits, v_noisy)
    assert abs(float(res.q) - q_noisy) <= 1e-12, (float(res.q), q_noisy)
    # frac = 0 leaves the priors unchanged even with noise on.
    c = MCTS(StubEvaluator(), dirichlet_frac=0.0).search(state, 16, add_noise=True, rng=np.random.default_rng(1))
    np.testing.assert_allclose(np.asarray(c.priors, dtype=np.float64), P, rtol=0, atol=1e-15)


def test_search_result_fields_and_terminal_root_raises():
    state = HexState.from_moves(3, True, [2])
    res = MCTS(StubEvaluator()).search(state, 20)
    assert isinstance(res, SearchResult)
    assert isinstance(res.visits, np.ndarray), type(res.visits)
    visits = res.visits
    assert visits.dtype == np.float64 and visits.shape == (10,)
    assert visits[2] == 0  # occupied cell
    assert visits.sum() == 20
    np.testing.assert_allclose(np.asarray(res.priors, dtype=np.float64), _stub_ref(state)[0], rtol=0, atol=1e-15)
    terminal = HexState.from_moves(3, False, [0, 7, 3, 8, 6])
    assert terminal.is_terminal()
    with pytest.raises(ValueError):
        MCTS(StubEvaluator()).search(terminal, 8)


# --- 8. select_action --------------------------------------------------------------------


def test_select_action_argmax_and_sampling():
    rng = np.random.default_rng(0)
    cases = [
        ([1.0, 5.0, 2.0, 5.0, 0.0], 1),
        ([5.0, 5.0], 0),
        ([0.0, 0.0, 3.0], 2),
        ([2.0, 7.0, 7.0, 7.0, 1.0, 0.0], 1),
        ([0.0, 4.0, 1.0, 0.0, 9.0, 9.0, 0.0, 0.0, 0.0, 9.0], 4),
    ]

    def checked(raw, n):
        # A raw return must be an integer index in [0, n) -- no negative
        # indices that only "work" because NumPy counts them from the end.
        assert isinstance(raw, (int, np.integer)) and not isinstance(raw, (bool, np.bool_)), type(raw)
        assert 0 <= raw < n, (raw, n)
        return int(raw)

    for visits, expected in cases:
        assert checked(select_action(np.array(visits), 0, rng), len(visits)) == expected, visits
    for temperature, visits, expected in [
        (1.0, [0.0, 10.0, 30.0, 0.0, 60.0], [0.0, 0.1, 0.3, 0.0, 0.6]),
        (0.5, [0.0, 1.0, 3.0], [0.0, 0.1, 0.9]),  # proportional to visits ** 2
    ]:
        n = len(visits)
        rng = np.random.default_rng(12345)
        counts = np.zeros(n)
        drawn = []
        for _ in range(10_000):
            before = rng.bit_generator.state
            a = checked(select_action(np.array(visits), temperature, rng), n)
            assert rng.bit_generator.state != before, "select_action did not advance the supplied rng"
            drawn.append(a)
            counts[a] += 1
        # Same seed -> same draws, whatever the global random state is.
        np_state, py_state = np.random.get_state(), random.getstate()
        try:
            np.random.seed(999)
            random.seed(999)
            rng2 = np.random.default_rng(12345)
            again = [checked(select_action(np.array(visits), temperature, rng2), n) for _ in range(500)]
        finally:
            np.random.set_state(np_state)
            random.setstate(py_state)
        assert again == drawn[:500], temperature
        freq = counts / 10_000
        for a, p in enumerate(expected):
            if p == 0:
                assert counts[a] == 0, (temperature, a)
            assert abs(freq[a] - p) <= 0.05, (temperature, a, freq[a], p)
