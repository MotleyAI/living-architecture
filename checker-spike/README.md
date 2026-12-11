# Linked-checker spike (DEV-2584)

Throwaway: this branch is pushed and never merged. It answers DEV-2584's research items; the plan is
`openspec/changes/dev-2584-living-architecture-trmv-on-a-linked-rust/`, the answers are comments on the issue.

## Setup

- Rust `1.100.0`, pinned by `rust-toolchain.toml`. `maturin` 1.16.0 runs through `uvx`. The local cross builds of
  item 7 also need `rustup target add aarch64-unknown-linux-gnu x86_64-unknown-linux-musl aarch64-unknown-linux-musl`
  (run inside `checker-spike/`, so the pinned toolchain gets them).
- The checkers' sources: `uv run --project python python checker-spike/py/vendor.py` makes a shallow checkout of each
  checker at its pin under `rust/<core>/vendor/` (gitignored) and applies `patches/<core>.patch` (design decision 23).
  No cargo build works without it.
- ty 1.2.0 and Pyrefly 1.5.2 as tools: a scratch venv (`uv venv -p 3.12 tools && uv pip install -p tools/bin/python
  ty==1.2.0 pyrefly==1.5.2`), never a project dependency. `--tools <tools>/bin` below means its `bin` directory.
- SLayer copy: `~/dr-spike/slayer-452a2f57` (DEV-2328's `git archive 452a2f57`, `.venv` symlinked), manifest hash in
  `slayer-manifest.sha256`. Its `living-architecture.yaml` is converted to format 0.14.0 with `la-arch-migrate`
  inside the copy. trmv 0.16.0 is this checkout's `python/.venv/bin/` (the copy's venv puts trmv 0.14.0 on PATH).
  `uv run --project python python checker-spike/py/check_slayer.py` checks all of it. No runner writes to it.
- `uv run` exports `VIRTUAL_ENV` (this checkout's venv), and ty follows it over a project's `.venv`. The runners that
  need a project's own environment clear it.

## Layout

- `rust/contract`: the sidecar protocol (its doc comment) and the loop serving it.
- `rust/ty`, `rust/pyrefly`: one Cargo workspace per candidate, each with a committed `Cargo.lock`: `core` (the
  library; `build.rs` prints and embeds the checker's resolved git revision), `sidecar` (bin `checker-spike-<core>`;
  its `pyproject.toml` builds it as a maturin `bin` wheel) and `module` (the PyO3 abi3-py311 module
  `checker_spike_<core>`, built by maturin). ty's crates come from `astral-sh/ruff` at `dee82f03`, the commit ty
  1.2.0's ruff submodule records; Pyrefly's from `facebook/pyrefly` tag `1.5.2` (`0fab2def`; the repository is now
  `pyrefly-org/pyrefly`). `patches/`: the one patch each core carries.
- `py/`:
  - the bindings: `protocol.py` (the shared client), `sidecar.py` and `pyo3_server.py`;
  - the shim: `checker_spike_hook.py`, `shim_classes.py`, `shim/sitecustomize.py`;
  - the harness: `recorder.py`, `replay.py`, `compare.py`, `sampler.py`, `measure.py`, `runs.py`, `corpus.py`;
  - one runner or more per item (see Results);
  - investigation tools: `trace_case.py CASE A B [--diagnostics]` (one trmv conformance case, by name, under two
    checkers, where their sessions differ), `differential_summary.py REPORT CORE` (a differential report read for one
    core), `PYTHONPATH=tests contract_diff.py CHECKER [--facts]` (from `checker-spike/`: a core's answers on the
    contract fixture beside the tests' expectations);
  - setup checks: `check_slayer.py`, `vendor.py`.
- `fixtures/`: `contract/` (the contract tests' package), `project/` (a trmv checkout for the subprocess tests),
  `dangling/` (the rebuilt dangling-reference fixture, its README), `classes/` and `keywords/` (item 3's adjudicating
  fixtures), `gate/` (item 4's edit cases), `smoke/` (item 7's smoke goldens), `blindspot/` and `lsp/lspclient.py`
  (copied from DEV-2587's research bundle), `fake_sidecar.py`.
- `bump/`: item 8's port of the ty core to ty 0.0.85.
- `tests/`: pytest, outside `python/tests` and outside CI.
- `results/`: the JSON reports, and a Markdown reading for the items that need one.
- `../.github/workflows/checker-spike.yml`: item 7's build workflow, on this branch only.

## The shim

`PYTHONPATH=checker-spike/py/shim:checker-spike/py` plus `CHECKER_SPIKE=ty|pyrefly` runs any trmv command on that core:
`trmv.lang.language_server.LanguageServer` is replaced as the module executes, so every by-name import binds the
sidecar class. `CHECKER_SPIKE_RECORD=FILE` records each session, `CHECKER_SPIKE_MARKER=FILE` logs each
instantiation, and `CHECKER_SPIKE_SIDECAR_TY` (or `_PYREFLY`) runs another build of a core's sidecar wherever the
harness would start its own. `checker_spike_hook.shim_env` builds that environment. `trmv-typecheck` and
`trmv-refactor`'s `baseline` phase still run the repo's basedpyright: the gate stays basedpyright under the shim.

## Running the tests

```bash
source ~/.cargo/env
cd checker-spike && uv run --project ../python pytest -q --slayer=$HOME/dr-spike/slayer-452a2f57 --tools=<tools>/bin
```

The options take `=` (otherwise pytest reads the path as a test path). Without them the three SLayer tests skip. The
core tests build the sidecars (`cargo build --release --locked`) and the PyO3 wheels (`uvx maturin build`) once per
session. Never rebuild a core while a runner uses it: sidecars started after the rebuild use the new binary.

## Results

Every runner below is run from `py/` as `uv run --project ../../python python <runner>`. The ones that read the
SLayer copy take `--slayer` (default: the copy above) and refuse a copy whose manifest hash differs.

| Item | Report | Runner | Reading |
|---|---|---|---|
| 1 | `results/baseline.json`, `results/share.json` | `baseline_run.py`, `share_run.py` | the item 1 comment |
| 1, decision 22 | `results/baseline-ty.json`, `results/baseline-pyrefly.json` | `baseline_run.py --checker C --only slayer-map repo-member` | checkpoint 2 |
| 2 | – | read from the sources and probed | `results/item2-ty.md`, `results/item2-pyrefly.md` |
| 3 | `results/differential-corpus.json`, `results/differential-slayer.json` | `differential_run.py [--part corpus slayer] [--cores ...]` | `results/differential-classes.md` |
| 4 | `results/gate.json`, `results/dangling.json` | `gate_run.py --tools <tools>/bin` (`gate_edit.py` for the SLayer edit alone, `dangling_check.py` for the fixture alone) | `results/gate.md` |
| 5 | `results/config.json` | `config_probe.py --tools <tools>/bin` (builds both PyO3 wheels) | `results/config.md` |
| 6 | `results/binding.json` | `binding_run.py [--transcript FILE]` (without one it records the DEV-1607 map under the ty core first) | `results/binding.md` |
| 7 | `results/build.json`, `results/licences.json` | the workflow, then `build_report.py RUN_ID --local FILE`; `local_build.py --out FILE` for the local Linux builds; `licences.py` | `results/build.md` |
| 8 | `results/bump.json`, `results/differential-ty-0.0.85.json` | `bump/README.md`, then `bump_compare.py` | the item 8 comment |
| 11 | `results/warm.json` | `warm_run.py [--transcript FILE]` (the ty core's `sync` request) | the item 11 comment |
| DEV-2628 | `results/typecheck-memory.json` | `typecheck_memory.py --tools <tools>/bin`: the gate's memory, `trmv-typecheck` against `ty check` | DEV-2628; its wall times ran at load 21 to 27 |

Items 9 and 10 are analysis and research; their answers are the issue comments.
