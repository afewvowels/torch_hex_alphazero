"""Exercise the farm HTTP protocol in memory and over loopback."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import socket
import stat
from threading import Thread
from time import sleep
from http.client import HTTPResponse
from http.server import ThreadingHTTPServer
from io import BytesIO
from urllib.error import HTTPError

import pytest

from hexaz import farm, runio, selfplay
from hexaz.config import validate_config
from hexaz.game import HexState
from hexaz.mcts import StubEvaluator


class MemoryConnection:
    def __init__(self, incoming):
        self.incoming = BytesIO(incoming)
        self.outgoing = BytesIO()

    def makefile(self, mode, *args):
        assert mode == "rb"
        return self.incoming

    def settimeout(self, timeout):
        assert timeout == 30

    def sendall(self, data):
        self.outgoing.write(data)


@pytest.fixture
def protocol(tmp_path, monkeypatch):
    paths = runio.run_paths(tmp_path / "farm-test").ensure()
    config = validate_config({
        "run": paths.root.name, "board_size": 2, "sims_selfplay": 2,
        "games_per_shard": 1,
    })
    faults = {}
    handler = farm._hub_handler(paths, config, b"secret", lambda path: faults.pop(path, None))

    def open_request(request, timeout):
        path = request.selector
        data = request.data or b""
        token = request.get_header("X-hex-token")
        headers = f"X-Hex-Token: {token}\r\nContent-Length: {len(data)}\r\n"
        raw = f"{request.get_method()} {path} HTTP/1.0\r\n{headers}\r\n".encode()
        connection = MemoryConnection(raw + data)
        handler(connection, ("127.0.0.1", 0), None)
        response = HTTPResponse(MemoryConnection(connection.outgoing.getvalue()))
        response.begin()
        if response.status >= 400:
            raise HTTPError(request.full_url, response.status, response.reason, response.headers, response)
        return response

    monkeypatch.setattr(farm, "urlopen", open_request)
    client = farm.HubClient("http://hub", "secret", tmp_path / "cache")
    return paths, client, faults


@pytest.mark.parametrize("forbidden", [False, True])
def test_remote_cli_runs_worker_and_cleans_up_pid(protocol, tmp_path, monkeypatch, capsys, forbidden):
    paths, client, _ = protocol
    home = tmp_path / "workers"
    worker_dir = home / paths.root.name / "cpu-1"
    pid = worker_dir / "worker.pid"
    token = tmp_path / "token.txt"
    token.write_text("secret\n", encoding="utf-8")
    other_run = home / "other"
    other_run.mkdir(parents=True)
    (other_run / "STOP").touch()
    args = [
        "--hub", client.url, "--run", paths.root.name, "--token-file", str(token),
        "--worker", "cpu-1", "--home", str(home), "--shards", "1", "--seed", "21",
    ]
    checkpoint = b"test weights"
    filename = runio.ckpt_name(7)
    (paths.ckpt_dir / filename).write_bytes(checkpoint)
    runio.atomic_write_json(paths.latest, {
        "step": 7, "file": filename, "sha256": hashlib.sha256(checkpoint).hexdigest(),
    })

    def load(path, device):
        assert int(pid.read_text(encoding="ascii")) == os.getpid()
        assert path == worker_dir / "cache" / "ckpt" / filename
        assert path.read_bytes() == checkpoint
        return StubEvaluator(), {}

    def evaluate(net, device):
        return net

    push = farm.HubClient.push_shard

    def push_with_token_change(transport, local, shard_id):
        transport.token = "invalid"
        return push(transport, local, shard_id)

    monkeypatch.setattr(selfplay, "load_net", load)
    monkeypatch.setattr(selfplay, "NetEvaluator", evaluate)
    if forbidden:
        monkeypatch.setattr(farm.HubClient, "push_shard", push_with_token_change)
        with pytest.raises(farm.HubForbidden):
            selfplay.main(args)
        assert not list(paths.games_dir.iterdir())
        pending, = (worker_dir / "outbox").iterdir()
        assert selfplay.read_shard(pending)[1]["ckpt_steps"] == [7]
    else:
        assert selfplay.main(args) == 0
        shard, = paths.games_dir.iterdir()
        assert selfplay.read_shard(shard)[1]["ckpt_steps"] == [7]
        assert not list((worker_dir / "outbox").iterdir())
    assert not pid.exists()
    assert capsys.readouterr().out.splitlines()[0] == (
        f"run={paths.root.name} worker=cpu-1 hub={client.url}"
    )


@pytest.mark.parametrize("hub_config", [{"run": "other"}, {"run": "farm-test", "board_size": 1}])
def test_remote_cli_rejects_invalid_config_before_creating_worker(tmp_path, monkeypatch, capsys, hub_config):
    token = tmp_path / "token.txt"
    token.write_text("secret\n", encoding="utf-8")
    home = tmp_path / "workers"
    monkeypatch.setattr(
        farm.HubClient, "config", lambda client: {"run": "farm-test", "config": hub_config}
    )
    assert selfplay.main([
        "--hub", "http://hub", "--run", "farm-test", "--token-file", str(token),
        "--worker", "cpu-1", "--home", str(home),
    ]) == 1
    assert not home.exists()
    assert ("run" if hub_config["run"] == "other" else "board_size") in capsys.readouterr().err


@pytest.fixture
def shard(protocol, tmp_path):
    paths, _, _ = protocol
    samples = {name: [] for name in ("planes", "mask", "pi", "z")}
    state = HexState(2)
    for move in (0, 1, 2):
        policy = [0.0] * 5
        policy[state.to_canonical_action(move)] = 1.0
        samples["planes"].append(state.encode())
        samples["mask"].append(state.legal_mask())
        samples["pi"].append(policy)
        samples["z"].append(float(state.to_move))
        state = state.play(move)
    return selfplay.write_shard(tmp_path / "outbox", "worker-1", [samples], {
        "run": paths.root.name, "swap_mix": 0.0, "ckpt_steps": [0],
    })


def test_checkpoint_and_authorization(protocol, monkeypatch):
    paths, client, _ = protocol
    assert client.latest() is None
    assert client.config()["run"] == paths.root.name

    weights = b"weights"
    filename = runio.ckpt_name(1)
    source = paths.ckpt_dir / filename
    source.write_bytes(weights)
    info = {"file": filename, "step": 1, "sha256": hashlib.sha256(weights).hexdigest()}
    runio.atomic_write_json(paths.latest, info)
    assert client.latest() == info
    cached = client.fetch_checkpoint(info)
    assert cached.read_bytes() == weights
    cached.write_bytes(b"bad cache")
    assert client.fetch_checkpoint(info).read_bytes() == weights

    cached.unlink()
    monkeypatch.setattr(client, "token", "bad")
    for operation in (client.latest, client.config, lambda: client.fetch_checkpoint(info)):
        with pytest.raises(farm.HubForbidden):
            operation()
    monkeypatch.setattr(client, "token", "secret")
    source.write_bytes(b"bad download")
    with pytest.raises(farm.ChecksumError):
        client.fetch_checkpoint(info)
    assert not cached.exists()


def test_shard_retries_and_conflicts(protocol, shard):
    paths, client, faults = protocol
    shard_id, local = shard
    endpoint = f"/shard/{shard_id}"
    stored = paths.games_dir / local.name
    faults[endpoint] = "incomplete"
    with pytest.raises(farm.HubError):
        client.push_shard(local, shard_id)
    assert not stored.exists()
    faults[endpoint] = "drop_after_store"
    with pytest.raises(farm.HubError):
        client.push_shard(local, shard_id)
    assert client.push_shard(local, shard_id) == "duplicate"
    original = local.read_bytes()

    # An NPZ remains readable with trailing bytes but has a different digest.
    local.write_bytes(original + b"changed")
    with pytest.raises(farm.ShardConflict):
        client.push_shard(local, shard_id)
    assert stored.read_bytes() == original
    stored.unlink()
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(lambda _: client.push_shard(local, shard_id), range(8)))
    assert sorted(statuses) == ["accepted"] + ["duplicate"] * 7


def test_cli_creates_and_reuses_token(tmp_path, monkeypatch):
    launches = []
    monkeypatch.setattr(farm, "serve_hub", lambda run, **kw: launches.append((run, kw)))
    args = ["hub", str(tmp_path), "--port", "9000"]
    farm.main(args)
    farm.main(args)
    token = (tmp_path / "token.txt").read_text().strip()
    assert len(bytes.fromhex(token)) == 16
    assert stat.S_IMODE((tmp_path / "token.txt").stat().st_mode) == 0o600
    assert launches == [(tmp_path, {"port": 9000, "token": token})] * 2


@pytest.mark.parametrize(("body", "length", "status"), [
    (b"short", 20, 408),
    (b"invalid NPZ", 11, 400),
])
def test_partial_and_invalid_uploads_leave_games_empty(protocol, body, length, status):
    paths, _, _ = protocol
    config = {"run": paths.root.name, "board_size": 2}
    handler = farm._hub_handler(paths, config, b"secret", None)
    shard_id = "worker-1_" + "0" * 32
    header = (
        f"POST /shard/{shard_id} HTTP/1.0\r\n"
        f"X-Hex-Token: secret\r\nContent-Length: {length}\r\n\r\n"
    )
    connection = MemoryConnection(header.encode() + body)
    handler(connection, ("127.0.0.1", 0), None)
    response = HTTPResponse(MemoryConnection(connection.outgoing.getvalue()))
    response.begin()
    with response:
        assert response.status == status
    assert list(paths.games_dir.iterdir()) == []


def test_rejected_post_drains_before_reply(protocol, monkeypatch):
    paths, _, _ = protocol
    monkeypatch.setattr(farm, "_MAX_SHARD_BYTES", 2 * farm._DRAIN_CHUNK_BYTES)
    body = b"x" * (3 * farm._DRAIN_CHUNK_BYTES)
    valid_path = "/shard/worker_" + "0" * 32
    cases = [
        (valid_path, "bad", 403),
        ("/unknown", "secret", 404),
        ("/shard/bad", "secret", 400),
        (valid_path, "secret", 400),
    ]
    for path, token, status in cases:
        headers = (
            f"POST {path} HTTP/1.0\r\n"
            f"X-Hex-Token: {token}\r\nContent-Length: {len(body)}\r\n\r\n"
        ).encode()

        class BoundedBody(BytesIO):
            def read(self, size):
                assert 0 < size <= farm._DRAIN_CHUNK_BYTES
                return super().read(size)

        class CheckDrain(MemoryConnection):
            def sendall(self, data):
                assert self.incoming.tell() == len(headers) + len(body)
                super().sendall(data)

        connection = CheckDrain(b"")
        connection.incoming = BoundedBody(headers + body)
        handler = farm._hub_handler(paths, {"run": paths.root.name}, b"secret", None)
        handler(connection, ("127.0.0.1", 0), None)
        with HTTPResponse(MemoryConnection(connection.outgoing.getvalue())) as response:
            response.begin()
            assert response.status == status
    assert list(paths.games_dir.iterdir()) == []


def test_upload_timeout_returns_incomplete(protocol):
    paths, _, _ = protocol

    class TimedOutBody(BytesIO):
        def read(self, size):
            raise TimeoutError("timed out reading body")

    shard_id = "worker_" + "0" * 32
    headers = (
        f"POST /shard/{shard_id} HTTP/1.0\r\n"
        "X-Hex-Token: secret\r\nContent-Length: 10\r\n\r\n"
    )
    connection = MemoryConnection(b"")
    connection.incoming = TimedOutBody(headers.encode())
    handler = farm._hub_handler(paths, {"run": paths.root.name}, b"secret", None)
    handler(connection, ("127.0.0.1", 0), None)
    with HTTPResponse(MemoryConnection(connection.outgoing.getvalue())) as response:
        response.begin()
        assert response.status == 408
        assert json.loads(response.read()) == {"status": "incomplete"}
    assert list(paths.games_dir.iterdir()) == []


def test_status_counts_committed_games_and_published_shards(protocol, shard):
    paths, client, _ = protocol
    runio.atomic_write_json(paths.ingested, {"games_ingested": 7})
    runio.atomic_write_json(paths.latest, {"step": 200})
    shard_id, local_path = shard
    assert client.push_shard(local_path, shard_id) == "accepted"
    for name in (".tmp_x.npz", "foo.npz"):
        (paths.games_dir / name).touch()
    assert json.loads(client._request("/status")) == {
        "run": paths.root.name, "step": 200, "games": 7, "shards": 1,
    }


def test_wrong_token_large_delayed_upload_over_loopback(tmp_path):
    paths = runio.run_paths(tmp_path / "farm-test").ensure()
    config = validate_config({"run": paths.root.name, "board_size": 2})
    handler = farm._hub_handler(paths, config, b"secret", None)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    except PermissionError as exc:
        pytest.skip(f"loopback TCP sockets are denied: {exc}")

    host, port = server.server_address
    shard_id = "worker_" + "0" * 32
    chunk = b"x" * (64 * 1024)
    chunks = 64
    headers = (
        f"POST /shard/{shard_id} HTTP/1.0\r\n"
        f"X-Hex-Token: bad\r\nContent-Length: {len(chunk) * chunks}\r\n\r\n"
    )
    with server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            with socket.create_connection((host, port), timeout=5) as connection:
                connection.sendall(headers.encode())
                sleep(0.1)
                for _ in range(chunks):
                    connection.sendall(chunk)
                with HTTPResponse(connection) as response:
                    response.begin()
                    assert response.status == 403
            local_path = tmp_path / "large.npz"
            local_path.write_bytes(chunk * chunks)
            client = farm.HubClient(f"http://{host}:{port}", "bad", tmp_path / "cache", timeout=5)
            with pytest.raises(farm.HubForbidden):
                client.push_shard(local_path, shard_id)
            assert list(paths.games_dir.iterdir()) == []
        finally:
            server.shutdown()
            thread.join()
