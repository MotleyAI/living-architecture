## Context

Symptom: a Python `move-symbol` writes `from pkg.big import _SEP` into `helpers.py` and `from pkg.helpers import helper`
into `big.py`, exits 0, and `import pkg` fails. Structural cause: move verification (`move_verify.verify` in Python,
the language service's edits plus `emit` in npm) proves that names resolve as before but never examines load order,
so any move that adds an import can leave a cycle no check sees. The fix is one check in the after-move verification
path every move takes, so `move-symbol` and `move-module` get it from the same code, in each twin.

Probe (npm twin, 0.16.0): the issue's case in TypeScript (`const SEP`, function declarations) leaves `big.ts` and
`helpers.ts` importing each other and loads from either entry; a variant with `export const helper = …` and a top-level
`export const DEFAULT = helper([…])` throws `ReferenceError` when entered through `helpers`. The existing golden
`refactor-ts-move-symbol-apply` leaves `a.ts` ↔ `b.ts` with `class Child extends Base`, which breaks when entered
through `a.ts`. A source starting with the private `const` hit a separate bug: TypeScript inserts both the new import
and `export ` at offset 0, and `mergeEdits` refused them as `projects disagree on an edit`.

Principles (`architecture/system.arc42.md`): 1 (twins: each language's behaviour is pinned by adapter cases; behaviour
for a language is identical through either twin, since the other twin forwards); 2 (both findings come only from
`shared/trmv/findings.yaml`); 3 (the import-time edge extraction lives in `trmv.lang`, the check in `trmv.refactor`);
4 (static only: the tools never import or run target code, so cycle detection never loads the project). No model or
arc42 edits: `refactor -> lang` arrows exist in both twins. The new requirements join the `refactor` spec, owned by
`python.trmv.refactor`.

## Goals / Non-Goals

**Goals:**
- Refuse every move that adds an import able to fail at load, in both languages, naming the import and the cycle.
- Never refuse a cycle the project already had when the move adds no import on it.
- Fix the npm same-offset merge so the issue's TypeScript shape moves.

**Non-Goals:**
- `retarget`, `rename`, `rename-map`: not checked (see the decisions).
- Reporting pre-existing cycles, or cycles of imports inside functions or `TYPE_CHECKING` blocks.
- Entry-order analysis: a TypeScript refusal does not depend on which module a program enters through.

## Decisions

1. Fix the npm twin's same-offset insert merge in this change, with its own adapter case (user). Edits carry the
   project they came from; each project's edits merge stably in its own order first, identical edits from different
   projects are deduplicated, and only differing edits from different projects on one span are
   `refactor.conflicting-edits` (codex).
2. A cycle is new when the move adds an import edge, identified by importing file, the file the edge goes to and the
   imported name with paths mapped through the move, whose file reaches its importer after the move (default). Rejected as strawmen:
   "two modules become mutually reachable" and "a new module-to-module edge closes a cycle"; both let the issue's
   `ImportError` through (an added `from pkg.big import _SEP` between modules already on a cycle, or an existing import
   gaining a name), so neither meets the issue's goal.
3. TypeScript refuses a new closing import only when its strongly connected component holds a module that is not
   load-safe; Python refuses every new closing import (user). A refactoring tool refuses what it would break, and the
   issue words the TypeScript outcome as cycles that break at load. Load-safety is a conservative allowlist: a
   load-safe module runs no user code at load, so no read of a binding not yet initialized can happen whatever the
   entry. Python keeps the issue's rule because every import a Python move adds is a `from … import`, which reads a
   binding at load, so the exemption could never apply.
4. Python import-time edges: module and class bodies, inside `if`/`try`/`with`/loops; not function bodies, not
   `if TYPE_CHECKING:` (guards resolved as `trmv.lang`'s import-target walker does), not `if __name__ == "__main__":`,
   which never runs on import (default). Each import names one target (`P.n` when that is a project module, else `P`);
   edges go to it and to its ancestor packages that are not the importer's own ancestors, since importing the target
   runs those `__init__`s first while the importer's own ancestors are already loading before its body runs (default).
5. TypeScript import-time edges: static `import`/`export … from` declarations that are not type-only by syntax (the
   rule `trmv.lang`'s runtime-specifier walker applies, as `la-arch-check` measures), and `import x = require(…)`;
   not dynamic `import()`, not `require()` inside a function (default).
6. One walker per language, with an import-time mode: Python's `trmv.lang` import walker and npm's
   `lang/specifiers.ts` gain an import-time mode; their existing modes and every existing caller's results stay
   unchanged (`la-arch-check`, affected tests and module renames rely on them), and both modes are tested (codex).
7. The check runs on the project as the move leaves it, after the resolution comparison: Python inside
   `move_verify.verify` on the temporary after-project it already builds; npm on a virtual post-move file set (merged
   edits applied, moved files at their new paths) whose specifiers are resolved with the projects' module resolution,
   before `emit`, so a dry run and `--apply` refuse alike (codex).
8. Every closing import is reported, one finding each, sorted by path then line, each with the shortest cycle by
   breadth-first search (ties by path order) as project-relative paths (default; the run's one-report rule). TypeScript
   adds `{at}`, the first statement that is not load-safe in the component, so the refusal says what to change.
9. `retarget` and `rename-map` are not extended (default). A retarget re-points an import to the module its alias's
   module already imports at load, so its target was already reached through the old import: it cannot join modules
   not already on a cycle, only change an import inside one. Renames map imports one to one.
10. TypeScript `move-module` runs the check, but its rewritten specifiers keep every import's identity under the path
    mapping, so it has no refusal case; Python `move-module` can refuse through a new package `__init__` edge
    (default).
11. The npm probe outcome is posted as a comment on DEV-2588, as the issue asks (default).
12. Tests also load the cycle fixtures for real: a Vitest test runs each TypeScript cycle fixture in Node from every
    entry (the load-safe one loads, each refused one throws from some entry), and a pytest test imports the Python
    repro's result from each entry in a subprocess, so the static rule is checked against the runtime (codex).

Proposed finding texts (default; open to your edit):
- `refactor.import-cycle: '{path}:{line}: this import closes the import cycle {cycle}, so nothing was refactored; move it by hand'`
- `refactor.import-cycle-at-load: '{path}:{line}: this import closes the import cycle {cycle}, and {at} runs code at load, so nothing was refactored; move it by hand'`

## Risks / Trade-offs

- [Existing goldens whose move now closes a new cycle flip to refusals] → each is listed in `pr-tests` and aligned only
  with the user's approval, keeping what its note tests (known: `refactor-ts-move-symbol-apply`).
- [Inside an existing cyclic cluster, an added import that happens to be bound early enough is refused] → accepted:
  telling it apart needs entry-order analysis, and the refusal names the import to move by hand.
- [TypeScript allows a latent load-safe cycle that a later edit can break] → accepted by decision 3.
- [The load-safe allowlist misses a form that runs code] → the allowlist only admits forms that run no user code;
  anything not listed is unsafe, and the Node load test checks the fixtures against the runtime.
