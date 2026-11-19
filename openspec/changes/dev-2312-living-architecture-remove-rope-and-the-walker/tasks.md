Calibration notes (read first):
- Paths are DEV-2320's layout (`python/dr/...`, `shared/dr/`, `conformance/dr/`, `plugin/dr/`, `node/dr/`); where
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

- [ ] 0.1 When the user says DEV-2320 is ready, merge it into this branch (origin/main if its PR has merged, else its branch), then check `git tag` and `scripts/release-check`: if any 0.13.x has shipped, STOP and ask the user (design decision 9); verify `uv sync` in `python/` and `npm ci` in `node/` succeed
- [ ] 0.2 Run `rg -n -i '\brope|rope[_-]|_rope|WalkerGap|walker[- ]gap' python node shared plugin docs conformance openspec/specs scripts .github` (ignoring durations files and vendored snapshots) and map every hit to a task below or to a kept hit of design decisions 1 and 3; STOP and ask about any hit that maps to neither; re-check that the `deterministic-refactor` skill holds no rope text

## 1. Tests

- [ ] 1.1 Convert `test_python_project` and `test_diff_render` from rope oracles to literal expectations: capture rope's answer for every layout, module name, lookup, coding cookie and edit/move vector, review it, write it as literals, drop the rope imports; verify both files pass with rope uninstalled from the test's view (no rope import left)
- [ ] 1.2 `test_rope_free_moves` and `test_rope_free_renames`: drop the no-rope guards and the two walker-gap tests; move the remaining behavioural assertions into the test files of the modules they exercise; delete both files; verify the moved tests pass
- [ ] 1.3 Delete `test_rope_patches.py` and `test_rope_parameters.py`; remove the walker-gap tests and fixtures from `test_refactor.py`, `test_compliance.py`, `test_refactor_progress.py` (walker-gap refusal, module rope cannot walk) and `conftest.py`, keeping any still-valid assertion; verify no test references `rope_patches`, `WalkerGap`, `walk_gap_line` or `walker_gaps`
- [ ] 1.4 Update `test_contract` (both `rope-walk` templates and their exemptions out), `test_contract_units` and the npm `compliance-kinds` test (Python list without `rope-walk`), `test_cli_entry_modules` (`HEAVY` without `rope`), `test_output_check` and `test_move_verify` (import `python_refactor`), the `test_baseline_align` comment; verify they fail only on the not-yet-removed check, findings and module name
- [ ] 1.5 Map each scenario of the delta's "Python refactors handle every source construct" to a test (the converted conformance cases and existing unit tests); add any missing one; verify each passes
- [ ] 1.6 Conformance: replace `compliance-rope-walk-clean` with a self-contained, typed rename case over the same constructs (design decision 12, `golden: manual`); rename `refactor-rename-rope-walk-constructs` without "rope-walk" (golden unchanged); replace `compliance-select-rope-walk-ts-file` with `compliance-select-python-only-ts-file` (`--select unannotated-attr web/a.ts`, exit 0); add `git_status: true` to `refactor-rename-dry-run` and `refactor-rename-apply` (design decision 14); verify each passes through both twins where it applies
- [ ] 1.7 Drop the `.ropeproject/history.json` entry from every case's `expect.files`; reword case notes that mention rope; update `INVENTORY.md` rows; verify the inventory test and that every remaining findings template is produced by a golden

## 2. Shared contract

- [ ] 2.1 In `shared/dr`: remove `refactor.rope-walk` and `compliance.rope-walk` from `findings.yaml`, `rope-walk` from `languages.yaml` `compliance_checks` and from the `cli.yaml` `--select` help, "rope's moves" from the `cli.yaml` refactor description; reword the `vectors/diff.yaml` header; run `scripts/sync-shared`; verify `scripts/sync-shared --check`, the drift tests, and that `dr-doctor --contract-hash`, `la-doctor`'s dr hash and every snapshot agree

## 3. Module rename

- [ ] 3.1 Rename `refactor/rope_refactor.py` to `refactor/python_refactor.py` with `dr-refactor` (a module rename), following the `deterministic-refactor` skill (dry-run, review, `--apply`, the gate); verify `dr-typecheck` against its baseline and the local test scope

## 4. Remove rope

- [ ] 4.1 Delete `refactor/rope_patches.py`; remove the walker-gap check from a move's `checks` phase, the `WalkerGap` handler, `walker_gaps`, the `rope-walk` compliance check and every helper that only rope needed; verify the tests of groups 1 and 2 pass
- [ ] 4.2 Remove `rope>=1.15` from `python/dr/pyproject.toml`, relock `python/uv.lock`, reword the "imports (rope)" comment in `python/pyproject.toml`; verify `uv sync --locked`, that `import rope` fails in the workspace venv, and the local test scope

## 5. Rewording

- [ ] 5.1 Reword the Python docstrings that define behaviour by reference to rope (`python_project`, `diff_render`, `moved_imports`, `hierarchy`, `compliance`, the refactor package docstring) to state the rules themselves; `ProjectLayout`'s says it reads `[tool.rope]` (`source_folders`, `python_path`, `ignored_resources`); verify ruff and basedpyright
- [ ] 5.2 Reword the npm twin's comments in `src/refactor/diff.ts` and `test/refactor.test.ts`; verify `npm run lint`, `npm run typecheck`, `npm test`

## 6. Docs and the language reference

- [ ] 6.1 `docs/refactoring-internals.md`: the rope node out of the diagram, its table row out, the "being removed" sentence replaced by a pointer to the design doc, one line documenting that the project's `[tool.rope]` table sets source folders, the Python path and ignored resources; `docs/deterministic-refactoring.md`: `rope-walk` out of the compliance table; `docs/python-refactoring-design.md`: past tense, "How the change is made safely" dropped; verify the docs/links tests
- [ ] 6.2 `plugin/dr/languages/python.md`: delete exactly the approved `rope-walk` bullet (design decision 4); verify the skills tests and `npx -y @anthropic-ai/claude-code plugin validate plugin/dr`

## 7. Finish

- [ ] 7.1 Prune the deleted tests' entries from the pytest-split durations files; verify no entry names a test that no longer exists
- [ ] 7.2 Re-run the rope grep of task 0.2; verify only the kept hits remain; re-check the 0.13.x tag precondition of task 0.1
- [ ] 7.3 Run the enforcement bundle (`la-arch-check`, `npx likec4 validate`, `dr-typecheck` against its baseline) and the full local test scope through both twins (`scripts/conformance-cross` over the touched cases); verify all green
- [ ] 7.4 Confirm keyword-only parameter renames are covered (`refactor-rename-param-keyword-only-apply`, `refactor-symbol-keyword-only-param`) and propose closing DEV-2291 to the user (DEV-2296 is already Done)
