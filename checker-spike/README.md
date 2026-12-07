# Linked-checker spike (DEV-2584)

Throwaway: this branch is pushed and never merged. It answers DEV-2584's research items; the plan is
`openspec/changes/dev-2584-living-architecture-trmv-on-a-linked-rust/`, the answers are comments on the issue.

## Setup

- Rust `1.100.0`, pinned by `rust-toolchain.toml`. `maturin` 1.16.0 runs through `uvx`.
- ty 1.2.0 and Pyrefly 1.5.2 as tools: a scratch venv (`uv venv -p 3.12 tools && uv pip install -p tools/bin/python
  ty==1.2.0 pyrefly==1.5.2`), never a project dependency.
- SLayer copy: `~/dr-spike/slayer-452a2f57` (DEV-2328's `git archive 452a2f57`, `.venv` symlinked), manifest hash in
  `slayer-manifest.sha256`. Its `living-architecture.yaml` is converted to format 0.14.0 with `la-arch-migrate`
  inside the copy. trmv 0.16.0 is this checkout's `python/.venv/bin/` (the copy's venv puts trmv 0.14.0 on PATH).
  `uv run --project python python checker-spike/py/check_slayer.py` checks all of it.

## Layout

- `rust/contract`: the sidecar protocol (its doc comment) and the loop serving it.
- `rust/ty`, `rust/pyrefly`: one Cargo workspace per candidate, each with a committed `Cargo.lock`: `core` (the
  library; `build.rs` prints and embeds the checker's resolved git revision), `sidecar` (bin `checker-spike-<core>`)
  and `module` (the PyO3 abi3-py311 module `checker_spike_<core>`, built by maturin). ty's crates come from
  `astral-sh/ruff` at `dee82f03`, the commit ty 1.2.0's ruff submodule records; Pyrefly's from `facebook/pyrefly`
  tag `1.5.2` (`0fab2def`; the repository is now `pyrefly-org/pyrefly`).
- `py/`: `sidecar.py` and `pyo3_server.py` (`LanguageServer`'s interface over each binding), `checker_spike_hook.py`
  and `shim/sitecustomize.py` (the shim), `recorder.py` and `replay.py`, `compare.py`, `sampler.py`, `runs.py`, the
  item runners (`baseline_run.py`, `differential_run.py`, `gate_run.py`, `binding_run.py`, `warm_run.py`) and the
  setup checks (`check_slayer.py`, `dangling_check.py`).
- `fixtures/`: `contract/` (the contract tests' package), `project/` (a trmv checkout for the subprocess tests),
  `dangling/` (the rebuilt dangling-reference fixture, its README), `blindspot/` and `lsp/lspclient.py` (copied
  from DEV-2587's research bundle), `fake_sidecar.py`.
- `tests/`: pytest, outside `python/tests` and outside CI.
- `results/`: the JSON reports.

## The shim

`PYTHONPATH=checker-spike/py/shim` plus `CHECKER_SPIKE=ty|pyrefly` runs any trmv command on that core:
`trmv.lang.language_server.LanguageServer` is replaced as the module executes, so every by-name import binds the
sidecar class. `CHECKER_SPIKE_RECORD=FILE` records each session, `CHECKER_SPIKE_MARKER=FILE` logs each
instantiation. `checker_spike_hook.shim_env` builds that environment. `trmv-typecheck` and `trmv-refactor`'s
`baseline` phase still run the repo's basedpyright: the gate stays basedpyright under the shim.

## Running the tests

```bash
source ~/.cargo/env
cd checker-spike && uv run --project ../python pytest -q
```

The core tests build the sidecars (`cargo build --release --locked`) and the PyO3 wheels (`uvx maturin build`)
once per session.

## Results

- `results/dangling.json` (`uv run --project ../python python py/dangling_check.py --tools <tools>/bin`): basedpyright
  1.40.2 reports 5 of the 6 references, Pyrefly 1.5.2 0 with no checker config and 5 with `--preset default`,
  ty 1.2.0 4 by default and 5 with `analysis.return-type-inference = "always"`, as DEV-2327 recorded. Pyrefly reads
  `[tool.basedpyright]` when it has no config of its own and then runs preset `default`, so "no config" means a
  `pyproject.toml` with no checker section.
- `results/gate.json` (`uv run --project ../python python py/gate_run.py --tools <tools>/bin`, run in `py/`): item 4,
  read in `results/gate.md`.
- `results/config.json` (`uv run --project ../python python py/config_probe.py --tools <tools>/bin`, run in `py/`):
  item 5, read in `results/config.md`. It builds both PyO3 wheels.
- `results/binding.json` (`uv run --project ../python python py/binding_run.py [--transcript FILE]`, run in `py/`):
  item 6, read in `results/binding.md`. Without `--transcript` it records the DEV-1607 map under the ty core first.
- `results/build.json`: item 7, read in `results/build.md`. The branch workflow `.github/workflows/checker-spike.yml`
  builds both cores' wheels for the six targets and runs `py/smoke.py` on each; `py/local_build.py --out FILE`
  builds the four Linux targets here (`--zig`; needs the rustup targets), and `py/build_report.py RUN_ID --local FILE`
  joins the two. `results/licences.json` (`py/licences.py`): the linked crates by licence.
- `results/baseline-ty.json`, `results/baseline-pyrefly.json` (`py/baseline_run.py --checker C --only slayer-map
  repo-member`): item 1's runs with the index from each core (decision 22's matrix).
- `results/bump.json`, `results/differential-ty-0.0.85.json`: item 8, the ty core at ty 0.0.85 against 1.2.0; the
  steps are in `bump/README.md`. `CHECKER_SPIKE_SIDECAR_TY` (or `_PYREFLY`) runs another build of a core's sidecar
  everywhere the harness would start its own; `differential_run.py --cores ty` skips the other core.
- `results/warm.json` (`uv run --project ../python python py/warm_run.py [--transcript FILE]`, run in `py/`): item 11
  on the ty core, which takes `sync` (files changed on disk) for it.
