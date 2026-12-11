"""M7 acceptance checks: the network (BRIEF M7, hexaz/model.py), plus the
four test promises due by M7 (_dev/PROMISES.md, from R55-R58 / M6).

The M7 tests import hexaz.model INSIDE the test functions: the milestone is
not built yet, and the file must stay collectible so the promise tests
(which cover earlier milestones' code and must pass on correct code) can run.
Until M7 lands, every M7 test fails.

The JS promises (R55, R56, R57) cover web/hex.js and web/mcts.js; the test
writer may not edit web/test/*.test.js, so they run the exact assertions as
node scripts through subprocess. The pytest promise (R58) runs
scripts/make_fixtures.py in fresh temp-tree copies and proves the checkout's
fixtures are untouched.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import torch

from hexaz import runio
from hexaz.config import load_config, validate_config
from hexaz.game import HexState

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures"
TINY_CFG_PATH = REPO / "configs" / "hex4_tiny.toml"
HEX_JS_URI = (REPO / "web" / "hex.js").as_uri()
MCTS_JS_URI = (REPO / "web" / "mcts.js").as_uri()


def _param_count(net):
    return sum(p.numel() for p in net.parameters())


# --- M7 acceptance check 1: shapes for n = 4, 7, 11, values in [-1, 1] ------


def test_same_weights_give_fixed_shapes_for_n_4_7_11_and_values_in_range():
    from hexaz.model import HexNet

    torch.manual_seed(0)
    net = HexNet()  # defaults: blocks=6, channels=64
    net.eval()
    for n in (4, 7, 11):
        x = torch.full((2, 4, n, n), 0.1)
        with torch.no_grad():
            policy, value = net(x)
        assert tuple(policy.shape) == (2, n * n + 1), n
        assert tuple(value.shape) == (2, 1), n
        assert bool(torch.all(value >= -1.0)) and bool(torch.all(value <= 1.0)), n

    # The same weights must actually use the input: a net that returns a
    # constant policy/value for everything would pass the shape checks above.
    with torch.no_grad():
        policy_lo, value_lo = net(torch.full((2, 4, 4, 4), 0.0))
        policy_hi, value_hi = net(torch.full((2, 4, 4, 4), 0.7))
    assert not torch.allclose(policy_lo, policy_hi), "policy must depend on the input"
    assert not torch.allclose(value_lo, value_hi), "value must depend on the input"


# --- M7 acceptance check 2: parameter budgets -------------------------------


def test_default_net_under_600k_params_and_hex4_tiny_under_60k():
    from hexaz.model import HexNet, make_net

    tiny_cfg = load_config(TINY_CFG_PATH)  # blocks=2, channels=32, board_size=4

    n_default = _param_count(HexNet())
    n_tiny = _param_count(make_net(tiny_cfg))
    assert n_default < 600_000, n_default
    assert n_tiny < 60_000, n_tiny

    configs = {
        (blocks, channels): validate_config(
            {"run": "m7_budget", "blocks": blocks, "channels": channels}
        )
        for blocks, channels in ((1, 4), (1, 8), (1, 16), (2, 8), (3, 8))
    }
    counts = {size: _param_count(make_net(cfg)) for size, cfg in configs.items()}
    assert 0 < counts[1, 8] < counts[2, 8] < counts[3, 8], counts
    assert 0 < counts[1, 4] < counts[1, 8] < counts[1, 16], counts


# --- M7 acceptance check 3: save/load roundtrip, no .tmp_ files -------------


def test_save_then_load_gives_identical_outputs_and_leaves_no_tmp_files(
    tmp_path, monkeypatch
):
    from hexaz.model import load_net, make_net, save_checkpoint

    cfg = validate_config(
        {"run": "m7_roundtrip", "board_size": 4, "blocks": 1, "channels": 8}
    )
    torch.manual_seed(7)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(
        net.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"]
    )

    x = torch.full((2, 4, 4, 4), 0.25)
    policy, value = net(x)
    (policy.sum() + value.sum()).backward()
    optimizer.step()
    net.eval()
    with torch.no_grad():
        policy_before, value_before = net(x)

    writes = []
    real_atomic_write_bytes = runio.atomic_write_bytes

    def spy(path, data):
        writes.append(Path(path))
        return real_atomic_write_bytes(path, data)

    monkeypatch.setattr(runio, "atomic_write_bytes", spy)
    ckpt_path = tmp_path / "ckpt_0000042.pt"
    save_checkpoint(ckpt_path, net, optimizer, 42, cfg)
    assert writes == [ckpt_path]
    assert ckpt_path.is_file()
    file = torch.load(ckpt_path, weights_only=False)
    assert file["optimizer"]["state"]
    assert file["optimizer"]["state"].keys() == optimizer.state_dict()["state"].keys()
    assert not any(
        runio.is_tmp(p.name) for p in tmp_path.iterdir()
    ), "atomic writes must not leave .tmp_ files behind"

    loaded, ckpt = load_net(ckpt_path)
    assert not loaded.training
    assert isinstance(ckpt, dict)
    assert ckpt["step"] == 42
    # load_net builds the net from the stored config: same architecture.
    assert _param_count(loaded) == _param_count(net)
    with torch.no_grad():
        policy_after, value_after = loaded(x)
    assert torch.equal(policy_before, policy_after), "policy logits must be identical"
    assert torch.equal(value_before, value_after), "values must be identical"


# --- M7 acceptance check 4: the six keys and the ledger ---------------------


def test_checkpoint_keys_are_exactly_the_six_and_ledger_round_trips(tmp_path):
    from hexaz.model import load_net, make_net, save_checkpoint

    cfg = validate_config(
        {"run": "m7_ledger", "board_size": 4, "blocks": 1, "channels": 4}
    )
    torch.manual_seed(3)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(net.parameters(), lr=cfg["lr"])

    plain_path = tmp_path / "plain.pt"
    save_checkpoint(plain_path, net, optimizer, 3, cfg)
    _, ckpt = load_net(plain_path)
    assert set(ckpt) == {
        "model",
        "optimizer",
        "step",
        "config",
        "board_size",
        "ledger",
    }
    assert ckpt["step"] == 3
    assert ckpt["board_size"] == 4
    assert ckpt["ledger"] == {"shards": [], "rejected": [], "games_ingested": 0}
    assert ckpt["config"] == cfg

    ledger = {"shards": ["w_a", "w_b"], "rejected": ["w_c"], "games_ingested": 16}
    ledger_path = tmp_path / "with_ledger.pt"
    save_checkpoint(ledger_path, net, optimizer, 5, cfg, ledger=ledger)
    ledger["shards"].append("w_d")
    expected = {"shards": ["w_a", "w_b"], "rejected": ["w_c"], "games_ingested": 16}
    assert torch.load(ledger_path, weights_only=False)["ledger"] == expected
    _, ckpt_with = load_net(ledger_path)
    assert ckpt_with["ledger"] == expected
    assert set(ckpt_with) == {
        "model",
        "optimizer",
        "step",
        "config",
        "board_size",
        "ledger",
    }


# --- M7 acceptance check 5: NetEvaluator priors on an untrained net ---------


def test_untrained_net_evaluator_priors_sum_to_one_and_zero_on_illegal():
    from hexaz.mcts import NetEvaluator
    from hexaz.model import make_net

    cfg = validate_config(
        {"run": "m7_eval", "board_size": 4, "blocks": 1, "channels": 4}
    )
    torch.manual_seed(11)
    net = make_net(cfg)
    evaluator = NetEvaluator(net)

    states = [
        HexState(4, False),  # Black to move, swap off, empty board
        # White to move off an OFF-diagonal opening: the occupied cell is
        # real cell 1 = (0, 1) but canonical cell 4, so a NetEvaluator that
        # forgot decode_policy would keep a nonzero prior on real cell 1.
        HexState.from_moves(4, False, [1]),
        HexState.from_moves(4, True, [5]),  # White to move, swap available
        HexState.from_moves(4, True, [5, 16, 1]),  # White to move after swap and reply
    ]
    assert {int(s.to_move) for s in states} == {1, -1}, "both colours to move"
    assert states[2].swap_available(), "swap available in the third state"
    assert not states[3].swap_available()

    priors, values = evaluator.evaluate(states)
    assert tuple(priors.shape) == (4, 17)
    assert tuple(values.shape) == (4,)
    # Real action order: swap is 16, and the stones after [5, 16, 1]
    # occupy 5 (White, on the diagonal) and 1 (Black).
    illegal_by_state = ({16}, {1, 16}, {5}, {1, 5, 16})
    for i, (state, illegal) in enumerate(zip(states, illegal_by_state, strict=True)):
        row = priors[i]
        assert float(row.sum()) == pytest.approx(1.0, abs=1e-12), (i, state.moves)
        for a in range(17):
            if a in illegal:
                assert row[a] == 0.0, (i, state.moves, a)
            else:
                assert row[a] > 0.0, (i, state.moves, a)
        assert -1.0 <= float(values[i]) <= 1.0


# --- promise R57 / M6: the two missing M4b "play throws" assertions ---------

_R57_SCRIPT = """
import assert from 'node:assert/strict';
import { HexState, swapAction } from '__HEX_URI__';

// R44: SWAP with the rule OFF, after an opening move, must throw.
assert.throws(
  () => new HexState(3, false).play(2).play(swapAction(3)),
  Error,
  'SWAP with the rule off after an opening move must throw',
);

// R45: a play on a finished game must throw. 3x3, swap off, the White win
// [0, 2, 1, 4, 8, 6]: White stones (0,2), (1,1), (2,0) chain from column 0
// to column 2 under the §2.3 offsets. Cell 3 = (1, 0) is still empty, but
// the game is over.
const won = HexState.fromMoves(3, false, [0, 2, 1, 4, 8, 6]);
assert.equal(won.winner, -1, 'sanity: the hand-worked game is a White win');
assert.ok(won.isTerminal(), 'sanity: the game is finished');
assert.throws(() => won.play(3), Error, 'play on the finished game must throw');

// Control (kept from R57): the legal SWAP must NOT throw, so a
// throw-everything implementation cannot pass this check.
const afterSwap = HexState.fromMoves(3, true, [2]).play(swapAction(3));
assert.equal(afterSwap.toMove, 1, 'sanity: after a legal swap Black is to move');

console.log('OK');
"""


def test_promise_r57_m4b_play_throws_after_opening_and_on_finished_game(tmp_path):
    _run_node(tmp_path, _R57_SCRIPT.replace("__HEX_URI__", HEX_JS_URI))


# --- promise R55 / M6: exact completed-simulation counts on timer cancel ----

_R55_SCRIPT = """
import assert from 'node:assert/strict';
import { HexState } from '__HEX_URI__';
import { MCTS, stubEvaluate } from '__MCTS_URI__';

const sum = (values) => values.reduce((total, value) => total + value, 0);

// Case A: the timer is armed by onProgress; exactly 6 simulations complete
// (not 5, not 7): progress fires at 5, the yield at 6 lets the armed timer
// run, and the next shouldStop check ends the search.
{
  const state = new HexState(3, false);
  let stop = false;
  let timer;
  try {
    const result = await new MCTS(stubEvaluate, {}).search(state, 40, {
      progressEvery: 5,
      yieldEvery: 2,
      shouldStop: () => stop,
      onProgress: () => {
        timer ??= setTimeout(() => { stop = true; }, 0);
      },
    });
    assert.equal(result.stopped, true, 'case A: the search must stop');
    assert.equal(
      sum(result.visits),
      6,
      `case A: expected exactly 6 completed simulations, got ${sum(result.visits)}`,
    );
  } finally {
    clearTimeout(timer);
  }
}

// Case B: no onProgress; the timer is armed before the search starts. The
// default yieldEvery is 16, so the first macrotask yield is at 16 completed
// simulations; the timer runs there and the search stops at exactly 16.
{
  const state = new HexState(3, false);
  let stop = false;
  const timer = setTimeout(() => { stop = true; }, 0);
  try {
    const result = await new MCTS(stubEvaluate, {}).search(state, 40, {
      shouldStop: () => stop,
    });
    assert.equal(result.stopped, true, 'case B: the search must stop');
    assert.equal(
      sum(result.visits),
      16,
      `case B: expected exactly 16 completed simulations, got ${sum(result.visits)}`,
    );
  } finally {
    clearTimeout(timer);
  }
}

console.log('OK');
"""


def test_promise_r55_m6_timer_cancellation_completes_exactly_six_then_sixteen(tmp_path):
    script = _R55_SCRIPT.replace("__HEX_URI__", HEX_JS_URI).replace(
        "__MCTS_URI__", MCTS_JS_URI
    )
    _run_node(tmp_path, script)


# --- promise R56 / M6: the forced last cell on 2x2 --------------------------

_R56_SCRIPT = """
import assert from 'node:assert/strict';
import { HexState } from '__HEX_URI__';
import { MCTS } from '__MCTS_URI__';

// R56: the forced last cell on 2x2 after [0, 2, 1]. Every simulation ends
// in a terminal leaf, so the evaluator must be called exactly once (the
// root); visits[3] = sims and q = +1 for the side to move.
const state = HexState.fromMoves(2, false, [0, 2, 1]);
assert.deepEqual(state.legalActions(), [3], 'sanity: cell 3 is the only legal move');
assert.ok(!state.isTerminal(), 'sanity: the position is not finished');

const calls = [];
const evaluate = async (position) => {
  calls.push([...position.moves]);
  if (position.isTerminal()) {
    throw new Error('evaluator called on a terminal state');
  }
  const actions = position.legalActions();
  const priors = new Float64Array(position.n * position.n + 1);
  for (const action of actions) priors[action] = 1 / actions.length;
  return { priors, value: 0.5 };
};

const sims = 7;
const result = await new MCTS(evaluate, {}).search(state, sims);
assert.equal(
  calls.length,
  1,
  `expected exactly one evaluator call (the root), got ${calls.length}`,
);
assert.deepEqual(calls[0], [0, 2, 1], 'the single call must be the root');
assert.equal(result.visits[3], sims, 'all simulations visit the forced cell');
assert.equal(
  result.visits.reduce((total, v) => total + v, 0),
  sims,
  'every simulation lands on cell 3',
);
assert.ok(Math.abs(result.q - 1) <= 1e-12, `expected q = +1, got ${result.q}`);

console.log('OK');
"""


def test_promise_r56_m6_forced_last_cell_search_calls_evaluator_once(tmp_path):
    script = _R56_SCRIPT.replace("__HEX_URI__", HEX_JS_URI).replace(
        "__MCTS_URI__", MCTS_JS_URI
    )
    _run_node(tmp_path, script)


def _run_node(tmp_path, script):
    node = shutil.which("node")
    assert node is not None, "node must be on PATH (SPEC 2.1: Node >= 20)"
    src = tmp_path / "m7_promise_check.mjs"
    src.write_text(script, encoding="utf-8")
    proc = subprocess.run(
        [node, str(src)], capture_output=True, text=True, timeout=120
    )
    assert proc.returncode == 0, f"node check failed:\n{proc.stdout}\n{proc.stderr}"
    assert "OK" in proc.stdout


# --- promise R58 / M6: the fixture generator never writes into the checkout -


def test_promise_r58_make_fixtures_temp_tree_leaves_checkout_untouched(tmp_path):
    names = ("games.json", "encode.json", "search.json")
    committed_bytes = {name: (FIXTURES / name).read_bytes() for name in names}
    committed_mtimes = {name: (FIXTURES / name).stat().st_mtime_ns for name in names}

    # A fresh temp-tree copy of the generator. The script resolves its
    # output paths from its own location, so its copies write into the tree,
    # whatever the cwd is. Never run in the checkout.
    foreign = tmp_path / "foreign"
    foreign.mkdir()

    for run in (1, 2):
        tree = tmp_path / f"tree{run}"
        script = tree / "scripts" / "make_fixtures.py"
        script.parent.mkdir(parents=True)
        shutil.copyfile(REPO / "scripts" / "make_fixtures.py", script)
        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=tree if run == 1 else foreign,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert proc.returncode == 0, f"run {run}: {proc.stderr}"
        for name in names:
            out = tree / "tests" / "fixtures" / name
            assert out.is_file(), f"run {run}: {name} was not created"
            assert out.read_bytes() == committed_bytes[name], (
                f"run {run}: {name} differs from the committed fixture"
            )
        assert list(foreign.iterdir()) == [], (
            f"run {run}: the foreign cwd was written to"
        )

    # The checkout itself: bytes and mtimes of all three fixtures unchanged.
    for name in names:
        path = FIXTURES / name
        assert path.read_bytes() == committed_bytes[name], f"{name} changed in the checkout"
        assert path.stat().st_mtime_ns == committed_mtimes[name], (
            f"{name} mtime changed in the checkout"
        )
