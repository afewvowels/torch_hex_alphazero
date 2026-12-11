"""Ordinary unit tests for hexaz/model.py (M7).

The milestone grader is tests/milestones/test_M7.py (read-only); these
complement it with the hand-derived parameter budget, architecture boundary
behaviour and checkpoint semantics.

The parameter-count formula asserted below is derived by hand from the BRIEF
M7 layer list (C = channels, B = blocks; BatchNorm running statistics are
buffers, not parameters, and no layer depends on the board size n):

  stem:        Conv2d(4, C, 3): 4*C*9 + C,  BN(C): 2C            -> 39C
  block x B:   2*(Conv2d(C, C, 3): C*C*9 + C) + 2*BN(C): 4C      -> B*(18C^2 + 6C)
  policy head: Conv2d(C, 2, 1): 2C + 2,  BN(2): 4,
               Conv2d(2, 1, 1): 3,  swap Linear(C, 1): C + 1     -> 3C + 10
  value head:  Linear(C, 64): 64C + 64,  Linear(64, 1): 65       -> 64C + 129
  total:       18*B*C^2 + (106 + 6*B)*C + 139
"""

from pathlib import Path

import pytest
import torch

from hexaz import runio
from hexaz.config import load_config, validate_config
from hexaz.game import HexState
from hexaz.mcts import NetEvaluator
from hexaz.model import HexNet, load_net, make_net, save_checkpoint

REPO = Path(__file__).resolve().parents[1]
TINY_CFG_PATH = REPO / "configs" / "hex4_tiny.toml"


def _param_count(net):
    return sum(p.numel() for p in net.parameters())


def _expected_params(blocks, channels):
    """Hand-derived from the BRIEF M7 layer list (see module docstring)."""
    return 18 * blocks * channels * channels + (106 + 6 * blocks) * channels + 139


# --- architecture: parameter budget (hand-derived, pins the layer list) -----


@pytest.mark.parametrize("blocks,channels", [(1, 1), (1, 4), (2, 8), (3, 5), (6, 64)])
def test_parameter_count_matches_hand_derived_formula(blocks, channels):
    net = HexNet(blocks=blocks, channels=channels)
    assert _param_count(net) == _expected_params(blocks, channels)


def test_acceptance_budgets_default_and_hex4_tiny():
    default = _param_count(HexNet())
    assert default < 600_000, default
    # BRIEF M7: the default net is "fp32 under ~2.4 MB".
    assert default * 4 < 2_400_000, default
    tiny_cfg = load_config(TINY_CFG_PATH)
    assert (tiny_cfg["blocks"], tiny_cfg["channels"]) == (2, 32)
    tiny = _param_count(make_net(tiny_cfg))
    assert tiny < 60_000, tiny


def test_make_net_uses_config_blocks_and_channels():
    cfg = validate_config({"run": "model_units", "blocks": 3, "channels": 5})
    net = make_net(cfg)
    assert isinstance(net, HexNet)
    assert len(net.blocks) == 3
    assert _param_count(net) == _expected_params(3, 5)
    tiny = make_net(load_config(TINY_CFG_PATH))
    assert _param_count(tiny) == _expected_params(2, 32)


# --- forward behaviour: shapes, bounds, dependence, determinism -------------


def test_same_weights_shape_and_range_for_every_board_size():
    torch.manual_seed(0)
    net = HexNet(blocks=2, channels=8)
    net.eval()
    gen = torch.Generator().manual_seed(1)
    for n in range(2, 14):  # every legal board size, same weights
        x = torch.randn(2, 4, n, n, generator=gen)
        with torch.no_grad():
            policy, value = net(x)
        assert tuple(policy.shape) == (2, n * n + 1), n
        assert tuple(value.shape) == (2, 1), n
        assert bool(torch.isfinite(policy).all()) and bool(torch.isfinite(value).all()), n
        assert bool((value >= -1.0).all() and (value <= 1.0).all()), n


def test_extreme_inputs_stay_bounded_and_finite():
    torch.manual_seed(2)
    net = HexNet(blocks=1, channels=4)
    net.eval()
    x = 1.0e3 * torch.randn(2, 4, 4, 4, generator=torch.Generator().manual_seed(3))
    with torch.no_grad():
        policy, value = net(x)
    assert bool(torch.isfinite(policy).all())
    assert bool((value.abs() <= 1.0).all())


def test_output_depends_on_input_and_is_deterministic_per_seed():
    x_lo = torch.full((2, 4, 4, 4), 0.0)
    x_hi = torch.full((2, 4, 4, 4), 0.7)
    torch.manual_seed(4)
    net_a = HexNet(blocks=2, channels=8)
    torch.manual_seed(4)
    net_b = HexNet(blocks=2, channels=8)
    net_a.eval()
    net_b.eval()
    with torch.no_grad():
        pa_lo, va_lo = net_a(x_lo)
        pa_hi, va_hi = net_a(x_hi)
        pb_lo, vb_lo = net_b(x_lo)
    assert not torch.allclose(pa_lo, pa_hi), "policy must depend on the input"
    assert not torch.allclose(va_lo, va_hi), "value must depend on the input"
    assert torch.equal(pa_lo, pb_lo)
    assert torch.equal(va_lo, vb_lo)


def test_train_mode_batch_one_smallest_board():
    """BatchNorm must not require a big batch: 1x4x2x2 trains end to end."""
    torch.manual_seed(7)
    net = HexNet(blocks=1, channels=4)
    net.train()
    x = torch.randn(1, 4, 2, 2, generator=torch.Generator().manual_seed(8))
    policy, value = net(x)
    (policy.sum() + value.sum()).backward()
    assert tuple(policy.shape) == (1, 5)
    assert tuple(value.shape) == (1, 1)
    assert all(p.grad is not None for p in net.parameters())


def test_backward_reaches_every_parameter_with_finite_gradients():
    torch.manual_seed(5)
    net = HexNet(blocks=2, channels=8)
    net.train()
    x = torch.randn(2, 4, 4, 4, generator=torch.Generator().manual_seed(6))
    policy, value = net(x)
    (policy.sum() + value.sum()).backward()
    missing = [name for name, p in net.named_parameters() if p.grad is None]
    assert missing == [], missing
    for name, p in net.named_parameters():
        grad = p.grad
        assert grad is not None, name
        assert bool(torch.isfinite(grad).all()), name


# --- checkpoints: one atomic write, six keys, identical outputs -------------


def test_save_then_load_identical_outputs_single_atomic_write_no_tmp(
    tmp_path, monkeypatch
):
    cfg = validate_config(
        {"run": "model_rt", "board_size": 4, "blocks": 1, "channels": 8}
    )
    torch.manual_seed(9)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(
        net.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"]
    )
    x = torch.full((2, 4, 4, 4), 0.25)
    policy, value = net(x)  # train mode: updates the BN running stats too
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
    ckpt_path = tmp_path / "ckpt_0000009.pt"
    save_checkpoint(ckpt_path, net, optimizer, 9, cfg)
    assert writes == [ckpt_path], "exactly one atomic write, to the checkpoint"
    assert ckpt_path.is_file()
    assert not any(
        runio.is_tmp(p.name) for p in tmp_path.iterdir()
    ), "atomic writes must not leave .tmp_ files behind"

    file = torch.load(ckpt_path, weights_only=False)
    assert set(file) == {
        "model",
        "optimizer",
        "step",
        "config",
        "board_size",
        "ledger",
    }
    assert file["step"] == 9
    assert file["board_size"] == 4
    assert file["config"] == cfg
    assert file["optimizer"]["state"], "the step above must populate Adam state"
    assert file["ledger"] == {"shards": [], "rejected": [], "games_ingested": 0}

    loaded, ckpt = load_net(ckpt_path)
    assert not loaded.training
    assert isinstance(ckpt, dict)
    assert ckpt["step"] == 9
    assert _param_count(loaded) == _param_count(net)
    with torch.no_grad():
        policy_after, value_after = loaded(x)
    assert torch.equal(policy_before, policy_after), "policy logits must be identical"
    assert torch.equal(value_before, value_after), "values must be identical"


def test_ledger_defaults_empty_and_given_ledger_is_copied(tmp_path):
    cfg = validate_config(
        {"run": "model_ledger", "board_size": 5, "blocks": 1, "channels": 4}
    )
    torch.manual_seed(10)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(net.parameters(), lr=cfg["lr"])

    plain = tmp_path / "plain.pt"
    save_checkpoint(plain, net, optimizer, 0, cfg)
    _, ckpt = load_net(plain)
    assert set(ckpt) == {
        "model",
        "optimizer",
        "step",
        "config",
        "board_size",
        "ledger",
    }
    assert ckpt["ledger"] == {"shards": [], "rejected": [], "games_ingested": 0}
    assert ckpt["step"] == 0
    assert ckpt["board_size"] == 5

    ledger = {"shards": ["w_a", "w_b"], "rejected": ["w_c"], "games_ingested": 16}
    path = tmp_path / "ledger.pt"
    save_checkpoint(path, net, optimizer, 5, cfg, ledger=ledger)
    ledger["shards"].append("w_d")  # mutate the caller's dict after the save
    ledger["games_ingested"] = 99
    expected = {"shards": ["w_a", "w_b"], "rejected": ["w_c"], "games_ingested": 16}
    assert torch.load(path, weights_only=False)["ledger"] == expected
    _, ckpt_with = load_net(path)
    assert ckpt_with["ledger"] == expected
    assert ckpt_with["step"] == 5


# --- integration with the M5 NetEvaluator (acceptance check 5) --------------


def test_untrained_net_evaluator_priors_legal_and_bounded():
    cfg = validate_config(
        {"run": "model_eval", "board_size": 3, "blocks": 1, "channels": 4}
    )
    torch.manual_seed(11)
    evaluator = NetEvaluator(make_net(cfg))
    states = [
        HexState(3, False),  # Black to move, empty board, swap off
        HexState.from_moves(3, False, [1]),  # White to move, swap off
        HexState.from_moves(3, True, [1]),  # White to move, swap available
        # Post-swap (opening cell 1 = (0, 1) swaps to White at (1, 0) = cell
        # 3), then a Black reply; White to move, swap gone. An off-diagonal
        # swap, so the canonical view is a genuine transpose of the real one.
        HexState.from_moves(3, True, [1, 9, 4]),
    ]
    assert {int(s.to_move) for s in states} == {1, -1}, "both colours to move"
    assert states[2].swap_available()
    assert not states[3].swap_available()

    priors, values = evaluator.evaluate(states)
    assert tuple(priors.shape) == (4, 10)
    assert tuple(values.shape) == (4,)
    illegal_by_state = ({9}, {1, 9}, {1}, {3, 4, 9})
    for i, (state, illegal) in enumerate(zip(states, illegal_by_state, strict=True)):
        row = priors[i]
        assert float(row.sum()) == pytest.approx(1.0, abs=1e-12), (i, state.moves)
        for a in range(10):
            if a in illegal:
                assert row[a] == 0.0, (i, state.moves, a)
            else:
                assert row[a] > 0.0, (i, state.moves, a)
        assert -1.0 <= float(values[i]) <= 1.0