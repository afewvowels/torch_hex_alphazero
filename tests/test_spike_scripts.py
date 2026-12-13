"""Tests for the M12 spike scripts: scripts/vendor_ort.py (offline, with a
fake npm tarball) and scripts/make_spike_assets.py (in a temp web/ tree)."""

import base64
import hashlib
import importlib.util
import io
import json
import tarfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(f"_m12_{name}", REPO / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


vendor_ort = _load("vendor_ort")
make_spike_assets = _load("make_spike_assets")


def _tarball(files: dict) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _package(version="9.8.7", *, drop=None, name="onnxruntime-web"):
    files = {
        "package/package.json": json.dumps({"name": name, "version": version}).encode(),
        "package/LICENSE": b"MIT",
        "package/dist/ort.wasm.min.mjs": b"export const x = 1;",
        "package/dist/ort-wasm-simd-threaded.mjs": b"glue",
        "package/dist/ort-wasm-simd-threaded.wasm": b"\0asm",
        "package/dist/ort.webgpu.min.mjs": b"not wanted",
        "package/dist/ort-wasm-simd-threaded.jsep.wasm": b"not wanted",
    }
    if drop:
        del files[drop]
    return _tarball(files)


def test_repo_pin_is_consistent():
    version = vendor_ort.read_version()
    assert version and version == version.strip()
    vendor_ort.check_worker_pin(version)
    with pytest.raises(ValueError):
        vendor_ort.check_worker_pin("0.0.0")


def test_extract_copies_only_the_single_thread_wasm_files(tmp_path):
    written = vendor_ort.extract(_package(), "9.8.7", tmp_path)
    out = tmp_path / "vendor" / "ort" / "9.8.7"
    assert sorted(p.name for p in out.iterdir()) == sorted(written) == sorted(
        ["ort.wasm.min.mjs", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm", "LICENSE"]
    )
    assert (out / "ort-wasm-simd-threaded.wasm").read_bytes() == b"\0asm"
    assert (tmp_path / "vendor" / "ort" / "VERSION").read_text() == "9.8.7\n"


@pytest.mark.parametrize("drop", ["package/dist/ort.wasm.min.mjs", "package/dist/ort-wasm-simd-threaded.wasm",
                                  "package/package.json"])
def test_extract_refuses_incomplete_packages(tmp_path, drop):
    with pytest.raises(ValueError):
        vendor_ort.extract(_package(drop=drop), "9.8.7", tmp_path)
    assert not (tmp_path / "vendor" / "ort" / "VERSION").exists()


def test_extract_refuses_the_wrong_package_or_version(tmp_path):
    with pytest.raises(ValueError):
        vendor_ort.extract(_package("9.8.6"), "9.8.7", tmp_path)
    with pytest.raises(ValueError):
        vendor_ort.extract(_package(name="onnxruntime-node"), "9.8.7", tmp_path)


def test_integrity_check():
    data = _package()
    good = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    vendor_ort.check_integrity(data, good)
    with pytest.raises(ValueError):
        vendor_ort.check_integrity(data + b"x", good)
    with pytest.raises(ValueError):
        vendor_ort.check_integrity(data, "sha1-abc")


def test_export_commands_are_exactly_the_spec_cli(tmp_path):
    import sys

    cmd = make_spike_assets.export_command(9, tmp_path)
    assert cmd == [sys.executable, "-m", "hexaz.export", "dev", "--n", "9", "--seed", "0",
                   "--out", str(tmp_path / "models" / "hex9_dev.onnx"),
                   "--fixture", str(tmp_path / "spike" / "fixture_9.json")]


def test_make_assets_writes_models_fixtures_then_a_dev_manifest(tmp_path):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    (tmp_path / "vendor" / "ort").mkdir(parents=True)
    (tmp_path / "vendor" / "ort" / "VERSION").write_text("9.8.7\n")
    make_spike_assets.make_assets(tmp_path, sizes=(4, 5))
    manifest = json.loads((tmp_path / "models" / "manifest.json").read_text())
    assert manifest["ort_version"] == "9.8.7"
    assert sorted(manifest["sizes"]) == ["4", "5"]
    for n in (4, 5):
        (entry,) = manifest["sizes"][str(n)]
        assert entry["level"] == "dev" and entry["file"] == f"hex{n}_dev.onnx" and entry["eval"] == {}
        assert (tmp_path / "models" / entry["file"]).is_file()
        fixture = json.loads((tmp_path / "spike" / f"fixture_{n}.json").read_text())
        assert fixture["model_file"] == entry["file"] and fixture["n"] == n
    assert not [p for p in (tmp_path / "models").iterdir() if p.name.startswith(".tmp_")]
