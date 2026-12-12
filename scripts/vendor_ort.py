"""Vendor the pinned onnxruntime-web release into web/vendor/ort/<VERSION>/ (M12).

Downloads the npm tarball for the version in `web/vendor/ort/VERSION` (or
`--version`), checks it against the registry's sha512 `integrity`, and copies
only the files the single-thread WASM path needs:

    ort.wasm.min.mjs              the WASM-only ES module the worker imports
    ort-wasm-simd-threaded.mjs    the Emscripten glue it loads from wasmPaths
    ort-wasm-simd-threaded.wasm   the WASM binary (also serves numThreads = 1)
    LICENSE

Anything else in the package (WebGPU/JSEP/JSPI builds, CommonJS bundles,
source maps) is left out. Stdlib only; needs network access.

    python scripts/vendor_ort.py            # version from web/vendor/ort/VERSION
    python scripts/vendor_ort.py --tarball onnxruntime-web-1.32.0.tgz   # offline
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import re
import sys
import tarfile
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WEB = REPO / "web"
REGISTRY = "https://registry.npmjs.org/onnxruntime-web"

# package/dist/<name> -> required?
DIST_FILES = {
    "ort.wasm.min.mjs": True,
    "ort-wasm-simd-threaded.mjs": True,
    "ort-wasm-simd-threaded.wasm": True,
}
EXTRA_FILES = {"LICENSE": False}


def read_version(web_dir: Path = WEB) -> str:
    return (web_dir / "vendor" / "ort" / "VERSION").read_text(encoding="utf-8").strip()


def check_integrity(data: bytes, integrity: str) -> None:
    """Verify an npm `sha512-<base64>` integrity string."""
    algo, _, digest = integrity.partition("-")
    if algo != "sha512":
        raise ValueError(f"unsupported integrity algorithm {algo!r}")
    got = base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")
    if got != digest:
        raise ValueError("tarball sha512 does not match the registry integrity")


def extract(tgz: bytes, version: str, web_dir: Path = WEB) -> list[str]:
    """Copy the needed files from an npm tarball into web/vendor/ort/<version>/.

    Checks the package's own version, writes VERSION last, and returns the
    vendored file names.
    """
    out_dir = web_dir / "vendor" / "ort" / version
    wanted = {f"package/dist/{k}": (k, req) for k, req in DIST_FILES.items()}
    wanted.update({f"package/{k}": (k, req) for k, req in EXTRA_FILES.items()})
    found = {}
    with tarfile.open(fileobj=io.BytesIO(tgz), mode="r:gz") as tar:
        for member in tar.getmembers():
            if member.name == "package/package.json":
                pkg = json.load(tar.extractfile(member))
                if pkg.get("name") != "onnxruntime-web" or pkg.get("version") != version:
                    raise ValueError(
                        f"tarball is {pkg.get('name')}@{pkg.get('version')}, expected onnxruntime-web@{version}"
                    )
                found["package.json"] = None
            elif member.name in wanted and member.isfile():
                name, _ = wanted[member.name]
                found[name] = tar.extractfile(member).read()
    if "package.json" not in found:
        raise ValueError("tarball has no package/package.json")
    missing = [name for name, req in {**DIST_FILES, **EXTRA_FILES}.items() if req and name not in found]
    if missing:
        raise ValueError(f"tarball lacks required files: {missing}")
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name in list(DIST_FILES) + list(EXTRA_FILES):
        if name in found:
            (out_dir / name).write_bytes(found[name])
            written.append(name)
    (web_dir / "vendor" / "ort" / "VERSION").write_text(version + "\n", encoding="utf-8")
    return written


def check_worker_pin(version: str, web_dir: Path = WEB) -> None:
    """worker.js must import exactly this version (literal path, §2.6/M12)."""
    text = (web_dir / "worker.js").read_text(encoding="utf-8")
    pinned = set(re.findall(r"\./vendor/ort/([^/'\"]+)/", text))
    if pinned != {version}:
        raise ValueError(f"web/worker.js imports ORT versions {sorted(pinned)}, expected [{version!r}]")


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as resp:  # noqa: S310 (fixed https URL)
        return resp.read()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", help="onnxruntime-web version (default: web/vendor/ort/VERSION)")
    parser.add_argument("--tarball", help="use a local npm tarball instead of downloading")
    args = parser.parse_args(argv)
    version = args.version or read_version()
    if args.tarball:
        tgz = Path(args.tarball).read_bytes()
    else:
        meta = json.loads(fetch(f"{REGISTRY}/{version}"))
        tgz = fetch(meta["dist"]["tarball"])
        check_integrity(tgz, meta["dist"]["integrity"])
    written = extract(tgz, version)
    check_worker_pin(version)
    print(f"vendored onnxruntime-web {version}: {', '.join(written)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
