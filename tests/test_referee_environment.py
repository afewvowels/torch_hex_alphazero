import os
import subprocess

from test_referee import FAILING_PY, make_tree


def test_referee_runs_pytest_despite_inherited_collect_only(tmp_path):
    root = make_tree(tmp_path / "repo", {"tests/milestones/test_M0.py": FAILING_PY})
    result = subprocess.run(
        ["bash", "scripts/referee.sh", "M0"],
        cwd=root,
        env={**os.environ, "PYTEST_ADDOPTS": "--collect-only"},
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.rstrip().endswith("RESULT: FAIL (pytest)"), result.stdout
