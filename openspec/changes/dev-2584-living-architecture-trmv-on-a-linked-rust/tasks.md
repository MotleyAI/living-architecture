## 1. Setup (pr-tests)

- [x] 1.1 Scaffold `checker-spike/` (README, `rust-toolchain.toml`, `rust/contract`, `rust/ty`, `rust/pyrefly` workspaces
  with stub library, sidecar and PyO3 crates, `py/`, `fixtures/`, `tests/`, `results/`); verify both workspaces resolve
  their pinned git dependencies (`cargo metadata`) and print the resolved revisions: ty's ruff commit equals the one
  ty 1.2.0's ruff submodule records, Pyrefly's is tag `1.5.2`.
- [x] 1.2 Prepare the SLayer copy `~/dr-spike/slayer-452a2f57`: manifest hash matches DEV-2328's recorded one;
  `la-arch-migrate` run inside the copy; trmv 0.16.0 resolved by absolute path; each of item 3's nine sample targets
  found at its declaration. Verify with a `py/` check script that exits 0.
- [x] 1.3 Copy DEV-2587's blind-spot fixture and LSP client from its research bundle into `checker-spike/fixtures/`;
  verify the fixture's 4 tests pass in its own scratch venv.
- [x] 1.4 Rebuild the dangling-reference fixture (`fixtures/dangling/`, design decision 4); verify it gives basedpyright
  1.40.2 5, Pyrefly 1.5.2 0 / 5 (no config / `--preset default`), ty 1.2.0 4 / 5 (default / `return-type-inference =
  "always"`), or record the adjustment for item 4.

## 2. Harness tests (pr-tests; failing until section 3 builds the harness)

- [x] 2.1 Shim tests: under `CHECKER_SPIKE=<c>`, a subprocess `trmv-refactor` and `trmv-compliance --attr` instantiate the
  shim class (marker file), both through `trmv.lang` and `trmv.lang.language_server`; without it, the real class.
- [x] 2.2 Contract tests per `LanguageServer` method on fixtures, for each core through the sidecar: `open`/`change`
  (repeated opens and changes, version order), `definition`, `diagnostics`, `export` with every `Occurrence` and
  `PositionFacts` field, `followed`; UTF-16 positions, CRLF and lone CR, non-ASCII and astral characters; path and URI
  normalization; `*args`/`**kwargs` declaration spans start at the name.
- [x] 2.3 Error tests: sidecar EOF, crash and malformed answers map to `LanguageServerError` kinds (`start`, `exit`,
  `error`, `other`) with stderr captured.
- [x] 2.4 Recorder and replay tests: a recorded basedpyright session (opens, changes, exports, definitions, diagnostics,
  answers, environment) replays to the same answers through basedpyright; identical-request replay to a core produces
  a field-by-field diff in the agreed schema; probe follow-up requests replay in order.
- [x] 2.5 Cache isolation test: alternating checkers on one input, each in its own `LA_CACHE_DIR`, never serves one
  checker's entry to another (each run's export is computed, as the recorder shows).
- [x] 2.6 Output comparison tests: the comparer splits exit, written files and edits, findings, and checker diagnostics
  into separately normalized fields, drops timing lines, and classes checker-derived text apart.
- [x] 2.7 Binding parity test: the PyO3 module and the sidecar give byte-equal canonical indexes on the fixtures.
- [x] 2.8 Measurement tests: the process-tree sampler reports per-role and total RSS on a synthetic process tree; the
  runners refuse a SLayer copy whose manifest hash differs.

## 3. Harness (pr-implement)

- [x] 3.1 Contract crate and sidecar protocol; shim with the import hook; recorder and replayer; comparer; sampler;
  runners for items 1, 3, 4, 6, 11. Verify section 2's shim, error, recorder, cache, comparer and measurement tests pass
  (the core-specific tests pass with section 5).

## 4. Items 1 and 2, then checkpoint 1 (pr-implement)

- [x] 4.1 Item 1: baseline on trmv 0.16.0 (design decision 16, regimes a and b) for DEV-2328's method rename, the DEV-1607
  map dry run and `Outcome.finding` on this repo; explain the 1.9 s vs 21.9 s `references` disagreement; table of
  removable (`load`, `references`, `literal-probe`; `baseline` only if the gate moves) vs not. Deliverable:
  `results/baseline.json` and the item 1 comment.
- [x] 4.2 Item 2: field-by-field mapping for ty and Pyrefly at the pins (every `Occurrence` and `PositionFacts` field,
  `definition`, one-file `diagnostics`, in-memory texts and the three probes, DEV-2587's ten new facts), each cell an API
  at the pinned revision or what is missing and what it would take, confirmed by a probe where the source does not
  settle it. Deliverable: the item 2 comment.
- [x] 4.3 Checkpoint 1: ask the user for the go/no-go bar, and, for any candidate that cannot answer a contract field at
  all, whether its core is built. Record the answers in this file and design.md before continuing.
  Answers (2026-12-07, design decisions 22 to 24):
  - Bar: no hard thresholds. Report a matrix of actuals per checker against the criteria of decision 22. The six wheel
    targets building (item 7) is the one hard gate.
  - Both cores are built, each on a pinned fork carrying one small patch: ty exposes the exact MRO, Pyrefly lets
    importers see in-memory texts. Pyrefly's keyword declarations are rebuilt in the core from public parts.
  - The hook's one deferred import (`importlib.import_module("shim_classes")` in `exec_module`) stays.

## 5. Item 3, the cores and the differential (pr-implement)

- [x] 5.1 Build each approved core (library, sidecar, PyO3 module); verify section 2's contract and parity tests pass for
  it.
- [x] 5.2 Record basedpyright sessions and command outputs over every Python `trmv-refactor` and `trmv-compliance --attr`
  conformance case (adapter, neutral, paired Python side), the DEV-1607 map and the nine sample renames on the SLayer
  copy; verify a repeated basedpyright replay is stable or record its nondeterminism.
- [x] 5.3 Run both replay modes per core; classify every difference (design decisions 10, 11) with count, example,
  verdict and its adjudicating fixture; lost blind spots counted apart with soundness. Deliverable:
  `results/differential-<candidate>.json` and the item 3 comment. No golden regenerated.

## 6. Items 4 to 7 (pr-implement)

- [x] 6.1 Item 4: gate vs index on different checkers, per candidate, with the rebuilt fixture, ty's 43% gap explained,
  the `__all__` deletion case, and each option's consequences. Deliverable: the item 4 comment.
- [x] 6.2 Item 5: configuration reading per candidate, interpreter execution reported against principle 4, the cache
  fingerprint's inputs. Deliverable: the item 5 comment.
- [x] 6.3 Item 6: PyO3 vs sidecar handover time and memory on the DEV-1607 export, fit with DEV-2332's wheel.
  Deliverable: `results/binding.json` and the item 6 comment.
- [x] 6.4 Item 7: the branch-only workflow `.github/workflows/checker-spike.yml` builds both cores for the six targets,
  loads each wheel where the runner can and runs the contract smoke cases; local Linux builds; clean build time, sizes,
  licence notices, Pyrefly plain `cargo`. Verify a green workflow run on this branch. Deliverable: `results/build.json`
  and the item 7 comment.
- [x] 6.5 Checkpoint 2: ask the user ty or Pyrefly, with items 1 to 7 in view. Record the answer here and in design.md.
  Answer (2026-12-07, design decision 25): ty. Items 8, 10 and 11 run on the ty core. The evidence page:
  https://claude.ai/artifact/1YxSHcNY547jDcLVn97Esh

## 7. Items 8 to 11 and the decisions (pr-implement)

- [x] 7.1 Item 8: pin the chosen core to the release about two months earlier, bump to the pin; hours and every API break.
  Deliverable: the item 8 comment.
- [x] 7.2 Item 9: order against DEV-2327 for both orders. Deliverable: the item 9 comment.
- [x] 7.3 Item 10: the chosen candidate's gaps, cadence and stability statement. Deliverable: the item 10 comment.
- [x] 7.4 Item 11: warm mode on the chosen core (regimes c and d, idle memory, many changed files, file watcher need,
  silent staleness and detection). Deliverable: `results/warm.json` and the item 11 comment.
- [x] 7.5 README: setup, layout, how to reproduce every result. Verify each reproduce command runs.
- [x] 7.6 Checkpoint 3: ask the user the issue's five decisions with the numbers; post them as a decisions comment on
  DEV-2584. Verify the comment exists.
  Answers (2026-12-11, design decision 26): go; ty (checkpoint 2); the gate stays basedpyright; the sidecar; checker
  first, with DEV-2331 reduced to the gate runner plus linking the ty core. The evidence page:
  https://claude.ai/artifact/GhJxBBEsMtS3n54VxMKhdQ
