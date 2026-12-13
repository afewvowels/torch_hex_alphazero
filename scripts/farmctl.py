"""Farm launcher (BRIEF M13c): self-play workers on the mini PC farm, over SSH.

Adapted from python_ctf_league/farm.py (its `keys`, `check`, `deploy`, `run`
commands and the `--only` / `--group` options; the league commands are gone).
Machines are listed in farm.ini (copy farm.example.ini; farm.ini is git-ignored).

Run it with the repo's venv python. It imports `hexaz`, which the README setup
installs only into .venv:

    .venv/bin/python scripts/farmctl.py keys           # one time: install your SSH key on each host
    .venv/bin/python scripts/farmctl.py check          # reachable? cores, Python, deployed venv
    .venv/bin/python scripts/farmctl.py deploy         # code + venv into <home>/repo/ on each host
    .venv/bin/python scripts/farmctl.py run "command"  # any command on every host (--serial: one by one)
    .venv/bin/python scripts/farmctl.py start <run>    # hub up (started here if needed), then workers
    .venv/bin/python scripts/farmctl.py stop <run> [--force]
    .venv/bin/python scripts/farmctl.py status <run>   # hub /status + one line per worker

`--only name1,name2` or `--group name` picks hosts. `<run>` must equal
farm.ini's `[hub] run`, or the command exits 1 before contacting anything.

Every remote action is a bash script built by a pure function
(`start_script`, `stop_script`, `status_script`, ...) and sent as
`ssh user@host bash -s` with the script on stdin, so the same text runs
locally with `bash -s`. The hub token travels only inside that stdin and is
written to `<home>/<run>/token.txt` (mode 600) by a shell builtin, so it never
appears in a process argv and never goes in the repo. Linux hosts only.
"""

from __future__ import annotations

import argparse
import configparser
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

try:
    from hexaz.config import RUN_NAME_RE
except ImportError:  # R118: started with a python that doesn't have the venv
    print("farmctl: can't import hexaz. Run it with the repo's venv: "
          ".venv/bin/python scripts/farmctl.py ... (see the README setup)", file=sys.stderr)
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "farm.ini"
DEFAULT_HOME = "~/hexaz-farm"
DEFAULT_PORT = 8766
ROLES = ("worker", "trainer", "none")
HOST_NAME_RE = r"[A-Za-z0-9][A-Za-z0-9-]{0,47}"  # worker names are <host>-<i>
DEFAULT_TORCH_INDEX = "https://download.pytorch.org/whl/cpu"
BUNDLE_NAME = "hexaz-farm-bundle.tar.gz"
# What `deploy` copies: the package and what the §2.1 setup needs. Nothing
# else (no runs/, no farm.ini, no tokens).
BUNDLE_ITEMS = ("hexaz", "scripts", "configs", "pyproject.toml", "requirements.txt", "README.md")
SSH_OPTS = ["-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=30",
            "-o", "StrictHostKeyChecking=accept-new"]
HUB_START_TIMEOUT = 30.0  # seconds to wait for a hub this script started
STARTUP_WAIT = 30.0  # longest time `start` waits for new workers to be ready (R117)
STARTUP_POLL = 2.0  # seconds between readiness checks
FORCE_GRACE_TICKS = 50  # stop --force: 50 x 0.2 s = 10 s between TERM and KILL

_print_lock = threading.Lock()


def say(name, text):
    with _print_lock:
        print(f"[{name}] {text}", flush=True)


# ------------------------------------------------------------------ scripts ---
# Pure functions: arguments in, bash text out. Each runs with `bash -s`.


def _sh_path(path) -> str:
    """A shell word for `path`; a leading `~` becomes "$HOME" (expanded remotely)."""
    path = str(path)
    if path == "~":
        return '"$HOME"'
    if path.startswith("~/"):
        return '"$HOME"/' + shlex.quote(path[2:])
    return shlex.quote(path)


def _check_run(run):
    if not isinstance(run, str) or re.fullmatch(RUN_NAME_RE, run) is None:
        raise ValueError(f"run must match {RUN_NAME_RE}, got {run!r}")


# is_worker PID RUN WORKER: true only if PID is a live (non-zombie) process
# whose NUL-separated /proc/<pid>/cmdline holds the consecutive pairs
# (-m hexaz.selfplay), (--run RUN) and (--worker WORKER). A zombie's cmdline
# is empty, and a reused pid belongs to some other command line.
_PRELUDE = r"""
is_worker() {
  local pid=$1 run=$2 worker=$3 i m=0 r=0 w=0
  local -a a=()
  case "$pid" in ''|*[!0-9]*) return 1 ;; esac
  [ -r "/proc/$pid/cmdline" ] || return 1
  mapfile -d '' -t a < "/proc/$pid/cmdline" 2>/dev/null || return 1
  for ((i = 0; i + 1 < ${#a[@]}; i++)); do
    case "${a[i]}" in
      -m) [ "${a[i+1]}" = hexaz.selfplay ] && m=1 ;;
      --run) [ "${a[i+1]}" = "$run" ] && r=1 ;;
      --worker) [ "${a[i+1]}" = "$worker" ] && w=1 ;;
    esac
  done
  [ "$m$r$w" = 111 ]
}
read_pid() { head -c 64 "$1" 2>/dev/null | tr -d '[:space:]'; }
"""


def _header(home, run) -> str:
    _check_run(run)
    return (
        "#!/bin/bash\n"
        + _PRELUDE
        + f"H={_sh_path(home)}\n"
        + f"RUN={shlex.quote(run)}\n"
        + 'RD="$H/$RUN"\n'
    )


def start_script(home, run, hub_url, token, workers, host) -> str:
    """Start `workers` self-play workers `<host>-<i>` for `run` under `<home>`.

    `workers=None` means cores - 1 (at least 1), counted on the host. A worker
    whose worker.pid names a live process of this run/worker is left alone;
    otherwise the stale pid file is removed and the worker is started with
    nohup (output appended to its worker.log). Prints `STARTED <w> <pid>` or
    `ALREADY <w> <pid>` per worker, or `FAILED: ...` and exits 1.

    If `<home>/<run>/STOP` exists and a worker of this run is still alive
    (finishing its game after a `stop`, maybe on old code), STOP is kept,
    nothing starts, each such worker gets a `STOPPING <w> <pid>` line, and the
    script exits 3 (R116).
    """
    if re.fullmatch(HOST_NAME_RE, str(host)) is None:
        raise ValueError(f"host name must match {HOST_NAME_RE}, got {host!r}")
    if workers is not None and (isinstance(workers, bool) or not isinstance(workers, int) or workers < 0):
        raise ValueError(f"workers must be an int >= 0 or None, got {workers!r}")
    if not token or any(c in str(token) for c in "\r\n"):
        raise ValueError("a one-line hub token is required")
    count = str(workers) if workers is not None else (
        '$(( $(nproc) - 1 ))\n[ "$N" -ge 1 ] 2>/dev/null || N=1'
    )
    return _header(home, run) + f"""umask 077
mkdir -p "$RD" || {{ echo "FAILED: cannot create $RD"; exit 1; }}
tmp="$RD/.tmp_token.txt.$$"
if ! {{ printf '%s\\n' {shlex.quote(str(token))} > "$tmp" && chmod 600 "$tmp" && mv -f "$tmp" "$RD/token.txt"; }}; then
  rm -f "$tmp"; echo "FAILED: cannot write $RD/token.txt"; exit 1
fi
if [ -e "$RD/STOP" ]; then
  busy=0
  for pf in "$RD"/*/worker.pid; do
    [ -e "$pf" ] || continue
    WD=${{pf%/worker.pid}}
    W=${{WD##*/}}
    pid=$(read_pid "$pf")
    if [ -n "$pid" ] && is_worker "$pid" "$RUN" "$W"; then
      echo "STOPPING $W $pid"
      busy=1
    fi
  done
  if [ "$busy" = 1 ]; then
    echo "FAILED: workers from the last stop are still finishing their game; STOP kept"
    exit 3
  fi
fi
rm -f "$RD/STOP"
PY="$H/repo/.venv/bin/python"
[ -x "$PY" ] || {{ echo "FAILED: $PY is missing (run: farmctl.py deploy)"; exit 1; }}
N={count}
for ((i = 0; i < N; i++)); do
  W={shlex.quote(str(host))}-$i
  WD="$RD/$W"
  mkdir -p "$WD" || {{ echo "FAILED: cannot create $WD"; exit 1; }}
  pid=$(read_pid "$WD/worker.pid")
  if [ -n "$pid" ] && is_worker "$pid" "$RUN" "$W"; then
    echo "ALREADY $W $pid"
    continue
  fi
  rm -f "$WD/worker.pid"
  nohup "$PY" -m hexaz.selfplay --hub {shlex.quote(str(hub_url))} --run "$RUN" \\
    --token-file "$RD/token.txt" --worker "$W" --home "$H" >> "$WD/worker.log" 2>&1 < /dev/null &
  echo "STARTED $W $!"
done
"""


def stop_script(home, run, force) -> str:
    """Create `<home>/<run>/STOP` (workers finish their game and exit).

    With `force`, also signal each `<home>/<run>/<w>/worker.pid` process, but
    only if its cmdline is this run's worker `<w>` (see `is_worker`): TERM, then
    KILL after 10 s if it's still alive. A pid file naming anything else gets
    `skip <w>: pid <pid> is not this worker` and is removed without a signal.
    Without `force`, prints `RUNNING <w> <pid>` for each worker still alive.
    """
    text = _header(home, run) + """mkdir -p "$RD" && : > "$RD/STOP" || { echo "FAILED: cannot create $RD/STOP"; exit 1; }
echo "STOP-SENT $RD/STOP"
"""
    if not force:
        # Report the workers that are still finishing their game (R116).
        return text + """for pf in "$RD"/*/worker.pid; do
  [ -e "$pf" ] || continue
  WD=${pf%/worker.pid}
  W=${WD##*/}
  pid=$(read_pid "$pf")
  [ -n "$pid" ] && is_worker "$pid" "$RUN" "$W" && echo "RUNNING $W $pid"
done
exit 0
"""
    return text + f"""sent=()
for pf in "$RD"/*/worker.pid; do
  [ -e "$pf" ] || continue
  WD=${{pf%/worker.pid}}
  W=${{WD##*/}}
  pid=$(read_pid "$pf")
  if [ -n "$pid" ] && is_worker "$pid" "$RUN" "$W"; then
    kill -TERM "$pid" 2>/dev/null
    echo "TERM $W $pid"
    sent+=("$pid:$W")
  else
    echo "skip $W: pid $pid is not this worker"
    rm -f "$pf"
  fi
done
left=("${{sent[@]}}")
for ((t = 0; t < {FORCE_GRACE_TICKS} && ${{#left[@]}} > 0; t++)); do
  sleep 0.2
  still=()
  for e in "${{left[@]}}"; do
    is_worker "${{e%%:*}}" "$RUN" "${{e#*:}}" && still+=("$e")
  done
  left=("${{still[@]}}")
done
for e in "${{left[@]}}"; do
  kill -KILL "${{e%%:*}}" 2>/dev/null
  echo "KILL ${{e#*:}} ${{e%%:*}}"
done
for e in "${{sent[@]}}"; do
  pf="$RD/${{e#*:}}/worker.pid"
  [ "$(read_pid "$pf")" = "${{e%%:*}}" ] && rm -f "$pf"
done
exit 0
"""


def status_script(home, run) -> str:
    """One tab-separated line per worker dir of `run`: name, yes/no (alive), last log line."""
    return _header(home, run) + r"""found=0
for WD in "$RD"/*/; do
  [ -d "$WD" ] || continue
  WD=${WD%/}
  W=${WD##*/}
  [ -e "$WD/worker.log" ] || [ -e "$WD/worker.pid" ] || continue
  found=1
  pid=$(read_pid "$WD/worker.pid")
  alive=no
  [ -n "$pid" ] && is_worker "$pid" "$RUN" "$W" && alive=yes
  last=$(tail -n 50 "$WD/worker.log" 2>/dev/null | tr -d '\r' | grep -v '^[[:space:]]*$' | tail -n 1 \
         | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
  printf '%s\t%s\t%s\n' "$W" "$alive" "$last"
done
[ "$found" = 1 ] || echo "NONE $RD"
exit 0
"""


_READY_FN = r"""
ready() {
  local W=$1 pid=$2 state last
  if is_worker "$pid" "$RUN" "$W"; then
    if [ "$(read_pid "$RD/$W/worker.pid")" = "$pid" ]; then state=ready; else state=starting; fi
  else
    state=exited
  fi
  last=$(tail -n 50 "$RD/$W/worker.log" 2>/dev/null | tr -d '\r' | grep -v '^[[:space:]]*$' | tail -n 1 \
         | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
  printf '%s\t%s\t%s\t%s\n' "$W" "$pid" "$state" "$last"
}
"""


def ready_script(home, run, launched) -> str:
    """Readiness of just-launched workers; `launched` = [(worker, pid)] from STARTED lines.

    Prints one tab-separated line per entry: worker, pid, state, last log line.
    The state is `ready` (alive, and worker.pid holds this pid, so it got
    /config and won its lock), `starting` (alive, worker.pid not written yet)
    or `exited` (the launched process is gone). R117.
    """
    lines = []
    for worker, pid in launched:
        if re.fullmatch(HOST_NAME_RE + r"-\d+", str(worker)) is None or not str(pid).isdigit():
            raise ValueError(f"bad launched entry {(worker, pid)!r}")
        lines.append(f"ready {shlex.quote(str(worker))} {int(pid)}\n")
    return _header(home, run) + _READY_FN + "".join(lines) + "exit 0\n"


def parse_ready(output):
    """ready_script output -> {worker: (pid, state, last log line)}."""
    rows = {}
    for line in output.splitlines():
        parts = line.split("\t", 3)
        if len(parts) >= 3 and parts[2] in ("ready", "starting", "exited"):
            rows[parts[0]] = (parts[1], parts[2], parts[3] if len(parts) > 3 else "")
    return rows


def check_script(home) -> str:
    return f"""H={_sh_path(home)}
echo "HOST=$(hostname)"
echo "CORES=$(nproc)"
echo "PY=$(python3 --version 2>&1)"
python3 -c 'import venv, ensurepip' 2>/dev/null && echo VENV=ok || echo VENV=missing
[ -x "$H/repo/.venv/bin/python" ] && echo REPO=deployed || echo REPO=missing
"""


def deploy_script(home, bundle_name, torch_spec, torch_index) -> str:
    """Unpack the bundle (scp'd to ~/<bundle_name>) into <home>/repo and run the §2.1 setup.

    With `torch_index`, torch (`torch_spec`, e.g. torch==2.15.0) is installed
    from that index first (the CPU wheels by default), so pip doesn't pull the
    CUDA build onto a CPU-only box. While any worker under `<home>` is still
    alive it refuses: one `BUSY <run> <w> <pid>` line each, exit 3 (R124).
    """
    torch_line = ""
    if torch_index:
        torch_line = (f".venv/bin/pip install -q {shlex.quote(torch_spec)} "
                      f"--index-url {shlex.quote(torch_index)} || exit 1\n")
    return "#!/bin/bash\n" + _PRELUDE + f"""set -u
H={_sh_path(home)}
B="$HOME"/{shlex.quote(bundle_name)}
busy=0
for pf in "$H"/*/*/worker.pid; do
  [ -e "$pf" ] || continue
  WD=${{pf%/worker.pid}}
  W=${{WD##*/}}
  R=${{WD%/*}}
  R=${{R##*/}}
  pid=$(read_pid "$pf")
  if [ -n "$pid" ] && is_worker "$pid" "$R" "$W"; then
    echo "BUSY $R $W $pid"
    busy=1
  fi
done
if [ "$busy" = 1 ]; then
  rm -f "$B"
  echo "FAILED: workers are still running here; stop them first"
  exit 3
fi
mkdir -p "$H/repo" || exit 1
rm -rf "$H/repo/hexaz" "$H/repo/scripts" "$H/repo/configs"
tar -xzf "$B" -C "$H/repo" || {{ echo "FAILED: unpack"; exit 1; }}
rm -f "$B"
cd "$H/repo" || exit 1
[ -x .venv/bin/python ] || python3 -m venv .venv || {{ echo "FAILED: python3 -m venv"; exit 1; }}
{torch_line}.venv/bin/pip install -q -r requirements.txt || exit 1
.venv/bin/pip install -q -e . || exit 1
.venv/bin/python -c 'import hexaz.selfplay' || exit 1
echo DEPLOYED
"""


# -------------------------------------------------------------------- hosts ---


@dataclass
class Host:
    name: str
    addr: str
    user: str
    os: str
    role: str
    workers: int | None  # None = cores - 1 (counted on the host)
    groups: list
    torch_index: str

    @property
    def target(self):
        return f"{self.user}@{self.addr}"


@dataclass
class Farm:
    url: str
    run: str
    home: str
    token_file: Path
    hosts: list


def _fail(message):
    print(f"farmctl: {message}", file=sys.stderr)
    raise SystemExit(1)


def _parse_host(name, sec) -> Host:
    if re.fullmatch(HOST_NAME_RE, name) is None:
        _fail(f"farm.ini: section name [{name}] must match {HOST_NAME_RE} (worker names are <name>-<i>)")
    addr = sec.get("host", "").strip()
    user = sec.get("user", "").strip()
    if not addr or not user:
        _fail(f"farm.ini: [{name}] needs both host and user")
    os_name = sec.get("os", "linux").strip().lower()
    if os_name != "linux":
        _fail(f"farm.ini: [{name}] os = {os_name}: only Linux hosts are supported (docs/FARM.md)")
    role = sec.get("role", "worker").strip().lower()
    if role not in ROLES:
        _fail(f"farm.ini: [{name}] role must be one of {', '.join(ROLES)}")
    raw = sec.get("workers", "").strip()
    workers = None
    if raw:
        try:
            workers = int(raw)
        except ValueError:
            workers = -1
        if workers < 0:
            _fail(f"farm.ini: [{name}] workers must be an integer >= 0")
    groups = [g.strip().lower() for g in sec.get("group", "").split(",") if g.strip()]
    torch_index = sec.get("torch_index", DEFAULT_TORCH_INDEX).strip()
    return Host(name, addr, user, os_name, role, workers, groups, torch_index)


def load_farm(path=CONFIG) -> Farm:
    path = Path(path)
    if not path.is_file():
        _fail(f"no {path.name} yet: copy farm.example.ini to {path} and fill it in")
    cp = configparser.ConfigParser()
    cp.read(path, encoding="utf-8")
    if not cp.has_section("hub"):
        _fail(f"{path.name} has no [hub] section")
    hub = cp["hub"]
    run = hub.get("run", "").strip()
    if re.fullmatch(RUN_NAME_RE, run) is None:
        _fail(f"{path.name}: [hub] run must match {RUN_NAME_RE}, got {run!r}")
    url = hub.get("url", "").strip().rstrip("/")
    if "://" not in url:
        url = "http://" + url
    host = urlsplit(url).hostname
    if not host or host == "0.0.0.0":
        _fail(f"{path.name}: [hub] url must be an address the workers can reach, got {url!r}")
    home = hub.get("home", "").strip() or DEFAULT_HOME
    token_file = hub.get("token_file", "").strip()
    token_path = Path(token_file).expanduser() if token_file else ROOT / "runs" / run / "token.txt"
    if not token_path.is_absolute():
        token_path = ROOT / token_path
    hosts = [_parse_host(n, cp[n]) for n in cp.sections() if n != "hub"]
    return Farm(url, run, home, token_path, hosts)


def select_hosts(hosts, only=None, group=None):
    if only:
        want = {w.strip().lower() for w in only.split(",") if w.strip()}
        missing = want - {h.name.lower() for h in hosts}
        if missing:
            _fail(f"not in farm.ini: {', '.join(sorted(missing))}")
        hosts = [h for h in hosts if h.name.lower() in want]
    if group:
        g = group.strip().lower()
        hosts = [h for h in hosts if g in h.groups]
        if not hosts:
            _fail(f"no host in farm.ini has group = {group}")
    if not hosts:
        _fail("no hosts selected")
    return hosts


def worker_hosts(hosts):
    """Hosts that run self-play workers: role worker, or role trainer with workers > 0."""
    return [h for h in hosts
            if h.role == "worker" or (h.role == "trainer" and (h.workers or 0) > 0)]


# ---------------------------------------------------------------------- ssh ---


def ssh_script(host, script, timeout=120):
    """Run `script` on `host` as `ssh user@host bash -s` (script on stdin). -> (rc, output)."""
    argv = ["ssh", *SSH_OPTS, "-o", "BatchMode=yes", host.target, "bash", "-s"]
    try:
        proc = subprocess.run(argv, input=script, text=True, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"ssh timed out after {timeout} s"
    except OSError as exc:
        return 127, f"ssh: {exc}"
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def ssh_command(host, command, interactive=False):
    opts = list(SSH_OPTS)
    if interactive:
        return subprocess.call(["ssh", *opts, "-t", host.target, command]), ""
    proc = subprocess.run(["ssh", *opts, "-o", "BatchMode=yes", host.target, command],
                          text=True, capture_output=True, stdin=subprocess.DEVNULL)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def scp_to(host, local, remote_name):
    argv = ["scp", "-q", *SSH_OPTS, "-o", "BatchMode=yes", str(local), f"{host.target}:{remote_name}"]
    return subprocess.call(argv)


def parallel(hosts, fn):
    with ThreadPoolExecutor(max_workers=max(1, len(hosts))) as ex:
        return list(ex.map(fn, hosts))


def parse_status(output):
    """status_script output -> [(worker, alive: bool, last log line)]."""
    rows = []
    for line in output.splitlines():
        parts = line.split("\t", 2)
        if len(parts) >= 2 and parts[1] in ("yes", "no"):
            rows.append((parts[0], parts[1] == "yes", parts[2] if len(parts) > 2 else ""))
    return rows


# ---------------------------------------------------------------------- hub ---


def _hub_status(farm, token, timeout=5.0):
    """The hub's /status dict. Raises HubError (unreachable), HubForbidden, ..."""
    from hexaz.farm import HubClient

    client = HubClient(farm.url, token, Path(tempfile.gettempdir()), timeout=timeout)
    return client.status()


def _read_token(farm):
    try:
        return farm.token_file.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def _probe(farm):
    """-> (token, status) if the hub answers /status for this run, else (token, None)."""
    from hexaz.farm import HubForbidden

    token = _read_token(farm)
    if token is None:
        return None, None
    try:
        status = _hub_status(farm, token)
    except HubForbidden:
        _fail(f"the hub at {farm.url} refused the token in {farm.token_file}")
    except Exception:  # noqa: BLE001 - HubError (unreachable) is the usual one
        return token, None
    if status.get("run") != farm.run:
        _fail(f"the hub at {farm.url} serves run {status.get('run')!r}, not {farm.run!r}")
    return token, status


def ensure_hub(farm):
    """Confirm the hub answers /status; if not, start it here when runs/<run>/ exists.

    Returns (token, status). Exits 1 if the hub can't be confirmed.
    """
    token, status = _probe(farm)
    if status is not None:
        return token, status
    run_dir = ROOT / "runs" / farm.run
    if not (run_dir / "config.toml").is_file():
        _fail(
            f"the hub isn't answering at {farm.url}, and there is no {run_dir}/config.toml "
            "here to start one. Start the hub on the GPU box (docs/FARM.md) or fix [hub] url."
        )
    hub_token = run_dir / "token.txt"
    if farm.token_file.resolve() != hub_token.resolve():
        # R126: a hub started here reads runs/<run>/token.txt, not [hub] token_file.
        try:
            same = hub_token.read_text(encoding="utf-8").strip() == (token or "")
        except OSError:
            same = False
        if not same or not token:
            _fail(
                f"the hub isn't answering at {farm.url}, and [hub] token_file ({farm.token_file}) "
                f"doesn't hold the token in {hub_token} that a hub started here would use. "
                "Start the hub by hand (docs/FARM.md) or fix token_file."
            )
    port = urlsplit(farm.url).port or DEFAULT_PORT
    (run_dir / "logs").mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "logs" / "hub.log"
    pid_path = run_dir / "logs" / "hub.pid"
    print(f"hub: not answering at {farm.url}; starting it here (log: {log_path})", flush=True)
    with open(log_path, "ab") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "hexaz.farm", "hub", str(run_dir), "--port", str(port)],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    pid_path.write_text(f"{proc.pid}\n", encoding="utf-8")  # R125: so the user can stop it
    print(f"hub: pid {proc.pid} (in {pid_path}); stop it with: kill $(cat {pid_path})", flush=True)
    deadline = time.monotonic() + HUB_START_TIMEOUT
    while time.monotonic() < deadline:
        time.sleep(0.5)
        token, status = _probe(farm)
        if status is not None:
            return token, status
    _fail(f"the hub didn't answer at {farm.url} within {HUB_START_TIMEOUT:.0f} s; see {log_path}")


# ----------------------------------------------------------------- commands ---


def cmd_keys(farm, hosts, args):
    """Install your public key on each host (asks each password once)."""
    ssh_dir = Path.home() / ".ssh"
    pub = next((ssh_dir / f"{k}.pub" for k in ("id_ed25519", "id_ecdsa", "id_rsa")
                if (ssh_dir / f"{k}.pub").exists()), None)
    if pub is None:
        print("No SSH key on this computer yet, so let's make one (Enter accepts the defaults).")
        subprocess.call(["ssh-keygen", "-t", "ed25519"])
        pub = ssh_dir / "id_ed25519.pub"
        if not pub.exists():
            _fail("the key wasn't created")
    key = pub.read_text().strip()
    if "'" in key or "\n" in key:
        _fail(f"unexpected characters in {pub}")
    command = ("mkdir -p ~/.ssh && chmod 700 ~/.ssh && touch ~/.ssh/authorized_keys && "
               f"(grep -qxF '{key}' ~/.ssh/authorized_keys || echo '{key}' >> ~/.ssh/authorized_keys) && "
               "chmod 600 ~/.ssh/authorized_keys && echo KEY-OK")
    for h in hosts:  # one at a time, so you can type each password
        rc, _ = ssh_command(h, command)
        if rc == 0:
            say(h.name, "key already works")
            continue
        say(h.name, f"enter the password for {h.target} when asked")
        rc, _ = ssh_command(h, command, interactive=True)
        say(h.name, "key installed" if rc == 0 else f"FAILED (exit {rc})")
    return 0


def cmd_check(farm, hosts, args):
    script = check_script(farm.home)

    def one(h):
        rc, out = ssh_script(h, script, timeout=60)
        info = {}
        for line in out.splitlines():
            k, _, v = line.strip().partition("=")
            if k in ("HOST", "CORES", "PY", "VENV", "REPO"):
                info[k] = v
        return h, rc, info

    failed = 0
    print(f"{'name':<14} {'role':<8} {'hostname':<18} {'cores':>5} {'workers':>7}  {'python':<16} notes")
    for h, rc, info in parallel(hosts, one):
        if rc != 0 or "CORES" not in info:
            failed += 1
            print(f"{h.name:<14} {h.role:<8} UNREACHABLE (ssh exit {rc}). Run `farmctl.py keys` "
                  "or check the address.")
            continue
        notes = []
        if info.get("VENV") == "missing":
            notes.append("needs python3-venv")
        if info.get("REPO") != "deployed":
            notes.append("not deployed yet")
        cores = info.get("CORES", "?")
        if h not in worker_hosts([h]):
            workers = "-"
        elif h.workers is not None:
            workers = str(h.workers)
        else:
            workers = str(max(1, int(cores) - 1)) if cores.isdigit() else "?"
        print(f"{h.name:<14} {h.role:<8} {info.get('HOST', '?')[:18]:<18} {cores:>5} {workers:>7}  "
              f"{info.get('PY', '?').replace('Python ', '')[:16]:<16} {'; '.join(notes)}")
    return 1 if failed else 0


def _torch_spec():
    try:
        for line in (ROOT / "requirements.txt").read_text().splitlines():
            if re.match(r"\s*torch\s*([=<>~!]|$)", line):
                return line.strip()
    except OSError:
        pass
    return "torch"


def make_bundle(out_path):
    def keep(info):
        name = info.name.rsplit("/", 1)[-1]
        if name in ("__pycache__",) or name.startswith(".tmp_") or name.endswith(".pyc"):
            return None
        return info

    with tarfile.open(out_path, "w:gz") as tar:
        for item in BUNDLE_ITEMS:
            if (ROOT / item).exists():
                tar.add(ROOT / item, arcname=item, filter=keep)
    return out_path


def cmd_deploy(farm, hosts, args):
    torch_spec = _torch_spec()
    with tempfile.TemporaryDirectory() as tmp:
        bundle = make_bundle(Path(tmp) / BUNDLE_NAME)

        def one(h):
            if scp_to(h, bundle, BUNDLE_NAME) != 0:
                say(h.name, "copy FAILED")
                return False
            say(h.name, "copied; installing (the first deploy downloads torch, allow several minutes)")
            rc, out = ssh_script(h, deploy_script(farm.home, BUNDLE_NAME, torch_spec, h.torch_index),
                                 timeout=None)
            ok = rc == 0 and "DEPLOYED" in out
            busy = [ln.split() for ln in out.splitlines() if ln.startswith("BUSY ")]
            if busy:
                for parts in busy:
                    say(h.name, "worker {2} (pid {3}) of run {1} is still running".format(
                        *(parts + ["?"] * 4)))
                say(h.name, "NOT deployed: stop the workers first (`stop <run> --force`, or "
                            "`stop <run>` and wait until `status` shows alive no)")
                return False
            say(h.name, f"deployed to {farm.home}/repo" if ok
                else f"FAILED (exit {rc}): {out[-400:]}")
            return ok

        results = parallel(hosts, one)
    return 0 if all(results) else 1


def cmd_run(farm, hosts, args):
    command = " ".join(args.cmd)
    if args.serial:
        for h in hosts:
            say(h.name, "$ " + command)
            ssh_command(h, command, interactive=True)
        return 0

    def one(h):
        rc, out = ssh_command(h, command)
        with _print_lock:
            print(f"----- {h.name} (exit {rc}) -----\n{out}", flush=True)
        return rc

    return 0 if all(rc == 0 for rc in parallel(hosts, one)) else 1


def _status_rows(farm, hosts):
    script = status_script(farm.home, farm.run)
    return dict(zip([h.name for h in hosts],
                    parallel(hosts, lambda h: ssh_script(h, script, timeout=60))))


def cmd_start(farm, hosts, args):
    hosts = worker_hosts(hosts)
    if not hosts:
        _fail("no selected host runs workers (role = worker, or trainer with workers > 0)")
    token, status = ensure_hub(farm)
    print(f"hub: {farm.url} is up (run {status.get('run')}, step {status.get('step')}, "
          f"{status.get('shards')} shards). Workers use this URL.", flush=True)

    def one(h):
        rc, out = ssh_script(h, start_script(farm.home, farm.run, farm.url, token, h.workers, h.name))
        rows = [ln.split() for ln in out.splitlines()]
        started = [(r[1], r[2]) for r in rows if len(r) >= 3 and r[0] == "STARTED"]
        already = [r[1] for r in rows if len(r) >= 2 and r[0] == "ALREADY"]
        stopping = [(r[1], r[2]) for r in rows if len(r) >= 3 and r[0] == "STOPPING"]
        if stopping:  # R116: never clear STOP under a worker that is still shutting down
            for w, pid in stopping:
                say(h.name, f"worker {w} (pid {pid}) is still finishing its game from the last "
                            "stop: it runs the code it started with")
            say(h.name, "nothing started here. Wait until `status` shows alive no for it "
                        "(or run `stop <run> --force`), then start again")
            return False, started
        if rc != 0:
            say(h.name, f"FAILED (exit {rc}): {out[-300:] or 'no answer'}")
            return False, started
        say(h.name, f"started {len(started)}, already running {len(already)}")
        return True, started

    results = dict(zip([h.name for h in hosts], parallel(hosts, one)))
    ok = all(r[0] for r in results.values())
    fresh = {name: r[1] for name, r in results.items() if r[1]}
    if fresh and not _await_ready(farm, [h for h in hosts if h.name in fresh], fresh, args.wait):
        ok = False
    print(f"Watch it with: .venv/bin/python scripts/farmctl.py status {farm.run}", flush=True)
    return 0 if ok else 1


def _await_ready(farm, hosts, fresh, wait):
    """Poll the launched pids until each is ready or exited, at most `wait` s (R117).

    A worker that can't reach /config (or loses its worker.lock) exits 1 at
    once (R114) and is reported with its last log line. A live process that
    hasn't written worker.pid yet is still starting (importing torch on a busy
    box, waiting for /config): that's no failure. A host whose check fails,
    or a launched worker missing from the answer, is reported as unverified.
    Returns False if any worker exited or couldn't be verified.
    """
    pending = {h.name: dict(fresh[h.name]) for h in hosts}  # host -> {worker: pid}
    last_state = {}
    by_name = {h.name: h for h in hosts}
    deadline = time.monotonic() + max(0.0, wait)
    ok = True
    while pending:
        time.sleep(max(0.0, min(STARTUP_POLL, deadline - time.monotonic())))
        final = time.monotonic() >= deadline

        def one(name):
            h = by_name[name]
            return ssh_script(h, ready_script(farm.home, farm.run, sorted(pending[name].items())),
                              timeout=60)

        names = list(pending)
        for name, (rc, out) in zip(names, parallel(names, one)):
            if rc != 0:
                if final:
                    say(name, f"could not verify {len(pending[name])} new worker(s): "
                              f"check FAILED (exit {rc}): {out[-300:] or 'no answer'}")
                    ok = False
                    pending.pop(name)
                continue
            rows = parse_ready(out)
            for w in list(pending[name]):
                state = rows.get(w)
                if state is None:
                    last_state[(name, w)] = "missing"
                    continue
                _pid, kind, last = state
                last_state[(name, w)] = kind
                if kind == "ready":
                    del pending[name][w]
                elif kind == "exited":
                    say(name, f"worker {w} exited at startup: {last or '(empty log)'}")
                    ok = False
                    del pending[name][w]
            if not pending[name]:
                del pending[name]
        if final:
            break
    for name, workers in pending.items():
        for w, pid in sorted(workers.items()):
            if last_state.get((name, w)) == "starting":
                say(name, f"worker {w} (pid {pid}) is still starting after {wait:g} s; "
                          "check `status` in a minute")
            elif last_state.get((name, w)) == "missing":
                say(name, f"worker {w} (pid {pid}): could not verify (no answer for it)")
                ok = False
    return ok


def cmd_stop(farm, hosts, args):
    hosts = worker_hosts(hosts)
    script = stop_script(farm.home, farm.run, args.force)

    def one(h):
        rc, out = ssh_script(h, script, timeout=60)
        if rc != 0:
            say(h.name, f"FAILED (exit {rc}): {out[-300:] or 'no answer'}")
            return False
        running = 0
        for line in out.splitlines():
            if line.startswith(("skip ", "KILL ")):
                say(h.name, line)
            elif line.startswith("RUNNING "):
                running += 1
        if args.force:
            say(h.name, "stopped (forced)")
        elif running:
            say(h.name, f"STOP sent; {running} worker(s) still finishing their game. Before a "
                        "deploy, wait until `status` shows alive no for all of them")
        else:
            say(h.name, "STOP sent; no worker is running")
        return True

    ok = all(parallel(hosts, one)) if hosts else True
    print("(The hub and trainer keep running; see docs/FARM.md to stop them.)", flush=True)
    return 0 if ok else 1


def cmd_status(farm, hosts, args):
    hosts = worker_hosts(hosts)
    token = _read_token(farm)
    if token is None:
        print(f"hub: {farm.url} (no token at {farm.token_file}, so /status can't be asked)")
    else:
        try:
            st = _hub_status(farm, token)
            print(f"hub: {farm.url}  run {st.get('run')}  step {st.get('step')}  "
                  f"games ingested {st.get('games')}  shards {st.get('shards')}")
        except Exception as exc:  # noqa: BLE001 - any failure is "not answering"
            print(f"hub: NOT answering at {farm.url} ({exc})")
    print()
    print(f"{'host':<14} {'worker':<20} {'alive':<5} last log line")
    for name, (rc, out) in _status_rows(farm, hosts).items():
        if rc != 0:
            print(f"{name:<14} {'-':<20} {'?':<5} UNREACHABLE (ssh exit {rc})")
            continue
        rows = parse_status(out)
        if not rows:
            print(f"{name:<14} {'-':<20} {'-':<5} no workers for this run")
        for worker, alive, last in rows:
            print(f"{name:<14} {worker:<20} {'yes' if alive else 'no':<5} {last[:90]}")
    return 0


# --------------------------------------------------------------------- main ---


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--only", help="comma-separated host names from farm.ini")
    common.add_argument("--group", help="every host with this group in farm.ini")
    common.add_argument("--ini", type=Path, default=CONFIG, help="farm config (default: farm.ini)")
    parser = argparse.ArgumentParser(prog="farmctl.py", description="Hex self-play farm launcher")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("keys", parents=[common], help="install your SSH key on each host")
    sub.add_parser("check", parents=[common], help="reachability, cores, Python, deployed venv")
    sub.add_parser("deploy", parents=[common], help="code + venv into <home>/repo on each host")
    run = sub.add_parser("run", parents=[common], help="run a command on every host")
    run.add_argument("--serial", action="store_true", help="one host at a time, interactive")
    run.add_argument("cmd", nargs="+", help="the command")
    start = sub.add_parser("start", parents=[common], help="confirm/start the hub, then the workers")
    start.add_argument("run")
    start.add_argument("--wait", type=float, default=STARTUP_WAIT,
                       help="longest time to wait for new workers to get /config and their lock "
                            f"(default {STARTUP_WAIT:g} s); one still starting then is only reported")
    stop = sub.add_parser("stop", parents=[common], help="STOP the workers (--force: signal them)")
    stop.add_argument("run")
    stop.add_argument("--force", action="store_true")
    status = sub.add_parser("status", parents=[common], help="hub /status + every worker")
    status.add_argument("run")
    return parser


COMMANDS = {"keys": cmd_keys, "check": cmd_check, "deploy": cmd_deploy, "run": cmd_run,
            "start": cmd_start, "stop": cmd_stop, "status": cmd_status}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        farm = load_farm(args.ini)
        if args.command in ("start", "stop", "status") and args.run != farm.run:
            _fail(f"run {args.run!r} is not farm.ini's [hub] run {farm.run!r}")
        if not shutil.which("ssh"):
            _fail("can't find the ssh program")
        hosts = select_hosts(farm.hosts, args.only, args.group)
        return COMMANDS[args.command](farm, hosts, args)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 1


if __name__ == "__main__":
    sys.exit(main())
