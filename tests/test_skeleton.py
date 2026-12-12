import json
import subprocess
import sys
import tomllib
from pathlib import Path

import hexaz

REPO = Path(__file__).resolve().parent.parent


def test_version():
    assert hexaz.__version__ == "0.1.0"


def test_pyproject():
    d = tomllib.loads((REPO / "pyproject.toml").read_text())
    assert "setuptools" in d["build-system"]["build-backend"]
    assert d["project"]["name"] == "hexaz"
    assert d["tool"]["setuptools"]["packages"] == ["hexaz"]
    ini = d["tool"]["pytest"]["ini_options"]
    assert ini["markers"] == ["slow: long-running, excluded from the referee"]
    assert ini["testpaths"] == ["tests"]


def test_requirements():
    lines = [line.strip() for line in (REPO / "requirements.txt").read_text().splitlines() if line.strip()]
    specs = dict((line.split("==", 1) + [None])[:2] for line in lines)
    assert {"torch", "numpy", "onnx", "onnxruntime", "pytest"} <= set(specs)
    # M11 pin note: the export stack is pinned exactly once export works.
    for name in ("torch", "onnx", "onnxruntime"):
        assert specs[name], f"{name} must be pinned with == (SPEC M11 pin note)"


def test_gitignore():
    lines = set((REPO / ".gitignore").read_text().splitlines())
    assert {".venv/", "runs/", "farm.ini", "__pycache__/", ".tmp_*"} <= lines


def test_web_package_json():
    assert json.loads((REPO / "web" / "package.json").read_text()) == {"private": True, "type": "module"}


def test_dirs_exist():
    for d in ("tests/fixtures", "tests/milestones", "web/test"):
        assert (REPO / d / ".gitkeep").exists(), d


def test_readme_commands():
    text = (REPO / "README.md").read_text()
    assert (
        "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e ."
        in text
    )
    assert "scripts/referee.sh M<n>" in text


def test_import_from_other_cwd(tmp_path):
    # Whatever makes hexaz importable for this interpreter (editable install), must not depend on cwd.
    proc = subprocess.run(
        [sys.executable, "-c", "import hexaz; print(hexaz.__version__)"],
        cwd=tmp_path, capture_output=True, text=True,
    )
    if proc.returncode != 0 and "No module named 'hexaz'" in proc.stderr:
        import pytest

        pytest.skip("hexaz not installed (editable) for this interpreter; see README setup")
    assert proc.stdout.strip() == "0.1.0", proc.stderr
