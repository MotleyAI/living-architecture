## Context

See proposal.md for why. After DEV-2310 and DEV-2311, the Python `trmv-refactor` computes every rename and move itself;
rope is called only for the walker-gap check (a move's `checks` phase and `trmv-compliance --select rope-walk`), through
`refactor/rope_patches.py`. Several Python tests still use rope as an oracle, comparing la's output with rope's
(`test_python_project`, `test_diff_render`), or guard that rope is not called (`test_rope_free_moves`,
`test_rope_free_renames`). Docstrings, docs and conformance notes still define behaviour as "as rope 1.15 did".

The change is built on DEV-2320's split and DEV-2378's rename, both on main since v0.14.0. Every path here is that
layout: `python/trmv/src/trmv/`, `python/trmv/tests/`, `shared/trmv/`, `conformance/trmv/`, `plugin/trmv/`, `node/trmv/`. Where DEV-2320 placed a file elsewhere, its location wins.

Structural cause: rope's walker was a second parser and scope model beside `ast`; each construct it misread became a
refusal or a patch. Deleting it removes the whole walker-gap refusal class, leaving one rule: basedpyright decides what
a type decides, the static resolver decides what scoping and imports decide.

Applicable principles (`architecture/system.arc42.md` after DEV-2320): 1 twins identical, decided by the conformance
corpus (the compliance check list comes from the shared registry, so both twins lose `rope-walk` together);
2 parameters, defaults, texts and command surfaces only from the shared contracts (check ids and finding texts leave
`shared/trmv`); 3 language-specific code only in `trmv.lang` and `trmv.refactor`; 4 tools never import or execute target-repo
code (`[tool.rope]` is read as TOML data); 5 `trmv` never depends on `la`. None is strained. No harness edit, no new
capability, no model edge change; the deltas go to the existing `refactor` spec (element `python.trmv.refactor`).

## Goals / Non-Goals

**Goals:**
- Nothing under `python/` imports rope, and rope is not installed.
- Every guarantee that still holds without rope stays specified and tested; every oracle vector keeps its expectation.
- The only observable changes: the two `rope-walk` refusals can no longer happen, and `--select rope-walk` exits 2.

**Non-Goals:**
- Moving `[tool.rope]` into trmv's config (DEV-2362).
- The TypeScript twin's behaviour (it never used rope; only comments there are reworded).
- A version bump of its own (see decision 9).

## Decisions

Tags: `(user)` the user's choice, `(default)` an obvious default, `(codex)` a Codex finding folded in.

1. **`[tool.rope]` stays** as the project's source-folder setting (`source_folders`, `python_path`,
   `ignored_resources`), read unchanged; `ProjectLayout`'s docstring states what it reads, and
   `docs/refactoring-internals.md` gets one line documenting it. Rejected: moving it into trmv's config now (a behaviour
   change the issue rules out, while DEV-2320 reworks the config) — filed as DEV-2362. (user)
2. **The construct guarantee stays specified**: "Python refactors walk every source construct" is replaced by "Python
   refactors handle every source construct" with the same construct list, the character-position rule and the six
   construct scenarios; the walker-coverage clauses and the two "rope does not walk" scenarios go. Rejected: removing it
   outright as the issue says (the converted cases would pin behaviour no requirement states, and the Rust port in
   DEV-2327 could drop a construct silently). (user)
3. **Rope edits beyond the issue's spec list** (user, approved extension):
   - "Compliance check sets are per language": `rope-walk` leaves Python's list; "files rope's walker fully covers and
     that reference no `Any`" becomes "files that reference no `Any`"; the Python-only-id scenario uses
     `unannotated-attr`; `--select rope-walk` now exits 2 like any id no language lists.
   - "Python rope-walk compliance check" removed (parse-error precedence stays in the `explicit-any` requirement).
   - "A Python dry-run writes nothing": the `.ropeproject` sentence goes; the scenarios become "a dry-run leaves the
     tree unchanged" and "an apply changes only the refactored files"; the `.ropeproject/history.json` `<MISSING>`
     entry leaves the `expect.files` of the 68 conformance cases that list it.
   - "Every refusal of a run is reported in one report": "A walker gap the checks did not predict and" dropped.
   - "Python refactors resolve every occurrence from one occurrence index": "rope SHALL play no part …" dropped.
   - "Python moves resolve statically without rope" becomes "Python moves resolve statically", without the two rope
     sentences and the "rope computes nothing" scenario.
   - "Cheap checks…": besides the walker-gap bullet and its scenario, "walker gaps by path" leaves the print order.
   - Reworded, no behaviour change: Python docstrings defining behaviour "as rope 1.15 did" (`python_project`,
     `diff_render`, `moved_imports`, `hierarchy`); the `shared/trmv/cli.yaml` refactor description ("rope's moves");
     the `shared/trmv/vectors/diff.yaml` header and the npm twin's `diff.ts` / `refactor.test.ts` comments; conformance
     notes and `INVENTORY.md` rows; `docs/python-refactoring-design.md` to the past tense, its "How the change is made
     safely" section dropped (history).
   - Kept: `.ropeproject` among the excluded directories (`shared/trmv/languages.yaml`, the project model's ignored
     list); `rope` in the skill-leaks vector; the README link to the rope design doc.
4. **`plugin/trmv/languages/python.md`**: delete exactly this bullet and nothing else (user, approved wording):
   "- `rope-walk` → rope cannot walk this construct, so `trmv-refactor` refuses a move whose files include it. It is a
   rope bug, not a source error: report it with the named line; rewriting the construct is only a stopgap."
   The `trmv:rename-move` skill has no rope text and stays unchanged (re-checked after merging DEV-2320).
5. **Rope-oracle tests become literal expectations**: for `test_python_project` (source folders, module names, module
   lookup, coding cookies) and `test_diff_render` (edit and move descriptions), rope's answer for every vector is
   captured once while rope is still installed, reviewed, and written as literals; then the rope imports go. Deleting
   the oracle comparisons would lose coverage; keeping rope as a test dependency contradicts the issue. (default)
6. **`refactor/rope_refactor.py` becomes `refactor/python_refactor.py`**, mirroring the npm twin's `typescript.ts` /
   `runTypescriptRefactor`: the Python `trmv-refactor` handler. (default)
7. **The module rename is done with `trmv-refactor`** (`rename` of the module), following the `trmv:rename-move`
   skill and its gate, not by hand. (default)
8. **Paths follow the trmv layout on main.** (user)
9. **No version bump** of its own: v0.14.0 shipped DEV-2320 and the trmv rename, and v0.15.0 and v0.16.0 shipped
   without this change; it ships in 0.17.0, which a release PR cuts. Checked again before the PR: if v0.17.0 has shipped without this change,
   stop and ask. (default; precondition (codex))
10. **No separate "nothing imports rope" test**: with the dependency gone, any rope import fails the suite. (default)
11. **Spec form**: OpenSpec 1.11 refuses a MODIFIED block that drops a scenario, so the four requirements losing one
    are REMOVED and re-ADDED under new names (the repo's precedent, dev-2033): "Python refactors handle every source
    construct", "Python moves resolve statically", "A Python dry-run leaves the tree unchanged" and "Resolution and
    checks run before any reference search" (the cheap-checks requirement, unchanged in substance). (default)
12. **The converted `compliance-rope-walk-clean` case is self-contained**: its `constructs.py` today uses undefined
    names (`A`, `F`, `_Payload`, `Field`, `g`); the rename case defines and types every name it uses, has one function
    called inside every retained construct, renames it, and its `golden: manual` shows every occurrence rewritten (diff
    and changed files). (codex)
13. **Walker-gap tests outside the named files** go too: the walker-gap refusal and "module rope cannot walk" tests in
    `test_refactor_progress.py` and the two walker-gap tests in `test_rope_free_moves.py`, keeping any still-valid
    move or rename assertion they hold. (codex)
14. **Tree-level dry-run and apply pins**: `refactor-rename-dry-run` and `refactor-rename-apply` gain `git_status: true`,
    pinning the whole tree after the run; they back the two dry-run scenarios, and catch any stray file, not just
    `.ropeproject`. (codex)
15. **The rope grep covers every tree and term**: after the merge and at the end, `rg -n -i
    '\brope|rope[_-]|_rope|WalkerGap|walker[- ]gap'` over `python node shared plugin docs conformance openspec/specs
    scripts .github`; every surviving hit must be one of decision 3's kept hits, `[tool.rope]` (decision 1) or the
    design doc's subject. (codex)
16. **Directory listings are sorted**: the project model lists each folder's entries in sorted order, so the source
    folders, and which of two same-named modules a lookup finds, no longer depend on the filesystem's listing order.
    The literals in `test_python_project` pin that order. (user)

## Risks / Trade-offs

- [DEV-2320 lands files elsewhere than this plan names] → its layout wins; task 0.2 maps every rope hit to a task after
  the merge and stops on any it cannot map.
- [A captured oracle literal encodes a rope quirk nobody wants] → the literals pin today's output, which is the
  behaviour the issue keeps; review them like goldens, and raise any that looks wrong instead of changing it.
- [The module rename misses a reference] → `trmv-refactor` plus the type-check gate and the full local scope.
- [0.17.0 ships before this merges] → decision 9's precondition stops the work.

## Migration Plan

Ships in 0.17.0. Scripts calling `trmv-compliance --select rope-walk` must drop the id (exit 2 otherwise).
Rollback is reverting the change; nothing in a target repo changes.
