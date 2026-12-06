## Why

DEV-2584 asks whether trmv's Python twin should get its Python semantics from a Rust type checker (ty or Pyrefly)
linked into a Rust core, instead of the bundled basedpyright Node process, while trmv's own Python code stays as it is.
The reasons are speed and memory, and dropping Node, the two preloads and the pinned basedpyright from the Python
package. Before anything is built for real, this spike answers the issue's eleven research items with measurements and
ends with the decisions the user makes from them: go or no-go, ty or Pyrefly, the gate, PyO3 module or sidecar, and
the order against DEV-2327 (with the change to DEV-2331).

## What Changes

- A throwaway `checker-spike/` directory on this branch, pushed, never merged and with no PR: two Cargo workspaces
  (one minimal core per candidate, each with a sidecar binary and a PyO3 module over one library) and a shared
  contract crate; a `sitecustomize` shim that runs the unchanged Python code on a core; a session recorder and
  replayer; the measurement and differential runners; fixtures; harness tests outside CI; JSON results.
- A workflow that runs only on this branch (`.github/workflows/checker-spike.yml`, push to this branch touching
  `checker-spike/**`), building both cores for the six wheel targets on clean GitHub runners (item 7).
- One comment per research item on DEV-2584, then a decisions comment, with the user's decisions taken at three
  checkpoints.
- Nothing under `python/`, `node/`, `shared/`, `conformance/`, `plugin/`, `architecture/` or the existing workflows
  changes. No golden is regenerated. No command's behaviour changes, so this change has no spec delta
  (`skip_specs: true`).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None.

## Impact

- New, unmerged: `checker-spike/` and `.github/workflows/checker-spike.yml` on this branch only.
- Developer machine: the Rust toolchain pinned by `checker-spike/rust-toolchain.toml`; `maturin` and zig through
  `uvx`; ty 1.2.0, Pyrefly 1.5.2 and DEV-2587's tools in scratch environments only, never in a project's dependencies.
- The SLayer copy `~/dr-spike/slayer-452a2f57` (outside both repos): its `living-architecture.yaml` is converted in the
  copy. The SLayer repo is never written.
- GitHub Actions minutes on the public repo for the branch-only workflow.
- Tracker: research comments and a decisions comment on DEV-2584. Rewriting DEV-2327, DEV-2331 and DEV-2586 is
  DEV-2586's planning step, not this change.
