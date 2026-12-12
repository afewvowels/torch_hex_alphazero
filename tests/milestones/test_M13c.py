"""M13c: farm launcher (scripts/farmctl.py) plus the worker promises due now."""

from contextlib import contextmanager
import configparser
import fcntl
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
from threading import Thread
import time
import types

import pytest

from hexaz import farm, model, runio, selfplay
from hexaz.config import save_config, validate_config
from hexaz.mcts import StubEvaluator

ROOT = Path(__file__).resolve().parents[2]
HOST = "127.0.0.1"
TOKEN = "m13c-test-token-0123456789"
RUN = "hexfarm"


def _farmctl():
    from scripts import farmctl

    return farmctl


# --------------------------------------------------------------------------- helpers


def _tiny_cfg(run):
    return validate_config({
        "run": run, "board_size": 2, "channels": 2, "blocks": 1,
        "sims_selfplay": 2, "leaf_batch": 1, "games_per_shard": 1,
        "swap_mix": 0.0, "temp_moves": 0, "dirichlet_frac": 0.0,
    })


def _make_run(root, run=RUN, *, real_ckpt=True):
    """A hub-side run dir with config.toml and (optionally) a real step-5 checkpoint."""
    run_dir = root / run
    (run_dir / "ckpt").mkdir(parents=True)
    (run_dir / "games").mkdir()
    cfg = _tiny_cfg(run)
    save_config(cfg, run_dir / "config.toml")
    if real_ckpt:
        import torch

        net = model.make_net(cfg)
        path = run_dir / "ckpt" / "ckpt_0000005.pt"
        model.save_checkpoint(path, net, torch.optim.Adam(net.parameters()), 5, cfg)
        runio.atomic_write_json(run_dir / "latest.json", {
            "step": 5, "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "board_size": 2,
        })
    return run_dir, cfg


@contextmanager
def _hub(run_dir, monkeypatch, *, fault=None, token=TOKEN):
    started = Queue()
    serve_forever = ThreadingHTTPServer.serve_forever

    def observe(server, *args, **kwargs):
        started.put(server)
        return serve_forever(server, poll_interval=0.02)

    def serve():
        try:
            farm.serve_hub(run_dir, host=HOST, port=0, token=token, _fault=fault)
        except Exception as exc:  # pragma: no cover - surfaced below
            started.put(exc)

    with monkeypatch.context() as patch:
        patch.setattr(ThreadingHTTPServer, "serve_forever", observe)
        thread = Thread(target=serve, daemon=True)
        thread.start()
        server = started.get(timeout=5)
        if isinstance(server, Exception):
            raise server
        try:
            yield f"http://{HOST}:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=3)


def _env():
    """os.environ with the repo on PYTHONPATH, so hexaz imports without an install."""
    old = os.environ.get("PYTHONPATH", "")
    return dict(os.environ, PYTHONPATH=str(ROOT) + (os.pathsep + old if old else ""))


_GROUPS = []  # process groups started by _bash, killed on cleanup


def _bash(script, timeout=40):
    assert isinstance(script, str) and script.strip()
    proc = subprocess.Popen(
        ["bash", "-s"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, env=_env(), start_new_session=True,
    )
    _GROUPS.append(proc.pid)
    try:
        out, err = proc.communicate(script, timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise
    return subprocess.CompletedProcess(["bash", "-s"], proc.returncode, out, err)


def _kill_groups():
    while _GROUPS:
        try:
            os.killpg(_GROUPS.pop(), signal.SIGKILL)
        except OSError:
            pass


def _cmdline(pid):
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return None
    return raw.split(b"\0")[:-1] if raw.endswith(b"\0") else raw.split(b"\0")


def _alive(pid):
    """Running and not a zombie."""
    try:
        text = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return False
    return text.rsplit(")", 1)[1].split()[0] != "Z"


def _has_pair(args, key, value):
    key, value = key.encode(), value.encode()
    return any(a == key and b == value for a, b in zip(args, args[1:]))


def _worker_procs(home, run, worker):
    """Live hexaz.selfplay processes for exactly this home/run/worker."""
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        args = _cmdline(entry.name)
        if not args or b"hexaz.selfplay" not in args:
            continue
        if (
            _has_pair(args, "--worker", worker)
            and _has_pair(args, "--run", run)
            and _has_pair(args, "--home", str(home))
            and _alive(int(entry.name))
        ):
            found.append(int(entry.name))
    return sorted(found)


def _kill_everything_under(home):
    needle = str(home).encode()
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) == os.getpid():
            continue
        args = _cmdline(entry.name)
        if args and any(needle in a for a in args):
            try:
                os.kill(int(entry.name), signal.SIGKILL)
            except OSError:
                pass


def _wait_for(predicate, timeout, what):
    deadline = time.monotonic() + timeout
    while True:
        value = predicate()
        if value:
            return value
        if time.monotonic() > deadline:
            pytest.fail(f"timed out waiting for {what}")
        time.sleep(0.05)


def _shards_by(run_dir, worker):
    return {p.name for p in (run_dir / "games").glob(f"{worker}_*.npz")}


def _dead_pid():
    with subprocess.Popen([sys.executable, "-c", "pass"]) as proc:
        proc.wait(timeout=10)
        return proc.pid


def _shim_venv_python(home, launch_log):
    """<home>/repo/.venv/bin/python: a bash shim that appends one line per call to
    `launch_log`, then execs sys.executable (same pid, so `$!` and worker.pid agree)."""
    python = home / "repo" / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(
        "#!/bin/bash\n"
        f'printf "%s\\n" "$$ $*" >> "{launch_log}"\n'
        f'exec "{sys.executable}" "$@"\n',
        encoding="utf-8",
    )
    python.chmod(0o755)
    probe = subprocess.run(
        [str(python), "-c", "import hexaz.selfplay"], capture_output=True, text=True,
        timeout=60, env=_env(),
    )
    assert probe.returncode == 0, probe.stderr
    launch_log.unlink()


def _launches(launch_log):
    """Worker launches through the venv python so far (one line per call)."""
    if not launch_log.exists():
        return []
    text = launch_log.read_text(encoding="utf-8")
    return [ln for ln in text.splitlines() if "hexaz.selfplay" in ln]


def _log_lines(path):
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def _status_line(stdout, worker):
    pattern = re.compile(rf"(?<![\w-]){re.escape(worker)}(?![\w-])")
    lines = [ln for ln in stdout.splitlines() if pattern.search(ln)]
    assert len(lines) == 1, f"want exactly one status line for {worker}: {stdout!r}"
    return lines[0]


def _check_status(stdout, worker, alive, log_candidates):
    """The worker's status line shows one of its last log lines and the right yes/no
    (yes/no is checked outside the log text, which may itself contain 'no')."""
    line = _status_line(stdout, worker)
    shown = [c for c in log_candidates if c and c in line]
    assert shown, f"{worker}: status lacks its last log line {log_candidates[-1:]!r}: {line!r}"
    rest = line.replace(max(shown, key=len), " ")
    yes = re.search(r"\byes\b", rest, re.IGNORECASE) is not None
    no = re.search(r"\bno\b", rest, re.IGNORECASE) is not None
    assert (yes, no) == (alive, not alive), f"{worker} should be alive={alive}: {line!r}"


# --------------------------------------------------------------------------- farmctl CLI


def _example_ini():
    path = ROOT / "farm.example.ini"
    assert path.is_file(), "farm.example.ini is missing"
    cp = configparser.ConfigParser()
    assert cp.read(path) == [str(path)]
    return cp


def _host_sections(cp):
    return [s for s in cp.sections() if s != "hub"]


def _fake_farm_tree(tmp_path):
    """A copy of farmctl with farm.ini (= farm.example.ini) and an ssh that only logs."""
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    shutil.copy2(ROOT / "scripts" / "farmctl.py", tree / "scripts" / "farmctl.py")
    for where in (tree, tree / "scripts"):
        shutil.copy2(ROOT / "farm.example.ini", where / "farm.ini")
        shutil.copy2(ROOT / "farm.example.ini", where / "farm.example.ini")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "ssh.log"
    for tool in ("ssh", "scp"):
        fake = bindir / tool
        fake.write_text(
            "#!/bin/bash\n"
            f'printf "%s\\n" "{tool} $*" >> "{log}"\n'
            f'cat >> "{tmp_path / "ssh.stdin"}"\n'
            "exit 0\n",
            encoding="utf-8",
        )
        fake.chmod(0o755)
    env = _env()
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    return tree, env, log


def _farmctl_cli(tree, env, *args, timeout=60):
    return subprocess.run(
        [sys.executable, str(tree / "scripts" / "farmctl.py"), *args],
        cwd=tree, env=env, text=True, capture_output=True, timeout=timeout,
        stdin=subprocess.DEVNULL,
    )


def test_farm_example_ini_has_hub_and_linux_host_sections():
    cp = _example_ini()
    assert cp.has_section("hub")
    for key in ("url", "run", "home"):
        assert cp.get("hub", key, fallback="").strip(), f"[hub] {key} is empty"
    assert validate_config({"run": cp.get("hub", "run").strip()})["run"]
    hosts = _host_sections(cp)
    assert hosts, "no host sections"
    for name in hosts:
        for key in ("host", "user", "os", "role"):
            assert cp.get(name, key, fallback="").strip(), f"[{name}] {key} missing"
    assert any(cp.get(name, "os").strip().lower() == "linux" for name in hosts)


def test_farmctl_check_reads_hosts_from_ini_and_honors_only(tmp_path):
    cp = _example_ini()
    hosts = _host_sections(cp)
    targets = {n: f"{cp.get(n, 'user').strip()}@{cp.get(n, 'host').strip()}" for n in hosts}
    tree, env, log = _fake_farm_tree(tmp_path)

    _farmctl_cli(tree, env, "check")
    calls = log.read_text(encoding="utf-8") if log.exists() else ""
    for name, target in targets.items():
        assert target in calls, f"check never contacted [{name}] ({target}): {calls!r}"

    log.unlink(missing_ok=True)
    first = hosts[0]
    _farmctl_cli(tree, env, "check", "--only", first)
    calls = log.read_text(encoding="utf-8") if log.exists() else ""
    assert targets[first] in calls
    for name, target in targets.items():
        if target != targets[first]:
            assert target not in calls, f"--only {first} also contacted {name}"


def test_farmctl_stop_for_the_hub_run_sends_stop_script_over_ssh(tmp_path):
    """Control for the refusal test: with the matching run, `stop` exits 0 and runs
    `bash -s` on the hosts over ssh, with the stop script on stdin."""
    cp = _example_ini()
    run = cp.get("hub", "run").strip()
    targets = {f"{cp.get(n, 'user').strip()}@{cp.get(n, 'host').strip()}" for n in _host_sections(cp)}
    tree, env, log = _fake_farm_tree(tmp_path)
    result = _farmctl_cli(tree, env, "stop", run, timeout=30)
    assert result.returncode == 0, (result.stdout, result.stderr)
    text = log.read_text(encoding="utf-8") if log.exists() else ""
    calls = [ln for ln in text.splitlines() if ln.startswith("ssh ")]
    assert calls, "stop contacted no host"
    assert any(t in call for call in calls for t in targets), calls
    for call in calls:
        assert "bash -s" in call, call
    sent = (tmp_path / "ssh.stdin").read_text(encoding="utf-8")
    assert "STOP" in sent and run in sent, sent


@pytest.mark.parametrize("command", [["start"], ["stop"], ["stop", "--force"], ["status"]])
def test_farmctl_refuses_a_run_other_than_hub_run(tmp_path, command):
    cp = _example_ini()
    run = cp.get("hub", "run").strip()
    tree, env, log = _fake_farm_tree(tmp_path)
    wrong = run + "x"
    result = _farmctl_cli(tree, env, command[0], wrong, *command[1:], timeout=30)
    assert result.returncode == 1, (result.stdout, result.stderr)
    assert not log.exists() or log.read_text(encoding="utf-8") == "", "contacted a host"


# --------------------------------------------------------------------------- local start / stop / start


def test_local_start_stop_start_with_two_workers(tmp_path, monkeypatch):
    ctl = _farmctl()
    run_dir, _ = _make_run(tmp_path / "hub")
    home = tmp_path / "home"
    launch_log = tmp_path / "launches.log"
    _shim_venv_python(home, launch_log)
    workers = ["lab-0", "lab-1"]
    wdir = {w: home / RUN / w for w in workers}

    def throttle(path):
        if path.startswith("/shard/"):
            time.sleep(0.05)

    try:
        with _hub(run_dir, monkeypatch, fault=throttle) as url:
            # 1. First start: two workers, both push shards.
            first = _bash(ctl.start_script(str(home), RUN, url, TOKEN, 2, "lab"))
            assert first.returncode == 0, first.stderr
            token = home / RUN / "token.txt"
            assert token.read_text(encoding="utf-8").strip() == TOKEN
            assert stat.S_IMODE(token.stat().st_mode) == 0o600
            assert not (home / RUN / "lab-2").exists()
            _wait_for(lambda: all(_shards_by(run_dir, w) for w in workers), 60, "shards from both")
            pids = {}
            for w in workers:
                (pid,) = _worker_procs(home, RUN, w)
                pids[w] = pid
                assert int((wdir[w] / "worker.pid").read_text().strip()) == pid
            for w in workers:
                assert (wdir[w] / "worker.log").read_text().startswith(f"run={RUN} worker={w}")
            launched = _launches(launch_log)
            assert len(launched) == 2, launched
            for w in workers:
                assert sum(f"--worker {w}" in ln for ln in launched) == 1, launched

            # status: one line per worker with yes and its last log line (the log
            # may grow while status runs, so any line from the last one seen before on).
            before = {w: _log_lines(wdir[w] / "worker.log") for w in workers}
            status = _bash(ctl.status_script(str(home), RUN))
            assert status.stdout.strip(), status.stderr
            for w in workers:
                after = _log_lines(wdir[w] / "worker.log")
                _check_status(status.stdout, w, True, after[max(len(before[w]) - 1, 0):])

            # 2. Starting again launches nothing (not even a duplicate that then
            #    loses the lock), and doesn't truncate the logs.
            again = _bash(ctl.start_script(str(home), RUN, url, TOKEN, 2, "lab"))
            assert again.returncode == 0, again.stderr
            for w in workers:
                assert _worker_procs(home, RUN, w) == [pids[w]]
            time.sleep(1.0)
            assert _launches(launch_log) == launched
            for w in workers:
                assert _worker_procs(home, RUN, w) == [pids[w]]
                assert int((wdir[w] / "worker.pid").read_text().strip()) == pids[w]
                assert (wdir[w] / "worker.log").read_text().startswith(f"run={RUN} worker={w}")

            # 3. stop_script (no force) makes both exit through STOP.
            _bash(ctl.stop_script(str(home), RUN, False))
            assert (home / RUN / "STOP").exists()
            _wait_for(lambda: not any(_alive(p) for p in pids.values()), 20, "workers to exit")
            status = _bash(ctl.status_script(str(home), RUN))
            for w in workers:
                _check_status(status.stdout, w, False, _log_lines(wdir[w] / "worker.log")[-1:])

            # 4. Stale pid files (dead pid; live but unrelated pid) don't block a restart,
            #    and the restart clears the old STOP.
            dead = _dead_pid()
            (wdir["lab-0"] / "worker.pid").write_text(f"{dead}\n")
            with subprocess.Popen(["sleep", "60"]) as unrelated:
                try:
                    (wdir["lab-1"] / "worker.pid").write_text(f"{unrelated.pid}\n")
                    before = {w: _shards_by(run_dir, w) for w in workers}
                    restart = _bash(ctl.start_script(str(home), RUN, url, TOKEN, 2, "lab"))
                    assert restart.returncode == 0, restart.stderr
                    assert not (home / RUN / "STOP").exists()
                    assert _alive(unrelated.pid)
                    assert len(_launches(launch_log)) == 4, _launches(launch_log)
                    _wait_for(
                        lambda: all(_shards_by(run_dir, w) - before[w] for w in workers),
                        60, "new shards after the restart",
                    )
                    new = {}
                    for w in workers:
                        (pid,) = _worker_procs(home, RUN, w)
                        assert pid not in (dead, unrelated.pid, pids[w])
                        new[w] = pid

                    # 5. Stopping another run leaves these workers running.
                    _bash(ctl.stop_script(str(home), "otherrun", True))
                    assert (home / "otherrun" / "STOP").exists()
                    assert not (home / RUN / "STOP").exists()
                    time.sleep(1.0)
                    for w in workers:
                        assert _worker_procs(home, RUN, w) == [new[w]]
                    assert _alive(unrelated.pid)
                finally:
                    unrelated.kill()

            _bash(ctl.stop_script(str(home), RUN, True))
            _wait_for(lambda: not any(_alive(p) for p in new.values()), 20, "workers to exit")
    finally:
        _kill_groups()
        _kill_everything_under(home)


# --------------------------------------------------------------------------- force-stop safety


def _decoy(run, worker, *, ignore_term=False):
    body = "import time\n"
    if ignore_term:
        body += "import signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
    body += "time.sleep(60)\n"
    return subprocess.Popen(
        [sys.executable, "-c", body, "-m", "hexaz.selfplay", "--run", run, "--worker", worker]
    )


def test_force_stop_kills_only_processes_that_are_this_worker(tmp_path):
    ctl = _farmctl()
    home = tmp_path / "home"
    procs = {}
    try:
        procs["a-0"] = subprocess.Popen(["sleep", "60"])            # unrelated process
        procs["a-1"] = _decoy(RUN, "a-1")                           # this worker, ignores STOP
        procs["a-2"] = _decoy(RUN, "a-20")                          # a different worker name
        procs["a-3"] = _decoy(RUN + "_other", "a-3")                # same worker, other run
        procs["a-4"] = _decoy("a-4", RUN)                           # run/worker values swapped
        for w, proc in procs.items():
            (home / RUN / w).mkdir(parents=True)
            (home / RUN / w / "worker.pid").write_text(f"{proc.pid}\n")
        # Make sure the decoys' cmdlines are in place before the script reads /proc.
        _wait_for(lambda: all(b"hexaz.selfplay" in (_cmdline(procs[w].pid) or [])
                              for w in ("a-1", "a-2", "a-3", "a-4")), 10, "decoys to start")

        _bash(ctl.stop_script(str(home), RUN, False))
        assert (home / RUN / "STOP").exists()
        time.sleep(0.3)
        assert all(proc.poll() is None for proc in procs.values()), "non-force stop signalled"

        # Reap the matching decoy as soon as it dies, so it doesn't linger as a zombie.
        reaper = Thread(target=procs["a-1"].wait, daemon=True)
        reaper.start()
        forced = _bash(ctl.stop_script(str(home), RUN, True), timeout=40)
        reaper.join(timeout=15)
        procs["a-1"].wait(timeout=15)
        assert procs["a-1"].returncode == -signal.SIGTERM
        time.sleep(0.3)
        for w in ("a-0", "a-2", "a-3", "a-4"):
            proc = procs[w]
            assert proc.poll() is None, f"{w} was signalled"
            assert f"skip {w}: pid {proc.pid} is not this worker" in forced.stdout, forced.stdout
            assert not (home / RUN / w / "worker.pid").exists()
        assert "skip a-1" not in forced.stdout
    finally:
        for proc in procs.values():
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)


@pytest.mark.slow
def test_force_stop_escalates_to_kill_when_term_is_ignored(tmp_path):
    ctl = _farmctl()
    home = tmp_path / "home"
    proc = _decoy(RUN, "b-0", ignore_term=True)
    try:
        (home / RUN / "b-0").mkdir(parents=True)
        (home / RUN / "b-0" / "worker.pid").write_text(f"{proc.pid}\n")
        time.sleep(1.0)  # let the SIG_IGN take effect
        started = time.monotonic()
        _bash(ctl.stop_script(str(home), RUN, True), timeout=40)
        proc.wait(timeout=15)
        assert proc.returncode == -signal.SIGKILL
        assert time.monotonic() - started >= 9
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=5)


# --------------------------------------------------------------------------- promises: hub token / config


def test_hub_cli_writes_token_0600_and_prints_reachable_url(tmp_path):
    run_dir, _ = _make_run(tmp_path, real_ckpt=False)
    proc = subprocess.Popen(
        [sys.executable, "-m", "hexaz.farm", "hub", str(run_dir), "--port", "0"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=_env(),
    )
    lines = Queue()
    Thread(target=lambda: lines.put(proc.stdout.readline()), daemon=True).start()
    try:
        try:
            url = lines.get(timeout=15).strip()
        except Empty:
            pytest.fail("the hub printed no URL line within 15 s")
        assert url.startswith("http://"), (url, proc.poll())
        assert "0.0.0.0" not in url
        token_path = run_dir / "token.txt"
        assert stat.S_IMODE(token_path.stat().st_mode) == 0o600
        token = token_path.read_text(encoding="utf-8").strip()
        assert len(token) >= 16
        response = farm.HubClient(url, token, tmp_path / "cache", timeout=5).config()
        assert response["run"] == RUN
    finally:
        proc.kill()
        proc.communicate(timeout=5)


@contextmanager
def _failing_hub():
    """A hub stand-in that answers 500 to everything and counts /config requests."""
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def _fail(self):
            if self.path.split("?")[0] == "/config":
                hits.append(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)
            self.send_response(500)
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = do_POST = do_PUT = _fail

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer((HOST, 0), Handler)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield f"http://{HOST}:{server.server_port}", hits
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


@contextmanager
def _closed_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
    yield f"http://{HOST}:{port}", None


@pytest.mark.parametrize("hub", [_failing_hub, _closed_port], ids=["http-500", "closed-port"])
def test_remote_worker_exits_1_without_retry_when_config_fails(tmp_path, hub):
    home = tmp_path / "home"
    (home / RUN).mkdir(parents=True)
    token_file = home / RUN / "token.txt"
    token_file.write_text(TOKEN)
    with hub() as (url, hits):
        started = time.monotonic()
        result = subprocess.run(
            [sys.executable, "-m", "hexaz.selfplay", "--hub", url, "--run", RUN,
             "--token-file", str(token_file), "--worker", "lab-0", "--home", str(home)],
            capture_output=True, text=True, timeout=60, env=_env(),
        )
        assert result.returncode == 1, (result.stdout, result.stderr)
        assert time.monotonic() - started < 30
        if hits is not None:
            assert len(hits) == 1, f"/config was requested {len(hits)} times"
    assert not (home / RUN / "lab-0" / "worker.pid").exists()
    assert not (home / RUN / "lab-0" / "outbox").exists()


# --------------------------------------------------------------------------- promise: one worker per dir (flock)

_DRIVER = r"""
import json, os, sys, time
from pathlib import Path
from hexaz import farm, selfplay
cfg = json.loads(sys.argv[1])
entered, release = Path(sys.argv[2]), Path(sys.argv[3])
farm.HubClient.config = lambda self: {"run": cfg["run"], "config": cfg}
def worker_main(*args, **kwargs):
    with open(entered, "a") as f:
        f.write(f"{os.getpid()}\n")
    while not release.exists():
        time.sleep(0.02)
selfplay.worker_main = worker_main
code = selfplay.main(sys.argv[4:])
sys.exit(code or 0)
"""


def test_only_one_remote_worker_per_worker_dir_and_restart_after_exit(tmp_path):
    cfg = _tiny_cfg(RUN)
    home = tmp_path / "home"
    (home / RUN).mkdir(parents=True)
    token_file = home / RUN / "token.txt"
    token_file.write_text(TOKEN)
    wdir = home / RUN / "lab-0"
    entered = tmp_path / "entered.txt"
    cli = ["--hub", "http://127.0.0.1:9", "--run", RUN, "--token-file", str(token_file),
           "--worker", "lab-0", "--home", str(home), "--device", "cpu"]

    def start(release):
        return subprocess.Popen(
            [sys.executable, "-c", _DRIVER, json.dumps(cfg), str(entered), str(release), *cli],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=_env(),
        )

    def entries():
        return entered.read_text().split() if entered.exists() else []

    procs = []
    try:
        owner = start(tmp_path / "release-owner")
        procs.append(owner)
        _wait_for(lambda: entries() == [str(owner.pid)], 30, "the owner to enter worker_main")
        pid_file = wdir / "worker.pid"
        assert pid_file.read_text().strip() == str(owner.pid)
        assert (wdir / "worker.lock").exists()
        before = pid_file.stat()

        loser = start(tmp_path / "release-loser")
        procs.append(loser)
        out, _ = loser.communicate(timeout=30)
        assert loser.returncode not in (0, None), out
        assert entries() == [str(owner.pid)]
        after = pid_file.stat()
        assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
        assert pid_file.read_text().strip() == str(owner.pid)
        assert not (wdir / "outbox").exists()
        assert owner.poll() is None

        # The owner really holds an exclusive flock on worker.lock ...
        fd = os.open(wdir / "worker.lock", os.O_RDWR)
        try:
            with pytest.raises(BlockingIOError):
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(fd)

        # ... and the kernel releases it when the owner is SIGKILLed; the stale pid
        # file does not block the next start.
        owner.kill()
        owner.wait(timeout=10)
        fd = os.open(wdir / "worker.lock", os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)
        second = start(tmp_path / "release-second")
        procs.append(second)
        _wait_for(lambda: len(entries()) == 2, 30, "the restart to enter worker_main")
        assert entries()[1] == str(second.pid)
        assert pid_file.read_text().strip() == str(second.pid)

        # A normal exit also frees the dir.
        (tmp_path / "release-second").touch()
        out, _ = second.communicate(timeout=30)
        assert second.returncode == 0, out
        (tmp_path / "release-third").touch()
        third = start(tmp_path / "release-third")
        procs.append(third)
        out, _ = third.communicate(timeout=30)
        assert third.returncode == 0, out
        assert entries()[2:] == [str(third.pid)]
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.kill()
            proc.communicate(timeout=5)


# --------------------------------------------------------------------------- test promises from M13b

OLD, NEW = 17, 83


@pytest.fixture
def stub_net(monkeypatch):
    loaded = []
    games = []

    class RecordingEvaluator(StubEvaluator):
        def __init__(self, step, device):
            self.step = step

    def load(path, device="cpu"):
        step = {b"old checkpoint": OLD, b"new checkpoint": NEW}[Path(path).read_bytes()]
        loaded.append(step)
        return step, {"step": step}

    play_game = selfplay.play_game

    def play(evaluator, *args, **kwargs):
        games.append(evaluator.step)
        return play_game(evaluator, *args, **kwargs)

    monkeypatch.setattr(selfplay, "load_net", load)
    monkeypatch.setattr(selfplay, "NetEvaluator", RecordingEvaluator)
    monkeypatch.setattr(selfplay, "play_game", play)
    return loaded, games


def _publish(run_dir, step, data):
    path = run_dir / "ckpt" / f"ckpt_{step:07d}.pt"
    path.write_bytes(data)
    runio.atomic_write_json(run_dir / "latest.json", {
        "step": step, "file": path.name,
        "sha256": hashlib.sha256(data).hexdigest(), "board_size": 2,
    })


def test_worker_continues_after_409_and_keeps_rejected_bytes(tmp_path, monkeypatch, stub_net):
    run_dir, cfg = _make_run(tmp_path / "hub", real_ckpt=False)
    _publish(run_dir, OLD, b"old checkpoint")
    local = tmp_path / "home" / RUN
    outbox = local / "lab-0" / "outbox"
    original = farm.HubClient.push_shard
    pushed = []

    def push(client, path, shard_id):
        data = Path(path).read_bytes()
        pushed.append((Path(path).name, data))
        if len(pushed) == 1:
            (run_dir / "games" / Path(path).name).write_bytes(b"already stored")
        return original(client, path, shard_id)

    monkeypatch.setattr(farm.HubClient, "push_shard", push)
    with _hub(run_dir, monkeypatch) as url:
        client = farm.HubClient(url, TOKEN, local / "lab-0" / "cache", timeout=5)
        selfplay.worker_main(
            client, local, "lab-0", cfg, max_shards=2, outbox=outbox,
            stop_path=local / "STOP", seed=7, retry_wait=0.05,
        )
    assert len(pushed) == 2
    (first_name, first_bytes), (second_name, second_bytes) = pushed
    assert first_name != second_name
    stored = {p.name: p.read_bytes() for p in (run_dir / "games").glob("*.npz")}
    assert stored == {first_name: b"already stored", second_name: second_bytes}
    rejected = {p.name: p.read_bytes() for p in (outbox / "rejected").glob("*.npz")}
    assert rejected == {first_name: first_bytes}
    assert list(outbox.glob("*.npz")) == []
    _, meta = selfplay.read_shard(run_dir / "games" / second_name)
    assert meta["shard_id"] == Path(second_name).stem


def test_checksum_retry_keeps_old_evaluator_during_backoff(tmp_path, monkeypatch, stub_net):
    loaded, games = stub_net
    run_dir, cfg = _make_run(tmp_path / "hub", real_ckpt=False)
    local = tmp_path / "home" / RUN
    old_path = run_dir / "ckpt" / "old.pt"
    old_path.write_bytes(b"old checkpoint")
    new_path = run_dir / "ckpt" / "new.pt"
    new_path.write_bytes(b"new checkpoint")
    state = {"latest": OLD, "bad_fetches": 0}
    during_backoff = []
    pushed = {}

    class Transport:
        def latest(self):
            return {"step": state["latest"], "file": f"ckpt_{state['latest']:07d}.pt"}

        def fetch_checkpoint(self, info):
            if info["step"] == OLD:
                return old_path
            if state["bad_fetches"] == 0:
                state["bad_fetches"] += 1
                state["in_backoff"] = True
                raise farm.ChecksumError("checksum mismatch")
            state["in_backoff"] = False
            return new_path

        def push_shard(self, path, shard_id):
            pushed[shard_id] = Path(path).read_bytes()
            return "accepted"

    original_play = selfplay.play_game

    def play_then_publish(evaluator, *args, **kwargs):
        result = original_play(evaluator, *args, **kwargs)
        state["latest"] = NEW  # a newer checkpoint is committed after game 1
        return result

    monkeypatch.setattr(selfplay, "play_game", play_then_publish)

    real_time = time

    class FakeTime(types.ModuleType):
        def __getattr__(self, name):
            return getattr(real_time, name)

        def sleep(self, seconds):
            if state.get("in_backoff"):
                during_backoff.append((list(loaded), list(games)))
            real_time.sleep(min(seconds, 0.01))

    monkeypatch.setattr(selfplay, "time", FakeTime("time"))
    selfplay.worker_main(
        Transport(), local, "lab-0", {**cfg, "games_per_shard": 2}, max_shards=1,
        outbox=local / "lab-0" / "outbox", stop_path=local / "STOP", seed=3, retry_wait=0.05,
    )
    assert during_backoff, "no backoff wait after the ChecksumError"
    for loaded_then, games_then in during_backoff:
        assert loaded_then == [OLD]
        assert games_then == [OLD]
    assert loaded == [OLD, NEW]
    assert games == [OLD, NEW]
    (data,) = pushed.values()
    shard = tmp_path / "shard.npz"
    shard.write_bytes(data)
    _, meta = selfplay.read_shard(shard)
    assert meta["ckpt_steps"] == [OLD, NEW]
