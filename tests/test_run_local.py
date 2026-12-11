"""Unit tests for scripts/run_local.py and scripts/bench_selfplay.py edge cases
(the M10b acceptance checks live in tests/milestones/test_M10b.py)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(f"_unit_{name}", REPO / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def rl():
    return _load("run_local")


@pytest.mark.parametrize("content", [{"pid": 0}, {"pid": -1}, {"pid": True}, {"pid": "1"}, {}])
def test_lock_with_unusable_pid_is_stale(rl, tmp_path, content):
    # pid 0 / negative must never reach os.kill (0 would signal our own group).
    lock = tmp_path / "run_local.lock"
    lock.write_text(json.dumps(content))
    assert rl._acquire_lock(lock) is True
    assert json.loads(lock.read_text()) == {"pid": rl.os.getpid()}
    rl._release_lock(lock)
    assert not lock.exists()


def test_children_exiting_0_on_their_own_end_an_untimed_run(rl, tmp_path):
    run = tmp_path / "r"
    run.mkdir()
    trainer = [sys.executable, "-c",
               "import json,sys,os; open(os.path.join(sys.argv[1],'latest.json'),'w').write('{}')",
               str(run)]
    worker = [sys.executable, "-c", "pass"]
    assert rl.supervise([trainer, worker], str(run), None, poll=0.05, grace=5,
                        ready_timeout=30) == 0
    assert (run / "STOP").exists() and not (run / "run_local.lock").exists()
    assert (run / "logs" / "0.log").is_file() and (run / "logs" / "1.log").is_file()


def test_trainer_spawn_failure_returns_1(rl, tmp_path):
    run = tmp_path / "r"
    run.mkdir()
    rc = rl.supervise([[str(tmp_path / "missing")]], str(run), 0.01, poll=0.05, grace=1,
                      ready_timeout=5)
    assert rc == 1
    assert (run / "STOP").exists() and not (run / "run_local.lock").exists()


def test_bench_rejects_zero_games():
    bench = _load("bench_selfplay")
    from hexaz.config import load_config

    with pytest.raises(ValueError):
        bench.bench(load_config(REPO / "configs" / "hex4_tiny.toml"), 0, [1])
