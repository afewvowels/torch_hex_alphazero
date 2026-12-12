"""Unit tests for hexaz/export.py (M11), beyond tests/milestones/test_M11.py.

The ONNX-free parts (manifest validation, dev cases, parity positions) always
run; the ones that need `onnx`/`onnxruntime` skip if those aren't installed.
"""

import json
import subprocess
import sys

import pytest
import torch

from hexaz import export
from hexaz.config import load_config, validate_config
from hexaz.game import BLACK, WHITE, HexState, swap_action
from hexaz.model import make_net, save_checkpoint
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------- dev cases


@pytest.mark.parametrize("n", range(export.DEV_MIN_N, 14))
def test_dev_cases_are_legal_and_have_the_specified_shape(n):
    expected = {
        "empty_off": (False, 0, BLACK, False),
        "black_mid": (False, 6, BLACK, False),
        "white_mid": (False, 5, WHITE, False),
        "white_swap_turn": (True, 1, WHITE, True),
        "after_swap": (True, 2, BLACK, False),
    }
    assert [name for name, _, _ in export.DEV_CASES] == list(expected)
    for name, swap_rule, moves in export.DEV_CASES:
        actions = export.dev_case_moves(n, moves)
        state = HexState.from_moves(n, swap_rule, actions)
        rule, plies, to_move, swap_avail = expected[name]
        assert swap_rule is rule
        assert len(actions) == plies
        assert state.to_move == to_move
        assert state.swap_available() is swap_avail
        assert not state.is_terminal()
    opening = export.dev_case_moves(n, dict((c[0], c[2]) for c in export.DEV_CASES)["white_swap_turn"])
    r, c = divmod(opening[0], n)
    assert r != c
    after = export.dev_case_moves(n, dict((c[0], c[2]) for c in export.DEV_CASES)["after_swap"])
    assert after == opening + [swap_action(n)]


@pytest.mark.parametrize("n", [2, 3, 14])
def test_export_dev_rejects_unsupported_sizes(tmp_path, n):
    with pytest.raises(ValueError):
        export.export_dev(n, 0, tmp_path / "m.onnx", tmp_path / "f.json")
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------- parity positions


@pytest.mark.parametrize("n", [4, 7])
def test_parity_positions_cover_both_colours_rules_and_swap_turns(n):
    states = export.parity_positions(n, 50, 0)
    assert len(states) == 50
    assert {s.swap_rule for s in states} == {False, True}
    assert {s.to_move for s in states} == {BLACK, WHITE}
    assert any(s.swap_available() for s in states)
    assert not any(s.is_terminal() for s in states)
    again = export.parity_positions(n, 50, 0)
    assert [s.moves for s in states] == [s.moves for s in again]
    other = export.parity_positions(n, 50, 1)
    assert [s.moves for s in states] != [s.moves for s in other]


# ---------------------------------------------------------------- manifest


def _entry(level="beginner", file="hex7_beginner_0123abcd.onnx", modes=("off", "on")):
    return {"level": level, "name": level.capitalize(), "file": file, "sims": 8,
            "temperature": 0.0, "swap_modes": list(modes), "eval": {}}


def test_manifest_is_sorted_indent_1_and_atomic(tmp_path):
    (tmp_path / "hex7_beginner_0123abcd.onnx").touch()
    export.write_manifest(tmp_path, {7: [_entry()]}, "1.2.3")
    text = (tmp_path / "manifest.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert data == {"ort_version": "1.2.3", "sizes": {"7": [_entry()]}}
    assert text == json.dumps(data, sort_keys=True, indent=1) + "\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "hex7_beginner_0123abcd.onnx", "manifest.json"]


@pytest.mark.parametrize("sizes, error", [
    ({"7": [_entry()]}, None),
    ({"7": [_entry(file="missing.onnx")]}, FileNotFoundError),
    ({"7": [_entry(level="hard")]}, ValueError),
    ({"7": [_entry(file="../x.onnx")]}, ValueError),
    ({"7": [_entry(modes=("maybe",))]}, ValueError),
    ({"7": [_entry(modes=())]}, ValueError),
    ({"7": [_entry(), _entry(level="max", modes=("on",))]}, ValueError),
    ({"7": [{**_entry(), "extra": 1}]}, ValueError),
    ({"7": []}, ValueError),
    ({"x": [_entry()]}, ValueError),
    ({}, ValueError),
])
def test_manifest_validation(tmp_path, sizes, error):
    (tmp_path / "hex7_beginner_0123abcd.onnx").touch()
    if error is None:
        export.write_manifest(tmp_path, sizes, "1.2.3")
        assert (tmp_path / "manifest.json").exists()
    else:
        with pytest.raises(error):
            export.write_manifest(tmp_path, sizes, "1.2.3")
        assert not (tmp_path / "manifest.json").exists()


def test_manifest_rejects_empty_ort_version(tmp_path):
    (tmp_path / "hex7_beginner_0123abcd.onnx").touch()
    with pytest.raises(ValueError):
        export.write_manifest(tmp_path, {"7": [_entry()]}, "")


# --------------------------------------------------- export (needs ONNX)


def test_export_onnx_failure_leaves_no_files(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        Path(args[2]).write_bytes(b"partial")
        raise RuntimeError("export failed")

    monkeypatch.setattr(torch.onnx, "export", boom)
    out = tmp_path / "m.onnx"
    with pytest.raises(RuntimeError):
        export.export_onnx(make_net(validate_config({"run": "t", "blocks": 1, "channels": 4})), 3, out)
    assert list(tmp_path.iterdir()) == []


def test_export_onnx_uses_the_torchscript_exporter_and_fixed_names(tmp_path, monkeypatch):
    seen = {}

    # Same keyword as the real exporter, so export_onnx's signature check sees it.
    def record(model, args, f, *, dynamo=True, **kwargs):
        seen.update(kwargs, dynamo=dynamo, shape=tuple(args[0].shape), training=model.training)
        Path(f).write_bytes(b"model")

    monkeypatch.setattr(torch.onnx, "export", record)
    net = make_net(validate_config({"run": "t", "blocks": 1, "channels": 4}))
    net.train()
    export.export_onnx(net, 5, tmp_path / "sub" / "m.onnx")
    assert (tmp_path / "sub" / "m.onnx").read_bytes() == b"model"
    assert seen["shape"] == (1, 4, 5, 5)
    assert seen["training"] is False
    assert seen["input_names"] == ["board"]
    assert seen["output_names"] == ["policy_logits", "value"]
    assert seen["opset_version"] == 17
    assert seen["dynamo"] is False


def test_checkpoint_cli_exports_at_the_checkpoint_board_size(tmp_path):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    import onnx

    cfg = load_config(REPO / "configs" / "hex4_tiny.toml")
    torch.manual_seed(3)
    net = make_net(cfg)
    opt = torch.optim.Adam(net.parameters())
    ckpt = tmp_path / "ckpt_0000000.pt"
    save_checkpoint(ckpt, net, opt, 0, cfg)
    out = tmp_path / "out.onnx"
    proc = subprocess.run(
        [sys.executable, "-m", "hexaz.export", str(ckpt), str(out)],
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stderr
    dims = [d.dim_value for d in onnx.load(out).graph.input[0].type.tensor_type.shape.dim]
    assert dims == [1, 4, 4, 4]


def test_dev_cli_writes_model_and_fixture(tmp_path):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    out = tmp_path / "models" / "hex5_dev.onnx"
    fixture = tmp_path / "spike" / "fixture_5.json"
    proc = subprocess.run(
        [sys.executable, "-m", "hexaz.export", "dev", "--n", "5", "--seed", "0",
         "--out", str(out), "--fixture", str(fixture)],
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(fixture.read_text(encoding="utf-8"))
    assert data["model_file"] == "hex5_dev.onnx" and data["n"] == 5
    assert all(len(c["logits"]) == 26 for c in data["cases"])


def test_parity_check_detects_a_changed_net(tmp_path):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    cfg = validate_config({"run": "t", "board_size": 4, "blocks": 1, "channels": 8})
    torch.manual_seed(0)
    net = make_net(cfg)
    path = tmp_path / "m.onnx"
    export.export_onnx(net, 4, path)
    assert export.parity_check(net, path, 4) < 1e-4
    with torch.no_grad():
        net.swap_logit.bias.add_(0.5)
    assert export.parity_check(net, path, 4) == pytest.approx(0.5, abs=1e-4)


# ------------------------------- parity-gated replace (R94, R96 / M12 promise)


def _fake_exporter(monkeypatch, diff):
    """export_onnx writes b'new model'; parity_check returns `diff`."""
    def fake_export(net, n, out_path):
        Path(out_path).write_bytes(b"new model")

    monkeypatch.setattr(export, "export_onnx", fake_export)
    monkeypatch.setattr(export, "parity_check", lambda *a, **k: diff)


def _tiny_checkpoint(tmp_path):
    cfg = validate_config({"run": "t", "board_size": 4, "blocks": 1, "channels": 4})
    net = make_net(cfg)
    ckpt = tmp_path / "ckpt_0000000.pt"
    save_checkpoint(ckpt, net, torch.optim.Adam(net.parameters()), 0, cfg)
    return ckpt


@pytest.mark.parametrize("diff", [1e-3, float("nan"), float("inf")])
def test_checkpoint_cli_parity_failure_keeps_the_existing_file(tmp_path, monkeypatch, diff):
    ckpt = _tiny_checkpoint(tmp_path)
    out = tmp_path / "out" / "m.onnx"
    out.parent.mkdir()
    out.write_bytes(b"good old model")
    _fake_exporter(monkeypatch, diff)
    assert export.main([str(ckpt), str(out)]) == 1
    assert out.read_bytes() == b"good old model"
    assert [p.name for p in out.parent.iterdir()] == ["m.onnx"]


def test_checkpoint_cli_parity_pass_replaces_the_file(tmp_path, monkeypatch):
    ckpt = _tiny_checkpoint(tmp_path)
    out = tmp_path / "out" / "m.onnx"
    out.parent.mkdir()
    out.write_bytes(b"good old model")
    _fake_exporter(monkeypatch, 1e-6)
    assert export.main([str(ckpt), str(out)]) == 0
    assert out.read_bytes() == b"new model"
    assert [p.name for p in out.parent.iterdir()] == ["m.onnx"]


def test_export_dev_parity_failure_leaves_no_files(tmp_path, monkeypatch):
    _fake_exporter(monkeypatch, float("nan"))
    out = tmp_path / "models" / "hex4_dev.onnx"
    fixture = tmp_path / "spike" / "fixture_4.json"
    with pytest.raises(RuntimeError):
        export.export_dev(4, 0, out, fixture)
    assert list(out.parent.iterdir()) == []
    assert not fixture.exists()


def test_parity_check_reports_nan_outputs_as_infinite(tmp_path):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    cfg = validate_config({"run": "t", "board_size": 4, "blocks": 1, "channels": 8})
    net = make_net(cfg)
    path = tmp_path / "m.onnx"
    export.export_onnx(net, 4, path)
    with torch.no_grad():
        net.swap_logit.bias.fill_(float("nan"))
    assert export.parity_check(net, path, 4) == float("inf")
