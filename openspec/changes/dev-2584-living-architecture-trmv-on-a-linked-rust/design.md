## Context

See proposal.md for why. The contract a core must answer is `python/trmv/src/trmv/lang/language_server.py`
(`LanguageServer`: `open`, `change`, `definition`, `diagnostics`, `export`; `ExportRequest` in, `OccurrenceIndex` out:
`Occurrence` with span, kind, declarations, bindings, receiver; `PositionFacts` with definition, type_definition,
verdict, access, ancestors, members, signature, callee; `followed` facts) as `lang/pyright_export.cjs` computes it
inside basedpyright. The probes that change files in memory and ask again are in `refactor/literal_rename.py` and
`refactor/keyword_links.py`. `LanguageServer` is reached through `trmv.lang`'s re-export (`occurrence_index.py`,
`literal_rename.py` import it by name). `trmv-typecheck` and `trmv-refactor`'s `baseline` phase do not go through
`LanguageServer`: they run the repo's configured basedpyright with the patch preload. The occurrence-index cache
(`refactor/index_cache.py`) keys entries by the request and in-memory texts and fingerprints basedpyright's version and
the preloads, not the checker behind `LanguageServer`.

DEV-2587 (done) supplies the facts the new surface needs (its item 6 comment), measurements of ty 1.2.0, Pyrefly 1.5.2
and basedpyright 1.40.2 as plain language servers, and a research bundle (an LSP client, a blind-spot fixture, scale
scripts). DEV-2328's `spike/` (branch `egor/dev-2328-living-architecture-rust-dr-step-1-spike`) is the precedent for
layout, measurement protocol and manifest checks.

Architecture: no model element, arrow or spec mapping changes. `system.arc42.md` principle 4 (tools never import or
execute target-repo code, except a configured command) applies to the cores: they parse and never import or execute
target code, and item 5 reports any interpreter execution a candidate performs against it and against today's
isolation. Principle 1 (twins) is not touched because nothing merges; item 9 analyses what a Python-only checker
change means for paired cases. Principles 2, 3 and 5 are not touched. `la-arch-check` stays green with
`checker-spike/` present.

## Goals / Non-Goals

**Goals:**

- Every research item of DEV-2584 answered in its own comment, meeting the item's done criterion, with the numbers
  reproducible from `checker-spike/` and `checker-spike/results/`.
- The user's decisions taken at three checkpoints, with the numbers in view.

**Non-Goals:**

- Porting trmv's own Python code (DEV-2327); any npm or TypeScript work; designing DEV-2587's commands.
- Any change under `python/`, `node/`, `shared/`, `conformance/`, `plugin/`, `architecture/` or the existing
  workflows; regenerating any golden.
- Editing DEV-2327, DEV-2331 or DEV-2586 (DEV-2586's planning step does that).
- Merging anything; archiving this change.

## Decisions

1. **Where the spike lives: `checker-spike/` on this branch, pushed, no PR, never merged or archived; the `/la:pr`
   flow ends after `pr-implement`; `skip_specs: true`.** Weighed: reusing DEV-2328's `spike/` on a branch from its
   branch (its ruff 0.0.22 pins and the candidates' ruff revisions would conflict in one workspace); a PR merging a
   results document (duplicates the issue comments). (default; DEV-2586's planning names this branch's spike as an
   input)
2. **Item 3 builds the minimal core on both candidates and runs the differential on both; the candidate is chosen
   after.** A candidate that item 2 shows cannot answer a contract field at all (no API, and building one means
   patching the checker) goes to the user, with the evidence, before its core is built. Items 8, 10 and 11 run on the
   chosen candidate only. Weighed: one core for the candidate item 2's mapping favours (the choice would rest on
   reading APIs, not on measured resolution). (user)
3. **Item 7 builds all six wheel targets on clean GitHub runners through a branch-only workflow**, labelling runner
   numbers as such; on each target it loads the wheel and runs a small set of contract cases against it. The four
   Linux targets are also built locally. Weighed: local Linux-only builds as in DEV-2328 (macOS unmeasured, warm
   local build time is not what release CI sees). (default, delegated by user)
4. **The dangling-reference fixture is rebuilt** to the recorded shape: a rename leaving 6 references, 5 visible to
   a checker and 1 not (a `getattr` string), one of the 5 reaching the renamed member through an unannotated
   function's inferred return. It is checked against DEV-2327's recorded counts (basedpyright 5; Pyrefly 0 without
   config, 5 with `--preset default`; ty 4 by default, 5 with `return-type-inference = "always"`) on basedpyright
   1.40.2, Pyrefly 1.5.2 and ty 1.2.0; any adjustment is stated in item 4's comment, and the fixture is labelled a
   reconstruction. The original could not be found (DEV-2327 has no attachment; not in DEV-2587's bundle, the session
   transcripts or on disk). Weighed: the user supplying the original. (user)
5. **The Python code runs unmodified under a `sitecustomize` shim** (`CHECKER_SPIKE=ty|pyrefly`) that installs an
   import hook replacing `LanguageServer` in `trmv.lang.language_server` as soon as that module executes, so
   `trmv.lang`'s re-export and every consumer's by-name import bind the shim. A subprocess smoke test proves
   `trmv-refactor` and `trmv-compliance --attr` instantiate it. Rejected: an in-tree switch in `python/` (no longer
   the unchanged Python code the issue asks for); patching the attribute after import (misses the by-name imports).
   (default; codex)
6. **The gate stays basedpyright in the differential.** Under the shim, `trmv-typecheck` and `trmv-refactor`'s
   `baseline` phase still run the repo's configured basedpyright. Item 3 therefore measures "index from the
   candidate, gate basedpyright"; item 4 studies moving the gate; item 1 marks `baseline` as removable only if the
   gate moves. (codex)
7. **The recorder logs whole session transcripts**: in order, every `open` (text, version), `change`, `export`,
   `definition` and `diagnostics` request with its answer, plus the run environment (decision 9). Replay has two
   modes: identical requests to each core, diffed field by field (root causes); and end to end through the shim,
   diffing command output (user-visible effect). Weighed: replaying only `ExportRequest`s (the probes' follow-ups
   depend on earlier answers, so replay would diverge). (default; codex)
8. **Cache isolation: a separate `LA_CACHE_DIR` per checker and per run, never shared**; the Python fingerprint is
   left unchanged (the Python code stays as it is). A test alternates checkers on one input and checks no run is
   served from another checker's entry. (codex)
9. **Each run records its environment**: interpreter and `sys.path`, config file hashes, the opened-file set and text
   hashes, the checker's initialization settings, tool versions and resolved git revisions. (codex)
10. **Output comparison by field.** Exit code, written files and edits, findings, and checker diagnostics are compared
    as separately normalized fields (timing lines removed). Checker-derived text (diagnostic wording, rule names,
    ordering) is its own difference class, kept apart from resolution differences. No golden is regenerated or
    edited. (codex)
11. **Adjudicating a difference.** Each difference class is decided on a minimal fixture reproducing it, with expected
    spans written by hand, plus, where runnable, a runtime check (the rename applied and the code run). A golden is
    never ground truth: it records basedpyright's behaviour. Each class: count, example, verdict (candidate right /
    basedpyright right / both defensible) and the fixture behind the verdict. Lost blind spots are counted apart, each
    with whether the inferred type is sound for a rename. (codex)
12. **Two Cargo workspaces** (`checker-spike/rust/ty`, `checker-spike/rust/pyrefly`), each with a committed
    `Cargo.lock`, plus `checker-spike/rust/contract` shared by path; one `rust-toolchain.toml` pins the Rust version,
    and maturin and PyO3 versions are pinned. Each candidate pins its own ruff revision. (default; codex for the
    toolchain pins)
13. **Pins: ty 1.2.0, Pyrefly 1.5.2, basedpyright 1.40.2 (bundled in trmv 0.16.0) for the whole spike**; item 8 is the
    only deliberate bump. ty's crates come from `astral-sh/ruff` at exactly the commit ty 1.2.0's ruff submodule
    records; Pyrefly's from `facebook/pyrefly` tag `1.5.2`. Every build prints the resolved git revisions. (default;
    codex for the exact ruff commit)
14. **Each core is one library with two front ends**: a sidecar binary (JSON lines over stdin/stdout: `open`,
    `change`, `definition`, `diagnostics`, `export`) and a PyO3 abi3-py311 module. Item 3 runs on the sidecar; item 6
    compares both and checks they give identical indexes. (default)
15. **SLayer copy: the existing `~/dr-spike/slayer-452a2f57`** (DEV-1607 branch commit, before the rename; holds the
    DEV-1607 map; manifest hash checked as in DEV-2328). Its `living-architecture.yaml` is converted inside the copy
    with `la-arch-migrate`; trmv 0.16.0 is called by absolute path (the copy's venv puts 0.14.0 on PATH). Item 3's
    sample of single renames: DEV-2328's `StorageBackend.validate_for_save` plus DEV-2587's eight targets
    (`SlayerModel.measures`, `.columns`, `.joins`, `ModelMeasure.formula`, `SlayerQuery.source_model`,
    `ColumnRef.model`, `StorageBackend.get_model`, `ModelDataset.model_name`), each confirmed to exist in the copy.
    The SLayer repo is never written. (default)
16. **Measurement protocol.** Four regimes, each defined: (a) cold process, empty `LA_CACHE_DIR`; (b) new process, the
    index cache hit; (c) a long-lived session's warm query (item 11); (d) a long-lived session after one edit
    (item 11). Median of at least 3 runs (p95 with 5 or more), run order alternating between checkers, identical
    source snapshots. Memory: a process-tree RSS sampler reporting Python, sidecar, Node checker and total
    separately, plus each process's `VmHWM`; PyO3 and sidecar measured over the same window. Machine load and CPU
    governor recorded before and after each run. The page cache is not dropped (needs sudo); both sides read the
    inputs in an untimed pass first. (default, DEV-2328's protocol; codex for the regimes and memory)
17. **Checkpoints** (the stage pauses for the user): after items 1 and 2 (the go/no-go bar; whether a candidate that
    cannot answer a field is still built); after items 3 to 7 (ty or Pyrefly, fixing items 8, 10 and 11); at the end
    (the issue's five decisions with the numbers). (default; the issue leaves these to the user)
18. **Edits to DEV-2327, DEV-2331 and DEV-2586 are left to DEV-2586's planning step**, which lists them as its
    outputs. (default)
19. **Spike tests live in `checker-spike/tests`, outside `python/tests` and outside CI** (the branch-only workflow runs
    only the per-wheel contract smoke cases): nothing merges, so CI has nothing to guard. (default)
20. **What the branch-only workflow does not run: the differential and the measurements.** The SLayer copy is local
    and private, and runner timings are not comparable with local ones. (rejected (codex): "make CI run the spike's
    tests, replay differential and conformance corpus")
21. **Building both candidates despite the issue's "the better candidate".** (rejected (codex): "build item 3 for one
    candidate only"; the user decided otherwise, decision 2)

22. **The go/no-go bar is a matrix of actuals, not thresholds** (checkpoint 1). Per checker (basedpyright, ty,
    Pyrefly), the final decisions show:
    - the cold export time on the DEV-1607 map (basedpyright 186 s) and on `Outcome.finding` (23.4 s);
    - the checker's peak memory on the map (3.9 GB);
    - the item 3 difference classes where basedpyright is right that the patches of decision 23 do not fix.

    The six wheel targets building (item 7) is the one hard gate. Weighed: hard thresholds (25% of the time, 50% of the
    memory); resolution first with speed as a tiebreak; end-to-end wall time. (user)
23. **Each core carries one small patch on a pinned fork** (checkpoint 1). The patch is a committed patch file under
    `checker-spike/`, applied to a fork at the pin:
    - ty: expose the exact MRO (`ClassLiteral::iter_mro` is `pub(crate)`).
    - Pyrefly: importers see in-memory texts (`Load::load_from_path`, `Transaction::set_memory`).

    Pyrefly's keyword declarations are rebuilt in the core from public parts, with no patch. Item 8 measures carrying
    the patch across a bump. Weighed: no patches (C3 approximation for ty; Pyrefly probes wrong by construction); a patch
    for Pyrefly only. (user)
24. **The import hook keeps one deferred import.** `exec_module` calls `importlib.import_module("shim_classes")` after
    `trmv.lang.language_server` has executed. Importing it at startup would run that module before the hook is
    installed. (user)

25. **ty is the chosen candidate** (checkpoint 2): items 8, 10 and 11 run on the ty core. Evidence (items 1 to 7 and
    decision 22's matrix, with the index from each core): DEV-1607 map cold export 34 s (Pyrefly 46 s, basedpyright
    186 s), checker peak memory on the map 3.3 GB (Pyrefly 6.7 GB), one checker patch against two, a sound baseline,
    no interpreter run. Against it: item 3's class U (one silent leftover) and no rule for a name left in `__all__`.
    Weighed: Pyrefly. (user)

26. **The issue's decisions** (checkpoint 3), with items 1 to 11 in view:
    - **Go**: ty 1.2.0 becomes trmv's Python index (DEV-1607 map 222 s cold against 383 s; `Outcome.finding` 3.6 s
      against 26.5 s; all six wheel targets build).
    - **The gate stays basedpyright**: no repo's baseline is rewritten; Node and basedpyright stay for the gate only.
      Weighed: moving it to ty (9 missed lines on the SLayer edit, no `__all__` rule); per repo.
    - **Sidecar**: a checker crash stays outside trmv's process, and it is the warm daemon's shape. Weighed: PyO3
      (1.6 s faster on the largest export).
    - **Checker first**: the Python twin switches to the ty core before DEV-2327; DEV-2331 drops the Rust LSP client,
      the export preload and the Node lookup for the index, keeps the gate runner and gains linking the core. Weighed:
      port first.

    Raised and not decided: handling item 3's classes K (`functools.partial` keywords), T (type comments) and U (dict
    keys spread into a call) as trmv rules in Python, so a rename does them instead of leaving them to the gate.
    (user)

## Risks / Trade-offs

- [A candidate's internal API lacks a field, or needs a checker patch] → item 2 names it with what it would take; the
  user decides at checkpoint 1 whether that core is built.
- [ty's `ty_ide` or Pyrefly's `state` APIs change between the pinned revision and the bump] → item 8 measures exactly
  that; every other item stays on the pins.
- [The shim diverges from `LanguageServer`'s behaviour on errors or offsets] → harness tests pin every method, UTF-16
  offsets, error kinds and EOF/crash handling, and the end-to-end replay runs basedpyright through the same recorder.
- [Nondeterminism in basedpyright's answers (partial first answers)] → the recorder records the answers trmv actually
  received; replays of basedpyright are repeated and compared before differences are attributed.
- [Machine load skews timings] → medians of repeated runs, alternating order, load recorded.
- [Page cache not dropped] → an untimed warm-up read on both sides; "cold" means an empty `LA_CACHE_DIR` and a new
  process.

## Migration Plan

None: nothing merges.
