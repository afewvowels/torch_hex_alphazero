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


# ------------------------------- review fixes: R116, R117, R118, R123-R126

# A worker stand-in: like hexaz.selfplay it writes worker.pid only after its
# startup (here: sleeping DELAY s), then plays until STOP and removes the file.
_READY_WORKER = """
while [ $# -gt 0 ]; do
  case "$1" in --home) H=$2 ;; --run) R=$2 ;; --worker) W=$2 ;; esac
  shift
done
sleep {delay}
echo $$ > "$H/$R/$W/worker.pid"
echo "worker $W ready"
while [ ! -e "$H/$R/STOP" ]; do sleep 0.1; done
rm -f "$H/$R/$W/worker.pid"
echo "worker $W stopped"
"""


def _pids_under(path):
    """Pids of live processes whose command line mentions `path`."""
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmd = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        if str(path).encode() in cmd:
            found.append(int(entry.name))
    return found


def _kill_all(pids):
    import signal

    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _free_port():
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_start_auto_starts_the_hub_before_any_ssh_call(tmp_path):
    """R123: no hub answering, runs/<run>/config.toml here -> farmctl starts the hub,
    which answers /status with the token in runs/<run>/token.txt before the first ssh."""
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    shutil.copy2(ROOT / "scripts" / "farmctl.py", tree / "scripts" / "farmctl.py")
    run_dir = tree / "runs" / RUN
    run_dir.mkdir(parents=True)
    save_config(validate_config({"run": RUN, "board_size": 2}), run_dir / "config.toml")
    home = tmp_path / "home"
    _fake_python(home, _READY_WORKER.format(delay=0))
    url = f"http://127.0.0.1:{_free_port()}"
    (tree / "farm.ini").write_text(  # no token_file: the default runs/<run>/token.txt
        f"[hub]\nurl = {url}\nrun = {RUN}\nhome = {home}\n\n"
        "[box]\nhost = 127.0.0.1\nuser = me\nos = linux\nrole = worker\nworkers = 2\n",
        encoding="utf-8",
    )
    calls = tmp_path / "ssh_calls.txt"
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import sys, tempfile\nfrom pathlib import Path\nfrom hexaz.farm import HubClient\n"
        f"token = Path({str(run_dir / 'token.txt')!r}).read_text().strip()\n"
        "try:\n"
        f"    st = HubClient({url!r}, token, Path(tempfile.gettempdir()), timeout=5).status()\n"
        "    print('HUB-OK', st.get('run'))\n"
        "except Exception as exc:\n"
        "    print('HUB-FAIL', type(exc).__name__, exc)\n",
        encoding="utf-8",
    )
    bindir = tmp_path / "bin"
    bindir.mkdir()
    ssh = bindir / "ssh"
    ssh.write_text(
        f'#!/bin/bash\n{shlex_quote(sys.executable)} {shlex_quote(str(probe))} >> {shlex_quote(str(calls))} 2>&1\n'
        'exec "${@: -2:1}" "${@: -1}"\n',
        encoding="utf-8",
    )
    ssh.chmod(0o755)
    env = _env(PATH=f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}")
    try:
        result = subprocess.run(
            [sys.executable, str(tree / "scripts" / "farmctl.py"), "start", RUN, "--wait", "20"],
            cwd=tree, env=env, text=True, capture_output=True, timeout=120,
        )
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert "starting it here" in result.stdout
        assert f"hub: {url} is up" in result.stdout
        hub_pid = int((run_dir / "logs" / "hub.pid").read_text().strip())  # R125
        assert f"hub: pid {hub_pid}" in result.stdout
        cmd = Path(f"/proc/{hub_pid}/cmdline").read_bytes().split(b"\0")
        assert b"hexaz.farm" in cmd and b"hub" in cmd
        token = (run_dir / "token.txt").read_text().strip()
        assert token and (home / RUN / "token.txt").read_text().strip() == token
        probes = _lines(calls)
        assert probes and all(ln == f"HUB-OK {RUN}" for ln in probes), probes
        assert "exited at startup" not in result.stdout
        for w in ("box-0", "box-1"):
            assert (home / RUN / w / "worker.pid").exists()
    finally:
        (home / RUN).mkdir(parents=True, exist_ok=True)
        (home / RUN / "STOP").touch()
        _kill_all(_pids_under(run_dir))
        time.sleep(0.3)
        _kill_all(_pids_under(home))


def shlex_quote(text):
    import shlex

    return shlex.quote(text)


@pytest.mark.parametrize("delay, wait, ready", [(4, 1, False), (1, 15, True)],
                         ids=["still-starting", "ready-in-time"])
def test_start_does_not_call_a_slow_starting_worker_exited(tmp_path, monkeypatch, delay, wait, ready):
    """R117: a worker that writes worker.pid only after --wait is "still starting", not
    "exited at startup"; one that gets ready within --wait is simply started."""
    run_dir = tmp_path / "hub" / RUN
    run_dir.mkdir(parents=True)
    save_config(validate_config({"run": RUN, "board_size": 2}), run_dir / "config.toml")
    token_file = tmp_path / "token.txt"
    token_file.write_text(TOKEN + "\n")
    home = tmp_path / "home"
    _fake_python(home, _READY_WORKER.format(delay=delay))
    try:
        with _hub(run_dir, monkeypatch) as url:
            tree, env = _local_farm_tree(tmp_path, url, token_file, home)
            result = subprocess.run(
                [sys.executable, str(tree / "scripts" / "farmctl.py"), "start", RUN,
                 "--wait", str(wait)],
                cwd=tree, env=env, text=True, capture_output=True, timeout=120,
            )
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert "exited at startup" not in result.stdout
        for w in ("box-0", "box-1"):
            assert (f"worker {w} " in result.stdout and "still starting" in result.stdout) != ready
    finally:
        (home / RUN / "STOP").touch()
        time.sleep(0.5)
        _kill_all(_pids_under(home))


def _host(name="box"):
    return farmctl.Host(name, "127.0.0.1", "me", "linux", "worker", 1, [], "")


def _farm(home="/h"):
    return farmctl.Farm("http://127.0.0.1:9", RUN, home, Path("/nonexistent"), [])


@pytest.mark.parametrize("answer", [(0, "box-0\t123\tready\tok\n"), (0, ""), (255, "ssh: no route")],
                         ids=["ready", "row-missing", "ssh-failed"])
def test_await_ready_reports_unverified_workers(monkeypatch, capsys, answer):
    """R117: a launched worker missing from the answer, or a host whose check fails,
    is reported as unverified (False), never skipped silently."""
    monkeypatch.setattr(farmctl, "STARTUP_POLL", 0.01)
    monkeypatch.setattr(farmctl, "ssh_script", lambda h, script, timeout=None: answer)
    ok = farmctl._await_ready(_farm(), [_host()], {"box": [("box-0", "123")]}, 0.05)
    out = capsys.readouterr().out
    if answer[1].startswith("box-0"):
        assert ok and out == ""
    else:
        assert not ok and "could not verify" in out


def test_ready_script_states(tmp_path):
    home = tmp_path / "home"
    python = _fake_python(home, _READY_WORKER.format(delay=0))
    wd = home / RUN / "box-0"
    wd.mkdir(parents=True)
    (home / RUN / "box-1").mkdir()
    proc = subprocess.Popen([str(python), "-m", "hexaz.selfplay", "--run", RUN, "--worker", "box-0",
                             "--home", str(home)])
    try:
        deadline = time.monotonic() + 10
        while not (wd / "worker.pid").exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        dead = subprocess.Popen(["true"])
        dead.wait()
        with subprocess.Popen(["sleep", "30"]) as other:
            rows = farmctl.parse_ready(_bash(farmctl.ready_script(
                str(home), RUN, [("box-0", proc.pid), ("box-1", dead.pid), ("box-2", other.pid)])).stdout)
            other.kill()
        assert rows["box-0"][1] == "ready"
        assert rows["box-1"][1] == "exited"
        assert rows["box-2"][1] == "exited"  # alive, but not this run's worker box-2
        with pytest.raises(ValueError):
            farmctl.ready_script(str(home), RUN, [("box-0; rm -rf /", 1)])
    finally:
        (home / RUN / "STOP").touch()
        proc.wait(timeout=10)


def test_start_keeps_stop_while_an_old_worker_finishes(tmp_path, monkeypatch):
    """R116 (+R124): after `stop`, a worker still finishing its game keeps STOP in place:
    start_script starts nothing (exit 3, STOPPING line), the CLI explains it and exits 1,
    plain stop lists it as RUNNING, and deploy refuses the host. Once it has exited,
    start clears STOP and starts workers again."""
    home = tmp_path / "home"
    launches = tmp_path / "launches.txt"
    python = _fake_python(home, f'echo "$*" >> "{launches}"\n' + _READY_WORKER.format(delay=0))
    wd = home / RUN / "box-0"
    wd.mkdir(parents=True)
    # This "old" worker ignores STOP until we let it go (it's mid-game).
    hold = tmp_path / "hold"
    hold.touch()
    old = subprocess.Popen(
        ["bash", "-c", f'echo $$ > "{wd}/worker.pid"; while [ -e "{hold}" ]; do sleep 0.1; done; '
                       f'rm -f "{wd}/worker.pid"',
         "-m", "hexaz.selfplay", "--run", RUN, "--worker", "box-0"])
    try:
        deadline = time.monotonic() + 10
        while not (wd / "worker.pid").exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        stopped = _bash(farmctl.stop_script(str(home), RUN, False))
        assert stopped.returncode == 0
        assert f"RUNNING box-0 {old.pid}" in stopped.stdout

        result = _bash(farmctl.start_script(str(home), RUN, "http://h:1", TOKEN, 2, "box"))
        assert result.returncode == 3, result.stdout
        assert f"STOPPING box-0 {old.pid}" in result.stdout
        assert "STARTED" not in result.stdout
        assert (home / RUN / "STOP").exists()
        assert not launches.exists()

        # deploy refuses while a worker is alive, and touches nothing in repo/.
        marker = home / "repo" / "hexaz" / "keep.txt"
        marker.parent.mkdir(parents=True)
        marker.write_text("old")
        bundle_home = tmp_path / "bundlehome"
        bundle_home.mkdir()
        (bundle_home / "b.tar.gz").write_bytes(b"x")
        dep = _bash(farmctl.deploy_script(str(home), "b.tar.gz", "torch", ""), HOME=str(bundle_home))
        assert dep.returncode == 3, dep.stdout
        assert f"BUSY {RUN} box-0 {old.pid}" in dep.stdout
        assert marker.read_text() == "old"

        # The CLI explains it.
        run_dir = tmp_path / "hub" / RUN
        run_dir.mkdir(parents=True)
        save_config(validate_config({"run": RUN, "board_size": 2}), run_dir / "config.toml")
        token_file = tmp_path / "token.txt"
        token_file.write_text(TOKEN + "\n")
        with _hub(run_dir, monkeypatch) as url:
            tree, env = _local_farm_tree(tmp_path, url, token_file, home)
            cli = subprocess.run(
                [sys.executable, str(tree / "scripts" / "farmctl.py"), "start", RUN, "--wait", "1"],
                cwd=tree, env=env, text=True, capture_output=True, timeout=60,
            )
            assert cli.returncode == 1, (cli.stdout, cli.stderr)
            assert f"worker box-0 (pid {old.pid}) is still finishing its game" in cli.stdout
            assert (home / RUN / "STOP").exists() and not launches.exists()

            # Once the old worker has exited, start clears STOP and launches again.
            hold.unlink()
            old.wait(timeout=10)
            again = _bash(farmctl.start_script(str(home), RUN, url, TOKEN, 2, "box"))
            assert again.returncode == 0, again.stdout
            assert "STARTED box-0" in again.stdout and "STARTED box-1" in again.stdout
            assert not (home / RUN / "STOP").exists()
    finally:
        if hold.exists():
            hold.unlink()
        (home / RUN / "STOP").touch()
        time.sleep(0.5)
        _kill_all(_pids_under(home) + _pids_under(hold))
        old.wait(timeout=10)


def test_farmctl_without_the_venv_says_to_use_it(tmp_path):
    """R118: a python that can't import hexaz gets a clear "use .venv/bin/python" message."""
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    shutil.copy2(ROOT / "scripts" / "farmctl.py", tree / "scripts" / "farmctl.py")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    probe = subprocess.run([sys.executable, "-I", "-c", "import hexaz"], cwd=tree, env=env,
                           capture_output=True)
    if probe.returncode == 0:
        pytest.skip("hexaz is installed in this interpreter")
    result = subprocess.run([sys.executable, "-I", str(tree / "scripts" / "farmctl.py"), "status", "x"],
                            cwd=tree, env=env, text=True, capture_output=True, timeout=30)
    assert result.returncode == 1
    assert ".venv/bin/python scripts/farmctl.py" in result.stderr


def test_ensure_hub_wont_start_a_hub_with_another_token(tmp_path, monkeypatch):
    """R126: [hub] token_file holds a token other than runs/<run>/token.txt -> no auto-start."""
    monkeypatch.setattr(farmctl, "ROOT", tmp_path)
    run_dir = tmp_path / "runs" / RUN
    run_dir.mkdir(parents=True)
    save_config(validate_config({"run": RUN, "board_size": 2}), run_dir / "config.toml")
    (run_dir / "token.txt").write_text("the-hub-token-0000000000\n")
    custom = tmp_path / "custom_token.txt"
    custom.write_text(TOKEN + "\n")

    def no_popen(*a, **k):
        raise AssertionError("started a hub")

    monkeypatch.setattr(farmctl.subprocess, "Popen", no_popen)
    farm_cfg = farmctl.Farm(f"http://127.0.0.1:{_free_port()}", RUN, "/h", custom, [])
    with pytest.raises(SystemExit):
        farmctl.ensure_hub(farm_cfg)
