import os
import subprocess

from test_referee import FAILING_JS, PASSING_PY, make_tree, needs_node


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
