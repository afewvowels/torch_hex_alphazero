import math
import shutil
from pathlib import Path

import pytest

from hexaz import config
from hexaz.config import DEFAULTS, load_config, save_config, validate_config

REPO = Path(__file__).resolve().parent.parent
CONFIGS = REPO / "configs"

SPEC_DEFAULTS = {
    "board_size": 7,
    "swap_mix": 0.5,
    "blocks": 6,
    "channels": 64,
    "sims_selfplay": 200,
    "c_puct": 1.5,
    "dirichlet_alpha": 0.3,
    "dirichlet_frac": 0.25,
    "leaf_batch": 8,
    "temp_moves": 8,
    "games_per_shard": 8,
    "batch_size": 256,
    "lr": 0.001,
    "weight_decay": 0.0001,
    "window_games": 5000,
    "min_buffer_games": 50,
    "steps_per_game": 4,
    "ckpt_every": 500,
    "seed": 0,
}

TINY = {
    "board_size": 4,
    "blocks": 2,
    "channels": 32,
    "sims_selfplay": 64,
    "swap_mix": 0.0,
    "batch_size": 128,
    "window_games": 2000,
    "ckpt_every": 200,
    "min_buffer_games": 20,
}


def test_defaults_match_spec():
    assert DEFAULTS == SPEC_DEFAULTS
    assert "run" not in DEFAULTS
    for k, v in SPEC_DEFAULTS.items():
        assert type(DEFAULTS[k]) is type(v), k


def test_run_name_re():
    assert config.RUN_NAME_RE == r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"


def test_validate_minimal_equals_defaults_plus_run():
    assert validate_config({"run": "x"}) == {**DEFAULTS, "run": "x"}


def test_validate_does_not_mutate_input():
    d = {"run": "x", "lr": 1}
    validate_config(d)
    assert d == {"run": "x", "lr": 1}


def test_missing_run_raises():
    with pytest.raises(ValueError, match="run"):
        validate_config({})
    with pytest.raises(ValueError, match="run"):
        validate_config({"board_size": 5})


@pytest.mark.parametrize(
    "extra, key",
    [
        ({"bogus": 1}, "bogus"),
        ({"sims_selfplay": 0}, "sims_selfplay"),
        ({"leaf_batch": 0}, "leaf_batch"),
        ({"board_size": 14}, "board_size"),
        ({"board_size": 1}, "board_size"),
        ({"board_size": True}, "board_size"),
        ({"board_size": 7.0}, "board_size"),
        ({"blocks": 0}, "blocks"),
        ({"channels": 0}, "channels"),
        ({"temp_moves": -1}, "temp_moves"),
        ({"games_per_shard": 0}, "games_per_shard"),
        ({"batch_size": 0}, "batch_size"),
        ({"window_games": 0}, "window_games"),
        ({"min_buffer_games": 0}, "min_buffer_games"),
        ({"steps_per_game": 0}, "steps_per_game"),
        ({"ckpt_every": 0}, "ckpt_every"),
        ({"seed": -1}, "seed"),
        ({"lr": math.nan}, "lr"),
        ({"lr": math.inf}, "lr"),
        ({"lr": 0.0}, "lr"),
        ({"lr": "0.1"}, "lr"),
        ({"lr": True}, "lr"),
        ({"swap_mix": 1.5}, "swap_mix"),
        ({"swap_mix": -0.1}, "swap_mix"),
        ({"c_puct": 0}, "c_puct"),
        ({"dirichlet_alpha": 0.0}, "dirichlet_alpha"),
        ({"dirichlet_frac": 1.01}, "dirichlet_frac"),
        ({"weight_decay": -1e-9}, "weight_decay"),
        ({"min_buffer_games": 100, "window_games": 50}, "min_buffer_games"),
        ({"run": "../x"}, "run"),
        ({"run": "a/b"}, "run"),
        ({"run": ""}, "run"),
        ({"run": "_x"}, "run"),
        ({"run": "x\n"}, "run"),
        ({"run": "a" * 65}, "run"),
        ({"run": 5}, "run"),
    ],
)
def test_invalid_values_raise_naming_key(extra, key):
    d = {"run": "x", **extra}
    with pytest.raises(ValueError) as exc:
        validate_config(d)
    assert key in str(exc.value)


def test_boundaries_accepted():
    cfg = validate_config(
        {
            "run": "A" + "b" * 63,
            "board_size": 2,
            "temp_moves": 0,
            "seed": 0,
            "swap_mix": 1,
            "dirichlet_frac": 0,
            "weight_decay": 0,
            "min_buffer_games": 7,
            "window_games": 7,
        }
    )
    assert cfg["board_size"] == 2
    validate_config({"run": "x", "board_size": 13})


def test_int_accepted_as_float_and_stored_as_float():
    cfg = validate_config({"run": "x", "lr": 1, "swap_mix": 0, "c_puct": 2})
    assert cfg["lr"] == 1.0 and type(cfg["lr"]) is float
    assert type(cfg["swap_mix"]) is float
    assert type(cfg["c_puct"]) is float


@pytest.mark.parametrize("stem", ["hex4_tiny", "hex5_smoke", "hex7_short"])
def test_committed_configs_load(stem):
    cfg = load_config(CONFIGS / f"{stem}.toml")
    expected = {**DEFAULTS, "run": stem}
    if stem == "hex4_tiny":
        expected.update(TINY)
    elif stem == "hex5_smoke":
        expected.update(TINY, board_size=5, swap_mix=0.5)
    assert cfg == expected


def test_save_load_roundtrip(tmp_path):
    cfg = load_config(CONFIGS / "hex5_smoke.toml")
    cfg["lr"] = 3.0e-4
    cfg["c_puct"] = 1.25
    cfg["weight_decay"] = 1e-05
    out = tmp_path / "saved.toml"
    save_config(cfg, out)
    assert load_config(out) == cfg
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tmp_")]


def test_save_config_format(tmp_path):
    out = tmp_path / "c.toml"
    save_config({"run": "abc", "lr": 1}, out)
    lines = out.read_text().splitlines()
    assert 'run = "abc"' in lines
    assert "lr = 1.0" in lines
    assert "board_size = 7" in lines


def test_save_config_rejects_invalid(tmp_path):
    with pytest.raises(ValueError, match="board_size"):
        save_config({"run": "x", "board_size": 99}, tmp_path / "c.toml")
    assert not list(tmp_path.iterdir())


def test_save_config_uses_runio_atomic_write(tmp_path, monkeypatch):
    calls = []
    real = config.runio.atomic_write_bytes

    def spy(path, data):
        calls.append(Path(path))
        real(path, data)

    monkeypatch.setattr("hexaz.runio.atomic_write_bytes", spy)
    save_config({"run": "x"}, tmp_path / "c.toml")
    assert calls == [tmp_path / "c.toml"]


def test_renamed_copy_keeps_persisted_run(tmp_path):
    src = tmp_path / "other.toml"
    shutil.copy(CONFIGS / "hex4_tiny.toml", src)
    cfg = load_config(src)
    assert cfg["run"] == "other"

    saved = tmp_path / "runs" / "other" / "config.toml"
    saved.parent.mkdir(parents=True)
    save_config(cfg, saved)
    assert load_config(saved)["run"] == "other"

    moved = tmp_path / "runs" / "third" / "config.toml"
    moved.parent.mkdir(parents=True)
    saved.rename(moved)
    assert load_config(moved)["run"] == "other"


def test_load_config_explicit_run_wins_over_stem(tmp_path):
    p = tmp_path / "file_stem.toml"
    p.write_text('run = "named"\nboard_size = 5\n')
    assert load_config(p)["run"] == "named"


def test_load_config_unknown_key(tmp_path):
    p = tmp_path / "x.toml"
    p.write_text("bogus = 1\n")
    with pytest.raises(ValueError, match="bogus"):
        load_config(p)


def test_load_config_bad_stem(tmp_path):
    p = tmp_path / "bad.name.toml"  # stem "bad.name" doesn't match RUN_NAME_RE
    p.write_text("")
    with pytest.raises(ValueError, match="run"):
        load_config(p)
