"""Generate the M12 spike's dev models, fixtures and dev manifest.

For each size N (default 7, 9, 11) this runs exactly
    python -m hexaz.export dev --n N --seed 0 --out web/models/hexN_dev.onnx \
        --fixture web/spike/fixture_N.json
(as a `sys.executable` subprocess), then writes `web/models/manifest.json`
with a single `dev` level per size, last (§2.6).

    python scripts/make_spike_assets.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from hexaz.export import write_manifest

REPO = Path(__file__).resolve().parents[1]
SIZES = (7, 9, 11)
SEED = 0
DEV_SIMS = 64  # placeholder until docs/SPIKE.md fixes max_sims_7


def export_command(n: int, web_dir: Path) -> list[str]:
    return [
        sys.executable, "-m", "hexaz.export", "dev",
        "--n", str(n), "--seed", str(SEED),
        "--out", str(web_dir / "models" / f"hex{n}_dev.onnx"),
        "--fixture", str(web_dir / "spike" / f"fixture_{n}.json"),
    ]


def dev_manifest_sizes(sizes) -> dict:
    return {
        str(n): [{
            "level": "dev",
            "name": "Dev",
            "file": f"hex{n}_dev.onnx",
            "sims": DEV_SIMS,
            "temperature": 0.0,
            "swap_modes": ["off", "on"],
            "eval": {},
        }]
        for n in sizes
    }


def make_assets(web_dir: Path, sizes=SIZES) -> None:
    web_dir = Path(web_dir)
    for n in sizes:
        subprocess.run(export_command(n, web_dir), check=True)
    ort_version = (web_dir / "vendor" / "ort" / "VERSION").read_text(encoding="utf-8").strip()
    write_manifest(web_dir / "models", dev_manifest_sizes(sizes), ort_version)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--web", default=str(REPO / "web"), help="web/ directory")
    parser.add_argument("--sizes", type=int, nargs="+", default=list(SIZES))
    args = parser.parse_args(argv)
    make_assets(Path(args.web), args.sizes)
    print(f"wrote dev models, fixtures and manifest for sizes {args.sizes}")


if __name__ == "__main__":
    main()
