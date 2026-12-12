"""Exercise the farm HTTP protocol without binding a TCP socket."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPResponse
from io import BytesIO
from urllib.error import HTTPError

import pytest

from hexaz import farm, runio, selfplay
from hexaz.config import validate_config
from hexaz.game import HexState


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
    config = validate_config({"run": paths.root.name, "board_size": 2})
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
