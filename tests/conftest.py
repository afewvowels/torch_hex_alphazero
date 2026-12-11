"""Session setup shared by every test.

Test subprocesses run `sys.executable` (SPEC §2.1 interpreter rule) and
expect `hexaz` to be importable from any cwd, which the §2.1 editable install
(`pip install -e .`) provides. The orchestrator runs the suite with an
interpreter that does not carry that install (the docs venv), so here the
repo root goes on PYTHONPATH for every child process: the same single path
entry the editable install adds, nothing more. Scripts themselves keep no
sys.path logic. With the editable install present this is a no-op in effect
(both point at the same checkout).
"""

import os
from pathlib import Path

_REPO = str(Path(__file__).resolve().parents[1])

_existing = os.environ.get("PYTHONPATH", "")
if _REPO not in _existing.split(os.pathsep):
    os.environ["PYTHONPATH"] = _REPO + (os.pathsep + _existing if _existing else "")
