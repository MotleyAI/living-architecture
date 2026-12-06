Calibration notes (read first):
- Paths are DEV-2320's layout (`python/trmv/...`, `shared/trmv/`, `conformance/trmv/`, `plugin/trmv/`, `node/trmv/`); where
  DEV-2320 placed a file elsewhere, its location wins (design.md, Context).
- Group 0 runs before any test is written. Never rebase or stash; a merge message's first line names the merged ref in
  single quotes (`Merge branch 'origin/main' …`).
- The tests stage needs rope still installed: task 1.1 captures rope's answers before group 4 removes it.
- Some new or converted tests pass before implementation (the oracle literals pin today's output; the
  `unannotated-attr` case already holds); the failing ones are those pinning the removed check, findings and
  dependency.
- Harness and skill edits apply only the wording approved in design.md (decisions 3 and 4); any other wording needs the
  user's OK on the exact diff first.

## 0. Base

- [x] 0.1 Merge origin/main (it carries DEV-2320 and the trmv rename), then check `git tag`: if v0.15.0 has shipped, STOP and ask the user (design decision 9); verify `uv sync --all-packages` in `python/` and `npm ci` in `node/` succeed
- [x] 0.2 Run `rg -n -i '\brope|rope[_-]|_rope|WalkerGap|walker[- ]gap' python node shared plugin docs conformance openspec/specs scripts .github` (ignoring durations files and vendored snapshots) and map every hit to a task below or to a kept hit of design decisions 1 and 3; STOP and ask about any hit that maps to neither; re-check that the `trmv:rename-move` skill holds no rope text

## 1. Tests

- [x] 1.1 Convert `test_python_project` and `test_diff_render` from rope oracles to literal expectations: capture rope's answer for every layout, module name, lookup, coding cookie and edit/move vector, review it, write it as literals, drop the rope imports; verify both files pass with rope uninstalled from the test's view (no rope import left)
- [x] 1.2 `test_rope_free_moves` and `test_rope_free_renames`: drop the no-rope guards and the two walker-gap tests; move the remaining behavioural assertions into the test files of the modules they exercise; delete both files; verify the moved tests pass
- [x] 1.3 Delete `test_rope_patches.py` and `test_rope_parameters.py`; remove the walker-gap tests and fixtures from `test_refactor.py`, `test_compliance.py`, `test_refactor_progress.py` (walker-gap refusal, module rope cannot walk) and `conftest.py`, keeping any still-valid assertion; drop the `.ropeproject` assertions of `test_refactor.py` and `test_symbol_paths.py` (their `file_tree` checks stay); verify no test references `rope_patches`, `WalkerGap`, `walk_gap_line` or `walker_gaps`
- [x] 1.4 Update `test_contract` (both `rope-walk` templates and their exemptions out), `test_conformance_split` (both `rope-walk` ids out of `UNPRODUCED_BY_DESIGN`), `test_contract_units` and the npm `compliance-kinds` test (Python list without `rope-walk`), `test_cli_entry_modules` (`HEAVY` without `rope`), `test_output_check` and `test_move_verify` (import `python_refactor`), the `test_baseline_align` comment; verify they fail only on the not-yet-removed check, findings and module name
- [x] 1.5 Map each scenario of the delta's "Python refactors handle every source construct" to a test (the converted conformance cases and existing unit tests); add any missing one; verify each passes
- [x] 1.6 Conformance: replace `compliance-rope-walk-clean` with a self-contained, typed rename case over the same constructs (design decision 12, `golden: manual`); rename `refactor-rename-rope-walk-constructs` without "rope-walk" (golden unchanged); replace `compliance-select-rope-walk-ts-file` with `compliance-select-python-only-ts-file` (`--select unannotated-attr web/a.ts`, exit 0); add `git_status: true` to `refactor-rename-dry-run` and `refactor-rename-apply` (design decision 14); verify each passes through both twins where it applies
- [x] 1.7 Drop the `.ropeproject/history.json` entry from every case's `expect.files`; reword case notes that mention rope; update `INVENTORY.md` rows; verify the inventory test and that every remaining findings template is produced by a golden
- [x] 1.8 Reword rope out of test names, fixtures, comments and docstrings that keep their behaviour: `test_move_edits` (two test names), `test_rename_map` (`ROPE_FAILS`), `test_occurrence_index` (`ROPE_ONLY`, its test and subdirectory names), `test_rename_union` (module docstring, `test_module_rename_keeps_ropes_behaviour_alone`), `test_member_conflicts` (comment), `test_entry_location` (docstring), la's `test_vectors` (`test_diff_vectors_are_what_rope_prints`)
- [x] 1.9 Sort `ProjectLayout`'s directory listings; `test_python_project`'s duplicate-dotted-modules and src-and-scripts literals pin the sorted order

## 2. Shared contract

- [x] 2.1 In `shared/trmv`: remove `refactor.rope-walk` and `compliance.rope-walk` from `findings.yaml`, `rope-walk` from `languages.yaml` `compliance_checks` and from the `cli.yaml` `--select` help, "rope's moves" from the `cli.yaml` refactor description; reword the `vectors/diff.yaml` header; run `scripts/sync-shared`; verify `scripts/sync-shared --check`, the drift tests, and that `trmv-doctor --contract-hash`, `la-doctor`'s trmv hash and every snapshot agree

## 3. Module rename

- [x] 3.1 Rename `refactor/rope_refactor.py` to `refactor/python_refactor.py` with `trmv-refactor` (a module rename), following the `trmv:rename-move` skill (dry-run, review, `--apply`, the gate); verify `trmv-typecheck` against its baseline and the local test scope

## 4. Remove rope

- [x] 4.1 Delete `refactor/rope_patches.py`; remove the walker-gap check from a move's `checks` phase, the `WalkerGap` handler, `walker_gaps`, the `rope-walk` compliance check and every helper that only rope needed; verify the tests of groups 1 and 2 pass
- [x] 4.2 Remove `rope>=1.15` from `python/trmv/pyproject.toml`, relock `python/uv.lock`, reword the "imports (rope)" comment in `python/pyproject.toml`; verify `uv sync --locked`, that `import rope` fails in the workspace venv, and the local test scope

## 5. Rewording

- [x] 5.1 Reword the Python docstrings that define behaviour by reference to rope (`python_project`, `diff_render`, `moved_imports`, `hierarchy`, `compliance`, `module_rename`, `entry_location`, `rename_map`, the refactor package docstring) to state the rules themselves; `ProjectLayout`'s says it reads `[tool.rope]` (`source_folders`, `python_path`, `ignored_resources`); verify ruff and basedpyright
- [x] 5.2 Reword the npm twin's comments in `src/refactor/diff.ts` and `test/refactor.test.ts`; verify `npm run lint`, `npm run typecheck`, `npm test`

## 6. Docs and the language reference

- [x] 6.1 `docs/refactoring-internals.md`: the rope node out of the diagram, its table row out, the "being removed" sentence replaced by a pointer to the design doc, one line documenting that the project's `[tool.rope]` table sets source folders, the Python path and ignored resources; `docs/rename-and-move.md`: `rope-walk` out of the compliance table and "Python walker gaps" out of the `checks` failure list; `docs/python-refactoring-design.md`: past tense, "How the change is made safely" dropped; verify the docs/links tests
- [x] 6.2 `plugin/trmv/languages/python.md`: delete exactly the approved `rope-walk` bullet (design decision 4); verify the skills tests and `npx -y @anthropic-ai/claude-code plugin validate plugin/trmv`

## 7. Finish

- [x] 7.1 Prune the deleted tests' entries from the pytest-split durations files; verify no entry names a test that no longer exists
- [x] 7.2 Re-run the rope grep of task 0.2; verify only the kept hits remain; re-check that v0.17.0 has not shipped (design decision 9)
- [x] 7.3 Run the enforcement bundle (`la-arch-check`, `npx likec4 validate`, `trmv-typecheck` against its baseline) and the full local test scope through both twins (`scripts/conformance-cross` over the touched cases); verify all green
- [x] 7.4 Confirm keyword-only parameter renames are covered (`refactor-rename-param-keyword-only-apply`, `refactor-symbol-keyword-only-param`) and propose closing DEV-2291 to the user (DEV-2296 is already Done)
