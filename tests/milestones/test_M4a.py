"""M4a acceptance checks: the shared rules fixtures (BRIEF M4a, SPEC §2.3).

1. Running scripts/make_fixtures.py twice gives byte-identical files, which
   equal the committed ones (also checked from a foreign cwd: the script
   resolves its paths from its own location).
2. Every games.json entry replays through HexState with the stored winners
   (winners[i] = state.winner after move i) and final board.
3. Every encode.json entry matches encode(), legal_mask() and both canonical
   action maps.
4. The required named cases are present — swap_offdiag_3, swap_diag_5,
   swap_wins_4, and every other name in the script's NAMED_GAMES list.
5. The BRIEF's coverage: n = 3, 4, 5, 7; both colours to move; rule off;
   rule on before, at and after the swap turn; after an off-diagonal swap;
   a finished game (all-zero mask); 20 random full games at n = 7 with
   10 swap-on games where White swaps in about half.

The script subprocess runs with sys.executable (interpreter rule). The test
interpreter need not carry the editable install (the orchestrator's venv does
not), so the subprocess gets the repo root on PYTHONPATH — the same thing the
editable install provides; make_fixtures.py itself has no sys.path logic.
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

from hexaz.game import BLACK, WHITE, HexState, swap_action

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "tests" / "fixtures"
GAMES_JSON = FIXTURES / "games.json"
ENCODE_JSON = FIXTURES / "encode.json"
SCRIPT = REPO / "scripts" / "make_fixtures.py"

GAMES_KEYS = {"name", "n", "swap_rule", "moves", "winners", "final_board"}
ENCODE_KEYS = {
    "name",
    "n",
    "swap_rule",
    "moves",
    "to_move",
    "planes",
    "legal_mask",
    "to_canonical",
    "from_canonical",
}


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _load_script():
    # scripts/ is not a package; load the file directly. Importing runs no
    # side effects (main() is __main__-guarded).
    spec = importlib.util.spec_from_file_location("make_fixtures", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_script(cwd):
    env = dict(os.environ)
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(REPO) + (os.pathsep + existing if existing else "")
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )


# --- acceptance check 1: determinism, byte-identical, equals committed -----


def test_script_twice_is_byte_identical_and_matches_committed(tmp_path):
    committed = {p: p.read_bytes() for p in (GAMES_JSON, ENCODE_JSON)}
    for run in (1, 2):
        proc = _run_script(REPO)
        assert proc.returncode == 0, proc.stderr
        for path, data in committed.items():
            assert path.read_bytes() == data, f"run {run} changed {path.name}"
    # Once more from a foreign cwd: paths resolve from the script's location.
    proc = _run_script(tmp_path)
    assert proc.returncode == 0, proc.stderr
    for path, data in committed.items():
        assert path.read_bytes() == data, f"foreign-cwd run changed {path.name}"


# --- acceptance check 2: every games.json entry replays ---------------------


def test_games_fixtures_replay_through_hexstate():
    entries = _load(GAMES_JSON)
    assert len(entries) == 25  # 5 named + 20 random
    for e in entries:
        assert set(e) == GAMES_KEYS, e["name"]
        state = HexState(e["n"], e["swap_rule"])
        winners = []
        for a in e["moves"]:
            state = state.play(a)
            winners.append(int(state.winner))
        assert winners == e["winners"], e["name"]
        assert len(e["winners"]) == len(e["moves"])
        assert state.is_terminal(), f"{e['name']}: not a full game"
        assert e["winners"][-1] in (BLACK, WHITE), e["name"]
        assert e["final_board"] == [int(v) for v in state.board.reshape(-1)], e["name"]
        assert len(e["final_board"]) == e["n"] * e["n"]


# --- acceptance check 3: every encode.json entry matches the reference ------


def test_encode_fixtures_match_reference():
    for e in _load(ENCODE_JSON):
        assert set(e) == ENCODE_KEYS, e["name"]
        n = e["n"]
        state = HexState.from_moves(n, e["swap_rule"], e["moves"])
        assert e["to_move"] == int(state.to_move), e["name"]
        assert e["planes"] == [float(v) for v in state.encode().reshape(-1)], e["name"]
        assert e["legal_mask"] == [int(v) for v in state.legal_mask()], e["name"]
        actions = list(range(n * n + 1))
        assert e["to_canonical"] == [state.to_canonical_action(a) for a in actions], e["name"]
        assert e["from_canonical"] == [
            state.from_canonical_action(a) for a in actions
        ], e["name"]
        assert len(e["planes"]) == 4 * n * n
        assert len(e["legal_mask"]) == n * n + 1


# --- acceptance check 4: the required named cases ---------------------------


def test_required_named_cases_present():
    module = _load_script()
    named = {name: (n, swap_rule, moves, expected) for name, n, swap_rule, moves, expected in module.NAMED_GAMES}
    for required in ("swap_offdiag_3", "swap_diag_5", "swap_wins_4"):
        assert required in named, f"the script no longer defines {required}"
    by_name = {e["name"]: e for e in _load(GAMES_JSON)}
    for name, (n, swap_rule, moves, expected) in named.items():
        assert name in by_name, name
        e = by_name[name]
        assert (e["n"], e["swap_rule"], e["moves"]) == (n, swap_rule, moves), name
        assert e["winners"][-1] == expected, name
        if swap_rule:
            assert swap_action(n) in e["moves"], name


# --- BRIEF coverage: the 20 random games ------------------------------------


def test_random_games_coverage():
    entries = [e for e in _load(GAMES_JSON) if e["name"].startswith("random7_")]
    assert len(entries) == 20
    off = [e for e in entries if "_off_" in e["name"]]
    on = [e for e in entries if "_on_" in e["name"]]
    assert len(off) == 10 and len(on) == 10
    for e in off:
        assert e["n"] == 7 and e["swap_rule"] is False
        assert swap_action(7) not in e["moves"]
    for e in on:
        assert e["n"] == 7 and e["swap_rule"] is True
    swapped = [e for e in on if swap_action(7) in e["moves"]]
    assert 3 <= len(swapped) <= 7, "White should swap in about half of them"


# --- BRIEF coverage: the encode positions -----------------------------------


def test_encode_coverage():
    entries = _load(ENCODE_JSON)
    by_name = {e["name"]: e for e in entries}
    assert {3, 4, 5, 7} <= {e["n"] for e in entries}
    assert {e["to_move"] for e in entries} == {int(BLACK), int(WHITE)}
    assert {e["swap_rule"] for e in entries} == {True, False}
    # Rule on before, at and after the swap turn; after an off-diagonal swap.
    for name in (
        "rule_on_before_swap_5",
        "rule_on_at_swap_5",
        "rule_on_after_decline_5",
        "swap_offdiag_3",
    ):
        assert name in by_name, name
    assert by_name["rule_on_at_swap_5"]["legal_mask"][-1] == 1  # SWAP offered
    for name in ("rule_on_before_swap_5", "rule_on_after_decline_5"):
        assert by_name[name]["legal_mask"][-1] == 0
    # A finished game: all-zero mask.
    finished = [
        e["name"] for e in entries if e["legal_mask"] == [0] * (e["n"] * e["n"] + 1)
    ]
    assert finished == ["finished_3_black_wins"]
    # The off-diagonal swap position: Black's stone at (0, 2) is gone, White
    # stands at (c, r) = (2, 0), Black is to move.
    e = by_name["swap_offdiag_3"]
    assert e["moves"] == [2, 9]
    state = HexState.from_moves(e["n"], e["swap_rule"], e["moves"])
    assert state.board[0, 2] == 0 and state.board[2, 0] == WHITE
    assert e["to_move"] == int(BLACK)
    # Planes 2/3 agree with the rule and with the mask's SWAP entry.
    for e in entries:
        n = e["n"]
        p2 = e["planes"][2 * n * n: 3 * n * n]
        p3 = e["planes"][3 * n * n: 4 * n * n]
        assert set(p2) == ({1.0} if e["swap_rule"] else {0.0}), e["name"]
        offered = e["legal_mask"][-1] == 1
        assert set(p3) == ({1.0} if offered else {0.0}), e["name"]
