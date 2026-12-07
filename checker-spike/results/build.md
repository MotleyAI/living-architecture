# Item 7: building and shipping a linked checker

Data: `results/build.json` (`py/build_report.py 47890794690 --local <local-build.json>`: the branch workflow run on
`3af0dd7d`, its wheels, and `py/local_build.py`'s local Linux builds), `results/licences.json` (`py/licences.py`).

## Clean runners (workflow `checker-spike`, run 47890794690)

Each job vendors the pin (`py/vendor.py`), builds the PyO3 wheel, then the sidecar wheel (maturin `bindings = "bin"`)
on the same target directory. Seconds:

| Target (runner) | ty module | ty sidecar | Pyrefly module | Pyrefly sidecar |
|---|---|---|---|---|
| manylinux_2_28 x86_64 (`ubuntu-24.04`, container) | 288 | 33 | 398 | 35 |
| manylinux_2_28 aarch64 (`ubuntu-24.04-arm`, container) | 187 | 25 | 349 | 29 |
| musllinux_1_2 x86_64 (`ubuntu-24.04`, container) | 313 | 268 | 352 | 307 |
| musllinux_1_2 aarch64 (`ubuntu-24.04-arm`, container) | 259 | 229 | 360 | 308 |
| macOS 10.12+ x86_64 (`macos-15-intel`) | 857 | 665 | 1,188 | 660 |
| macOS 11.0+ arm64 (`macos-15`) | 476 | 404 | 551 | 430 |

On musl and macOS the sidecar build does not reuse the module's artifacts and takes nearly as long (not investigated).
Every smoke job passed: each wheel loaded on its own platform (musl in `python:3.12-alpine`),
the module and the sidecar gave the same answers, equal to `fixtures/smoke/<core>.json`.

## Sizes

| | ty | Pyrefly |
|---|---|---|
| Wheel, Linux, spike profile (`debug = "line-tables-only"`) | 46–49 MB | 48–52 MB |
| Compiled file in it | 211–227 MB | 215–228 MB |
| Wheel, macOS (debug info stays out of the binary) | 14.1–14.6 MB | 14.5–14.9 MB |
| Compiled file, Linux x86_64, stripped | 32.3 MB | 29.5 MB |
| Wheel, Linux x86_64, `maturin --strip` | 13.1 MB | 14.1 MB |

For comparison, trmv 0.16.0 installs basedpyright (77 MB) and `nodejs-wheel-binaries` (204 MB) today.

## Local Linux builds (32 cores, `--zig`)

Clean PyO3 wheel 70–75 s (ty) and 80–95 s (Pyrefly) per target; the sidecar after it 3 s on glibc, 77–92 s on musl. A
native build without `--zig` links against the host's glibc 2.39 and fails maturin's `manylinux_2_28` check.

## Dependencies and licences

- Both checkers come from git, not crates.io: ty's crates from `astral-sh/ruff` at `dee82f03` (ty 1.2.0's ruff
  submodule), Pyrefly's from tag `1.5.2`. Each carries one patch (decision 23), so a real build pins a fork's commit.
  Pyrefly's own crates.io dependencies (ruff 0.0.21, `starlark_map`, `gen-lsp-types`) resolve normally.
- Pyrefly builds with plain `cargo` (here through maturin) on stable Rust 1.100.0, on all six targets; nothing of
  Meta's build system is needed.
- Linked crates: ty 206, Pyrefly 334. All permissive; the notices to ship are MIT, Apache-2.0, BSD-2/3-Clause, ISC,
  Zlib, Unicode-3.0 / Unicode-DFS-2016, BSL-1.0, 0BSD (Pyrefly), CC0-1.0, and MPL-2.0 (file-level: `colored`,
  `option-ext`, `version-ranges` in ty, `astral-version-ranges` in Pyrefly). `configparser` (Pyrefly) is MIT or
  LGPL-3.0-or-later; MIT applies.
- Bundled data: ty bundles typeshed (Apache-2.0 and MIT). Pyrefly bundles typeshed with its 204 third-party stub
  packages, plus eight more stub packages (`boto3`, `botocore`, `conans`, `pandas` BSD-3-Clause, `skimage`, `sklearn`,
  `sympy`, `vispy`, the rest MIT).
