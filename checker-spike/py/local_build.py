"""Item 7, the local Linux builds: per core and target, a clean release build (a new target directory) of the PyO3
wheel, then the sidecar wheel on the same target directory; wall time, wheel size and the compiled file's size,
stripped too. Native x86_64 builds with maturin; the other three Linux targets with `--zig`. Prints one JSON report.

Usage: local_build.py [--targets T ...] [--cores C ...] [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

from corpus import CORES, RUST
from sampler import machine_state

MATURIN = "maturin==1.16.0"
TARGETS = {"manylinux-x86_64": ("x86_64-unknown-linux-gnu", "2_28"),
           "manylinux-aarch64": ("aarch64-unknown-linux-gnu", "2_28"),
           "musllinux-x86_64": ("x86_64-unknown-linux-musl", "musllinux_1_2"),
           "musllinux-aarch64": ("aarch64-unknown-linux-musl", "musllinux_1_2")}


class Args(argparse.Namespace):
    targets: list[str]
    cores: list[str]
    out: Path | None


def _wheel(core: str, crate: str, triple: str, compat: str, target_dir: Path, out: Path) -> dict[str, Any]:
    zig = triple != "x86_64-unknown-linux-gnu"
    command = ["uvx", *(["--with", "ziglang"] if zig else []), MATURIN, "build", "--release", "--locked",
               "--target", triple, "--compatibility", compat, *(["--zig"] if zig else []),
               "-m", str(RUST / core / crate / "Cargo.toml"), "-o", str(out)]
    env = {**os.environ, "CARGO_TARGET_DIR": str(target_dir)}
    started = time.monotonic()
    done = subprocess.run(command, env=env, capture_output=True, text=True, check=False)
    seconds = round(time.monotonic() - started, 1)
    if done.returncode != 0:
        return {"seconds": seconds, "error": done.stderr[-2000:]}
    wheel = max(out.glob("*.whl"), key=lambda p: p.stat().st_mtime)
    with tempfile.TemporaryDirectory() as where, zipfile.ZipFile(wheel) as archive:
        info = max(archive.infolist(), key=lambda i: i.file_size)
        compiled = Path(archive.extract(info, where))
        stripped = compiled.with_suffix(".stripped")
        strip = shutil.which("llvm-strip") or "strip"
        subprocess.run([strip, "-o", str(stripped), str(compiled)], check=False, capture_output=True)
        stripped_mb = round(stripped.stat().st_size / 1e6, 1) if stripped.exists() else None
    return {"seconds": seconds, "wheel": wheel.name, "wheel_mb": round(wheel.stat().st_size / 1e6, 1),
            "compiled": info.filename, "compiled_mb": round(info.file_size / 1e6, 1), "stripped_mb": stripped_mb}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="*", default=list(TARGETS))
    parser.add_argument("--cores", nargs="*", default=list(CORES))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv, namespace=Args())
    report: dict[str, Any] = {"machine": machine_state().model_dump(), "cpus": os.cpu_count(), "builds": {}}
    for core in args.cores:
        for name in args.targets:
            triple, compat = TARGETS[name]
            with tempfile.TemporaryDirectory(prefix=f"local-build-{core}-") as where:
                target_dir, out = Path(where) / "target", Path(where) / "dist"
                module = _wheel(core, "module", triple, compat, target_dir, out)
                sidecar = _wheel(core, "sidecar", triple, compat, target_dir, out)
            report["builds"][f"{core} {name}"] = {"module (clean)": module, "sidecar (after the module)": sidecar}
            print(json.dumps({f"{core} {name}": report["builds"][f"{core} {name}"]}), file=sys.stderr)
    text = json.dumps(report, indent=1)
    if args.out is not None:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
