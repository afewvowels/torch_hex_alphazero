"""Ordinary unit tests for hexaz/selfplay.py (M8), beyond the milestone
grader tests/milestones/test_M8.py.

Expected values are hand-derived (the canonical maps, the handmade shard),
never read back from the implementation's own output.
"""

import io
import json
import re
import shutil
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from hexaz import runio
from hexaz.config import save_config, validate_config
from hexaz.farm import ChecksumError, HubError
from hexaz.game import WHITE, HexState
from hexaz.mcts import UniformEvaluator
from hexaz.selfplay import (
    main,
    new_shard_id,
    play_game,
    read_shard,
    visits_to_canonical_pi,
    worker_main,
    write_shard,
)

SHARD_NAME_RE = r"[A-Za-z0-9-]+_[0-9a-f]{32}\.npz"


def _cfg(run="t_selfplay", board_size=3, **overrides):
    base = {
        "run": run,
        "board_size": board_size,
        "blocks": 1,
        "channels": 8,
        "sims_selfplay": 8,
        "temp_moves": 2,
        "games_per_shard": 1,
        "leaf_batch": 1,
        "dirichlet_frac": 0.0,  # root noise is a no-op
        "swap_mix": 0.0,
    }
    base.update(overrides)
    return validate_config(base)


class OneShotHubError:
    """Fake transport: the first push raises a retriable HubError, then accepts.

    `stop_path` (optional) is created by the ACCEPTING push, never while the
    retriable backoff is pending. That matters since R65: a STOP present during
    the retry wait aborts the worker instead of letting the retry run. Creating
    it on the success path lets the worker return after the re-push phase via
    the ordinary between-games STOP check."""

    def __init__(self, stop_path=None):
        self.pushes = []
        self._failed_once = False
        self._stop_path = stop_path

    def latest(self):
        return None

    def fetch_checkpoint(self, info):
        raise AssertionError("must not be reached")

    def push_shard(self, local_path, shard_id):
        self.pushes.append(shard_id)
        if not self._failed_once:
            self._failed_once = True
            raise HubError("temporary hub trouble")
        if self._stop_path is not None:
            self._stop_path.write_text("stop", encoding="utf-8")
        return "accepted"


# --- visits_to_canonical_pi ----------------------------------------------------


def test_visits_to_canonical_pi_black_to_move_is_the_identity():
    # Empty 3x3, swap off: Black to move, canonical == real.
    state = HexState(3, False)
    visits = np.zeros(10, dtype=np.float64)
    visits[0] = 1
    visits[4] = 3  # centre
    visits[8] = 6
    pi = visits_to_canonical_pi(state, visits)
    assert pi.dtype == np.float32
    assert pi.shape == (10,)
    total = 10.0  # 1 + 3 + 6
    assert float(pi[0]) == pytest.approx(1.0 / 10.0, abs=1e-6)
    assert float(pi[4]) == pytest.approx(3.0 / 10.0, abs=1e-6)
    assert float(pi[8]) == pytest.approx(6.0 / 10.0, abs=1e-6)
    assert float(pi[9]) == 0.0  # the SWAP entry stays 0 (no visits on it)
    assert float(pi.sum()) == pytest.approx(1.0, abs=1e-6)


def test_visits_to_canonical_pi_white_to_move_transposes():
    # 3x3, swap off, Black played (0, 0) = action 0: White to move.
    state = HexState.from_moves(3, False, [0])
    assert state.to_move == WHITE
    visits = np.zeros(10, dtype=np.float64)
    visits[2] = 4  # real cell (0, 2) -> canonical (2, 0) = action 6
    pi = visits_to_canonical_pi(state, visits)
    assert float(pi[6]) == pytest.approx(1.0, abs=1e-6)
    assert float(pi.sum()) == pytest.approx(1.0, abs=1e-6)
    for a in range(10):
        if a != 6:
            assert float(pi[a]) == 0.0


def test_visits_to_canonical_pi_guards():
    state = HexState(3, False)
    with pytest.raises(ValueError):
        visits_to_canonical_pi(state, np.zeros(10, dtype=np.float64))  # total 0
    with pytest.raises(ValueError):
        visits_to_canonical_pi(state, np.ones(9, dtype=np.float64))  # wrong length


# --- play_game ------------------------------------------------------------------


def test_play_game_is_deterministic_per_seed_and_structurally_sound():
    cfg = _cfg(swap_mix=0.0)
    a, ra = play_game(UniformEvaluator(), 3, True, cfg, np.random.default_rng(7))
    b, rb = play_game(UniformEvaluator(), 3, True, cfg, np.random.default_rng(7))
    assert ra["moves"] == rb["moves"]
    assert ra["winner"] == rb["winner"]
    for key in ("planes", "pi", "mask", "z"):
        np.testing.assert_array_equal(a[key], b[key])

    n = 3
    moves = ra["moves"]
    assert ra["swap_rule"] is True
    T = len(moves)
    assert a["planes"].shape == (T, 4, n, n) and a["planes"].dtype == np.uint8
    assert a["pi"].shape == (T, n * n + 1) and a["pi"].dtype == np.float32
    assert a["mask"].shape == (T, n * n + 1) and a["mask"].dtype == np.uint8
    assert a["z"].shape == (T,) and a["z"].dtype == np.float32
    # Replay legally to the end; the winner matches the record.
    state = HexState(n, True)
    for t, mv in enumerate(moves):
        assert a["mask"][t].sum() > 0  # every recorded position is non-terminal
        state = state.play(mv)
    assert state.is_terminal()
    assert state.winner == ra["winner"]
    # pi rows sum to 1 and vanish with the mask; z is +/-1 and alternates.
    for t in range(T):
        assert float(a["pi"][t].sum()) == pytest.approx(1.0, abs=1e-5)
        assert np.all(a["pi"][t][a["mask"][t] == 0] == 0.0)
    assert set(np.unique(a["z"])) <= {1.0, -1.0}
    for t in range(T - 1):
        assert a["z"][t + 1] == -a["z"][t]


# --- shards ----------------------------------------------------------------------


def test_new_shard_id_rejects_bad_worker_names():
    for bad in ("", "bad name", "w/1", "w_1", None, 7):
        with pytest.raises(ValueError):
            new_shard_id(bad)


def test_write_shard_rejects_bad_input(tmp_path):
    cfg = _cfg()
    samples, _ = play_game(UniformEvaluator(), 3, False, cfg, np.random.default_rng(1))
    with pytest.raises(ValueError):
        write_shard(tmp_path, "w1", [], {"run": "r", "swap_mix": 0.0, "ckpt_steps": []})
    with pytest.raises(ValueError):
        write_shard(tmp_path, "w1", [dict(samples, extra=1)], {})
    bad = dict(samples, planes=samples["planes"][:, :3])  # [T, 3, n, n]
    with pytest.raises(ValueError):
        write_shard(tmp_path, "w1", [bad], {})


def test_read_shard_reads_a_handmade_npz(tmp_path):
    # The reader is checked against a file built here by hand (an independent
    # writer), not against write_shard's own output: §2.5 dtypes and a 0-d
    # str meta holding JSON.
    n = 2
    path = tmp_path / "hand_00.npz"
    planes = np.arange(2 * 4 * n * n, dtype=np.uint8).reshape(2, 4, n, n) % 2
    pi = np.array([[0.5, 0.5, 0.0, 0.0, 0.0], [0.25, 0.25, 0.25, 0.25, 0.0]], dtype=np.float32)
    mask = np.array([[1, 1, 1, 1, 0], [1, 1, 1, 1, 0]], dtype=np.uint8)
    z = np.array([1.0, -1.0], dtype=np.float32)
    meta = {
        "shard_id": "hand_00",
        "run": "t_hand",
        "worker": "hand",
        "board_size": n,
        "swap_mix": 0.25,
        "ckpt_steps": [3],
        "n_games": 1,
        "n_positions": 2,
        "created": "2026-12-11T00:00:00+00:00",
    }
    buf = io.BytesIO()
    np.savez_compressed(buf, planes=planes, pi=pi, mask=mask, z=z, meta=np.array(json.dumps(meta)))
    path.write_bytes(buf.getvalue())

    arrays, got = read_shard(path)
    assert arrays["planes"].dtype == np.float32
    assert arrays["pi"].dtype == np.float32
    assert arrays["mask"].dtype == np.bool_
    assert arrays["z"].dtype == np.float32
    np.testing.assert_array_equal(arrays["planes"], planes.astype(np.float32))
    np.testing.assert_array_equal(arrays["pi"], pi)
    np.testing.assert_array_equal(arrays["mask"], mask.astype(bool))
    np.testing.assert_array_equal(arrays["z"], z)
    assert got == meta


# --- worker_main error routing and housekeeping ---------------------------------


def _run_tree(tmp_path, run="t_wm", board_size=3):
    run_dir = tmp_path / run
    (run_dir / "ckpt").mkdir(parents=True)
    (run_dir / "games").mkdir(parents=True)
    (run_dir / "workers" / "w1" / "outbox").mkdir(parents=True)
    return run_dir


def test_worker_main_rejects_a_run_dir_whose_name_differs_from_cfg_run(tmp_path):
    run_dir = tmp_path / "some_other_name"
    run_dir.mkdir()
    with pytest.raises(ValueError):
        worker_main(
            None, run_dir, "w1", _cfg(run="t_wm"), outbox=run_dir / "outbox", stop_path=run_dir / "STOP"
        )


def test_worker_main_rejects_a_bad_worker_name(tmp_path):
    run_dir = _run_tree(tmp_path)
    with pytest.raises(ValueError):
        worker_main(
            None, run_dir, "bad name", _cfg(run="t_wm"),
            outbox=run_dir / "outbox", stop_path=run_dir / "STOP",
        )


def test_worker_main_retries_a_retriable_push_error(tmp_path):
    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    shard_id = "w1_" + "ab" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"shard")
    stop_path = run_dir / "STOP"
    # STOP is NOT present up front: since R65 a STOP during the retriable
    # backoff aborts the worker instead of letting the retry run. The fake
    # transport creates it on the ACCEPTING push, so the retry is exercised and
    # the worker still returns after the re-push phase.
    transport = OneShotHubError(stop_path=stop_path)
    worker_main(
        transport, run_dir, "w1", _cfg(run="t_wm"), outbox=outbox, seed=0,
        stop_path=stop_path, retry_wait=0,
    )
    # The failed push was retried (two push calls) and the shard was removed
    # from the outbox after the accepted one.
    assert transport.pushes == [shard_id, shard_id]
    assert not (outbox / f"{shard_id}.npz").exists()
    assert not (outbox / "rejected").exists()


class _StopOnFirstRetry:
    """Fake transport for the R65 checks: the named endpoint raises a retriable
    HubError on its FIRST call and creates the STOP file in the same moment, so
    the retry backoff that follows must observe STOP and abort. Counts calls
    per endpoint, so a test can assert no second attempt was made."""

    def __init__(self, stop_path, endpoint, latest_info=None, ckpt_path=None):
        self.stop_path = Path(stop_path)
        self.endpoint = endpoint
        self.latest_info = latest_info
        self.ckpt_path = ckpt_path
        self.calls = {"latest": 0, "fetch": 0, "push": 0}

    def _attempt(self, endpoint):
        self.calls[endpoint] += 1
        if self.endpoint == endpoint and self.calls[endpoint] == 1:
            self.stop_path.write_text("stop", encoding="utf-8")
            raise HubError("transient hub trouble")

    def latest(self):
        self._attempt("latest")
        return self.latest_info

    def fetch_checkpoint(self, info):
        self._attempt("fetch")
        return self.ckpt_path

    def push_shard(self, local_path, shard_id):
        self._attempt("push")
        return "accepted"


def _run_worker_bounded(fn, *args, timeout=30, **kwargs):
    """Run a blocking worker_main call in a daemon thread with a bounded join
    (the grader's pattern): a build that ignores STOP fails one test instead of
    hanging the referee. Re-raises whatever the thread caught."""
    result = {}

    def target():
        try:
            result["value"] = fn(*args, **kwargs)
        except BaseException as exc:  # re-raised on the main thread
            result["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(timeout=timeout)
    assert not thread.is_alive(), (
        f"worker_main did not return within {timeout}s — STOP was not honoured "
        "during a wait (R65)"
    )
    if "error" in result:
        raise result["error"]
    return result.get("value")


def test_worker_main_stop_during_latest_retry_makes_no_second_attempt(tmp_path):
    # R65: STOP created while the first latest() backoff is pending must end
    # the worker; latest() is never called a second time. retry_wait is long
    # (5 s) so a build that ignores STOP would show it as a second call.
    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    stop_path = run_dir / "STOP"
    transport = _StopOnFirstRetry(stop_path, "latest")
    _run_worker_bounded(
        worker_main, transport, run_dir, "w1", _cfg(run="t_wm"),
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=5,
    )
    assert transport.calls["latest"] == 1, transport.calls


def test_worker_main_stop_during_fetch_retry_makes_no_second_attempt(tmp_path):
    # R65: same for the fetch backoff. latest() succeeds once (so the worker
    # reaches _fetch), then fetch_checkpoint fails and creates STOP; the retry
    # must not call fetch_checkpoint again.
    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    stop_path = run_dir / "STOP"
    info = {"step": 1, "file": "ckpt_0000001.pt", "sha256": "0" * 64, "board_size": 3}
    transport = _StopOnFirstRetry(stop_path, "fetch", latest_info=info)
    _run_worker_bounded(
        worker_main, transport, run_dir, "w1", _cfg(run="t_wm"),
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=5,
    )
    assert transport.calls["fetch"] == 1, transport.calls
    assert transport.calls["latest"] == 1, transport.calls


def test_worker_main_stop_during_push_retry_keeps_shard_in_outbox(tmp_path):
    # R65: on STOP during a failed push, the worker returns and the pending
    # shard stays in the outbox for the next start — it is neither deleted nor
    # moved to rejected/, and push_shard is not called a second time.
    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    shard_id = "w1_" + "ab" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"pending shard")
    stop_path = run_dir / "STOP"
    transport = _StopOnFirstRetry(stop_path, "push")
    _run_worker_bounded(
        worker_main, transport, run_dir, "w1", _cfg(run="t_wm"),
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=5,
    )
    assert transport.calls["push"] == 1, transport.calls
    assert (outbox / f"{shard_id}.npz").read_bytes() == b"pending shard"
    assert not (outbox / "rejected").exists()


class _StopDuringBackoff(_StopOnFirstRetry):
    """R72: like _StopOnFirstRetry, but STOP is written by a timer thread
    ~0.3 s AFTER the failure, i.e. once the retry backoff has begun. A worker
    that checks STOP once and then sleeps the whole `retry_wait` blind fails."""

    DELAY = 0.3

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.timers = []

    def _attempt(self, endpoint):
        self.calls[endpoint] += 1
        if self.endpoint == endpoint and self.calls[endpoint] == 1:
            assert not self.stop_path.exists()
            timer = threading.Timer(
                self.DELAY, self.stop_path.write_text, args=("stop",), kwargs={"encoding": "utf-8"}
            )
            timer.start()
            self.timers.append(timer)
            raise HubError("transient hub trouble")


def _timed_worker(transport, run_dir, outbox, stop_path, retry_wait=8):
    started = time.monotonic()
    _run_worker_bounded(
        worker_main, transport, run_dir, "w1", _cfg(run="t_wm"),
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=retry_wait,
    )
    elapsed = time.monotonic() - started
    for timer in transport.timers:
        timer.join(timeout=5)
    assert stop_path.exists(), "the timer never wrote STOP"
    # Well before the 8 s backoff: STOP is seen within a few wait slices.
    assert elapsed < 3, f"worker took {elapsed:.2f}s; it slept through STOP"
    assert elapsed >= _StopDuringBackoff.DELAY * 0.5
    return elapsed


def test_worker_main_stop_written_mid_latest_backoff_returns_early(tmp_path):
    run_dir = _run_tree(tmp_path)
    stop_path = run_dir / "STOP"
    transport = _StopDuringBackoff(stop_path, "latest")
    _timed_worker(transport, run_dir, run_dir / "workers" / "w1" / "outbox", stop_path)
    assert transport.calls["latest"] == 1, transport.calls


def test_worker_main_stop_written_mid_fetch_backoff_returns_early(tmp_path):
    run_dir = _run_tree(tmp_path)
    stop_path = run_dir / "STOP"
    info = {"step": 1, "file": "ckpt_0000001.pt", "sha256": "0" * 64, "board_size": 3}
    transport = _StopDuringBackoff(stop_path, "fetch", latest_info=info)
    _timed_worker(transport, run_dir, run_dir / "workers" / "w1" / "outbox", stop_path)
    assert transport.calls["fetch"] == 1, transport.calls


def test_worker_main_stop_written_mid_push_backoff_keeps_shard(tmp_path):
    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    shard_id = "w1_" + "cd" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"pending shard")
    stop_path = run_dir / "STOP"
    transport = _StopDuringBackoff(stop_path, "push")
    _timed_worker(transport, run_dir, outbox, stop_path)
    assert transport.calls["push"] == 1, transport.calls
    assert (outbox / f"{shard_id}.npz").read_bytes() == b"pending shard"
    assert not (outbox / "rejected").exists()


def test_worker_main_stop_during_checkpoint_poll_interrupts_the_wait(tmp_path):
    # R65 also covers the initial 10 s checkpoint poll: STOP created shortly
    # after the worker starts must end it long before the poll would finish.
    # A build whose poll is a blind sleep would take ~10 s and poll latest()
    # twice; this build returns in well under a second after STOP appears.
    # (latest() may be called 0 or 1 times: in the rare case the worker reaches
    # its first between-games STOP check only after the file exists, it returns
    # there without polling at all — both are correct; the timing is not.)
    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    stop_path = run_dir / "STOP"
    transport = _StopOnFirstRetry(stop_path, "none")  # latest() always None
    started = time.monotonic()

    def create_stop_soon():
        time.sleep(0.5)
        stop_path.write_text("stop", encoding="utf-8")

    timer = threading.Thread(target=create_stop_soon, daemon=True)
    timer.start()
    _run_worker_bounded(
        worker_main, transport, run_dir, "w1", _cfg(run="t_wm"),
        outbox=outbox, seed=0, stop_path=stop_path, retry_wait=0.01,
        timeout=20,
    )
    elapsed = time.monotonic() - started
    assert transport.calls["latest"] <= 1, transport.calls
    assert elapsed < 8.0, f"worker took {elapsed:.1f}s — the 10 s poll ran through STOP"


def test_worker_main_fetch_retry_picks_up_a_newer_commit(tmp_path):
    # R70: after a retriable fetch failure the worker re-reads latest() before
    # the next attempt, so a permanently bad step-1 checkpoint cannot block the
    # newer step-2 commit: the second fetch attempt must carry info2. STOP is
    # created on that second failure so the worker returns without needing a
    # real checkpoint to load.
    run_dir = _run_tree(tmp_path)
    stop_path = run_dir / "STOP"
    info1 = {"step": 1, "file": "ckpt_0000001.pt", "sha256": "0" * 64, "board_size": 3}
    info2 = {"step": 2, "file": "ckpt_0000002.pt", "sha256": "1" * 64, "board_size": 3}
    fetched = []
    latest_reads = []

    class T:
        def latest(self):
            latest_reads.append(1)
            # First read (the game loop's _latest): step 1. Every later read
            # (the re-read inside _fetch): the newer commit.
            return info1 if len(latest_reads) == 1 else info2

        def fetch_checkpoint(self, info):
            fetched.append(info)
            if len(fetched) == 1:
                raise ChecksumError("step 1 is permanently bad")
            stop_path.write_text("stop", encoding="utf-8")
            raise HubError("hub trouble on the retry")

        def push_shard(self, local_path, shard_id):
            raise AssertionError("must not be reached")

    _run_worker_bounded(
        worker_main, T(), run_dir, "w1", _cfg(run="t_wm"),
        outbox=run_dir / "workers" / "w1" / "outbox", seed=0,
        stop_path=stop_path, retry_wait=0.01,
    )
    assert [i["step"] for i in fetched] == [1, 2], fetched
    assert len(latest_reads) == 2, latest_reads


def test_worker_re_pushes_outbox_shard_when_games_dir_is_missing(tmp_path):
    # R71 at the worker level: the run layout has no games/ (the trainer has
    # not run yet). Re-pushing the pending outbox shard must create games/
    # and publish the shard instead of crashing with FileNotFoundError.
    # STOP is present up front so the worker returns right after the re-push
    # phase (the re-push itself does not check STOP, by design).
    from hexaz.farm import LocalTransport

    run_dir = tmp_path / "t_wm"
    outbox = run_dir / "workers" / "w1" / "outbox"
    outbox.mkdir(parents=True)
    shard_id = "w1_" + "ab" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"pending shard")
    (run_dir / "STOP").write_text("stop", encoding="utf-8")
    transport = LocalTransport(run_dir)  # no latest.json, no games/, no ckpt/
    worker_main(
        transport, run_dir, "w1", _cfg(run="t_wm"), outbox=outbox, seed=0,
        stop_path=run_dir / "STOP", retry_wait=0.01,
    )
    assert (run_dir / "games" / f"{shard_id}.npz").read_bytes() == b"pending shard"
    assert not (outbox / f"{shard_id}.npz").exists()


def test_worker_main_ignores_tmp_files_in_the_outbox(tmp_path):
    run_dir = _run_tree(tmp_path)
    outbox = run_dir / "workers" / "w1" / "outbox"
    shard_id = "w1_" + "cd" * 16
    (outbox / f"{shard_id}.npz").write_bytes(b"real shard")
    tmp_name = ".tmp_handmade.npz"  # matches *.npz but is_tmp() says ignore it
    (outbox / tmp_name).write_bytes(b"in progress")
    stop_path = run_dir / "STOP"
    stop_path.write_text("stop", encoding="utf-8")

    pushed = []

    class T:
        def latest(self):
            return None

        def fetch_checkpoint(self, info):
            raise AssertionError("must not be reached")

        def push_shard(self, local_path, _shard_id):
            pushed.append(Path(local_path).name)
            return "accepted"

    worker_main(T(), run_dir, "w1", _cfg(run="t_wm"), outbox=outbox, seed=0, stop_path=stop_path, retry_wait=0)
    assert pushed == [f"{shard_id}.npz"]
    assert (outbox / tmp_name).is_file(), "the .tmp_ file must be left alone"


def test_worker_main_creates_the_default_outbox(tmp_path):
    run_dir = _run_tree(tmp_path)
    shutil.rmtree(run_dir / "workers")
    stop_path = run_dir / "STOP"
    stop_path.write_text("stop", encoding="utf-8")

    class T:
        def latest(self):
            return None

        def fetch_checkpoint(self, info):
            raise AssertionError("must not be reached")

        def push_shard(self, local_path, shard_id):
            raise AssertionError("must not be reached")

    worker_main(T(), run_dir, "w1", _cfg(run="t_wm"), seed=0, stop_path=stop_path, retry_wait=0)
    assert (run_dir / "workers" / "w1" / "outbox").is_dir()


# --- CLI -------------------------------------------------------------------------


def test_cli_exits_1_when_the_config_run_differs_from_the_dir(tmp_path):
    run_dir = tmp_path / "cli_run"
    run_dir.mkdir()
    save_config({"run": "other_name", "board_size": 3}, run_dir / "config.toml")
    assert main([str(run_dir), "--worker", "w1"]) == 1


def test_cli_rejects_a_bad_worker_name(tmp_path):
    run_dir = tmp_path / "cli_run"
    run_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([str(run_dir), "--worker", "bad name"])
    assert excinfo.value.code == 2


def test_cli_returns_when_stop_appears_before_the_config(tmp_path):
    run_dir = tmp_path / "cli_run"
    run_dir.mkdir()
    (run_dir / "STOP").write_text("stop", encoding="utf-8")
    started = time.monotonic()
    assert main([str(run_dir), "--worker", "w1"]) == 0
    assert time.monotonic() - started < 5  # no waiting loop


def test_cli_end_to_end_one_shard(tmp_path):
    import torch

    from hexaz.model import make_net, save_checkpoint

    run_name = "cli_e2e"
    run_dir = tmp_path / run_name
    (run_dir / "ckpt").mkdir(parents=True)
    (run_dir / "games").mkdir(parents=True)
    cfg = _cfg(
        run=run_name, board_size=3, blocks=1, channels=8,
        sims_selfplay=8, games_per_shard=1, swap_mix=0.0,
    )
    save_config(cfg, run_dir / "config.toml")
    torch.manual_seed(0)
    net = make_net(cfg)
    optimizer = torch.optim.Adam(net.parameters(), lr=cfg["lr"], weight_decay=cfg["weight_decay"])
    ckpt_path = run_dir / "ckpt" / "ckpt_0000001.pt"
    save_checkpoint(ckpt_path, net, optimizer, 1, cfg)
    latest = {
        "step": 1,
        "file": "ckpt_0000001.pt",
        "sha256": runio.sha256_file(ckpt_path),
        "board_size": 3,
    }
    runio.atomic_write_json(run_dir / "latest.json", latest)

    assert main([str(run_dir), "--worker", "w1", "--shards", "1", "--seed", "5"]) == 0
    shards = sorted((run_dir / "games").glob("*.npz"))
    assert len(shards) == 1
    assert re.fullmatch(SHARD_NAME_RE, shards[0].name)
    outbox = run_dir / "workers" / "w1" / "outbox"
    assert not list(outbox.glob("*.npz"))
    _arrays, meta = read_shard(shards[0])
    assert meta["run"] == run_name and meta["worker"] == "w1"
    assert meta["board_size"] == 3 and meta["n_games"] == 1 and meta["ckpt_steps"] == [1]


# --- R92 (measured in M11): CPU workers run torch with one intra-op thread ---


@pytest.mark.parametrize(("device", "expected"), [("cpu", 1), ("cpu:0", 1), ("cuda", 3)])
def test_cli_pins_cpu_workers_to_one_torch_thread_and_restores_it(tmp_path, monkeypatch, device, expected):
    import torch
    import hexaz.selfplay as selfplay

    run_dir = tmp_path / "r92"
    run_dir.mkdir()
    save_config(validate_config({"run": "r92"}), run_dir / "config.toml")
    seen = []
    monkeypatch.setattr(selfplay, "worker_main", lambda *a, **k: seen.append(torch.get_num_threads()))
    previous = torch.get_num_threads()
    torch.set_num_threads(3)
    try:
        assert selfplay.main([str(run_dir), "--worker", "w0", "--device", device]) == 0
        assert seen == [expected]
        assert torch.get_num_threads() == 3
    finally:
        torch.set_num_threads(previous)