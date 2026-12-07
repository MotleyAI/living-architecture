# Item 8: the ty core across a version bump

The core, written at ty 1.2.0 (ruff `dee82f03`), ported to ty 0.0.85 (ruff `19cb9977`, released 2026-10-06, two
months earlier), then bumped back. `core-0.0.85.patch` is the whole difference in the core's sources. The checker
patch `patches/ty.patch` applies unchanged at both pins.

To rebuild the core at 0.0.85, outside this checkout (it replaces the vendored checkout and the lockfile):

1. Copy `rust/ty` (without `vendor` and `target`), `rust/contract` and `rust-toolchain.toml` to a scratch directory.
2. In the copy, fetch ruff at `19cb997763936be5bd7f3f791965366a99b3989b` into `rust/ty/vendor/ruff` and apply
   `patches/ty.patch`.
3. Replace `rust/ty/Cargo.lock` with `vendor/ruff/Cargo.lock`: the spike's lockfile pins the newer salsa, which the
   older ty does not compile against. Cargo adds the spike's own crates to it.
4. Apply `core-0.0.85.patch` and `cargo build --release -p ty-sidecar`.

Then run the differential on that binary, ty only:
`CHECKER_SPIKE_SIDECAR_TY=<copy>/rust/ty/target/release/checker-spike-ty uv run --project ../../python python
differential_run.py --cores ty --out ../results/differential-ty-0.0.85.json` (in `py/`), and compare it with the 1.2.0
reports: `py/bump_compare.py results/differential-ty-0.0.85.json results/differential-corpus.json
results/differential-slayer.json --out results/bump.json`.
