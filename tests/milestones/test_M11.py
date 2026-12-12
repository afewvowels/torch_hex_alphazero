"""M11 ONNX export acceptance checks and the three M10b test promises."""

from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

import pytest
import torch

from hexaz.config import load_config, validate_config
from hexaz.game import BLACK, WHITE, HexState, swap_action
from hexaz.mcts import MCTS
from hexaz.model import make_net

REPO = Path(__file__).resolve().parents[2]
TINY = REPO / "configs" / "hex4_tiny.toml"


@pytest.fixture(scope="module")
def single_torch_thread():
    previous = torch.get_num_threads()
    torch.set_num_threads(1)
    try:
        yield
    finally:
        torch.set_num_threads(previous)


@pytest.fixture(scope="module")
def exports(tmp_path_factory, single_torch_thread):
    from hexaz.export import export_onnx

    directory = tmp_path_factory.mktemp("m11_models")
    configs = {4: load_config(TINY), 7: validate_config({"run": "default"})}
    exported = {}
    for n, cfg in configs.items():
        net = make_net(cfg)
        path = directory / f"hex{n}.onnx"
        export_onnx(net, n, path)
        exported[n] = (net, path)
    return exported


def test_dev_fixture_is_repeatable_and_contains_raw_cpu_outputs(tmp_path, single_torch_thread):
    from hexaz.export import export_dev
    import onnxruntime as ort

    n = 4
    expected_cases = {
        "empty_off": (False, 0, BLACK),
        "black_mid": (False, 6, BLACK),
        "white_mid": (False, 5, WHITE),
        "white_swap_turn": (True, 1, WHITE),
        "after_swap": (True, 2, BLACK),
    }
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1

    def export_and_check(seed, stem):
        model_path = tmp_path / f"{stem}.onnx"
        fixture_path = tmp_path / f"{stem}.json"
        export_dev(n, seed, model_path, fixture_path)
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        assert fixture["n"] == n
        assert fixture["model_file"] == model_path.name
        assert fixture["model_sha256"] == hashlib.sha256(model_path.read_bytes()).hexdigest()

        cases = {case["name"]: case for case in fixture["cases"]}
        assert len(fixture["cases"]) == len(expected_cases)
        assert cases.keys() == expected_cases.keys()
        opening = cases["white_swap_turn"]["moves"]
        assert len(opening) == 1
        row, col = divmod(opening[0], n)
        assert row != col
        assert cases["after_swap"]["moves"] == opening + [swap_action(n)]

        session = ort.InferenceSession(model_path, options, providers=["CPUExecutionProvider"])
        torch.manual_seed(seed)
        reference = make_net(validate_config({"run": "dev"})).eval()
        for name, (swap_rule, plies, to_move) in expected_cases.items():
            case = cases[name]
            assert case["swap_rule"] is swap_rule
            assert len(case["moves"]) == plies
            state = HexState.from_moves(n, swap_rule, case["moves"])
            assert state.to_move == to_move
            assert state.swap_available() == (name == "white_swap_turn")
            assert len(case["logits"]) == 17
            board = state.encode().reshape(1, 4, n, n)
            logits, value = session.run(["policy_logits", "value"], {"board": board})
            assert case["logits"] == pytest.approx(list(logits[0]), abs=1e-6, rel=0)
            assert case["value"] == pytest.approx(float(value[0, 0]), abs=1e-6, rel=0)

            with torch.no_grad():
                ref_logits, ref_value = reference(torch.from_numpy(board))
            assert case["logits"] == pytest.approx(ref_logits.tolist()[0], abs=1e-4, rel=0)
            assert case["value"] == pytest.approx(ref_value.tolist()[0][0], abs=1e-4, rel=0)
        return fixture["cases"]

    first = export_and_check(0, "dev_first")
    second = export_and_check(0, "dev_second")
    for a, b in zip(first, second, strict=True):
        assert (a["name"], a["swap_rule"], a["moves"]) == (b["name"], b["swap_rule"], b["moves"])
        assert a["logits"] == pytest.approx(b["logits"], abs=1e-6, rel=0)
        assert a["value"] == pytest.approx(b["value"], abs=1e-6, rel=0)

    other_seed = export_and_check(19, "dev_other_seed")
    first_empty = next(case for case in first if case["name"] == "empty_off")
    other_empty = next(case for case in other_seed if case["name"] == "empty_off")
    assert first_empty["logits"] != pytest.approx(other_empty["logits"], abs=1e-4, rel=0)


@pytest.mark.parametrize("n", [4, 7])
def test_onnx_has_fixed_tensor_names_shapes_and_opset(exports, n):
    import onnx

    _, path = exports[n]
    model = onnx.load(path)

    def signatures(values):
        return [
            (value.name, [dim.dim_value for dim in value.type.tensor_type.shape.dim])
            for value in values
        ]

    assert signatures(model.graph.input) == [("board", [1, 4, n, n])]
    assert signatures(model.graph.output) == [
        ("policy_logits", [1, n * n + 1]),
        ("value", [1, 1]),
    ]
    assert {opset.version for opset in model.opset_import if opset.domain == ""} == {17}


@pytest.mark.parametrize(("n", "policy_shift", "value_shift"), [(4, 0, 0.25), (7, -0.5, 0)])
def test_parity_reports_max_error_for_both_heads(exports, n, policy_shift, value_shift):
    from hexaz.export import parity_check

    net, path = exports[n]
    assert 0 <= parity_check(net, path, n) < 1e-4

    boards = []

    def shift_output(_net, args, kwargs, output):
        inputs = args[0] if args else next(iter(kwargs.values()))
        first_batch = not boards
        boards.extend(inputs.tolist())
        if not first_batch:
            return output
        policy, value = output
        if policy_shift:
            first_policy = torch.cat((policy[:1, :-1], policy[:1, -1:].add(policy_shift)), dim=1)
            policy = torch.cat((first_policy, policy[1:]))
        if value_shift:
            value = torch.cat((value[:1].add(value_shift), value[1:]))
        return policy, value

    # Keep the exported graph fixed while introducing a known error in one
    # reference head on one position so averaging the errors also fails.
    hook = net.register_forward_hook(shift_output, with_kwargs=True)
    try:
        difference = parity_check(net, path, n, count=37, seed=12)
    finally:
        hook.remove()
    assert difference == pytest.approx(max(abs(policy_shift), abs(value_shift)), abs=1e-4, rel=0)
    assert len(boards) == 37
    assert {board[2][0][0] for board in boards} == {0, 1}
    assert any(board[3][0][0] == 1 and board[2][0][0] == 1 for board in boards)
    stone_planes = [
        tuple(tuple(cell for row in plane for cell in row) for plane in board[:2])
        for board in boards
    ]
    assert len(set(stone_planes)) > 2


def test_default_7x7_model_is_under_two_megabytes(exports):
    _, path = exports[7]
    assert 0 < path.stat().st_size < 2_000_000


def test_manifest_round_trips_size_and_level_metadata(tmp_path):
    from hexaz.export import write_manifest

    sizes = {
        "7": [
            {
                "level": level,
                "name": level.capitalize(),
                "file": f"hex7_{level}_{index:08x}.onnx",
                "sims": 20 * index,
                "temperature": 0.5 / index,
                "swap_modes": ["off", "on"],
                "eval": {"wins": index, "games": 10},
            }
            for index, level in enumerate(("beginner", "casual", "strong", "max"), 1)
        ],
        "9": [
            {
                "level": "dev",
                "name": "Dev",
                "file": "hex9_dev.onnx",
                "sims": 12,
                "temperature": 0,
                "swap_modes": ["on"],
                "eval": {},
            }
        ],
    }
    # Publication callers provide the model files before writing the manifest.
    for levels in sizes.values():
        for level in levels:
            (tmp_path / level["file"]).touch()
    expected = {"ort_version": "1.32.0", "sizes": deepcopy(sizes)}
    write_manifest(tmp_path, sizes, expected["ort_version"])
    path = tmp_path / "manifest.json"
    with path.open(encoding="utf-8") as stream:
        assert json.load(stream) == expected
    assert path.read_text(encoding="utf-8").removesuffix("\n") == json.dumps(
        expected, sort_keys=True, indent=1
    )


def _load_script(path, monkeypatch):
    name = f"_m11_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


def test_benchmark_prints_and_records_signed_rates(tmp_path, monkeypatch, capsys):
    script = tmp_path / "scripts" / "bench_selfplay.py"
    script.parent.mkdir()
    shutil.copyfile(REPO / "scripts" / script.name, script)
    benchmark = _load_script(script, monkeypatch)

    def measured_rows(_cfg, games, leaf_batches):
        return [
            {
                "board_size": 4,
                "sims": 64,
                "leaf_batch": batch,
                "games": games,
                "positions": 12,
                "seconds": 3.0,
                "threads": 1,
                "games_per_hour_per_core": rate,
            }
            for batch, rate in zip(leaf_batches, (-12345.6, 23456.7), strict=True)
        ]

    monkeypatch.setattr(benchmark, "bench", measured_rows)
    monkeypatch.setattr(sys, "argv", [str(script), "--config", str(TINY),
                                     "--games", "1", "--leaf-batch", "1,4"])
    benchmark.main()
    report = (tmp_path / "docs" / "BENCH.md").read_text(encoding="utf-8")
    for output in (capsys.readouterr().out, report):
        numbers = re.findall(r"[-+]?(?:\d{1,3}(?:[,_]\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?", output)
        values = [float(number.replace(",", "").replace("_", "")) for number in numbers]
        assert -12345.6 in values
        assert 23456.7 in values


def test_launcher_uses_exclusive_os_open_against_a_live_lock(tmp_path, monkeypatch):
    lock = tmp_path / "run_local.lock"
    original = json.dumps({"pid": os.getpid()})
    lock.write_text(original, encoding="utf-8")
    stop = tmp_path / "STOP"
    stop.touch()
    calls = []
    real_open = os.open

    def record_open(path, flags, *args, **kwargs):
        if not isinstance(path, int) and os.fsdecode(path) == str(lock):
            calls.append(flags)
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", record_open)
    launcher = _load_script(REPO / "scripts" / "run_local.py", monkeypatch)
    assert launcher.supervise([], tmp_path, minutes=0) == 2
    required = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    assert len(calls) == 1 and calls[0] & required == required
    assert lock.read_text(encoding="utf-8") == original
    assert stop.exists()
    assert not (tmp_path / "logs").exists()


@pytest.mark.parametrize(("sims", "games", "seconds", "rate"), [(3, 2, 8, 900), (7, 3, 6, 1800)])
def test_benchmark_rate_uses_elapsed_seconds_and_search_uses_configured_sims(
    monkeypatch, sims, games, seconds, rate
):
    benchmark = _load_script(REPO / "scripts" / "bench_selfplay.py", monkeypatch)
    cfg = validate_config({
        "run": "bench", "board_size": 2, "blocks": 1, "channels": 4,
        "sims_selfplay": sims, "swap_mix": 0.0,
    })
    ticks = iter([100, 100 + seconds])
    searches = []
    real_search = MCTS.search

    def record_search(self, state, sims, *args, **kwargs):
        searches.append((len(state.moves), sims, torch.get_num_threads()))
        return real_search(self, state, sims, *args, **kwargs)

    monkeypatch.setattr(MCTS, "search", record_search)
    previous = torch.get_num_threads()
    torch.set_num_threads(2)
    try:
        with monkeypatch.context() as clock:
            clock.setattr(time, "perf_counter", lambda: next(ticks))
            rows = benchmark.bench(cfg, games, [1])
    finally:
        torch.set_num_threads(previous)
    assert sum(ply == 0 for ply, _, _ in searches) == games
    assert {(search_sims, threads) for _, search_sims, threads in searches} == {(sims, 1)}
    assert len(rows) == 1
    assert rows[0]["games_per_hour_per_core"] == pytest.approx(rate)
