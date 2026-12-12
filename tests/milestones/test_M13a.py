"""M13a farm HTTP protocol and the deferred checkpoint parity regression."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
from http.client import HTTPConnection, IncompleteRead, RemoteDisconnected
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from queue import Empty, Queue
import socket
from threading import Barrier, Thread
from urllib.error import HTTPError, URLError

import pytest

from hexaz import farm
from hexaz.config import save_config, validate_config

HOST = "127.0.0.1"
TOKEN = "m13a-test-token"
CHECKPOINT = "ckpt_0000027.pt"
WEIGHTS = b"checkpoint payload\x00\xff" * 13
WORKER = "cpu-7"
SHARD_ID = WORKER + "_0123456789abcdef0123456789abcdef"
PUSH = f"/shard/{SHARD_ID}"


@pytest.fixture
def run_dir(tmp_path):
    run = tmp_path / "m13a_run"
    (run / "ckpt").mkdir(parents=True)
    (run / "games").mkdir()
    save_config(_config(run.name), run / "config.toml")
    return run


def _config(run):
    return validate_config({"run": run, "board_size": 2, "seed": 413})


def _write_checkpoint(run):
    (run / "ckpt" / CHECKPOINT).write_bytes(WEIGHTS)
    info = {
        "step": 27,
        "file": CHECKPOINT,
        "sha256": hashlib.sha256(WEIGHTS).hexdigest(),
        "board_size": 2,
    }
    (run / "latest.json").write_text(json.dumps(info), encoding="utf-8")
    return info


def _write_shard(outbox, run, monkeypatch, *, shard_id=SHARD_ID, n=2, step=27):
    from hexaz import selfplay
    from hexaz.game import HexState

    # A complete Black win with the swap rule off. The earlier milestone's
    # public writer supplies the NPZ encoding. Vary only the requested fields.
    state = HexState(n, False)
    moves = [move for row in range(n - 1) for move in (row * n, row + 1)]
    moves.append((n - 1) * n)
    game = {"planes": [], "mask": [], "pi": [], "z": []}
    for ply, move in enumerate(moves):
        policy = [0.0] * (n * n + 1)
        policy[state.to_canonical_action(move)] = 1.0
        game["planes"].append(state.encode())
        game["mask"].append(state.legal_mask())
        game["pi"].append(policy)
        game["z"].append(1.0 if ply % 2 == 0 else -1.0)
        state = state.play(move)

    with monkeypatch.context() as patch:
        patch.setattr(selfplay, "new_shard_id", lambda worker: shard_id)
        _, path = selfplay.write_shard(outbox, WORKER, [game], {
            "run": run, "swap_mix": 0.0, "ckpt_steps": [step],
        })
    return path


@pytest.fixture
def shard(tmp_path, run_dir, monkeypatch):
    return _write_shard(tmp_path / "outbox", run_dir.name, monkeypatch)


@contextmanager
def _running_hub(run, monkeypatch, fault=None):
    serve_hub = farm.serve_hub
    startup = Queue()
    serve_forever = ThreadingHTTPServer.serve_forever

    def observe_server(server, *args, **kwargs):
        startup.put(server)
        return serve_forever(server, *args, **kwargs)

    def serve():
        try:
            serve_hub(run, host=HOST, port=0, token=TOKEN, _fault=fault)
        except Exception as exc:
            startup.put(exc)

    with monkeypatch.context() as patch:
        patch.setattr(ThreadingHTTPServer, "serve_forever", observe_server)
        thread = Thread(target=serve, daemon=True)
        thread.start()
        try:
            server = startup.get(timeout=3)
        except Empty:
            pytest.fail("serve_hub did not start a ThreadingHTTPServer")
        if isinstance(server, Exception):
            raise server
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()
            assert not thread.is_alive()


def _request(port, path, *, token=TOKEN, body=None):
    headers = {} if token is None else {"X-Hex-Token": token}
    conn = HTTPConnection(HOST, port, timeout=3)
    try:
        conn.request("GET" if body is None else "POST", path, body, headers)
        with conn.getresponse() as response:
            return response.status, response.read()
    finally:
        conn.close()


def _client(port, cache, token=TOKEN):
    return farm.HubClient(f"http://{HOST}:{port}", token, cache, timeout=3)


def _assert_stored(run, expected):
    assert {
        path.name: path.read_bytes()
        for path in (run / "games").iterdir()
        if not path.name.startswith(".tmp_")
    } == expected


@pytest.fixture(scope="module")
def happy_path():
    return {"passed": None}


@pytest.fixture
def working_protocol(happy_path):
    if happy_path["passed"] is False:
        pytest.skip("M13a happy path failed")


def test_happy_path_status_config_latest_checkpoint_and_push(
    run_dir, shard, tmp_path, monkeypatch, happy_path
):
    happy_path["passed"] = False
    with _running_hub(run_dir, monkeypatch) as port:
        cache = tmp_path / "cache"
        client = _client(port, cache)
        assert _request(port, "/latest")[0] == 404
        assert client.latest() is None

        expected = _write_checkpoint(run_dir)
        status, raw = _request(port, "/status")
        assert status == 200
        assert json.loads(raw) == {"run": run_dir.name, "step": 27, "games": 0, "shards": 0}

        status, raw = _request(port, "/config")
        assert status == 200
        assert json.loads(raw) == {"run": run_dir.name, "config": _config(run_dir.name)}
        assert client.config()["run"] == run_dir.name

        status, raw = _request(port, "/latest")
        assert status == 200
        assert json.loads(raw) == expected
        assert client.latest() == expected
        assert _request(port, f"/ckpt/{CHECKPOINT}") == (200, WEIGHTS)
        path = cache / "ckpt" / CHECKPOINT
        assert Path(client.fetch_checkpoint(expected)) == path
        assert path.read_bytes() == WEIGHTS
        assert client.push_shard(shard, SHARD_ID) == "accepted"
        _assert_stored(run_dir, {shard.name: shard.read_bytes()})
    happy_path["passed"] = True


def _raw_upload(port, length, body):
    headers = f"POST {PUSH} HTTP/1.0\r\nX-Hex-Token: {TOKEN}\r\n"
    if length is not None:
        headers += f"Content-Length: {length}\r\n"
    with socket.create_connection((HOST, port), timeout=3) as conn:
        conn.sendall(headers.encode("ascii") + b"\r\n" + body)
        conn.shutdown(socket.SHUT_WR)
        with conn.makefile("rb") as reply:
            return reply.readline().split()


def test_rejects_unauthorized_invalid_and_truncated_requests(
    run_dir, shard, tmp_path, monkeypatch, working_protocol
):
    info = _write_checkpoint(run_dir)
    body = shard.read_bytes()
    with _running_hub(run_dir, monkeypatch) as port:
        for token in ("wrong-token", None):
            for path in ("/status", "/config", "/latest", f"/ckpt/{CHECKPOINT}"):
                assert _request(port, path, token=token)[0] == 403, path
            assert _request(port, PUSH, body=body, token=token)[0] == 403

        client = _client(port, tmp_path / "forbidden-cache", token="wrong-token")
        for call in (
            client.config, client.latest, lambda: client.fetch_checkpoint(info),
            lambda: client.push_shard(shard, SHARD_ID),
        ):
            with pytest.raises(farm.HubForbidden):
                call()

        # Matching metadata ensures that only the ID syntax can cause rejection.
        bad_id = "cpu-7_bad"
        bad = _write_shard(tmp_path / "bad-id", run_dir.name, monkeypatch, shard_id=bad_id)
        assert _request(port, f"/shard/{bad_id}", body=bad.read_bytes())[0] == 400
        _assert_stored(run_dir, {})
        # Each metadata mismatch is isolated so checking just one field fails.
        for index, overrides in enumerate((
            {"shard_id": WORKER + "_" + "a" * 32},
            {"run": "other_run"},
            {"n": 3},
        )):
            fields = {"run": run_dir.name, **overrides}
            bad = _write_shard(tmp_path / f"bad-{index}", monkeypatch=monkeypatch, **fields)
            assert _request(port, PUSH, body=bad.read_bytes())[0] == 400
            _assert_stored(run_dir, {})

        for length in (None, "invalid", "-1"):
            assert _raw_upload(port, length, b"")[1:2] == [b"400"]
        try:
            reply = _raw_upload(port, len(body), body[:len(body) // 2])
        except ConnectionResetError:
            reply = []
        if reply:
            assert reply[1:2] == [b"408"]
        _assert_stored(run_dir, {})


def _once_on_push(action):
    remaining = iter([action])

    def fault(path):
        if path == PUSH:
            return next(remaining, None)
        return None

    return fault


def test_incomplete_upload_is_retriable_and_stores_nothing(
    run_dir, shard, tmp_path, monkeypatch, working_protocol
):
    with _running_hub(run_dir, monkeypatch, _once_on_push("incomplete")) as port:
        client = _client(port, tmp_path / "cache")
        with pytest.raises(farm.HubError) as caught:
            client.push_shard(shard, SHARD_ID)
        assert not isinstance(caught.value, farm.HubRejected)
        _assert_stored(run_dir, {})
        assert client.push_shard(shard, SHARD_ID) == "accepted"
        _assert_stored(run_dir, {shard.name: shard.read_bytes()})


def test_hub_rejects_mismatched_run_identity_and_reports_directory_name(
    run_dir, monkeypatch
):
    with _running_hub(run_dir, monkeypatch) as port:
        status, raw = _request(port, "/config")
        assert status == 200
        assert json.loads(raw)["run"] == run_dir.name

    save_config(_config("different_run"), run_dir / "config.toml")
    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", lambda server: None)
    with pytest.raises(ValueError):
        farm.serve_hub(run_dir, host=HOST, port=0, token=TOKEN)


def test_shard_publication_is_idempotent_conflict_safe_and_concurrent(
    run_dir, shard, tmp_path, monkeypatch
):
    conflict = _write_shard(tmp_path / "conflict", run_dir.name, monkeypatch, step=28)
    race_id = WORKER + "_" + "b" * 32
    race = _write_shard(tmp_path / "race", run_dir.name, monkeypatch, shard_id=race_id)
    body = shard.read_bytes()
    assert conflict.read_bytes() != body

    with _running_hub(run_dir, monkeypatch) as port:
        client = _client(port, tmp_path / "cache")
        assert client.push_shard(shard, SHARD_ID) == "accepted"
        assert client.push_shard(shard, SHARD_ID) == "duplicate"
        status, raw = _request(port, PUSH, body=body)
        assert (status, json.loads(raw)) == (200, {"status": "duplicate"})
        _assert_stored(run_dir, {shard.name: body})
        status, raw = _request(port, PUSH, body=conflict.read_bytes())
        assert (status, json.loads(raw)) == (409, {"status": "conflict"})
        with pytest.raises(farm.ShardConflict):
            client.push_shard(conflict, SHARD_ID)
        _assert_stored(run_dir, {shard.name: body})

        start = Barrier(8, timeout=3)

        def push(worker):
            client = _client(port, tmp_path / f"cache-{worker}")
            start.wait()
            return client.push_shard(race, race_id)

        with ThreadPoolExecutor(max_workers=8) as pool:
            assert sorted(pool.map(push, range(8))) == ["accepted"] + ["duplicate"] * 7
        _assert_stored(run_dir, {shard.name: body, race.name: race.read_bytes()})


def test_lost_response_is_retriable_after_committing_the_shard(
    run_dir, shard, tmp_path, monkeypatch, working_protocol
):
    with _running_hub(run_dir, monkeypatch, _once_on_push("drop_after_store")) as port:
        client = _client(port, tmp_path / "cache")
        with pytest.raises(farm.HubError):
            client.push_shard(shard, SHARD_ID)
        _assert_stored(run_dir, {shard.name: shard.read_bytes()})
        assert client.push_shard(shard, SHARD_ID) == "duplicate"
        _assert_stored(run_dir, {shard.name: shard.read_bytes()})


def test_checkpoint_cache_reuses_good_bytes_repairs_corruption_and_rejects_bad_hash(
    run_dir, tmp_path, monkeypatch
):
    info = _write_checkpoint(run_dir)
    original = run_dir / "ckpt" / CHECKPOINT
    malformed = run_dir / "ckpt" / "ckpt_27.pt"
    malformed.write_bytes(WEIGHTS)
    cache = tmp_path / "cache"
    cached = cache / "ckpt" / CHECKPOINT
    with _running_hub(run_dir, monkeypatch) as port:
        client = _client(port, cache)
        assert _request(port, f"/ckpt/{malformed.name}")[0] == 404
        assert Path(client.fetch_checkpoint(info)) == cached
        assert cached.read_bytes() == WEIGHTS

        original.unlink()
        assert _request(port, f"/ckpt/{CHECKPOINT}")[0] == 404
        assert Path(client.fetch_checkpoint(info)) == cached
        assert cached.read_bytes() == WEIGHTS

        original.write_bytes(WEIGHTS)
        cached.write_bytes(b"corrupt cache")
        assert Path(client.fetch_checkpoint(info)) == cached
        assert cached.read_bytes() == WEIGHTS

        cached.unlink()
        # The bytes still match the expected hash, so only length validation
        # can detect this incomplete HTTP response.
        send_header = BaseHTTPRequestHandler.send_header

        def overstate_length(handler, name, value):
            if handler.path == f"/ckpt/{CHECKPOINT}" and name.lower() == "content-length":
                value = str(int(value) + 1)
            return send_header(handler, name, value)

        with monkeypatch.context() as patch:
            patch.setattr(BaseHTTPRequestHandler, "send_header", overstate_length)
            with pytest.raises(farm.HubError):
                client.fetch_checkpoint(info)
        assert not cached.exists()

        original.write_bytes(b"server payload with the wrong digest")
        with pytest.raises(farm.ChecksumError):
            client.fetch_checkpoint(info)
        assert not cached.exists()


@pytest.mark.parametrize(("failure", "expected"), [
    (ConnectionRefusedError(), farm.HubError),
    (ConnectionResetError(), farm.HubError),
    (TimeoutError(), farm.HubError),
    (IncompleteRead(b"partial", 7), farm.HubError),
    (RemoteDisconnected(), farm.HubError),
    (URLError(ConnectionRefusedError()), farm.HubError),
    (408, farm.HubError),
    (500, farm.HubError),
    (503, farm.HubError),
    (599, farm.HubError),
    (403, farm.HubForbidden),
    (409, farm.ShardConflict),
    (400, farm.HubRejected),
    (404, farm.HubRejected),
    (HTTPError("http://127.0.0.1/config", 403, "Forbidden", None, None), farm.HubForbidden),
])
def test_classify_maps_transport_and_http_failures(failure, expected):
    classify = farm._classify
    try:
        result = classify(failure)
    except (farm.HubError, farm.HubRejected) as exc:
        result = exc
    assert result is expected or type(result) is expected


def test_checkpoint_export_cli_parity_failure_preserves_existing_output(tmp_path, monkeypatch):
    from hexaz import export

    checkpoint = tmp_path / CHECKPOINT
    output = tmp_path / "model.onnx"
    good = b"previously verified model"
    output.write_bytes(good)
    net = object()
    checked = []

    monkeypatch.setattr(export, "load_net", lambda *args, **kwargs: (net, {"board_size": 4}))

    def write_candidate(model, n, path):
        assert model is net and n == 4
        Path(path).write_bytes(b"candidate model")

    def fail_parity(model, path, n, *args, **kwargs):
        assert model is net and n == 4
        assert Path(path).read_bytes() == b"candidate model"
        checked.append(Path(path))
        return 2e-4

    monkeypatch.setattr(export, "export_onnx", write_candidate)
    monkeypatch.setattr(export, "parity_check", fail_parity)
    assert export.main([str(checkpoint), str(output)]) == 1
    assert len(checked) == 1
    assert output.read_bytes() == good
