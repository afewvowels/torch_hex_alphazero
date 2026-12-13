"""Unit tests for scripts/farmctl.py beyond the M13c grader."""

from contextlib import contextmanager
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
from queue import Queue
import shutil
import subprocess
import sys
from threading import Thread
import time

import pytest

from hexaz import farm
from hexaz.config import save_config, validate_config
from scripts import farmctl

ROOT = Path(__file__).resolve().parents[1]
RUN = "farmunit"
TOKEN = "unit-token-0123456789abcdef"


def _env(**extra):
    old = os.environ.get("PYTHONPATH", "")
    env = dict(os.environ, PYTHONPATH=str(ROOT) + (os.pathsep + old if old else ""))
    env.update(extra)
    return env


def _bash(script, **env):
    return subprocess.run(["bash", "-s"], input=script, text=True, capture_output=True,
                          timeout=60, env=_env(**env))


def test_sh_path_expands_tilde_remotely_and_quotes_the_rest():
    assert farmctl._sh_path("~") == '"$HOME"'
    assert farmctl._sh_path("~/hexaz-farm") == '"$HOME"/hexaz-farm'
    assert farmctl._sh_path("/a b/c") == "'/a b/c'"
    assert farmctl._sh_path("~/a b") == "\"$HOME\"/'a b'"


def test_stop_script_with_tilde_home_writes_under_home(tmp_path):
    result = _bash(farmctl.stop_script("~/hf farm", RUN, False), HOME=str(tmp_path))
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "hf farm" / RUN / "STOP").exists()


@pytest.mark.parametrize("kwargs", [
    {"run": "bad run"}, {"run": "-x"}, {"host": "bad_host"}, {"host": "a b"},
    {"workers": -1}, {"workers": True}, {"workers": 1.5}, {"token": ""}, {"token": "a\nb"},
])
def test_start_script_rejects_bad_arguments(kwargs):
    args = {"home": "/h", "run": RUN, "hub_url": "http://h:1", "token": TOKEN,
            "workers": 1, "host": "lab"}
    args.update(kwargs)
    with pytest.raises(ValueError):
        farmctl.start_script(**args)


def _fake_python(home, body):
    python = home / "repo" / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/bash\n" + body, encoding="utf-8")
    python.chmod(0o755)
    return python


def test_start_script_default_workers_is_cores_minus_one(tmp_path):
    home = tmp_path / "home"
    record = tmp_path / "calls.txt"
    _fake_python(home, f'echo "$*" >> "{record}"\n')
    result = _bash(farmctl.start_script(str(home), RUN, "http://h:1", TOKEN, None, "box"))
    assert result.returncode == 0, result.stderr
    cores = int(subprocess.run(["nproc"], capture_output=True, text=True).stdout)
    want = max(1, cores - 1)
    started = [ln for ln in result.stdout.splitlines() if ln.startswith("STARTED ")]
    assert [ln.split()[1] for ln in started] == [f"box-{i}" for i in range(want)]
    assert (home / RUN / "token.txt").read_text().strip() == TOKEN
    # The token is in the script's stdin and the token file, never in an argv.
    deadline = time.monotonic() + 20
    while len(_lines(record)) < want and time.monotonic() < deadline:
        time.sleep(0.05)  # nohup'd fake workers may log after the script returns
    calls = _lines(record)
    assert len(calls) == want
    assert all("--token-file" in c and TOKEN not in c for c in calls)


def _lines(path):
    return path.read_text().splitlines() if path.exists() else []


def test_start_script_zero_workers_starts_nothing(tmp_path):
    home = tmp_path / "home"
    _fake_python(home, "exit 0\n")
    result = _bash(farmctl.start_script(str(home), RUN, "http://h:1", TOKEN, 0, "box"))
    assert result.returncode == 0, result.stderr
    assert "STARTED" not in result.stdout


def test_start_script_fails_without_a_deployed_venv(tmp_path):
    result = _bash(farmctl.start_script(str(tmp_path / "home"), RUN, "http://h:1", TOKEN, 1, "box"))
    assert result.returncode == 1
    assert "FAILED" in result.stdout and "deploy" in result.stdout


def test_parse_status():
    out = "a-0\tyes\tlast line\twith tab\nb-1\tno\t\nNONE /x\ngarbage\n"
    assert farmctl.parse_status(out) == [("a-0", True, "last line\twith tab"), ("b-1", False, "")]


# ----------------------------------------------------------------- farm.ini


def _ini(tmp_path, hub="url = http://10.0.0.1:8766\nrun = r1\n", hosts=""):
    path = tmp_path / "farm.ini"
    path.write_text(f"[hub]\n{hub}\n{hosts}", encoding="utf-8")
    return path


def test_load_farm_defaults(tmp_path):
    f = farmctl.load_farm(_ini(tmp_path, hosts="[m1]\nhost = 1.2.3.4\nuser = u\n"))
    assert f.run == "r1" and f.home == "~/hexaz-farm" and f.url == "http://10.0.0.1:8766"
    assert f.token_file == ROOT / "runs" / "r1" / "token.txt"
    (h,) = f.hosts
    assert (h.role, h.os, h.workers, h.target) == ("worker", "linux", None, "u@1.2.3.4")
    assert farmctl.worker_hosts(f.hosts) == [h]


@pytest.mark.parametrize("hub, hosts", [
    ("url = http://0.0.0.0:8766\nrun = r1\n", ""),
    ("url = http://10.0.0.1:8766\nrun = bad run\n", ""),
    ("url = http://10.0.0.1:8766\nrun = r1\n", "[m1]\nhost = h\nuser = u\nos = windows\n"),
    ("url = http://10.0.0.1:8766\nrun = r1\n", "[m1]\nhost = h\nuser = u\nworkers = -2\n"),
    ("url = http://10.0.0.1:8766\nrun = r1\n", "[m1]\nhost = h\nuser = u\nworkers = many\n"),
    ("url = http://10.0.0.1:8766\nrun = r1\n", "[m1]\nhost = h\nuser = u\nrole = boss\n"),
    ("url = http://10.0.0.1:8766\nrun = r1\n", "[m_1]\nhost = h\nuser = u\n"),
    ("url = http://10.0.0.1:8766\nrun = r1\n", "[m1]\nuser = u\n"),
], ids=["0.0.0.0", "run", "windows", "neg-workers", "text-workers", "role", "name", "no-host"])
def test_load_farm_rejects(tmp_path, hub, hosts):
    with pytest.raises(SystemExit) as info:
        farmctl.load_farm(_ini(tmp_path, hub=hub, hosts=hosts))
    assert info.value.code == 1


def test_trainer_runs_workers_only_when_asked(tmp_path):
    hosts = ("[gpu]\nhost = h\nuser = u\nrole = trainer\n"
             "[gpu2]\nhost = h2\nuser = u\nrole = trainer\nworkers = 3\n"
             "[off]\nhost = h3\nuser = u\nrole = none\n")
    f = farmctl.load_farm(_ini(tmp_path, hosts=hosts))
    assert [h.name for h in farmctl.worker_hosts(f.hosts)] == ["gpu2"]


def test_bundle_has_the_package_and_no_secrets(tmp_path):
    import tarfile

    bundle = farmctl.make_bundle(tmp_path / "b.tar.gz")
    with tarfile.open(bundle) as tar:
        names = tar.getnames()
    assert "hexaz/selfplay.py" in names and "pyproject.toml" in names
    assert "requirements.txt" in names
    assert not any(n.startswith(("runs", ".venv", "_dev", ".git", "web", "tests")) for n in names)
    assert not any("token" in n or n.endswith("farm.ini") or "__pycache__" in n for n in names)


# ------------------------------------------- start: hub check + startup report


@contextmanager
def _hub(run_dir, monkeypatch):
    started = Queue()
    serve_forever = ThreadingHTTPServer.serve_forever

    def observe(server, *args, **kwargs):
        started.put(server)
        return serve_forever(server, poll_interval=0.02)

    with monkeypatch.context() as patch:
        patch.setattr(ThreadingHTTPServer, "serve_forever", observe)
        thread = Thread(target=farm.serve_hub, args=(run_dir,),
                        kwargs={"host": "127.0.0.1", "port": 0, "token": TOKEN}, daemon=True)
        thread.start()
        server = started.get(timeout=5)
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=3)


def _local_farm_tree(tmp_path, url, token_file, home):
    """farmctl copy + farm.ini + an ssh that runs the remote command locally."""
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    shutil.copy2(ROOT / "scripts" / "farmctl.py", tree / "scripts" / "farmctl.py")
    (tree / "farm.ini").write_text(
        f"[hub]\nurl = {url}\nrun = {RUN}\nhome = {home}\ntoken_file = {token_file}\n\n"
        "[box]\nhost = 127.0.0.1\nuser = me\nos = linux\nrole = worker\nworkers = 2\n",
        encoding="utf-8",
    )
    bindir = tmp_path / "bin"
    bindir.mkdir()
    ssh = bindir / "ssh"
    # The last two args are `bash -s`: run them here, script on stdin.
    ssh.write_text('#!/bin/bash\nexec "${@: -2:1}" "${@: -1}"\n', encoding="utf-8")
    ssh.chmod(0o755)
    return tree, _env(PATH=f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}")


def test_start_reports_workers_that_exit_at_startup(tmp_path, monkeypatch):
    run_dir = tmp_path / "hub" / RUN
    run_dir.mkdir(parents=True)
    save_config(validate_config({"run": RUN, "board_size": 2}), run_dir / "config.toml")
    token_file = tmp_path / "token.txt"
    token_file.write_text(TOKEN + "\n")
    home = tmp_path / "home"
    # A worker python that fails at once, like one whose /config request fails.
    _fake_python(home, 'echo "remote worker startup: /config: HTTP 500" >&2\nexit 1\n')
    with _hub(run_dir, monkeypatch) as url:
        tree, env = _local_farm_tree(tmp_path, url, token_file, home)
        result = subprocess.run(
            [sys.executable, str(tree / "scripts" / "farmctl.py"), "start", RUN, "--wait", "1"],
            cwd=tree, env=env, text=True, capture_output=True, timeout=60,
        )
    assert result.returncode == 1, (result.stdout, result.stderr)
    assert f"hub: {url} is up" in result.stdout
    for w in ("box-0", "box-1"):
        assert f"worker {w} exited at startup: remote worker startup: /config: HTTP 500" in result.stdout
    assert (home / RUN / "token.txt").read_text().strip() == TOKEN


def test_start_refuses_a_hub_serving_another_token(tmp_path, monkeypatch):
    run_dir = tmp_path / "hub" / RUN
    run_dir.mkdir(parents=True)
    save_config(validate_config({"run": RUN, "board_size": 2}), run_dir / "config.toml")
    token_file = tmp_path / "token.txt"
    token_file.write_text("not-the-hub-token-000000\n")
    home = tmp_path / "home"
    _fake_python(home, "exit 0\n")
    with _hub(run_dir, monkeypatch) as url:
        tree, env = _local_farm_tree(tmp_path, url, token_file, home)
        result = subprocess.run(
            [sys.executable, str(tree / "scripts" / "farmctl.py"), "start", RUN],
            cwd=tree, env=env, text=True, capture_output=True, timeout=60,
        )
    assert result.returncode == 1
    assert "refused the token" in result.stderr
    assert not (home / RUN).exists()
