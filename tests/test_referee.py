"""scripts/referee.sh, run on fake trees (never on the real repo, to avoid recursion)."""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
REFEREE = REPO / "scripts" / "referee.sh"

PASSING_PY = "def test_ok():\n    assert True\n"
FAILING_PY = "def test_bad():\n    assert False\n"
SLOW_FAILING_PY = (
    "import pytest\n\n@pytest.mark.slow\ndef test_slow_bad():\n    assert False\n"
)
PASSING_JS = "import test from 'node:test';\ntest('ok', () => {});\n"
FAILING_JS = (
    "import test from 'node:test';\nimport assert from 'node:assert';\n"
    "test('bad', () => { assert.strictEqual(1, 2); });\n"
)

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def make_tree(root: Path, files: dict[str, str], venv: bool = True) -> Path:
    """A fake repo: scripts/referee.sh plus `files`. With `venv`, a `.venv/bin/python`
    wrapper that runs this interpreter and records that it was used."""
    (root / "scripts").mkdir(parents=True)
    shutil.copy(REFEREE, root / "scripts" / "referee.sh")
    (root / "tests" / "milestones").mkdir(parents=True)
    (root / "web" / "test").mkdir(parents=True)
    (root / "web" / "package.json").write_text('{"private": true, "type": "module"}\n')
    (root / "pytest.ini").write_text(
        "[pytest]\nmarkers =\n    slow: long-running, excluded from the referee\n"
    )
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if venv:
        py = root / ".venv" / "bin" / "python"
        py.parent.mkdir(parents=True)
        marker = root / "venv_used"
        py.write_text(
            "#!/usr/bin/env bash\n"
            f"touch {shlex.quote(str(marker))}\n"
            f"exec {shlex.quote(sys.executable)} \"$@\"\n"
        )
        py.chmod(0o755)
    return root


def run_referee(root: Path, milestone: str | None, cwd: Path | None = None):
    args = ["bash", str(root / "scripts" / "referee.sh")]
    if milestone:
        args.append(milestone)
    proc = subprocess.run(
        args, cwd=cwd or root, capture_output=True, text=True, timeout=300
    )
    lines = proc.stdout.strip().splitlines()
    last = lines[-1] if lines else ""
    return proc.returncode, last, proc.stdout + proc.stderr


def test_pass(tmp_path):
    root = make_tree(tmp_path / "repo", {"tests/milestones/test_M0.py": PASSING_PY})
    code, last, out = run_referee(root, "M0")
    assert (code, last) == (0, "RESULT: PASS"), out
    assert (root / "venv_used").exists(), "referee must prefer .venv/bin/python"


def test_falls_back_to_python3_without_venv(tmp_path):
    if shutil.which("python3") is None:
        pytest.skip("no python3 on PATH")
    probe = subprocess.run(["python3", "-c", "import pytest"], capture_output=True)
    if probe.returncode != 0:
        pytest.skip("python3 on PATH has no pytest")
    root = make_tree(tmp_path / "repo", {"tests/milestones/test_M0.py": PASSING_PY}, venv=False)
    code, last, out = run_referee(root, "M0")
    assert (code, last) == (0, "RESULT: PASS"), out


@pytest.mark.parametrize("broken", ["not_executable", "dangling_symlink"])
def test_broken_venv_python_fails_instead_of_falling_back(tmp_path, broken):
    # R8/R12: an existing but unusable .venv/bin/python must give FAIL (pytest),
    # even though a working python3 is first on PATH.
    root = make_tree(tmp_path / "repo", {"tests/milestones/test_M0.py": PASSING_PY}, venv=False)
    py = root / ".venv" / "bin" / "python"
    py.parent.mkdir(parents=True)
    if broken == "not_executable":
        py.write_text(f"#!/usr/bin/env bash\nexec {shlex.quote(sys.executable)} \"$@\"\n")
        py.chmod(0o644)
    else:
        py.symlink_to(tmp_path / "no_such_python3.99")
        assert py.is_symlink() and not py.exists()
    # A working, recording python3 first on PATH: using it would give RESULT: PASS.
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
    assert (proc.returncode, last) == (1, "RESULT: FAIL (pytest)"), proc.stdout + proc.stderr
    assert not marker.exists(), "referee fell back to python3 despite an existing venv python"


def test_missing_milestone_test(tmp_path):
    root = make_tree(tmp_path / "repo", {"tests/test_unit.py": PASSING_PY})
    code, last, out = run_referee(root, "M99")
    assert (code, last) == (1, "RESULT: FAIL (missing test)"), out


@needs_node
def test_js_milestone_test_counts(tmp_path):
    root = make_tree(
        tmp_path / "repo",
        {"tests/test_unit.py": PASSING_PY, "web/test/M7.test.js": PASSING_JS},
    )
    code, last, out = run_referee(root, "M7")
    assert (code, last) == (0, "RESULT: PASS"), out


@pytest.mark.parametrize("m", ["M10c", "M12", "M15", "M20b", "M22"])
def test_no_test_milestones_pass_without_file(tmp_path, m):
    root = make_tree(tmp_path / "repo", {"tests/test_unit.py": PASSING_PY})
    code, last, out = run_referee(root, m)
    assert (code, last) == (0, "RESULT: PASS"), out


def test_similar_names_are_not_exempt(tmp_path):
    # M1 must not match M12 / M10c by substring.
    root = make_tree(tmp_path / "repo", {"tests/test_unit.py": PASSING_PY})
    # "M12 M15" / "M15 M20b" span two adjacent exemptions (R21, R22); "m12" is
    # not M12 (case-sensitive, R24).
    for m in ("M1", "M10", "M2", "M12 M15", "M15 M20b", "m12"):
        code, last, out = run_referee(root, m)
        assert (code, last) == (1, "RESULT: FAIL (missing test)"), (m, out)


def test_failing_pytest(tmp_path):
    root = make_tree(
        tmp_path / "repo",
        {"tests/milestones/test_M0.py": PASSING_PY, "tests/test_bad.py": FAILING_PY},
    )
    code, last, out = run_referee(root, "M0")
    assert (code, last) == (1, "RESULT: FAIL (pytest)"), out


def test_slow_tests_excluded(tmp_path):
    root = make_tree(
        tmp_path / "repo",
        {"tests/milestones/test_M0.py": PASSING_PY, "tests/test_slow.py": SLOW_FAILING_PY},
    )
    code, last, out = run_referee(root, "M0")
    assert (code, last) == (0, "RESULT: PASS"), out


@needs_node
def test_failing_node(tmp_path):
    root = make_tree(
        tmp_path / "repo",
        {"tests/milestones/test_M0.py": PASSING_PY, "web/test/x.test.js": FAILING_JS},
    )
    code, last, out = run_referee(root, "M0")
    assert (code, last) == (1, "RESULT: FAIL (node)"), out


@needs_node
def test_passing_node(tmp_path):
    root = make_tree(
        tmp_path / "repo",
        {"tests/milestones/test_M0.py": PASSING_PY, "web/test/x.test.js": PASSING_JS},
    )
    code, last, out = run_referee(root, "M0")
    assert (code, last) == (0, "RESULT: PASS"), out


@pytest.mark.parametrize(
    "files, milestone, expected",
    [
        ({"tests/milestones/test_M0.py": PASSING_PY}, "M0", (0, "RESULT: PASS")),
        ({"tests/test_unit.py": PASSING_PY}, "M99", (1, "RESULT: FAIL (missing test)")),
        (
            {"tests/milestones/test_M0.py": PASSING_PY, "tests/test_bad.py": FAILING_PY},
            "M0",
            (1, "RESULT: FAIL (pytest)"),
        ),
    ],
)
def test_other_cwd_same_result(tmp_path, files, milestone, expected):
    root = make_tree(tmp_path / "repo", files)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "tests").mkdir()  # a decoy tests/ dir in the cwd must not be used
    (elsewhere / "tests" / "test_decoy.py").write_text(FAILING_PY)
    code, last, out = run_referee(root, milestone, cwd=elsewhere)
    assert (code, last) == expected, out
    # relative invocation path from another cwd, too
    rel = Path("..") / "repo" / "scripts" / "referee.sh"
    proc = subprocess.run(
        ["bash", str(rel), milestone], cwd=elsewhere, capture_output=True, text=True, timeout=300
    )
    assert (proc.returncode, proc.stdout.strip().splitlines()[-1]) == expected, proc.stdout


@pytest.mark.parametrize("cdpath_kind", ["dot", "decoy"])
def test_cdpath_does_not_break_root_discovery(tmp_path, cdpath_kind):
    # R1: `cd` with CDPATH prints the path (polluting ROOT) and may jump to another dir.
    root = make_tree(tmp_path / "repo", {"tests/milestones/test_M0.py": PASSING_PY})
    decoy = tmp_path / "decoy"
    (decoy / "scripts").mkdir(parents=True)  # decoy/scripts/.. would be a wrong root
    (decoy / "tests").mkdir()
    (decoy / "tests" / "test_decoy.py").write_text(FAILING_PY)
    cdpath = "." if cdpath_kind == "dot" else str(decoy)
    env = {**os.environ, "CDPATH": cdpath}
    proc = subprocess.run(
        ["bash", "scripts/referee.sh", "M0"],
        cwd=root, env=env, capture_output=True, text=True, timeout=300,
    )
    last = proc.stdout.strip().splitlines()[-1]
    assert (proc.returncode, last) == (0, "RESULT: PASS"), proc.stdout + proc.stderr


def test_real_referee_constants():
    text = REFEREE.read_text()
    assert 'NO_TEST_MILESTONES="M10c M12 M15 M20b M22"' in text
    assert "set -u" in text
