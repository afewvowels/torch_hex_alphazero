# Running the self-play farm

One GPU box runs the **hub** (HTTP, `python -m hexaz.farm hub`) and the **trainer**
(`python -m hexaz.train`). The mini PCs run CPU **self-play workers**
(`python -m hexaz.selfplay --hub ...`), which fetch checkpoints from the hub and push
shards to it. `scripts/farmctl.py` starts, stops and watches the workers over SSH.

**Linux only.** python_ctf_league's farm script also drove Windows hosts through
PowerShell. That code didn't carry over unchanged (the workers depend on bash, `nohup`,
`/proc/<pid>/cmdline` and `flock`), so it was dropped. A host with `os = windows` is
refused.

## Layout

On the GPU box, in the repo checkout:

```
runs/<run>/            the run (config.toml, ckpt/, games/, latest.json, ...)
runs/<run>/token.txt   the hub token, mode 600; written by the hub on its first start
runs/<run>/logs/hub.log  the hub's output when farmctl started it
```

On every worker host (`<home>` = `[hub] home`, default `~/hexaz-farm`):

```
<home>/repo/                    deployed code + .venv (farmctl deploy)
<home>/<run>/token.txt          the hub token, mode 600 (written by farmctl start)
<home>/<run>/STOP               present = this host's workers for <run> finish their game and exit
<home>/<run>/<host>-<i>/        one dir per worker: outbox/, cache/ckpt/, worker.lock,
                                worker.pid, worker.log
```

The token never goes in the repo and never appears in a process's argv. farmctl reads it
from `runs/<run>/token.txt` (or `[hub] token_file`) and sends it inside the script it
pipes to `ssh ... bash -s`.

## One-time setup

Every command below runs in the repo checkout on the GPU box. Run farmctl with the venv's
python: `.venv/bin/python scripts/farmctl.py ...`. The README setup installs `hexaz`
only into `.venv`, and farmctl imports it, so a bare `python`/`python3` fails with
"can't import hexaz".

1. On the GPU box, do the setup in the README (`python3 -m venv .venv && ...`).
2. `cp farm.example.ini farm.ini` and fill it in:
   - `[hub] url`: the GPU box's **LAN** address and the hub port (default 8766), e.g.
     `http://192.168.1.10:8766`. The workers use exactly this URL. `0.0.0.0` is refused,
     and `127.0.0.1` only works for workers on the GPU box itself.
   - `[hub] run`: the run name (`runs/<run>/`).
   - One section per machine: `host`, `user`, `os = linux`, and `role` (`worker`,
     `trainer` or `none`). Also optional `workers` (default: cores - 1, at least 1),
     `group` and `torch_index`.
3. `.venv/bin/python scripts/farmctl.py keys` installs your SSH key on each host (it asks
   each password once).
4. `.venv/bin/python scripts/farmctl.py check` shows reachability, cores, Python, the
   worker count that will be used, and whether the code is deployed.
5. `.venv/bin/python scripts/farmctl.py deploy` copies `hexaz/`, `scripts/`, `configs/`,
   `pyproject.toml`, `requirements.txt` and `README.md` to `<home>/repo/` and runs the
   §2.1 setup there. torch comes from the CPU wheel index unless the host sets
   `torch_index` (empty = plain PyPI). The first deploy downloads torch, so allow a few
   minutes. Hosts need `python3-venv`. `deploy` refuses a host where a worker of any run
   is still alive (it prints `worker <w> (pid <pid>) of run <run> is still running`), so
   it never replaces code under a running worker.

`--only mini1,mini2` or `--group shelf` limits any command to some hosts.

## Starting a run

On the GPU box, in the repo checkout. The trainer and the hub run in the foreground until
stopped, so give each its own terminal (or a `tmux` window, or run it under `nohup ... &`).
Run the farmctl command in a third terminal.

```
# Terminal 1: create the run (once) and start the trainer. It publishes step 0 before training.
.venv/bin/python -m hexaz.train runs/hex7_short --init configs/hex7_short.toml --device cuda
#    (later starts: .venv/bin/python -m hexaz.train runs/hex7_short --device cuda)

# Terminal 2: start the hub (or skip this and let `farmctl start` start it in the
# background). It prints its URL and creates token.txt.
.venv/bin/python -m hexaz.farm hub runs/hex7_short --port 8766

# Terminal 3: start the workers.
.venv/bin/python scripts/farmctl.py start hex7_short
```

`farmctl start <run>`:
1. refuses a `<run>` other than `[hub] run` (exit 1, no host contacted);
2. asks the hub for `/status` with the token. If the hub doesn't answer and
   `runs/<run>/config.toml` exists here, it starts the hub in the background
   (`runs/<run>/logs/hub.log`, pid in `runs/<run>/logs/hub.pid`) and waits up to 30 s.
   It does this only if the token farmctl uses is the one in `runs/<run>/token.txt` (the
   file that hub reads), so a custom `[hub] token_file` with another token means you
   start the hub by hand. If the hub still doesn't answer, it exits 1 **before any worker
   starts**. It also exits 1 if the hub rejects the token or serves another run;
3. on each worker host, writes `<home>/<run>/token.txt`, removes that run's `STOP`, and
   starts each worker `<host>-<i>` that isn't already running. A `worker.pid` is only
   advisory: it counts only if that pid is alive and its command line is this run's
   worker. If `STOP` is there and a worker from the last `stop` is **still finishing its
   game** (so it still runs the code it started with), that host keeps `STOP`, starts
   nothing, and reports `worker <w> (pid <pid>) is still finishing its game from the last
   stop`. `start` then exits 1. Wait until `status` shows `alive no` (or use
   `stop --force`), then run `start` again;
4. follows each newly started worker by the pid it was launched with, for up to `--wait`
   seconds (default 30). A worker is **ready** once it has written its `worker.pid`, which
   it does after `/config` answered and it won its `worker.lock`. A worker whose process
   has gone is reported as `worker <w> exited at startup: <last log line>`. Typical causes
   are an unreachable hub or bad token (the worker exits 1 if `/config` fails, with no
   retry) or a second copy (each worker dir is guarded by an `flock` on `worker.lock`). A
   worker that is still alive but not ready yet (on a busy mini PC, importing torch takes a
   while) is reported as "still starting", which isn't an error. A host or worker that
   couldn't be checked is reported as "could not verify". `start` exits 1 if any worker
   exited or couldn't be verified.

Running `start` again is safe. Live workers are left alone, and only missing or dead ones
are started.

## Watching

```
.venv/bin/python scripts/farmctl.py status hex7_short
```

This prints the hub's `/status` (step, games ingested, shards on disk), then one line per
worker: host, worker, alive yes/no, and the last line of its `worker.log`. The trainer's
progress is in `runs/<run>/train_log.csv`.

## Stopping

```
.venv/bin/python scripts/farmctl.py stop hex7_short          # STOP file: each worker finishes its game, pushes, exits
.venv/bin/python scripts/farmctl.py stop hex7_short --force  # also TERM, wait up to 10 s, then KILL
```

Plain `stop` returns at once and tells you how many workers per host are still finishing
their game. They are gone once `status` shows `alive no` for every worker. `stop --force`
returns only after every worker has exited.

`--force` signals only a process whose `/proc/<pid>/cmdline` holds `-m hexaz.selfplay`,
`--run <run>` and `--worker <w>`. For any other pid in a `worker.pid` (an unrelated process
that reused the pid, or a dead one), it prints `skip <w>: pid <pid> is not this worker` and
deletes the stale file. Stopping one run never touches another run's workers.

The hub and trainer keep running after `stop`. To stop them:
- trainer: `touch runs/<run>/STOP`. It saves a checkpoint and exits. Remove `STOP`
  before restarting it.
- hub: Ctrl-C in its terminal. If farmctl started it: `kill $(cat runs/<run>/logs/hub.pid)`.

## Code updates

The old workers must be gone before `deploy`. Otherwise they would keep playing with the
old code:

```
.venv/bin/python scripts/farmctl.py stop <run> --force   # returns once every worker has exited
.venv/bin/python scripts/farmctl.py deploy
.venv/bin/python scripts/farmctl.py start <run>
```

To let each worker finish its current game, use plain `stop <run>` and repeat
`status <run>` until every worker shows `alive no`, then `deploy`. Both `deploy` and
`start` refuse a host where an old worker is still alive, so you can't skip this step by
mistake.

## Resuming after a crash

Everything is designed to be restarted:
- **Trainer:** start it again without `--init`. It resumes from `latest.json` (the
  commit point), drops uncommitted checkpoints and rebuilds the replay buffer from the
  committed ledger, so no shard is ingested twice.
- **Hub:** start it again (or run `farmctl start <run>`, which restarts it if
  `/status` doesn't answer). It reuses `runs/<run>/token.txt`, so the workers' tokens still
  match.
- **Workers:** while the hub is down, running workers keep retrying with backoff, and the
  shards they made wait in `outbox/`. After a host reboot or a killed worker, run
  `farmctl start <run>`: stale `worker.pid` files are ignored, the kernel already released
  the dead worker's `flock`, and the new worker pushes whatever is left in its `outbox/`
  first. A shard the hub already has with the same bytes counts as a duplicate, and one
  with different bytes is moved to `outbox/rejected/`.
- **GPU box reboot:** start the trainer, then `farmctl start <run>` (which starts the hub).
