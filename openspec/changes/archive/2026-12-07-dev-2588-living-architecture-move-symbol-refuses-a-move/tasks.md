## 1. Shared contract

- [x] 1.1 Add `refactor.import-cycle` and `refactor.import-cycle-at-load` (texts in design.md) to `shared/trmv/findings.yaml`, run `scripts/sync-shared`, and verify `scripts/sync-shared --check` and the drift tests pass and each snapshot's `CONTRACT_HASH` matches `shared/trmv/`

## 2. Tests (pr-tests)

- [x] 2.1 List every existing conformance case whose move now adds an import closing a cycle (known: `refactor-ts-move-symbol-apply`, a.ts ↔ b.ts with `class Child extends Base`; check every Python and TypeScript `move-symbol`/`move-module` case) and ask the user to approve aligning each, keeping what its note tests; verify the list by running those cases against the new check once it exists
- [x] 2.2 Python adapter cases, each listed in `conformance/trmv/INVENTORY.md` under `trmv-refactor`: the issue repro refused in dry run and with `--apply` (two closing imports, both reported, sorted); `move-module` refused through a new package `__init__` edge; an existing cycle with no new import not refused; a closing path only through a function-body import and only through a `TYPE_CHECKING` import not refused; verify each fails before the implementation
- [x] 2.3 TypeScript adapter cases, listed in `INVENTORY.md`: the issue's case (function declarations, `const SEP`) moves; the `DEFAULT = helper(…)` variant refused with `import-cycle-at-load` and its `{at}`, in dry run and with `--apply`; the `class Child extends Base` cycle refused; two closing imports both reported, sorted; a type-only import does not close a cycle; a source starting with the private `const` moves (merge fix); verify each fails before the implementation
- [x] 2.4 Unit tests: Python import-time edges (spec scenarios: plain dotted import, own ancestor package, function-body import, `TYPE_CHECKING`, `__main__` block, class body) and the walker's existing mode unchanged; npm import-time specifiers (type-only, dynamic `import()`, `require()` in a function) with `runtimeSpecifiers`/`allSpecifiers` unchanged; TypeScript load-safety per allowlist form and per unsafe form; `mergeEdits` per-project order, cross-project dedupe and cross-project conflict
- [x] 2.5 Runtime cross-checks: a Vitest test compiles each TypeScript cycle fixture and loads it in Node from every module as entry (the load-safe one loads from all; each refused one throws from at least one); a pytest test runs the Python repro's moved result in a subprocess from each entry and sees the `ImportError`; verify both pass against the fixtures as written

## 3. PyPI twin

- [x] 3.1 Give `trmv.lang`'s import walker an import-time mode (module and class bodies; not function bodies, `TYPE_CHECKING` or `__main__` blocks) returning each import's target module, name and line; verify the 2.4 Python edge tests pass and existing `la-arch-check` / affected-tests suites are unchanged
- [x] 3.2 Build the before and after import graphs in `move_verify.verify` (after-project in its temp dir, before mapped through the move's `final`), find each new import whose target reaches its importer, and raise every finding as one refusal after the resolution comparison; verify the 2.2 cases pass
- [x] 3.3 Run `uv run ruff check src tests` and `uv run basedpyright -p .. src tests` in `python/trmv`; verify clean

## 4. npm twin

- [x] 4.1 Carry each edit's project through collection and make `mergeEdits` merge per project first (stable), deduplicate identical cross-project edits, and refuse only differing cross-project edits; verify the merge unit tests and the offset-0 case pass and existing TS goldens are unchanged
- [x] 4.2 Add an import-time mode to `lang/specifiers.ts` and a load-safety classifier per the spec's allowlist; verify the 2.4 npm tests pass
- [x] 4.3 In the move path, build the virtual post-move file set (merged edits applied, moved files at new paths), resolve its import-time specifiers with the projects' module resolution, compare with the before graph mapped through the move, and refuse non-load-safe components before `emit`; verify the 2.3 cases pass in dry run and `--apply`
- [x] 4.4 Run `npm run lint && npm run typecheck`, `npm test`, `npm run build && npm run conformance` in `node/`; verify clean

## 5. Finish

- [x] 5.1 Run `scripts/conformance-cross` over the new and aligned cases through both twins; verify identical output
- [x] 5.2 Run the enforcement bundle (`la-arch-check`, LikeC4 validation, `trmv-typecheck` against its baseline); verify green
- [x] 5.3 Post the npm probe outcome on DEV-2588 (the issue's case loads; the `DEFAULT` and `extends` variants break from one entry; hence the load-safe rule); verify the comment exists
