"""M10b acceptance checks: local launcher (scripts/run_local.py) and the
self-play benchmark (scripts/bench_selfplay.py), plus the test promises due
by M10b (PROMISES.md).

The launcher checks drive ``supervise`` with fake children: tiny stdlib-only
``python -c`` programs (FAKE_TRAINER / FAKE_WORKER below). Every fake appends
``start <time.time()> <pid> <0|1>`` to a per-role file when it starts (the last
field is 1 if ``STOP`` existed at that moment) and ``stop <time.time()>`` when
it leaves because it saw ``STOP``. The fake
trainer writes ``latest.json`` (tmp + rename) after a configurable delay.
Expected values come from those files and from wall-clock bounds, never from
the implementation's own output.

Scripts are not a package, so ``scripts/run_local.py`` and
``scripts/bench_selfplay.py`` are loaded from their paths with importlib (the
SPEC requires their logic to live in importable functions).

Note on the simultaneous-acquisition check: both threads share one pid, so a
second launcher that sees the lock always finds a live pid. The only way to
fail that check is a lock that is not exclusive (e.g. check-then-create, or
treating a lock that is still being written as stale).

The real clean-directory launch runs the real trainer and a real worker for
the SPEC's ``minutes=0.5`` (about 30-45 s). It is an explicit acceptance check,
so it is not marked slow and the referee grades it.

The script command-line tests copy the script into a temp tree and run it
there, so nothing is written to the checkout (``runs/``, ``docs/``). No
``PYTHONPATH`` is injected: SPEC 2.1 says the editable install provides
``hexaz``.
"""

import importlib.util
import itertools
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest
import torch

import hexaz.model
from hexaz import runio
from hexaz.config import load_config, save_config, validate_config
from hexaz.game import HexState
from hexaz.mcts import MCTS, StubEvaluator, select_action
from hexaz.selfplay import write_shard

REPO = Path(__file__).resolve().parents[2]
TINY = REPO / "configs" / "hex4_tiny.toml"
FIXTURES = REPO / "tests" / "fixtures"
HELDOUT = {3: FIXTURES / "heldout_3.json", 4: FIXTURES / "heldout_4.json"}


_LOADED = itertools.count()


def _load_script(name, path=None, monkeypatch=None):
    """Load a script as a module under a unique name, registered in
    sys.modules while it executes and afterwards (module-level dataclasses
    need that). With ``monkeypatch`` the entry is removed at test teardown;
    otherwise the caller pops ``sys.modules[module.__name__]``."""
    path = Path(path) if path else REPO / "scripts" / f"{name}.py"
    assert path.is_file(), f"{path} does not exist"
    unique = f"_m10b_{name}_{next(_LOADED)}"
    spec = importlib.util.spec_from_file_location(unique, path)
    module = importlib.util.module_from_spec(spec)
    if monkeypatch is not None:
        monkeypatch.setitem(sys.modules, unique, module)
    else:
        sys.modules[unique] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(unique, None)
        raise
    return module


@pytest.fixture(scope="module")
def run_local():
    module = _load_script("run_local")
    yield module
    sys.modules.pop(module.__name__, None)


@pytest.fixture
def lock_opens(monkeypatch):
    """Pass-through recorder of every ``os.open`` call on a run_local.lock:
    a list of (path, flags)."""
    calls = []
    real = os.open

    def recording(path, flags, *args, **kwargs):
        if os.path.basename(os.fspath(path)) == "run_local.lock":
            calls.append((os.fspath(path), flags))
        return real(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", recording)
    return calls


def _assert_exclusive_creates(calls):
    """SPEC step 1: the lock is created with os.open(O_CREAT | O_EXCL | O_WRONLY).
    Every os.open on the lock that creates or writes must be exclusive
    (read-only opens, e.g. to read a holder's pid, are fine)."""
    writing = [f for _, f in calls
               if f & (os.O_CREAT | os.O_WRONLY | os.O_RDWR | os.O_TRUNC)]
    assert writing, "the lock was never created with os.open"
    for flags in writing:
        assert flags & os.O_CREAT and flags & os.O_EXCL, (
            f"a non-exclusive os.open on run_local.lock (flags {flags:#o})"
        )


# --- fake children --------------------------------------------------------------

FAKE_TRAINER = r"""
import json, os, sys, time
run, delay, log, mode = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
def note(text):
    with open(log, "a") as f:
        f.write(text + "\n")
stop = os.path.join(run, "STOP")
def stale():
    try:
        with open(stop) as f:
            return int(f.read() == "left over")
    except OSError:
        return 0
note("start %r %d %d" % (time.time(), os.getpid(), stale()))
if mode == "fail":
    sys.exit(1)
written = mode == "never"
t0 = time.time()
while True:
    if not written and time.time() - t0 >= delay:
        tmp = os.path.join(run, ".tmp_latest.json.fake")
        with open(tmp, "w") as f:
            json.dump({"step": 0, "file": "ckpt_0000000.pt", "sha256": "0" * 64,
                       "board_size": 4}, f)
        os.replace(tmp, os.path.join(run, "latest.json"))
        written = True
    if mode == "failafter" and written and time.time() - t0 >= delay + 2.0:
        sys.exit(1)
    if os.path.exists(stop) and mode != "ignore":
        note("stop %r" % time.time())
        sys.exit(0)
    time.sleep(0.02)
"""

FAKE_WORKER = r"""
import os, sys, time
run, log, mode = sys.argv[1], sys.argv[2], sys.argv[3]
def note(text):
    with open(log, "a") as f:
        f.write(text + "\n")
stop = os.path.join(run, "STOP")
def stale():
    try:
        with open(stop) as f:
            return int(f.read() == "left over")
    except OSError:
        return 0
note("start %r %d %d" % (time.time(), os.getpid(), stale()))
if mode == "fail":
    sys.exit(1)
if mode == "ignore":
    # Ignores STOP and SIGTERM, so only a SIGKILL ends it; writes a heartbeat
    # every 20 ms so the test can see how long it lived after STOP.
    import signal
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    while True:
        note("beat %r" % time.time())
        time.sleep(0.02)
while True:
    if os.path.exists(stop):
        note("stop %r" % time.time())
        sys.exit(0)
    time.sleep(0.02)
"""


def _trainer_cmd(run, log, delay=0.0, mode="ok"):
    return [sys.executable, "-c", FAKE_TRAINER, str(run), str(delay), str(log), mode]


def _worker_cmd(run, log, mode="ok"):
    return [sys.executable, "-c", FAKE_WORKER, str(run), str(log), mode]


def _events(log):
    """[(kind, time, pid-or-None, stop_flag-or-None)] from a fake child's log.

    ``start`` lines carry the pid and whether STOP existed at start (0/1)."""
    if not Path(log).exists():
        return []
    out = []
    for line in Path(log).read_text().splitlines():
        parts = line.split()
        out.append((parts[0], float(parts[1]),
                    int(parts[2]) if len(parts) > 2 else None,
                    int(parts[3]) if len(parts) > 3 else None))
    return out


def _starts(log):
    return [e for e in _events(log) if e[0] == "start"]


def _stops(log):
    return [e for e in _events(log) if e[0] == "stop"]


def _pid_gone(pid):
    """True when the process no longer runs (a zombie counts as gone)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    try:
        status = Path(f"/proc/{pid}/status").read_text()
    except OSError:
        return True
    return any(line.startswith("State:") and "Z" in line.split()[1]
               for line in status.splitlines())


def _wait_gone(pid, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _pid_gone(pid):
            return True
        time.sleep(0.05)
    return _pid_gone(pid)


@pytest.fixture
def run(tmp_path):
    d = tmp_path / "fake"
    d.mkdir()
    yield d
    # Cleanup even when an assertion failed: stop every fake child that may
    # still be running (STOP first, then SIGKILL any pid from the logs).
    try:
        (d / "STOP").touch()
    except OSError:
        pass
    for log in tmp_path.glob("*.log"):
        for _, _, pid, _ in _starts(log):
            if pid and not _pid_gone(pid):
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass


def _logs(tmp_path, k):
    return tmp_path / "trainer.log", [tmp_path / f"worker{i}.log" for i in range(k)]


# --- acceptance: readiness ------------------------------------------------------


def test_workers_start_only_after_latest_json_exists(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 2)
    cmds = [_trainer_cmd(run, tlog, delay=1.0)] + [_worker_cmd(run, w) for w in wlogs]
    rc = run_local.supervise(cmds, str(run), 0.06, poll=0.1, grace=5, ready_timeout=30)
    assert rc == 0
    latest_mtime = (run / "latest.json").stat().st_mtime
    trainer_start = _starts(tlog)[0][1]
    assert latest_mtime >= trainer_start + 0.9, "fake trainer delay not honoured"
    for w in wlogs:
        starts = _starts(w)
        assert len(starts) == 1, f"{w.name}: worker must start exactly once"
        assert starts[0][1] >= latest_mtime, (
            f"{w.name} started at {starts[0][1]} before latest.json "
            f"(mtime {latest_mtime})"
        )
        assert _stops(w), f"{w.name} never saw STOP"


def test_trainer_exiting_before_ready_returns_1_and_starts_no_worker(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 2)
    cmds = [_trainer_cmd(run, tlog, mode="fail")] + [_worker_cmd(run, w) for w in wlogs]
    t0 = time.monotonic()
    rc = run_local.supervise(cmds, str(run), 1.0, poll=0.1, grace=5, ready_timeout=30)
    assert rc == 1
    assert time.monotonic() - t0 < 20, "must not wait out ready_timeout after the trainer died"
    assert len(_starts(tlog)) == 1
    for w in wlogs:
        assert not _starts(w), f"{w.name} was started although the trainer never got ready"
    assert not (run / "run_local.lock").exists()


def test_ready_timeout_returns_1_and_stops_the_trainer(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 1)
    cmds = [_trainer_cmd(run, tlog, mode="never"), _worker_cmd(run, wlogs[0])]
    t0 = time.monotonic()
    rc = run_local.supervise(cmds, str(run), 1.0, poll=0.1, grace=5, ready_timeout=1)
    elapsed = time.monotonic() - t0
    assert rc == 1
    assert 0.9 <= elapsed < 15, f"ready_timeout=1 should end readiness in ~1 s, took {elapsed:.1f}"
    assert not _starts(wlogs[0]), "worker started without latest.json"
    (start,) = _starts(tlog)
    assert _wait_gone(start[2], 2.0), "trainer still running after supervise returned"
    assert (run / "STOP").exists(), "the trainer is stopped as in step 6 (STOP created)"
    assert not (run / "run_local.lock").exists()


# --- acceptance: spawn failure --------------------------------------------------


def test_spawn_failure_returns_1_creates_stop_and_stops_trainer(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 1)
    missing = str(tmp_path / "no-such-dir" / "no-such-executable")
    cmds = [_trainer_cmd(run, tlog), [missing, "--worker", "x"], _worker_cmd(run, wlogs[0])]
    t0 = time.monotonic()
    rc = run_local.supervise(cmds, str(run), 1.0, poll=0.1, grace=5, ready_timeout=30)
    assert rc == 1
    assert time.monotonic() - t0 < 20, "a spawn failure must stop the run, not wait for the timer"
    assert (run / "STOP").exists()
    (start,) = _starts(tlog)
    assert _wait_gone(start[2], 2.0), "trainer still running"
    assert _stops(tlog), "trainer should have seen STOP and exited"
    assert not (run / "run_local.lock").exists()
    # Whatever started after the failure (if anything) must be stopped too.
    for _, _, pid, _ in _starts(wlogs[0]):
        assert _wait_gone(pid, 2.0)


# --- acceptance: lock ------------------------------------------------------------


def test_simultaneous_supervise_exactly_one_runs(run_local, run, tmp_path, lock_opens):
    tlog, wlogs = _logs(tmp_path, 1)
    cmds = [_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0])]
    barrier = threading.Barrier(2)
    results = [None, None]
    errors = []

    def go(i):
        try:
            barrier.wait()
            results[i] = run_local.supervise(cmds, str(run), 0.04, poll=0.1,
                                             grace=5, ready_timeout=30)
        except BaseException as exc:  # pragma: no cover - reported below
            errors.append(exc)

    threads = [threading.Thread(target=go, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not errors, errors
    assert sorted(results) == [0, 2], f"expected one 0 and one 2, got {results}"
    assert len(_starts(tlog)) == 1, "the trainer must be started exactly once"
    assert len(_starts(wlogs[0])) == 1, "the worker must be started exactly once"
    assert not (run / "run_local.lock").exists()
    # One race can pass by luck with a check-then-create lock; the SPEC fixes
    # an exclusive create, so require it on every creating open.
    _assert_exclusive_creates(lock_opens)
    assert sum(1 for _, f in lock_opens if f & os.O_EXCL) >= 2, (
        "both launchers must try the exclusive create"
    )


def test_second_supervise_while_first_runs_returns_2_and_starts_nothing(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 1)
    cmds = [_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0])]
    first = {}
    t = threading.Thread(target=lambda: first.setdefault(
        "rc", run_local.supervise(cmds, str(run), 0.06, poll=0.1, grace=5, ready_timeout=30)))
    t.start()
    try:
        deadline = time.monotonic() + 20
        while not _starts(wlogs[0]) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert _starts(wlogs[0]), "first launcher never started its worker"
        lock = run / "run_local.lock"
        assert json.loads(lock.read_text()) == {"pid": os.getpid()}
        tlog2, wlogs2 = tmp_path / "t2.log", [tmp_path / "w2.log"]
        cmds2 = [_trainer_cmd(run, tlog2), _worker_cmd(run, wlogs2[0])]
        rc2 = run_local.supervise(cmds2, str(run), 0.02, poll=0.1, grace=5, ready_timeout=30)
        assert rc2 == 2
        assert not _starts(tlog2) and not _starts(wlogs2[0])
        assert json.loads(lock.read_text()) == {"pid": os.getpid()}
        assert not (run / "STOP").exists(), "the refused launcher must not touch STOP"
    finally:
        t.join(60)
    assert first.get("rc") == 0
    assert len(_starts(tlog)) == 1


def test_live_foreign_lock_returns_2_and_changes_nothing(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 1)
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        lock = run / "run_local.lock"
        lock.write_text(json.dumps({"pid": holder.pid}))
        (run / "STOP").write_text("stale")
        before = sorted(p.name for p in run.iterdir())
        rc = run_local.supervise([_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0])],
                                 str(run), 0.02, poll=0.1, grace=5, ready_timeout=30)
        assert rc == 2
        assert json.loads(lock.read_text()) == {"pid": holder.pid}
        assert (run / "STOP").read_text() == "stale", "step 2 must not run without the lock"
        assert sorted(p.name for p in run.iterdir()) == before
        assert not _starts(tlog) and not _starts(wlogs[0])
    finally:
        holder.kill()
        holder.wait()


@pytest.mark.parametrize("content", ["dead-pid", "garbage"])
def test_stale_lock_is_replaced(run_local, run, tmp_path, content, lock_opens):
    tlog, wlogs = _logs(tmp_path, 1)
    lock = run / "run_local.lock"
    if content == "dead-pid":
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        lock.write_text(json.dumps({"pid": dead.pid}))
    else:
        lock.write_text("not json {")
    seen = {}

    def watch():
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and "lock" not in seen:
            if _starts(wlogs[0]):
                try:
                    seen["lock"] = json.loads(lock.read_text())
                except (OSError, ValueError):
                    pass
            time.sleep(0.02)

    watcher = threading.Thread(target=watch)
    watcher.start()
    rc = run_local.supervise([_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0])],
                             str(run), 0.04, poll=0.1, grace=5, ready_timeout=30)
    watcher.join(30)
    assert rc == 0
    assert len(_starts(tlog)) == 1 and len(_starts(wlogs[0])) == 1
    assert seen.get("lock") == {"pid": os.getpid()}, "lock must hold our pid while running"
    assert not lock.exists()
    _assert_exclusive_creates(lock_opens)
    # The first exclusive create meets the stale lock; the one retry wins.
    assert sum(1 for _, f in lock_opens if f & os.O_EXCL) == 2, lock_opens


def test_stale_lock_retry_that_loses_returns_2(run_local, run, tmp_path, monkeypatch):
    """SPEC step 1: a dead-pid lock is removed and the O_EXCL create retried
    once; if another launcher takes the lock in between, return 2."""
    tlog, wlogs = _logs(tmp_path, 1)
    lock = run / "run_local.lock"
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    lock.write_text(json.dumps({"pid": dead.pid}))
    (run / "STOP").write_text("stale")
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    real = os.open
    excl_calls = []

    def racing(path, flags, *args, **kwargs):
        if os.path.basename(os.fspath(path)) == "run_local.lock" and flags & os.O_EXCL:
            excl_calls.append(flags)
            if len(excl_calls) == 2:
                # Another launcher wins the race just before our retry.
                lock.write_text(json.dumps({"pid": holder.pid}))
        return real(path, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", racing)
    try:
        rc = run_local.supervise([_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0])],
                                 str(run), 0.02, poll=0.1, grace=5, ready_timeout=30)
        monkeypatch.undo()
        assert len(excl_calls) == 2, f"expected one create and one retry, got {len(excl_calls)}"
        assert rc == 2
        assert not _starts(tlog) and not _starts(wlogs[0]), "a launcher without the lock started children"
        assert json.loads(lock.read_text()) == {"pid": holder.pid}, "the winner's lock was changed"
        assert (run / "STOP").read_text() == "stale", "step 2 must not run without the lock"
    finally:
        monkeypatch.undo()
        holder.kill()
        holder.wait()


def test_lock_not_removed_if_no_longer_ours(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 1)
    lock = run / "run_local.lock"
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        swapped = {}

        def swap_lock():
            # Swap only once the worker is seen running (supervise is then in
            # its run loop) and record when, so a late write can't recreate
            # the lock and hide an implementation that removes it regardless.
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if _starts(wlogs[0]):
                    lock.write_text(json.dumps({"pid": other.pid}))
                    swapped["at"] = time.monotonic()
                    return
                time.sleep(0.02)

        t = threading.Thread(target=swap_lock)
        t.start()
        run_local.supervise([_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0])],
                            str(run), 0.05, poll=0.1, grace=5, ready_timeout=30)
        returned = time.monotonic()
        t.join(30)
        assert "at" in swapped, "the worker never started, so the lock was never swapped"
        assert swapped["at"] < returned, "the lock was swapped only after supervise returned"
        assert lock.exists(), "a lock holding someone else's pid must not be removed"
        assert json.loads(lock.read_text()) == {"pid": other.pid}
    finally:
        other.kill()
        other.wait()


# --- acceptance: stopping ---------------------------------------------------------


def test_timer_stop_all_children_see_stop_and_return_0(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 2)
    cmds = [_trainer_cmd(run, tlog)] + [_worker_cmd(run, w) for w in wlogs]
    t0 = time.monotonic()
    rc = run_local.supervise(cmds, str(run), 0.02, poll=0.1, grace=5, ready_timeout=30)
    elapsed = time.monotonic() - t0
    assert rc == 0
    assert 1.0 <= elapsed < 15, f"minutes=0.02 is 1.2 s; supervise took {elapsed:.2f} s"
    assert (run / "STOP").exists()
    for log in [tlog, *wlogs]:
        assert len(_starts(log)) == 1, f"{log.name} must start once"
        assert len(_stops(log)) == 1, f"{log.name} must exit on STOP"
        assert _pid_gone(_starts(log)[0][2])
    assert not (run / "run_local.lock").exists()


@pytest.mark.parametrize("failing", ["worker", "trainer-after-ready"])
def test_child_failure_creates_stop_and_returns_1(run_local, run, tmp_path, failing, capfd):
    tlog, wlogs = _logs(tmp_path, 2)
    if failing == "worker":
        cmds = [_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0]),
                _worker_cmd(run, wlogs[1], mode="fail")]
        survivors = [tlog, wlogs[0]]
        failed_index, failed_log = 2, wlogs[1]
    else:
        # The trainer publishes latest.json, then exits 1 two seconds later
        # (well after readiness, so this is a run-time failure, not step 4).
        cmds = [_trainer_cmd(run, tlog, mode="failafter"), _worker_cmd(run, wlogs[0]),
                _worker_cmd(run, wlogs[1])]
        survivors = wlogs
        failed_index, failed_log = 0, tlog
    capfd.readouterr()
    t0 = time.monotonic()
    rc = run_local.supervise(cmds, str(run), 1.0, poll=0.1, grace=5, ready_timeout=30)
    elapsed = time.monotonic() - t0
    out = "".join(capfd.readouterr())
    assert rc == 1
    assert elapsed < 20, f"a failed child must end the run early (minutes=1), took {elapsed:.1f}"
    assert (run / "STOP").exists()
    for log in survivors:
        assert _stops(log), f"{log.name} did not see STOP"
        assert _pid_gone(_starts(log)[0][2])
    assert not (run / "run_local.lock").exists()
    # SPEC step 7: "name the failed child" (its index or its command; for the
    # trainer its role name counts too).
    # The index must sit next to a word that marks it as a child index (e.g.
    # "child 2", "worker #2", "cmds[2]", "index=2"); a bare "2" is not enough.
    # Printing the failed command counts too: its arguments include the log path.
    word = r"(?:child|worker|cmd|cmds|command|commands|index|idx|process|proc)"
    named = (
        re.search(rf"\b{word}\s*(?:\[|#|=|:|no\.?)?\s*{failed_index}\b", out, re.IGNORECASE)
        or str(failed_log) in out
    )
    if failing != "worker":
        named = named or re.search("trainer", out, re.IGNORECASE)
    assert named, (
        f"the failed child (index {failed_index}) is not named in the output: {out!r}"
    )


def test_keyboard_interrupt_stops_children_and_returns_0(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 2)
    cmds = [_trainer_cmd(run, tlog)] + [_worker_cmd(run, w) for w in wlogs]
    done = threading.Event()
    sent = threading.Event()

    def interrupt():
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not done.is_set():
            if all(_starts(w) for w in wlogs):
                time.sleep(0.3)
                if not done.is_set():
                    sent.set()
                    signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)
                return
            time.sleep(0.05)

    helper = threading.Thread(target=interrupt)
    helper.start()
    t0 = time.monotonic()
    try:
        rc = run_local.supervise(cmds, str(run), 1.0, poll=0.1, grace=5, ready_timeout=30)
    except KeyboardInterrupt:
        pytest.fail("supervise let KeyboardInterrupt escape instead of stopping the run")
    finally:
        done.set()
        helper.join(30)
    elapsed = time.monotonic() - t0
    assert sent.is_set(), "the workers never started, so no interrupt was sent"
    assert rc == 0
    assert elapsed < 20, f"an interrupt must end the run early (minutes=1), took {elapsed:.1f}"
    assert (run / "STOP").exists()
    for log in [tlog, *wlogs]:
        assert len(_stops(log)) == 1, f"{log.name} did not see STOP"
        assert _pid_gone(_starts(log)[0][2])
    assert not (run / "run_local.lock").exists()


def test_child_ignoring_stop_is_killed_after_grace(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 2)
    # wlogs[1] ignores STOP and SIGTERM and writes a heartbeat every 20 ms.
    cmds = [_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0]),
            _worker_cmd(run, wlogs[1], mode="ignore")]
    stop_seen = {}
    done = threading.Event()

    def watch_stop():
        while not done.is_set():
            if (run / "STOP").exists():
                stop_seen["t"] = time.time()
                return
            time.sleep(0.005)

    watcher = threading.Thread(target=watch_stop)
    watcher.start()
    t0 = time.monotonic()
    try:
        rc = run_local.supervise(cmds, str(run), 0.02, poll=0.1, grace=1, ready_timeout=30)
    finally:
        done.set()
        watcher.join(10)
    elapsed = time.monotonic() - t0
    (start,) = _starts(wlogs[1])
    assert _wait_gone(start[2], 2.0), (
        "the STOP/SIGTERM-ignoring child is still alive 2 s after supervise returned "
        "(it must be killed, not only terminated)"
    )
    assert not _stops(wlogs[1])
    assert _stops(wlogs[0]) and _stops(tlog)
    # When STOP appeared: the earliest of the watcher's sighting and its mtime.
    assert (run / "STOP").exists()
    stop_t = min(stop_seen.get("t", float("inf")), (run / "STOP").stat().st_mtime)
    beats = [e[1] for e in _events(wlogs[1]) if e[0] == "beat"]
    assert beats, "the ignoring child never wrote a heartbeat"
    assert beats[-1] >= stop_t + 0.8, (
        f"the ignoring child was killed {beats[-1] - stop_t:.2f} s after STOP; "
        "grace=1 means it gets about 1 s first"
    )
    assert elapsed < 15, f"took {elapsed:.2f} s"
    # A killed child did not exit 0, so by step 7 the result is 1.
    assert rc == 1
    assert not (run / "run_local.lock").exists()


def test_stale_stop_is_removed_at_start(run_local, run, tmp_path):
    tlog, wlogs = _logs(tmp_path, 1)
    (run / "STOP").write_text("left over")
    cmds = [_trainer_cmd(run, tlog), _worker_cmd(run, wlogs[0])]
    rc = run_local.supervise(cmds, str(run), 0.03, poll=0.1, grace=5, ready_timeout=30)
    assert rc == 0
    for log in (tlog, wlogs[0]):
        (start,) = _starts(log)
        assert start[3] == 0, f"{log.name} started while the stale STOP still existed"
        assert len(_stops(log)) == 1, f"{log.name} must exit exactly once, on the new STOP"


# --- acceptance: build_commands and the real launch -------------------------------


def test_build_commands_gives_the_exact_lists(run_local):
    cfg, rd = "/x/configs/smoke.toml", "/y/runs/smoke"
    for workers in (0, 1, 3):
        for device in ("cpu", "cuda"):
            cmds = run_local.build_commands(cfg, rd, workers, device)
            assert cmds[0] == [sys.executable, "-m", "hexaz.train", rd, "--init", cfg,
                               "--device", device]
            assert len(cmds) == 1 + workers
            # SPEC names the worker f"local{i}" with seed str(i) but does not
            # fix where i starts; accept 0..K-1 or 1..K, consistently.
            for base in (0, 1):
                expected = [[sys.executable, "-m", "hexaz.selfplay", rd,
                             "--worker", f"local{i}", "--seed", str(i)]
                            for i in range(base, base + workers)]
                if cmds[1:] == expected:
                    break
            else:
                pytest.fail(f"worker commands are not the SPEC lists: {cmds[1:]}")
            assert all(isinstance(a, str) for c in cmds for a in c)


def test_real_clean_directory_launch_produces_a_shard(run_local, tmp_path):
    src = tmp_path / "smoke.toml"
    shutil.copy(TINY, src)
    lines = [line for line in src.read_text().splitlines()
             if line.split("=")[0].strip() not in ("sims_selfplay", "games_per_shard")]
    src.write_text("\n".join(lines + ["sims_selfplay = 4", "games_per_shard = 1"]) + "\n")
    cfg = load_config(src)
    assert cfg["sims_selfplay"] == 4 and cfg["games_per_shard"] == 1 and cfg["run"] == "smoke"
    rd = tmp_path / "runs" / "smoke"
    rd.mkdir(parents=True)
    cmds = run_local.build_commands(str(src), str(rd), 1, "cpu")
    rc = run_local.supervise(cmds, str(rd), 0.5, poll=1.0, grace=60, ready_timeout=120)
    logs = {p.name: p.read_text(errors="replace")[-2000:]
            for p in (rd / "logs").glob("*.log")} if (rd / "logs").is_dir() else {}
    assert rc == 0, logs
    shards = [p for p in (rd / "games").glob("*.npz") if not p.name.startswith(".tmp_")]
    assert shards, f"no shard in games/: {logs}"
    assert (rd / "config.toml").is_file() and (rd / "latest.json").is_file()
    assert (rd / "logs" / "0.log").is_file() and (rd / "logs" / "1.log").is_file()
    assert not (rd / "run_local.lock").exists()


def test_run_local_command_line_calls_supervise_with_built_commands(tmp_path, monkeypatch):
    # A copy of the script in a temp tree, run with cwd = tree: whether main()
    # resolves runs/ from the cwd or from its own location, it lands in
    # tree/runs, never in the checkout.
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    (tree / "configs").mkdir()
    script_src = REPO / "scripts" / "run_local.py"
    assert script_src.is_file(), f"{script_src} does not exist"
    script = tree / "scripts" / "run_local.py"
    shutil.copy(script_src, script)
    mod = _load_script("run_local", script, monkeypatch)  # a fresh module: the stub never leaks
    # File stem "smoke", but the config names its run explicitly.
    src = tree / "configs" / "smoke.toml"
    src.write_text('run = "explicit_run"\n' + TINY.read_text())
    assert load_config(src)["run"] == "explicit_run"
    calls = []

    def stub(*args, **kwargs):
        calls.append((args, kwargs))
        return 0

    monkeypatch.setattr(mod, "supervise", stub)
    monkeypatch.chdir(tree)
    monkeypatch.setattr(sys, "argv", ["run_local.py", "--config", str(src), "--workers", "2",
                                      "--minutes", "0.5", "--device", "cpu"])
    try:
        mod.main()
    except SystemExit as exc:
        assert exc.code in (0, None), f"main() exited with {exc.code!r}"
    assert len(calls) == 1, f"supervise must be called exactly once, got {len(calls)}"
    args, kwargs = calls[0]
    names = ["cmds", "run_dir", "minutes"]
    bound = dict(zip(names, args))
    bound.update({k: v for k, v in kwargs.items() if k in names})
    assert set(names) <= set(bound), f"supervise called without {names}: {args} {kwargs}"
    cmds, run_dir, minutes = bound["cmds"], str(bound["run_dir"]), bound["minutes"]
    assert Path(run_dir).resolve() == (tree / "runs" / "explicit_run").resolve(), run_dir
    assert float(minutes) == 0.5
    assert len(cmds) == 3, "trainer + 2 workers"
    cmds = [[str(a) for a in c] for c in cmds]
    trainer = cmds[0]
    assert trainer[:4] == [sys.executable, "-m", "hexaz.train", run_dir]
    assert trainer[4] == "--init" and Path(trainer[5]).resolve() == src.resolve()
    assert trainer[6:] == ["--device", "cpu"]
    for base in (0, 1):
        expected = [[sys.executable, "-m", "hexaz.selfplay", run_dir,
                     "--worker", f"local{i}", "--seed", str(i)] for i in (base, base + 1)]
        if cmds[1:] == expected:
            break
    else:
        pytest.fail(f"worker commands are not the SPEC lists: {cmds[1:]}")


# --- acceptance: bench --------------------------------------------------------------


CHECKOUT_BENCH = REPO / "docs" / "BENCH.md"


def _checkout_bench_state():
    """The checkout's docs/BENCH.md: (bytes, mtime_ns), or None if absent."""
    if not CHECKOUT_BENCH.exists():
        return None
    return CHECKOUT_BENCH.read_bytes(), CHECKOUT_BENCH.stat().st_mtime_ns


def _bench_tree(tmp_path):
    """A temp tree with its own copy of the script and an empty docs/, so the
    script never writes the checkout's docs/BENCH.md."""
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    (tree / "docs").mkdir()
    script = tree / "scripts" / "bench_selfplay.py"
    src = REPO / "scripts" / "bench_selfplay.py"
    assert src.is_file(), f"{src} does not exist"
    shutil.copy(src, script)
    return tree, script


def _rate(row):
    value = row["games_per_hour_per_core"]
    assert isinstance(value, (int, float)) and not isinstance(value, bool)
    assert np.isfinite(value) and value > 0
    return float(value)


def test_bench_returns_one_measured_result_per_leaf_batch(tmp_path, monkeypatch):
    before = _checkout_bench_state()
    tree, script = _bench_tree(tmp_path)
    monkeypatch.chdir(tree)
    bench_mod = _load_script("bench_selfplay", script, monkeypatch)
    cfg = load_config(TINY)
    assert cfg["sims_selfplay"] == 64

    # SPEC's check: one call with both leaf batches gives one dict each.
    both = bench_mod.bench(cfg, 1, [1, 4])
    assert isinstance(both, list) and len(both) == 2
    for row in both:
        assert isinstance(row, dict)
        _rate(row)

    sizes = []
    empty_calls = [0]
    sleep_s = [0.0]
    original = hexaz.model.HexNet.forward

    def forward(self, x):
        sizes.append(int(x.shape[0]))
        # A call holding an empty board (planes 0 and 1 all zero) is the root
        # evaluation of a new game: once per game (plus any fixed warm-up).
        if bool((x[:, :2].reshape(x.shape[0], -1).abs().sum(dim=1) == 0).any()):
            empty_calls[0] += 1
        time.sleep(sleep_s[0])
        return original(self, x)

    monkeypatch.setattr(hexaz.model.HexNet, "forward", forward)

    def measure(games, lb, s):
        sizes.clear()
        empty_calls[0] = 0
        sleep_s[0] = s
        result = bench_mod.bench(cfg, games, [lb])
        assert isinstance(result, list) and len(result) == 1
        return {"calls": len(sizes), "sizes": list(sizes), "empty": empty_calls[0],
                "rate": _rate(result[0]), "games": games, "s": s}

    # Leaf batch 1 really evaluates one leaf per call.
    one = measure(1, 1, 0.0)
    assert one["calls"], "bench with leaf batch 1 never ran the net"
    assert set(one["sizes"]) == {1}, f"leaf batch 1 gave batch sizes {sorted(set(one['sizes']))}"
    # One 4x4 game: at most 16 moves of 64 sims (+ a root evaluation each).
    assert 64 <= one["calls"] <= 16 * 65 + 2, (
        f"{one['calls']} net calls for one game at sims_selfplay=64"
    )

    # Three leaf-batch-4 runs with a known sleep per net call. The time is
    # then about calls * (s + o) for a fixed per-call overhead o, so
    # rate * calls / games = K / (s + o), with K = 3600 / (per-core divisor);
    # the unknown divisor cancels in every ratio below.
    a = measure(1, 4, 0.002)
    b = measure(2, 4, 0.002)
    c = measure(1, 4, 0.012)
    for run_ in (a, b, c):
        assert run_["calls"], "bench with leaf batch 4 never ran the net"
        assert max(run_["sizes"]) <= 4, f"leaf batch 4 gave a batch of {max(run_['sizes'])}"
    assert max(a["sizes"] + b["sizes"] + c["sizes"]) > 1, (
        "leaf batch 4 never batched more than one leaf"
    )

    # games is honoured: asking for 2 games plays one more game than asking for 1.
    assert b["empty"] - a["empty"] == 1, (
        f"games=2 started {b['empty']} games, games=1 started {a['empty']}"
    )
    assert c["empty"] == a["empty"], (c["empty"], a["empty"])

    def per_call(r):
        return r["rate"] * r["calls"] / r["games"]

    # Same sleep: the call-normalised rate per game must agree (a bench that
    # plays one game for games=2 halves it). The 12 ms run below catches a
    # constant rate.
    ratio_ab = per_call(b) / per_call(a)
    assert 1 / 1.6 <= ratio_ab <= 1.6, (
        f"games=2 vs games=1 at the same per-call cost: normalised rates differ by {ratio_ab:.2f}x"
    )
    # Sleep 12 ms vs 2 ms per call: (2 + o) / (12 + o) lies in [1/6, 1); a
    # constant rate gives ~1. Allow noise below 1/6, require clearly < 0.5.
    ratio_ca = per_call(c) / per_call(a)
    assert 0.1 <= ratio_ca < 0.5, (
        f"6x the per-call time changed the normalised rate by {ratio_ca:.2f}x "
        "(expected between 1/6 and 1/2): the rate is not measured from the games played"
    )
    # r * c * s / games is the sleep-dominated part of the rate; it agrees
    # within a loose factor across the three runs (o >= 0 only raises the
    # 12 ms value relative to the 2 ms ones, by at most 6x).
    vals = [per_call(r) * r["s"] for r in (a, b, c)]
    assert max(vals) / min(vals) < 4.0, vals
    assert _checkout_bench_state() == before, "bench touched the checkout's docs/BENCH.md"


def test_bench_command_line_prints_and_appends_to_bench_md(tmp_path):
    before = _checkout_bench_state()
    tree, script = _bench_tree(tmp_path)
    cfg = tmp_path / "hex4_tiny.toml"
    shutil.copy(TINY, cfg)
    env = dict(os.environ)  # passed through unchanged: no PYTHONPATH injection
    md = tree / "docs" / "BENCH.md"
    contents = []
    for attempt in (1, 2):
        r = subprocess.run([sys.executable, str(script), "--config", str(cfg),
                            "--games", "1", "--leaf-batch", "1"],
                           cwd=tree, env=env, capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr[-3000:]
        assert r.stdout.strip(), "bench_selfplay printed nothing"
        assert md.is_file(), "docs/BENCH.md was not written in the script's tree"
        text = md.read_text()
        assert platform.node() in text, "BENCH.md does not name the machine"
        contents.append(md.read_bytes())
    assert len(contents[1]) > len(contents[0]) and contents[1].startswith(contents[0]), (
        "the second run did not append to BENCH.md (the first run's text must stay as a prefix)"
    )
    assert _checkout_bench_state() == before, "the script touched the checkout's docs/BENCH.md"


def _cpu_names():
    """Every reasonable name for this machine's CPU (any one may be used)."""
    names = [platform.processor(), platform.machine()]
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name") and ":" in line:
                names.append(line.split(":", 1)[1].strip())
                break
    except OSError:
        pass
    return [n for n in names if n and n.strip()]


def test_bench_main_prints_and_appends_the_measured_rates(tmp_path, monkeypatch, capsys):
    before = _checkout_bench_state()
    tree, script = _bench_tree(tmp_path)
    monkeypatch.chdir(tree)
    bench_mod = _load_script("bench_selfplay", script, monkeypatch)
    cfg_path = tmp_path / "hex4_tiny.toml"
    shutil.copy(TINY, cfg_path)
    # Wrap the real bench (so each row keeps whatever fields the script uses)
    # and replace only the rates with distinctive values.
    real = bench_mod.bench
    marks = iter([12345.6, 23456.7])
    seen = []

    def marked(cfg, games, leaf_batches):
        seen.append((games, list(leaf_batches)))
        rows = real(cfg, games, leaf_batches)
        for row in rows:
            row["games_per_hour_per_core"] = next(marks)
        return rows

    monkeypatch.setattr(bench_mod, "bench", marked)
    monkeypatch.setattr(sys, "argv", ["bench_selfplay.py", "--config", str(cfg_path),
                                      "--games", "1", "--leaf-batch", "1,4"])
    md = tree / "docs" / "BENCH.md"
    try:
        bench_mod.main()
    except SystemExit as exc:
        assert exc.code in (0, None), f"main() exited with {exc.code!r}"
    out = capsys.readouterr().out
    assert seen, "main() never called bench()"
    assert sum(len(lbs) for _, lbs in seen) == 2 and all(g == 1 for g, _ in seen), seen
    assert sorted(lb for _, lbs in seen for lb in lbs) == [1, 4]
    assert md.is_file(), "docs/BENCH.md was not written in the script's tree"
    appended = md.read_text()

    number = re.compile(
        r"\d{1,3}(?:[,_]\d{3})+(?:\.\d+)?(?:[eE][-+]?\d+)?|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
    )

    def numbers(text):
        vals = []
        for m in number.findall(text):
            try:
                vals.append(float(m.replace(",", "").replace("_", "")))
            except ValueError:
                pass
        return vals

    for label, text in (("stdout", out), ("BENCH.md", appended)):
        vals = numbers(text)
        for rate in (12345.6, 23456.7):
            assert any(abs(v - rate) <= 0.02 * rate for v in vals), (
                f"{label} lacks the measured rate {rate} (within 2%): {text!r}"
            )
    assert platform.node() in appended, "BENCH.md does not name the machine"
    cpus = _cpu_names()
    assert any(c in appended for c in cpus), f"BENCH.md names none of the CPU names {cpus}"
    assert _checkout_bench_state() == before, "main() touched the checkout's docs/BENCH.md"


# --- test promises due by M10b ------------------------------------------------------


def _trainer_run(tmp_path, **overrides):
    cfg = validate_config({
        "run": "trainer", "board_size": 4, "blocks": 1, "channels": 4,
        "batch_size": 8, "min_buffer_games": 1, "window_games": 8,
        **overrides,
    })
    rd = tmp_path / cfg["run"]
    (rd / "games").mkdir(parents=True)
    (rd / "ckpt").mkdir()
    save_config(cfg, rd / "config.toml")
    return rd


def _game(n):
    state = HexState(n, False)
    moves = [a for row in range(n - 1) for a in (row * n, row + 1)]
    moves.append((n - 1) * n)
    planes, pi, masks, z = [], [], [], []
    for ply, a in enumerate(moves):
        planes.append(state.encode())
        masks.append(state.legal_mask())
        p = np.zeros(n * n + 1, dtype=np.float32)
        p[state.to_canonical_action(a)] = 1
        pi.append(p)
        z.append(1 if ply % 2 == 0 else -1)
        state = state.play(a)
    return {"planes": np.array(planes, dtype=np.uint8), "pi": np.array(pi, dtype=np.float32),
            "mask": np.array(masks, dtype=np.uint8), "z": np.array(z, dtype=np.float32)}


def _shard(rd, worker, games, *, mtime=100, run_name=None):
    shard_id, path = write_shard(rd / "games", worker, [_game(4)] * games, {
        "run": run_name or rd.name, "swap_mix": 0.0, "ckpt_steps": [0] * games,
    })
    os.utime(path, (mtime, mtime))
    return shard_id


def _latest_payload(rd):
    latest = json.loads((rd / "latest.json").read_text())
    return latest, torch.load(rd / "ckpt" / latest["file"], map_location="cpu",
                              weights_only=True)


def test_promise_trainer_resume_restores_adam_state_exactly(tmp_path):
    from hexaz.train import Trainer

    rd = _trainer_run(tmp_path)
    _shard(rd, "a", 2)
    trainer = Trainer(rd)
    trainer.ingest()
    assert trainer.train_steps(5) == 5
    trainer.save()
    _, payload = _latest_payload(rd)
    saved = payload["optimizer"]
    assert saved["state"], "the committed optimizer has no Adam state"

    restarted = Trainer(rd)
    got = restarted.optimizer.state_dict()
    assert got["param_groups"] == saved["param_groups"]
    assert set(got["state"]) == set(saved["state"])
    for key, state in saved["state"].items():
        assert set(got["state"][key]) >= {"exp_avg", "exp_avg_sq", "step"}
        for name in ("exp_avg", "exp_avg_sq", "step"):
            a = torch.as_tensor(got["state"][key][name]).detach().cpu().numpy()
            b = torch.as_tensor(state[name]).detach().cpu().numpy()
            assert np.array_equal(a, b), f"param {key} {name} differs after restart"
        assert float(torch.as_tensor(state["step"])) == 5.0


def test_promise_restart_does_not_replay_the_sampling_sequence(tmp_path, monkeypatch):
    """R79: a trainer restarted at step 5 must not draw the same first batch
    as a fresh trainer at step 0 (the sampling RNG depends on the step)."""
    from hexaz.train import Trainer

    seen = []
    original = hexaz.model.HexNet.forward

    def forward(self, x):
        seen.append(x.detach().cpu().numpy().copy())
        return original(self, x)

    monkeypatch.setattr(hexaz.model.HexNet, "forward", forward)

    # Run A: fresh trainer, first batch at step 0.
    rd_a = _trainer_run(tmp_path, run="first")
    _shard(rd_a, "a", 2)
    trainer = Trainer(rd_a)
    assert trainer.ingest() == 2
    seen.clear()
    assert trainer.train_steps(1) == 1
    assert seen, "training never called HexNet.forward"
    batch_a = seen[0]

    # Run B: same config, same data; train 5 steps, commit, restart, step once.
    rd_b = _trainer_run(tmp_path, run="second")
    _shard(rd_b, "a", 2)
    trainer = Trainer(rd_b)
    assert trainer.ingest() == 2
    assert trainer.train_steps(5) == 5
    trainer.save()
    restarted = Trainer(rd_b)
    assert restarted.step == 5
    seen.clear()
    assert restarted.train_steps(1) == 1
    assert seen, "training never called HexNet.forward"
    batch_b = seen[0]

    assert batch_a.shape == batch_b.shape
    assert not np.array_equal(batch_a, batch_b), (
        "the restarted trainer replayed the fresh trainer's first batch"
    )


def _start_train_cli(rd, poll):
    return subprocess.Popen(
        [sys.executable, "-m", "hexaz.train", str(rd), "--poll", str(poll), "--device", "cpu"],
        cwd=rd.parent, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )


def _wait_for(pred, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(0.05)
    return pred()


def test_promise_cli_stop_during_idle_wait_exits_early(tmp_path):
    rd = _trainer_run(tmp_path)
    proc = _start_train_cli(rd, 120)
    try:
        assert _wait_for(lambda: (rd / "latest.json").exists(), 60), "step 0 never published"
        time.sleep(1.5)  # well inside the 120 s idle poll
        assert proc.poll() is None
        t0 = time.monotonic()
        (rd / "STOP").touch()
        rc = proc.wait(30)
        assert rc == 0
        assert time.monotonic() - t0 < 10, "STOP was not noticed during the idle wait"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def test_promise_cli_stop_publishes_trained_uncommitted_steps(tmp_path):
    rd = _trainer_run(tmp_path, ckpt_every=1000, steps_per_game=4)
    _shard(rd, "a", 2)  # cap = 4 * 2 = 8 steps, far below ckpt_every
    proc = _start_train_cli(rd, 120)
    try:
        def trained():
            log = rd / "train_log.csv"
            return log.exists() and any(line.startswith("8,")
                                        for line in log.read_text().splitlines())
        assert _wait_for(trained, 90), "trainer never reached step 8"
        time.sleep(1.0)  # now idle: cap reached, nothing new to ingest
        assert json.loads((rd / "latest.json").read_text())["step"] == 0
        t0 = time.monotonic()
        (rd / "STOP").touch()
        assert proc.wait(30) == 0
        assert time.monotonic() - t0 < 10
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    latest, payload = _latest_payload(rd)
    assert latest["step"] == 8 and latest["file"] == "ckpt_0000008.pt"
    assert latest["sha256"] == runio.sha256_file(rd / "ckpt" / latest["file"])
    assert payload["step"] == 8 and payload["ledger"]["games_ingested"] == 2


def test_promise_rejected_ids_survive_restart_and_are_not_reread(tmp_path, monkeypatch):
    import hexaz.train as train_mod
    from hexaz.train import Trainer

    rd = _trainer_run(tmp_path)
    good = _shard(rd, "a", 2, mtime=100)
    bad = _shard(rd, "b", 1, mtime=110, run_name="another")
    trainer = Trainer(rd)
    assert trainer.ingest() == 2
    assert trainer.train_steps(1) == 1
    trainer.save()
    _, payload = _latest_payload(rd)
    assert payload["ledger"] == {"shards": [good], "rejected": [bad], "games_ingested": 2}

    restarted = Trainer(rd)
    assert restarted.ledger["rejected"] == [bad]
    assert restarted.ledger["shards"] == [good]
    calls = []
    original = train_mod.read_shard

    def recording(path):
        calls.append(Path(path).stem)
        return original(path)

    monkeypatch.setattr(train_mod, "read_shard", recording)
    assert restarted.ingest() == 0
    assert bad not in calls and good not in calls, calls
    assert restarted.ledger == {"shards": [good], "rejected": [bad], "games_ingested": 2}


def test_promise_make_heldout_different_seeds_give_different_output(tmp_path):
    gen = REPO / "scripts" / "make_heldout.py"
    outs = []
    for seed in (99, 100):
        out = tmp_path / f"h{seed}.json"
        r = subprocess.run([sys.executable, str(gen), "--n", "3", "--count", "20",
                            "--seed", str(seed), "--out", str(out)],
                           cwd=tmp_path, capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        outs.append(out.read_bytes())
    assert outs[0] != outs[1], "different seeds produced identical held-out files"


class _RuleRecorder:
    def __init__(self):
        self.inner = StubEvaluator()
        self.count = 0
        self.bad = 0

    def evaluate(self, states):
        states = list(states)
        for s in states:
            self.count += 1
            if s.swap_rule is not False:
                self.bad += 1
        return self.inner.evaluate(states)


@pytest.mark.parametrize("n", [3, 4])
def test_promise_solver_accuracy_searches_with_swap_rule_off(n):
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[n])
    rec = _RuleRecorder()
    arena.solver_accuracy(rec, positions, n, 4)
    assert rec.count >= len(positions), "evaluator saw fewer states than positions"
    assert rec.bad == 0, f"{rec.bad} of {rec.count} evaluated states had swap_rule on"


def test_promise_solver_accuracy_4x4_matches_direct_mcts_at_1_and_32_sims():
    from hexaz import arena

    _, positions = arena.load_heldout(HELDOUT[4])
    states = [HexState.from_moves(4, False, [int(a) for a in p["moves"]]) for p in positions]
    truth = [set(int(a) for a in p["winning_moves"]) for p in positions]
    expected = {}
    for sims in (1, 32):
        searcher = MCTS(StubEvaluator(), leaf_batch=1)
        hits = sum(select_action(searcher.search(s, sims).visits, 0, None) in t
                   for s, t in zip(states, truth))
        expected[sims] = hits / len(states)
        got = arena.solver_accuracy(StubEvaluator(), positions, 4, sims)
        assert got == expected[sims], f"sims={sims}: {got!r} != {expected[sims]!r}"
