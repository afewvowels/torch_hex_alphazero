import os
import subprocess

from test_referee import FAILING_JS, PASSING_JS, PASSING_PY, make_tree, needs_node


@needs_node
def test_referee_runs_node_despite_inherited_test_only(tmp_path):
    root = make_tree(
        tmp_path / "repo",
        {"tests/milestones/test_M0.py": PASSING_PY, "web/test/x.test.js": FAILING_JS},
    )
    result = subprocess.run(
        ["bash", "scripts/referee.sh", "M0"],
        cwd=root,
        env={**os.environ, "NODE_OPTIONS": "--test-only"},
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.rstrip().endswith("RESULT: FAIL (node)"), result.stdout


@needs_node
def test_referee_runs_every_js_file(tmp_path):
    # R23: a failing file after a passing one must still fail the referee.
    root = make_tree(
        tmp_path / "repo",
        {
            "tests/milestones/test_M0.py": PASSING_PY,
            "web/test/a.test.js": PASSING_JS,
            "web/test/z.test.js": FAILING_JS,
        },
    )
    result = subprocess.run(
        ["bash", "scripts/referee.sh", "M0"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.rstrip().endswith("RESULT: FAIL (node)"), result.stdout


def test_exemption_ignores_inherited_nocasematch(tmp_path):
    # R24: `m12` must not become exempt under an inherited nocasematch.
    root = make_tree(tmp_path / "repo", {"tests/test_unit.py": PASSING_PY})
    for arg in ("m12", "M12 M15"):
        result = subprocess.run(
            ["bash", "scripts/referee.sh", arg],
            cwd=root,
            env={**os.environ, "BASHOPTS": "nocasematch"},
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert result.returncode == 1, (arg, result.stdout + result.stderr)
        assert result.stdout.rstrip().endswith("RESULT: FAIL (missing test)"), (arg, result.stdout)


def test_referee_accepts_python_only_tree_with_inherited_failglob(tmp_path):
    root = make_tree(tmp_path / "repo", {"tests/milestones/test_M0.py": PASSING_PY})
    result = subprocess.run(
        ["bash", "scripts/referee.sh", "M0"],
        cwd=root,
        env={**os.environ, "BASHOPTS": "failglob"},
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.rstrip().endswith("RESULT: PASS"), result.stdout
    assert "no match" not in result.stderr, result.stderr
