"""Deferred M0 referee test (PROMISES: R4).

The old `test_falls_back_to_python3_without_venv` skips when the system python3
lacks pytest, so on some machines the fallback path is never exercised. This
test puts a recording `python3` wrapper (delegating to the interpreter running
the tests, which has pytest) first on PATH and runs a venv-less fake tree: the
referee must use the fallback, print RESULT: PASS, and leave no .venv behind.
"""

import os
import shlex
import subprocess
import sys
from pathlib import Path

from test_referee import PASSING_PY, make_tree


def test_falls_back_to_recording_python3_on_path(tmp_path):
    root = make_tree(tmp_path / "repo", {"tests/milestones/test_M0.py": PASSING_PY}, venv=False)
    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    marker = tmp_path / "python3_used"
    fake_py3 = fakebin / "python3"
    fake_py3.write_text(
        "#!/usr/bin/env bash\n"
        f"touch {shlex.quote(str(marker))}\n"
        f"exec {shlex.quote(sys.executable)} \"$@\"\n"
    )
    fake_py3.chmod(0o755)
    env = {**os.environ, "PATH": f"{fakebin}{os.pathsep}{os.environ.get('PATH', '')}"}
    proc = subprocess.run(
        ["bash", str(root / "scripts" / "referee.sh"), "M0"],
        cwd=root, env=env, capture_output=True, text=True, timeout=300,
    )
    last = proc.stdout.strip().splitlines()[-1]
    assert (proc.returncode, last) == (0, "RESULT: PASS"), proc.stdout + proc.stderr
    assert marker.exists(), "referee did not take the python3 fallback path"
    # Sanity: the tree really had no venv, so the fallback was the only option.
    assert not (root / ".venv").exists()
