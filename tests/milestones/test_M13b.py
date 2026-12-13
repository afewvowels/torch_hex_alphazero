"""Remote worker integration and deferred worker and launcher regressions."""

from contextlib import ExitStack, contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from queue import Queue
import signal
import subprocess
import sys
from threading import Event, Thread, Timer
import time

import pytest

from hexaz import farm, model, runio, selfplay
from hexaz.config import save_config, validate_config
from hexaz.mcts import StubEvaluator


HOST = "127.0.0.1"
TOKEN = "m13b-test-token"
WORKER = "cpu-3"
OLD, NEW = 17, 83
RETRY = 0.1


def _publish(run, step, data=None):
    filename = f"ckpt_{step:07d}.pt"
    path = run / "ckpt" / filename
    if data is not None:
        path.write_bytes(data)
    runio.atomic_write_json(run / "latest.json", {
        "step": step,
        "file": filename,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "board_size": 2,
    })
    return path


@pytest.fixture
def remote(tmp_path):
    run = tmp_path / "hub" / "hex_remote"
    (run / "ckpt").mkdir(parents=True)
    (run / "games").mkdir()
    cfg = validate_config({
        "run": run.name, "board_size": 2, "channels": 2, "blocks": 1,
        "sims_selfplay": 2, "leaf_batch": 1, "games_per_shard": 1,
        "swap_mix": 0.0, "temp_moves": 0, "dirichlet_frac": 0.0,
    })
    save_config(cfg, run / "config.toml")
    local = tmp_path / "home" / run.name
    return run, cfg, local


@pytest.fixture
def stub(remote, monkeypatch):
    run, _, _ = remote
    _publish(run, OLD, b"old checkpoint")
    loaded = []
    positions = []

    class RecordingEvaluator(StubEvaluator):
        def __init__(self, step, device):
            self.step = step

        def evaluate(self, states):
            states = list(states)
            positions.extend((self.step, len(state.moves)) for state in states)
            return super().evaluate(states)

    def load(path, device="cpu"):
        step = {b"old checkpoint": OLD, b"new checkpoint": NEW}[Path(path).read_bytes()]
        loaded.append(step)
        return step, {"step": step}

    monkeypatch.setattr(selfplay, "load_net", load)
    monkeypatch.setattr(selfplay, "NetEvaluator", RecordingEvaluator)
    return loaded, positions


@contextmanager
def _hub(run, monkeypatch, *, fault=None, port=0, token=TOKEN):
    started = Queue()
    serve_forever = ThreadingHTTPServer.serve_forever

    def observe(server, *args, **kwargs):
        started.put(server)
        return serve_forever(server, poll_interval=0.02)

    def serve():
        try:
            farm.serve_hub(run, host=HOST, port=port, token=token, _fault=fault)
        except Exception as exc:
            started.put(exc)

    with monkeypatch.context() as patch:
        patch.setattr(ThreadingHTTPServer, "serve_forever", observe)
        thread = Thread(target=serve, daemon=True)
        thread.start()
        server = started.get(timeout=3)
        if isinstance(server, Exception):
            raise server
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(timeout=3)
            assert not thread.is_alive()


def _client(port, local, token=TOKEN):
    return farm.HubClient(f"http://{HOST}:{port}", token, local / WORKER / "cache", timeout=1)


def _outbox(remote):
    return remote[2] / WORKER / "outbox"


def _work(remote, transport, *, cfg=None, retry_wait=RETRY):
    _, default_cfg, local = remote
    selfplay.worker_main(
        transport, local, WORKER, default_cfg if cfg is None else cfg,
        max_shards=1, outbox=_outbox(remote), stop_path=local / "STOP",
        seed=43, retry_wait=retry_wait,
    )


@contextmanager
def _worker(remote, transport, **kwargs):
    failures = Queue()

    def run():
        try:
            _work(remote, transport, **kwargs)
        except BaseException as exc:
            failures.put(exc)

    thread = Thread(target=run, daemon=True)
    thread.start()

    def finish(timeout=3):
        thread.join(timeout)
        assert not thread.is_alive(), "worker did not finish"
        if not failures.empty():
            raise failures.get_nowait()

    try:
        yield finish
    finally:
        if thread.is_alive():
            remote[2].mkdir(parents=True, exist_ok=True)
            (remote[2] / "STOP").touch()
            thread.join(timeout=2)


def _files(folder):
    return {p.name: p.read_bytes() for p in folder.glob("*.npz")}


def _assert_games(run, steps):
    (shard,) = (run / "games").glob("*.npz")
    arrays, meta = selfplay.read_shard(shard)
    assert meta["shard_id"] == shard.stem
    assert shard.stem.startswith(WORKER + "_")
    assert (meta["run"], meta["worker"], meta["board_size"]) == (run.name, WORKER, 2)
    assert meta["n_games"] == len(steps)
    assert meta["ckpt_steps"] == steps
    assert 3 * len(steps) <= len(arrays["z"]) <= 4 * len(steps)
    return shard


def test_one_remote_shard_is_uploaded_and_outbox_drained(remote, stub, monkeypatch):
    run, _, local = remote
    with _hub(run, monkeypatch) as port:
        with _worker(remote, _client(port, local)) as finish:
            finish()
    _assert_games(run, [OLD])
    assert stub[0] == [OLD]
    assert list(_outbox(remote).iterdir()) == []


@pytest.mark.parametrize("failure", ["offline", "checksum"])
def test_worker_retries_outage_or_checksum_without_losing_state(
    remote, stub, monkeypatch, failure
):
    run, cfg, local = remote
    original_push = farm.HubClient.push_shard
    original_fetch = farm.HubClient.fetch_checkpoint
    at_push = Event()
    allow_push = Event()
    refused = Event()
    attempts = []
    fetches = []

    def push(client, path, shard_id):
        attempts.append({Path(path).name: Path(path).read_bytes()})
        if len(attempts) == 1:
            at_push.set()
            assert allow_push.wait(3)
        try:
            return original_push(client, path, shard_id)
        except farm.HubError:
            refused.set()
            raise

    good_new = b"new checkpoint"

    def fetch(client, info):
        fetches.append(info["step"])
        try:
            return original_fetch(client, info)
        except farm.ChecksumError:
            assert stub[0] == [OLD]
            assert stub[1] and {step for step, _ in stub[1]} == {OLD}
            (run / "ckpt" / info["file"]).write_bytes(good_new)
            raise

    monkeypatch.setattr(farm.HubClient, "push_shard", push)
    monkeypatch.setattr(farm.HubClient, "fetch_checkpoint", fetch)
    if failure == "checksum":
        original_evaluate = StubEvaluator.evaluate

        def publish_during_first_game(evaluator, states):
            if not (run / "ckpt" / "ckpt_0000083.pt").exists():
                path = _publish(run, NEW, good_new)
                path.write_bytes(b"wrong checksum")
            return original_evaluate(evaluator, states)

        monkeypatch.setattr(StubEvaluator, "evaluate", publish_during_first_game)
        allow_push.set()
        with _hub(run, monkeypatch) as port:
            with _worker(remote, _client(port, local), cfg={**cfg, "games_per_shard": 2}) as finish:
                finish()
        assert fetches == [OLD, NEW, NEW]
        assert stub[0] == [OLD, NEW]
        _assert_games(run, [OLD, NEW])
    else:
        # Enter contexts in this order so the same worker outlives the first hub.
        with ExitStack() as stack:
            with _hub(run, monkeypatch) as port:
                finish = stack.enter_context(_worker(remote, _client(port, local)))
                assert at_push.wait(3)
            allow_push.set()
            assert refused.wait(3)
            assert _files(_outbox(remote)) == attempts[0]
            assert _files(run / "games") == {}
            with _hub(run, monkeypatch, port=port):
                finish()
        assert len(attempts) >= 2
        assert all(attempt == attempts[0] for attempt in attempts)
        assert _files(run / "games") == attempts[0]
        _assert_games(run, [OLD])
    assert list(_outbox(remote).iterdir()) == []


@pytest.mark.parametrize("failure", ["conflict", "forbidden_latest", "forbidden_push"])
def test_worker_quarantines_conflict_and_treats_forbidden_as_fatal(
    remote, stub, monkeypatch, failure
):
    run, _, local = remote
    original = farm.HubClient.push_shard
    attempted = {}

    responses = []
    send_response = BaseHTTPRequestHandler.send_response

    def record_response(handler, code, *args, **kwargs):
        responses.append((handler.path, code))
        return send_response(handler, code, *args, **kwargs)

    monkeypatch.setattr(BaseHTTPRequestHandler, "send_response", record_response)

    def push(client, path, shard_id):
        attempted[Path(path).name] = Path(path).read_bytes()
        if failure == "conflict":
            (run / "games" / Path(path).name).write_bytes(b"already stored")
        return original(client, path, shard_id)

    monkeypatch.setattr(farm.HubClient, "push_shard", push)
    if failure == "forbidden_push":
        at_push = Event()
        rotated = Event()

        def push_after_rotation(client, path, shard_id):
            at_push.set()
            assert rotated.wait(3)
            return push(client, path, shard_id)

        monkeypatch.setattr(farm.HubClient, "push_shard", push_after_rotation)
        with ExitStack() as stack:
            with _hub(run, monkeypatch) as port:
                finish = stack.enter_context(_worker(remote, _client(port, local)))
                assert at_push.wait(3)
            with _hub(run, monkeypatch, port=port, token="rotated-token"):
                rotated.set()
                with pytest.raises(farm.HubForbidden):
                    finish()
        assert stub[0] == [OLD]
        assert _files(_outbox(remote)) == attempted
        (name,) = attempted
        assert ("/shard/" + Path(name).stem, 403) in responses
        assert _files(run / "games") == {}
    else:
        with _hub(run, monkeypatch) as port:
            token = TOKEN if failure == "conflict" else "bad-token"
            with _worker(remote, _client(port, local, token)) as finish:
                if failure == "conflict":
                    finish()
                else:
                    with pytest.raises(farm.HubForbidden):
                        finish()
        assert _files(_outbox(remote)) == {}
        if failure == "conflict":
            (name,) = attempted
            assert ("/shard/" + Path(name).stem, 409) in responses
            assert _files(run / "games") == dict.fromkeys(attempted, b"already stored")
            assert _files(_outbox(remote) / "rejected") == attempted
            return
        assert responses == [("/latest", 403)]
        assert stub[0] == []
        assert attempted == _files(run / "games") == {}
    assert _files(_outbox(remote) / "rejected") == {}


def test_incomplete_push_retries_same_shard_after_backoff(remote, stub, monkeypatch):
    run, _, local = remote
    uploads = []
    outbox_states = []
    hub_states = []

    def fault(path):
        if path.startswith("/shard/"):
            uploads.append((path, time.monotonic()))
            outbox_states.append(_files(_outbox(remote)))
            hub_states.append(_files(run / "games"))
            if len(uploads) == 1:
                return "incomplete"
        return None

    with _hub(run, monkeypatch, fault=fault) as port:
        with _worker(remote, _client(port, local)) as finish:
            finish()
    shard = _assert_games(run, [OLD])
    (first_path, first_time), (second_path, second_time) = uploads
    assert first_path == second_path == f"/shard/{shard.stem}"
    assert second_time - first_time >= RETRY - 0.01
    assert hub_states == [{}, {}]
    assert outbox_states == [{shard.name: shard.read_bytes()}] * 2
    assert list(_outbox(remote).iterdir()) == []


def test_checkpoint_is_pinned_through_game_and_updated_for_next_game(
    remote, stub, monkeypatch
):
    run, cfg, local = remote
    original = StubEvaluator.evaluate
    published = False
    games = []
    play_game = selfplay.play_game

    def evaluate(evaluator, states):
        nonlocal published
        if not published and any(state.moves for state in states):
            _publish(run, NEW, b"new checkpoint")
            published = True
        return original(evaluator, states)

    def play(*args, **kwargs):
        before = len(stub[1])
        samples, record = play_game(*args, **kwargs)
        games.append(stub[1][before:])
        return samples, record

    monkeypatch.setattr(StubEvaluator, "evaluate", evaluate)
    monkeypatch.setattr(selfplay, "play_game", play)
    with _hub(run, monkeypatch) as port:
        with _worker(remote, _client(port, local), cfg={**cfg, "games_per_shard": 2}) as finish:
            finish()
    assert published
    assert stub[0] == [OLD, NEW]
    assert len(games) == 2
    for evaluations, step in zip(games, (OLD, NEW)):
        assert {actual for actual, _ in evaluations} == {step}
        assert {0, 1, 2} <= {ply for _, ply in evaluations}
    _assert_games(run, [OLD, NEW])


@pytest.fixture
def real_checkpoint(remote):
    import torch

    run, cfg, _ = remote
    path = run / "ckpt" / "ckpt_0000017.pt"
    net = model.make_net(cfg)
    model.save_checkpoint(path, net, torch.optim.Adam(net.parameters()), OLD, cfg)
    return _publish(run, OLD)


def _cli_args(remote, port, run_name):
    _, _, local = remote
    token_file = local / "token.txt"
    local.mkdir(parents=True, exist_ok=True)
    token_file.write_text(TOKEN + "\n", encoding="utf-8")
    return [
        "--hub", f"http://{HOST}:{port}", "--run", run_name,
        "--token-file", str(token_file), "--worker", WORKER,
        "--home", str(local.parent), "--device", "cpu", "--seed", "43",
    ]


def test_remote_cli_checks_identity_and_honors_only_its_run_stop(
    remote, real_checkpoint, monkeypatch
):
    run, _, local = remote
    other = local.parent / "other_run"
    other.mkdir(parents=True)
    (other / "STOP").touch()
    command = [sys.executable, "-m", "hexaz.selfplay"]
    with _hub(run, monkeypatch) as port:
        bad = subprocess.run(
            command + _cli_args(remote, port, other.name),
            text=True, capture_output=True, timeout=8,
        )
        assert bad.returncode != 0
        diagnostic = (bad.stdout + bad.stderr).lower()
        assert other.name in diagnostic and run.name in diagnostic, diagnostic
        assert list(local.parent.glob(f"*/{WORKER}/outbox")) == []
        assert _files(run / "games") == {}

        good_args = _cli_args(remote, port, run.name)
        pid_file = local / WORKER / "worker.pid"
        with subprocess.Popen(
            command + good_args, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        ) as proc:
            try:
                deadline = time.monotonic() + 8
                while not (pid_file.exists() and _files(run / "games")):
                    if proc.poll() is not None:
                        pytest.fail(f"remote worker exited early: {proc.communicate()[0]}")
                    assert time.monotonic() < deadline, "remote worker did not publish"
                    time.sleep(0.025)
                assert int(pid_file.read_text(encoding="utf-8").strip()) == proc.pid
                assert proc.poll() is None
                assert (local / WORKER / "cache" / "ckpt" / real_checkpoint.name).read_bytes() == (
                    real_checkpoint.read_bytes()
                )
                assert _outbox(remote).is_dir()
                # Let a subsequent iteration see that the other run is stopped.
                first = set(_files(run / "games"))
                while set(_files(run / "games")) == first:
                    assert proc.poll() is None
                    assert time.monotonic() < deadline, "worker stopped producing shards"
                    time.sleep(0.025)
                (local / "STOP").touch()
                log, _ = proc.communicate(timeout=5)
                assert proc.returncode == 0, log
                assert log.splitlines()[0] == f"run={run.name} worker={WORKER} hub=http://{HOST}:{port}"
                assert not pid_file.exists()
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate(timeout=3)
    for path in (run / "games").glob("*.npz"):
        _, meta = selfplay.read_shard(path)
        assert (meta["run"], meta["worker"], meta["ckpt_steps"]) == (run.name, WORKER, [OLD])


def test_load_net_requests_weights_only(real_checkpoint, monkeypatch):
    import torch

    actual = torch.load
    modes = []

    def load(*args, **kwargs):
        modes.append(kwargs.get("weights_only"))
        return actual(*args, **kwargs)

    monkeypatch.setattr(torch, "load", load)
    _, checkpoint = model.load_net(real_checkpoint)
    assert checkpoint["step"] == OLD
    assert modes == [True]


@pytest.mark.parametrize("endpoint", ["latest", "fetch_checkpoint", "push_shard"])
def test_stop_interrupts_retry_backoff_and_preserves_pending_shard(
    remote, stub, monkeypatch, endpoint
):
    run, _, local = remote
    calls = []
    timers = []
    stop = local / "STOP"

    def fail(*args):
        payload = {Path(args[0]).name: Path(args[0]).read_bytes()} if endpoint == "push_shard" else {}
        calls.append((time.monotonic(), payload))
        if len(calls) == 1:
            timer = Timer(0.3, stop.touch)
            timers.append(timer)
            timer.start()
        raise farm.HubError("test retry")

    class Transport:
        def latest(self):
            return {"step": OLD, "file": "ckpt_0000017.pt"}

        def fetch_checkpoint(self, info):
            return run / "ckpt" / info["file"]

    transport = Transport()
    monkeypatch.setattr(transport, endpoint, fail, raising=False)
    try:
        with _worker(remote, transport, retry_wait=5) as finish:
            finish(timeout=2)
        (started, payload), = calls
        assert stop.exists()
        assert time.monotonic() - started < 2
        if endpoint == "push_shard":
            assert len(payload) == 1
            assert _files(_outbox(remote)) == payload
        assert _files(run / "games") == {}
    finally:
        for timer in timers:
            timer.cancel()
            timer.join()


def test_remote_cpu_worker_runs_with_one_torch_thread(remote, monkeypatch):
    import torch

    run, cfg, _ = remote
    observed = []

    def work(*args, **kwargs):
        observed.append(torch.get_num_threads())

    monkeypatch.setattr(selfplay, "worker_main", work)
    monkeypatch.setattr(farm.HubClient, "config", lambda client: {"run": run.name, "config": cfg})
    before = torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        assert selfplay.main(_cli_args(remote, 8766, run.name)) in (0, None)
    finally:
        torch.set_num_threads(before)
    assert observed == [1]


def test_two_launchers_cannot_both_recover_one_stale_lock(tmp_path, monkeypatch):
    from scripts import run_local

    # A reaped child supplies a dead PID without assuming a platform PID limit.
    with subprocess.Popen([sys.executable, "-c", "pass"]) as proc:
        assert proc.wait(timeout=3) == 0
        stale_pid = proc.pid
    lock = tmp_path / "run_local.lock"
    lock.write_text(json.dumps({"pid": stale_pid}), encoding="utf-8")
    unlink = os.unlink
    first_at_unlink = Event()
    second_at_unlink = Event()
    first_done = Event()
    outcomes = Queue()

    def ordered_unlink(path, *args, **kwargs):
        if Path(path) == lock:
            if not first_at_unlink.is_set():
                first_at_unlink.set()
                second_at_unlink.wait(0.3)
            else:
                second_at_unlink.set()
                assert first_done.wait(2)
        return unlink(path, *args, **kwargs)

    def acquire(first):
        try:
            outcomes.put(run_local._acquire_lock(lock))
        except BaseException as exc:
            outcomes.put(exc)
        finally:
            if first:
                first_done.set()

    monkeypatch.setattr(os, "unlink", ordered_unlink)
    first = Thread(target=acquire, args=(True,), daemon=True)
    second = Thread(target=acquire, args=(False,), daemon=True)
    first.start()
    # Implementations which atomically replace stale locks may never unlink.
    first_at_unlink.wait(0.4)
    second.start()
    for thread in (first, second):
        thread.join(timeout=3)
        assert not thread.is_alive()
    results = [outcomes.get_nowait(), outcomes.get_nowait()]
    assert results.count(True) == results.count(False) == 1, results
    assert json.loads(lock.read_text(encoding="utf-8")) == {"pid": os.getpid()}


@pytest.mark.parametrize("interrupt_child", [0, 1])
def test_launcher_reaps_child_when_sigint_hits_at_popen_return(
    tmp_path, monkeypatch, interrupt_child
):
    from scripts import run_local

    (tmp_path / "latest.json").write_text("{}", encoding="utf-8")
    stop = tmp_path / "STOP"
    command = [
        sys.executable, "-c",
        "from pathlib import Path\nimport sys, time\n"
        "while not Path(sys.argv[1]).exists():\n    time.sleep(0.01)\n",
        str(stop),
    ]
    popen = subprocess.Popen
    children = []

    def interrupt_after_start(*args, **kwargs):
        proc = popen(*args, **kwargs)
        children.append(proc)
        if len(children) == interrupt_child + 1:
            signal.raise_signal(signal.SIGINT)
        return proc

    monkeypatch.setattr(subprocess, "Popen", interrupt_after_start)
    try:
        try:
            run_local._supervise_locked(
                [command, command], tmp_path, 0, poll=0.02, grace=1, ready_timeout=1,
            )
        except KeyboardInterrupt:
            # Propagating SIGINT is fine if the child was already cleaned up.
            pass
        assert len(children) >= interrupt_child + 1
        assert stop.exists()
        assert [child.returncode for child in children] == [0] * len(children)
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=3)
