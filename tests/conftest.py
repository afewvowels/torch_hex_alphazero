"""Session setup shared by every test.

Test subprocesses run `sys.executable` (SPEC §2.1 interpreter rule) and
expect `hexaz` to be importable from any cwd, which the §2.1 editable install
(`pip install -e .`) provides. The orchestrator runs the suite with an
interpreter that does not carry that install (the docs venv), so here the
repo root goes on PYTHONPATH for every child process: the same single path
entry the editable install adds, nothing more. Scripts themselves keep no
sys.path logic. With the editable install present this is a no-op in effect
(both point at the same checkout).

It also bridges the ONNX packages from the project's `.venv` when the running
interpreter lacks them (see the block below).
"""

import atexit
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

_REPO = str(Path(__file__).resolve().parents[1])


def _prepend_pythonpath(entry):
    existing = os.environ.get("PYTHONPATH", "")
    if entry not in existing.split(os.pathsep):
        os.environ["PYTHONPATH"] = entry + (os.pathsep + existing if existing else "")


_prepend_pythonpath(_REPO)

# --- ONNX bridge (M11) -------------------------------------------------------
# `onnx` and `onnxruntime` are in requirements.txt and are installed in the
# project's own `.venv` (the §2.1 setup, and the referee's interpreter). The
# orchestrator's interpreter (the docs venv) has the same Python, torch and
# numpy but not those two packages, and can't be changed from here. If and
# only if `onnx` is missing from the running interpreter, the top-level
# packages ONNX needs and this interpreter lacks are linked from `.venv` into a
# temp dir. That dir goes on sys.path (appended, so it never shadows anything
# this interpreter already has) and on PYTHONPATH for child processes (it holds
# only those links, so torch/numpy still come from the running interpreter).
# With a complete interpreter (e.g. `.venv/bin/python`) this block does nothing.
_ONNX_TOPLEVEL = ("onnx", "onnxruntime", "google", "ml_dtypes", "flatbuffers")


def _bridge_onnx():
    if importlib.util.find_spec("onnx") is not None:
        return None
    site = (Path(_REPO) / ".venv" / "lib"
            / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages")
    if not (site / "onnx" / "__init__.py").is_file():
        return None
    bridge = Path(tempfile.mkdtemp(prefix="hexaz_onnx_bridge_"))
    atexit.register(shutil.rmtree, bridge, True)
    for name in _ONNX_TOPLEVEL:
        src = site / name
        if src.is_dir() and importlib.util.find_spec(name) is None:
            (bridge / name).symlink_to(src, target_is_directory=True)
    sys.path.append(str(bridge))
    existing = os.environ.get("PYTHONPATH", "")
    os.environ["PYTHONPATH"] = (existing + os.pathsep if existing else "") + str(bridge)
    importlib.invalidate_caches()
    return bridge


_ONNX_BRIDGE = _bridge_onnx()
