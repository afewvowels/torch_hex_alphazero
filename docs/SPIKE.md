# Browser spike (M12)

The spike checks that the real path works in a browser: a module Web Worker
runs onnxruntime-web on single-thread WASM and uses it in MCTS. It also
measures cold load and whole-move times against the budgets (cold load < 5 s
on a phone, AI move < 2 s).

> **Status: the code is built, but nothing is measured yet.** Nothing on this
> page has run in a browser yet. The automated M12 session had no network
> access, so it could not download onnxruntime-web. It also couldn't run
> `python -m hexaz.export`, so it could not generate the dev models. It had
> no browser or phone either. Every table below is waiting for the hand
> measurements. `max_sims_7` at the end stays `TBD` until the phone numbers
> are in. M20's level script must refuse `TBD`.

## Pinned onnxruntime-web

- Version: **1.32.0** (`web/vendor/ort/VERSION`). This is the same release
  line as the Python `onnxruntime==1.32.0` that made the parity fixtures.
- Vendored files (`web/vendor/ort/1.32.0/`), only those the single-thread WASM
  path needs:
  - `ort.wasm.min.mjs` (the WASM-only ES module that `web/worker.js` imports)
  - `ort-wasm-simd-threaded.mjs` (Emscripten glue, loaded from `wasmPaths`)
  - `ort-wasm-simd-threaded.wasm` (one binary that also serves
    `numThreads = 1`, so no SharedArrayBuffer or COOP/COEP headers are needed)
  - `LICENSE`
- `scripts/vendor_ort.py` fetches them. It downloads the npm tarball for
  `VERSION`, checks the registry's sha512 `integrity`, checks the package's
  own name and version, and copies only those files. It refuses a package
  that lacks any of them. It also checks that `web/worker.js` imports exactly
  that version.

## Setup (once, with network access)

```sh
.venv/bin/python scripts/vendor_ort.py          # web/vendor/ort/1.32.0/
.venv/bin/python scripts/make_spike_assets.py   # web/models/hex{7,9,11}_dev.onnx,
                                                # web/spike/fixture_{7,9,11}.json,
                                                # web/models/manifest.json (one "dev" level per size)
```

For each size, `make_spike_assets.py` runs exactly the SPEC command
`python -m hexaz.export dev --n N --seed 0 --out web/models/hexN_dev.onnx --fixture web/spike/fixture_N.json`.
It then writes the manifest last.

If `vendor_ort.py` reports a missing file, the package layout changed in
1.32.0. Open the tarball, find the WASM-only ESM entry and the plain (non-JSEP,
non-JSPI) wasm binary, and update `DIST_FILES` and the import path in
`web/worker.js` to match.

## Running the spike

Serve `web/` from a subpath so that relative URLs are checked:

```sh
cd <repo> && python3 -m http.server 8000     # then open http://<host>:8000/web/spike/
```

To reach it from a phone on the LAN, use `--bind 0.0.0.0` and the laptop's IP.
A module worker needs a secure context or `localhost` in some browsers. If
the phone refuses it over plain http, use the Vercel preview deploy (the repo
is deployed as is, and `web/spike/` is under it) or an https tunnel.

On the page:
- **Cold load**: starts a fresh Worker, then the ORT module, the WASM and the
  session for `../models/hex<N>_dev.onnx`. This file is loaded directly, never
  through the manifest. The time shown is from `new Worker` to `loaded`.
- **Move on empty board** / **Move in mid-game position**: one whole AI move
  at the chosen visit count, timed from `postMessage` to `result` (search and
  move choice, temperature 0). The mid-game position is the fixture's
  `black_mid` (6 moves, Black to move). If the chosen move were illegal, the
  row would be flagged `ILLEGAL`.
- **Benchmark this size**: a cold load, then both moves at 64, 200 and 400 visits.
- **Compare**: loads `fixture_<N>.json` and sends one `infer` per case. It
  compares every raw logit and the value within 1e-4 and shows PASS or FAIL
  with the max difference for each case. It also fails if the fixture's
  `model_file` is not the loaded file.
- The text box collects markdown rows (device = user agent) to paste below.

## Expected cost (arithmetic, not a measurement)

The default net (6 residual blocks, 64 channels) has 12 trunk convolutions of
64→64 3x3. Per forward pass at batch 1 that comes to about 21.8 M MACs on
7x7, 35.8 M on 9x9 and 53.5 M on 11x11. The search makes one evaluation per
visit plus the root, so a move costs about (visits + 1) forward passes. This
only says how the times should scale with size (about 1 : 1.6 : 2.5); the
real figures must come from the tables.

## Acceptance checks

| Check | Laptop | Phone |
|---|---|---|
| Legal move through the real Worker + WASM path | TBD | TBD |
| Compare 7x7, all 5 cases (incl. `white_swap_turn`, `after_swap`) | TBD | TBD |
| Compare 9x9 | TBD | n/a |
| Compare 11x11 | TBD | n/a |

Devices: laptop = TBD (browser, CPU); phone = TBD (model, browser).

### Timings (ms)

| device | size | what | visits | ms | move |
|---|---|---|---|---|---|
| laptop | 7x7 | cold load | | TBD | |
| laptop | 7x7 | move (empty) | 64 / 200 / 400 | TBD | |
| laptop | 7x7 | move (mid) | 64 / 200 / 400 | TBD | |
| laptop | 9x9 | … | | TBD | |
| laptop | 11x11 | … | | TBD | |
| phone | 7x7 | cold load | | TBD | |
| phone | 7x7 | move (empty / mid) | 64 / 200 / 400 | TBD | |
| phone | 9x9 | … | | TBD | |
| phone | 11x11 | … | | TBD | |

If 7x7 misses the phone budget even at 64 visits, also measure 32 and 16
(both are in the visits picker). If 16 still misses, time a smaller net
(`blocks 4, channels 48`), record it here, and mark M12 BLOCKED in STATUS.md
for the user's decision (SPEC M12).

## Recommendation

TBD once the tables are filled in:
- shipped visit count per level for 7x7 (every level must be `<= max_sims_7`);
- whether 9x9 and 11x11 would fit the budget later (Q3's feasibility question).

max_sims_7 = TBD
