"""Local and HTTP transports for the farm run directory.

Exception hierarchy (BRIEF M8):
- ``ChecksumError``: a checkpoint file's sha256 does not match ``latest.json``.
- ``HubError``: a retriable transport/hub failure (sleep, then retry).
- ``HubRejected``: a permanent rejection; never retried as-is. Two subclasses:
  - ``ShardConflict``: the shard id is already published with different bytes.
  - ``HubForbidden``: a bad or missing token (403); fatal everywhere.

``LocalTransport`` speaks the §2.5 run-directory layout directly (single
box): ``latest()`` reads ``latest.json``, ``fetch_checkpoint`` verifies and
returns ``ckpt/<file>``, and ``push_shard`` publishes ``games/<id>.npz``
through ``runio.publish_no_replace`` (never replacing an existing file).

All storage goes through the ``hexaz.runio`` module (module-style import),
so tests can patch ``hexaz.runio`` to inject failures (§2.5).
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
import secrets
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from socket import gethostname
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zipfile import BadZipFile

from hexaz import runio
from hexaz.config import load_config


_CHECKPOINT_NAME = re.compile(r"ckpt_[0-9]{7}\.pt")
_SHARD_ID = re.compile(r"[A-Za-z0-9-]+_[0-9a-f]{32}")
_TOKEN_HEADER = "X-Hex-Token"
_MAX_SHARD_BYTES = 64 * 1024 * 1024
_DRAIN_CHUNK_BYTES = 64 * 1024


class ChecksumError(Exception):
    """A checkpoint file does not match the sha256 in ``latest.json``."""


class HubError(Exception):
    """Retriable transport/hub failure: sleep ``retry_wait`` and retry."""


class HubRejected(Exception):
    """Permanent rejection by the hub: do not retry the same request."""


class ShardConflict(HubRejected):
    """The shard id is already published in ``games/`` with different bytes."""


class HubForbidden(HubRejected):
    """403: bad or missing token. Fatal everywhere (the worker exits)."""


class LocalTransport:
    """The §2.5 run-directory layout as a transport (single box)."""

    def __init__(self, run_dir):
        self.run_dir = Path(run_dir)

    def latest(self):
        """The committed ``latest.json`` dict, or None when it is absent."""
        return runio.read_json(self.run_dir / "latest.json")

    def fetch_checkpoint(self, info):
        """Verify ``ckpt/<info["file"]>`` against ``info["sha256"]``.

        Returns the path; raises ``ChecksumError`` when the file's sha256
        differs (a ``FileNotFoundError`` propagates when the file is absent).
        """
        path = self.run_dir / "ckpt" / info["file"]
        actual = runio.sha256_file(path)
        if actual != info["sha256"]:
            raise ChecksumError(
                f"{path.name}: sha256 {actual} != latest.json sha256 {info['sha256']}"
            )
        return path

    def push_shard(self, local_path, shard_id):
        """Publish a shard into ``games/`` without ever replacing.

        Returns "accepted" when this call created the file and "duplicate"
        when it already existed with identical bytes; raises
        ``ShardConflict`` when it existed with different bytes (the stored
        file is left untouched either way). A missing ``games/`` is created
        (R71): an outbox shard re-pushed before the trainer has laid out the
        run directory must not crash the worker with ``FileNotFoundError``.
        """
        data = Path(local_path).read_bytes()
        games_dir = self.run_dir / "games"
        games_dir.mkdir(parents=True, exist_ok=True)
        result = runio.publish_no_replace(games_dir / f"{shard_id}.npz", data)
        if result == "created":
            return "accepted"
        if result == "same":
            return "duplicate"
        raise ShardConflict(
            f"shard {shard_id} is already in games/ with different bytes"
        )

def _classify(exc_or_status):
    status = exc_or_status.code if isinstance(exc_or_status, HTTPError) else exc_or_status
    if isinstance(status, int):
        if status == 403:
            return HubForbidden
        if status == 409:
            return ShardConflict
        if status == 408 or 500 <= status <= 599:
            return HubError
        return HubRejected
    return HubError


class HubClient:
    """HTTP transport for workers with a local checkpoint cache."""

    def __init__(self, url, token, cache_dir, timeout=60):
        self.url = url.rstrip("/")
        if "://" not in self.url:
            self.url = "http://" + self.url
        self.token = token
        self.cache_dir = Path(cache_dir)
        self.timeout = timeout

    def _request(self, path, data=None):
        request = Request(self.url + path, data=data)
        request.add_unredirected_header(_TOKEN_HEADER, self.token)
        if data is not None:
            request.add_header("Content-Type", "application/octet-stream")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except HTTPError as exc:
            exc.close()
            if exc.code == 404 and path == "/latest":
                return None
            raise _classify(exc)(f"{path}: HTTP {exc.code}") from exc
        except (OSError, HTTPException) as exc:
            raise _classify(exc)(f"{path}: {exc}") from exc

    def config(self):
        return json.loads(self._request("/config"))

    def status(self):
        """GET /status: {"run", "step", "games", "shards"} (used by scripts/farmctl.py)."""
        return json.loads(self._request("/status"))

    def latest(self):
        data = self._request("/latest")
        return None if data is None else json.loads(data)

    def fetch_checkpoint(self, info):
        filename = info["file"]
        if not isinstance(filename, str) or not _CHECKPOINT_NAME.fullmatch(filename):
            raise HubRejected("invalid checkpoint filename")
        path = self.cache_dir / "ckpt" / filename
        expected = info["sha256"]
        try:
            if runio.sha256_file(path) == expected:
                return path
        except FileNotFoundError:
            pass

        data = self._request(f"/ckpt/{filename}")
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            # A good copy may have been published by another fetch.
            try:
                if runio.sha256_file(path) != expected:
                    path.unlink(missing_ok=True)
            except FileNotFoundError:
                pass
            raise ChecksumError(f"{filename}: sha256 {actual} != {expected}")
        path.parent.mkdir(parents=True, exist_ok=True)
        runio.atomic_write_bytes(path, data)
        return path

    def push_shard(self, local_path, shard_id):
        if not _SHARD_ID.fullmatch(shard_id):
            raise HubRejected("invalid shard id")
        data = Path(local_path).read_bytes()
        return json.loads(self._request(f"/shard/{shard_id}", data))["status"]


def _shard_meta(body):
    import numpy as np

    with np.load(BytesIO(body), allow_pickle=False) as archive:
        return json.loads(str(archive["meta"]))


def _hub_handler(paths, config, token, fault):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def log_message(self, format, *args):
            pass

        def _send(self, code, payload, content_type="application/json"):
            if content_type == "application/json":
                payload = json.dumps(payload).encode("utf-8")
            try:
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (ConnectionError, TimeoutError):
                pass

        def _authorized(self):
            supplied = self.headers.get(_TOKEN_HEADER)
            return supplied is not None and hmac.compare_digest(supplied.encode(), token)

        def do_GET(self):
            if not self._authorized():
                return self._send(403, {"error": "bad token"})
            path = urlsplit(self.path).path
            if fault is not None:
                fault(path)
            try:
                self._get(path)
            except OSError:
                self._send(500, {"error": "storage unavailable"})

        def _get(self, path):
            if path == "/config":
                return self._send(200, {"run": config["run"], "config": config})
            if path == "/latest":
                latest = runio.read_json(paths.latest)
                if latest is not None:
                    return self._send(200, latest)
            if path == "/status":
                latest = runio.read_json(paths.latest, {})
                ledger = runio.read_json(paths.ingested, {})
                shards = sum(
                    _SHARD_ID.fullmatch(entry.stem) is not None and entry.is_file()
                    for entry in paths.games_dir.glob("*.npz")
                )
                return self._send(200, {
                    "run": config["run"], "step": latest.get("step", 0),
                    "games": ledger.get("games_ingested", 0), "shards": shards,
                })
            filename = path.removeprefix("/ckpt/")
            if path.startswith("/ckpt/") and _CHECKPOINT_NAME.fullmatch(filename):
                try:
                    data = (paths.ckpt_dir / filename).read_bytes()
                except (FileNotFoundError, IsADirectoryError):
                    pass
                else:
                    return self._send(200, data, "application/octet-stream")
            self._send(404, {"error": "not found"})

        def _body_length(self):
            lengths = self.headers.get_all("Content-Length", [])
            if (
                len(lengths) != 1
                or not re.fullmatch(r"[0-9]+", lengths[0])
                or self.headers.get("Transfer-Encoding") is not None
            ):
                raise ValueError
            return int(lengths[0])

        def _reject_post(self, code, message):
            # Closing with unread request data can reset the connection and
            # prevent a client that is still uploading from seeing the reply.
            try:
                remaining = self._body_length()
                while remaining:
                    chunk = self.rfile.read(min(remaining, _DRAIN_CHUNK_BYTES))
                    if not chunk:
                        break
                    remaining -= len(chunk)
            except (ValueError, ConnectionError, TimeoutError):
                pass
            self._send(code, {"error": message})

        def do_POST(self):
            if not self._authorized():
                return self._reject_post(403, "bad token")
            path = urlsplit(self.path).path
            action = fault(path) if fault is not None else None
            if not path.startswith("/shard/"):
                return self._reject_post(404, "not found")
            shard_id = path.removeprefix("/shard/")
            if not _SHARD_ID.fullmatch(shard_id):
                return self._reject_post(400, "invalid shard id")

            try:
                length = self._body_length()
                if length <= 0:
                    raise ValueError
                if length > _MAX_SHARD_BYTES:
                    return self._reject_post(400, "shard exceeds 64 MiB")
                body = self.rfile.read(length)
            except ValueError:
                return self._send(400, {"error": "invalid Content-Length"})
            except (ConnectionError, TimeoutError):
                return self._send(408, {"status": "incomplete"})
            if len(body) != length or action == "incomplete":
                return self._send(408, {"status": "incomplete"})

            try:
                meta = _shard_meta(body)
            except (ValueError, TypeError, KeyError, EOFError, OSError, BadZipFile):
                return self._send(400, {"error": "invalid shard archive"})
            if not isinstance(meta, dict) or (
                meta.get("shard_id") != shard_id
                or meta.get("run") != config["run"]
                or type(meta.get("board_size")) is not int
                or meta["board_size"] != config["board_size"]
            ):
                return self._send(400, {"error": "shard metadata mismatch"})

            try:
                result = runio.publish_no_replace(paths.games_dir / f"{shard_id}.npz", body)
            except OSError:
                return self._send(500, {"error": "storage unavailable"})
            if result == "conflict":
                return self._send(409, {"status": "conflict"})
            if action == "drop_after_store":
                self.close_connection = True
                return
            status = "accepted" if result == "created" else "duplicate"
            self._send(200, {"status": status})

    return Handler


def serve_hub(run_dir, host="0.0.0.0", port=8766, token=None, *, _fault=None):
    """Serve a configured run until the HTTP server is shut down."""
    paths = runio.run_paths(run_dir)
    config = load_config(paths.config)
    if config["run"] != paths.root.name:
        raise ValueError(f"run directory {paths.root.name!r} differs from config run {config['run']!r}")
    if not token:
        raise ValueError("a hub token is required")
    paths.games_dir.mkdir(exist_ok=True)
    handler = _hub_handler(paths, config, token.encode(), _fault)
    with ThreadingHTTPServer((host, port), handler) as server:
        url_host = gethostname() if host == "0.0.0.0" else host
        print(f"http://{url_host}:{server.server_port}", flush=True)
        server.serve_forever()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Hex farm HTTP hub")
    commands = parser.add_subparsers(dest="command", required=True)
    hub = commands.add_parser("hub")
    hub.add_argument("run_dir", type=Path)
    hub.add_argument("--port", type=int, default=8766)
    args = parser.parse_args(argv)

    token_path = runio.run_paths(args.run_dir).token
    if not token_path.exists():
        runio.publish_no_replace(token_path, (secrets.token_hex(16) + "\n").encode(), mode=0o600)
    token = token_path.read_text(encoding="utf-8").strip()
    try:
        serve_hub(args.run_dir, port=args.port, token=token)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
