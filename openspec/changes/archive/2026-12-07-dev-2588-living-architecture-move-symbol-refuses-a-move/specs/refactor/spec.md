## ADDED Requirements

### Requirement: Moves refuse a new import cycle
In both twins, `move-symbol` and `move-module` SHALL refuse a move that adds an import closing an import cycle, in a
dry run and with `--apply`, with exit 1 and nothing written. The check SHALL run on the project as the move would leave
it, after the move's other checks pass, and SHALL be static: no target-repo code is imported or run.

The graph's nodes SHALL be the project's own source files; its edges SHALL be the imports that run when a module is
loaded, as the language's import-time requirement defines. An import's edge SHALL be identified by its importing file,
the file it goes to and the name the import imports (`default`, `*`, or none for a plain or side-effect import), paths
mapped through the move. An import SHALL be new when the project as the move leaves it holds one of its edges and the
project as read does not. A new import SHALL close a cycle when the file of one of its new edges reaches its importer
along import-time edges after the move; an import of its own module SHALL be a cycle. A cycle the project already had, with no new import on it, SHALL never be
refused, and a move whose only change to an import is the path it moves SHALL add no new import.

Python SHALL refuse every new import closing a cycle with `refactor.import-cycle`. TypeScript SHALL refuse a new import
closing a cycle with `refactor.import-cycle-at-load` unless every module of the strongly connected component holding
the import is load-safe, as the TypeScript load-safety requirement defines. Every closing import SHALL be reported, one
finding each, sorted by path then line: `{path}:{line}` SHALL be the import's place in its new text, and `{cycle}` the
shortest cycle from the import's file through one of its new edges back to that file, found by breadth-first search with ties
broken by path order, written as project-relative paths joined by ` -> ` that start and end with the importing file.
`{at}` SHALL be `{path}:{line}` of the first statement, by path then line, of that component's modules that is not
load-safe.

#### Scenario: Python move-symbol closing a cycle is refused
- **WHEN** `pkg/__init__.py` holds `from pkg.big import top`, `pkg/big.py` holds `_SEP`, `helper` reading it and `top`
  calling `helper`, and `move-symbol --file pkg/big.py --symbol helper --dest pkg/helpers.py` runs, with and without
  `--apply`
- **THEN** it exits 1 with `refactor.import-cycle` naming the new import of `pkg/big.py` or `pkg/helpers.py` and its
  cycle (`pkg/big.py -> pkg/helpers.py -> pkg/big.py` or `pkg/helpers.py -> pkg/big.py -> pkg/helpers.py`), one finding
  per closing import, and no file changes

#### Scenario: Python move-module closing a cycle through a package is refused
- **WHEN** `pkg/x.py` holds `from pkg.a import mod` and `pkg/b/__init__.py` imports a name from `pkg.x`, and
  `move-module --module pkg/a/mod.py --dest pkg/b` runs
- **THEN** it exits 1 with `refactor.import-cycle` for `pkg/x.py`'s rewritten import, whose cycle runs through
  `pkg/b/__init__.py`

#### Scenario: An existing cycle is not a refusal
- **WHEN** `pkg/a.py` and `pkg/b.py` import each other at module level and a symbol moves between two other modules
  without adding an import on that cycle
- **THEN** the move proceeds as without the check

#### Scenario: Deferred and type-checking imports do not close a cycle
- **WHEN** a move adds an import whose target reaches the importer only through imports inside a function body or under
  `if TYPE_CHECKING:`
- **THEN** the move is not refused

#### Scenario: Two closing imports are both reported
- **WHEN** a move adds two imports, in different files, each closing a cycle
- **THEN** both findings are printed, sorted by path then line, and the exit code is 1

#### Scenario: TypeScript cycle of load-safe modules moves
- **WHEN** `src/big.ts` holds `const SEP = ","` and the function declarations `helper` (reading `SEP`) and `top`
  (calling `helper`), and `move-symbol --file src/big.ts --symbol helper --dest src/helpers.ts` runs
- **THEN** the move succeeds, leaving `src/big.ts` and `src/helpers.ts` importing each other

#### Scenario: TypeScript cycle that can break at load is refused
- **WHEN** `src/big.ts` holds `export const helper = (items: string[]): string => items.join(SEP)` and
  `export const DEFAULT = helper(["x"])`, and `helper` moves to `src/helpers.ts`
- **THEN** it exits 1 with `refactor.import-cycle-at-load`, whose `{at}` is the `DEFAULT` statement of `src/big.ts`

#### Scenario: TypeScript class extending across the cycle is refused
- **WHEN** `src/b.ts` imports `Base` from `./a` and declares `class Child extends Base`, and `foo` moves from `src/a.ts`
  to `src/b.ts`, adding `src/a.ts`'s import of `foo` from `./b`
- **THEN** it exits 1 with `refactor.import-cycle-at-load`, whose `{at}` is the `Child` declaration

#### Scenario: TypeScript type-only import does not close a cycle
- **WHEN** a move adds an import whose target reaches the importer only through `import type` declarations
- **THEN** the move is not refused

### Requirement: Python import-time imports
A Python import SHALL run at load when it is in a module body or a class body, including inside `if`, `try`, `with`
and loop statements. An import inside a function body, in the body of `if TYPE_CHECKING:` (the guard resolved as the
import-target walker resolves it), or in the body of `if __name__ == "__main__":` SHALL NOT. An import SHALL name a
target module: `import a.b.c` names `a.b.c`; `from P import n` names `P.n` when that is a project module, else `P`.
Its edges SHALL go to that target and to each ancestor package of the target that is not an ancestor package of the
importer.

#### Scenario: Plain dotted import
- **WHEN** `app/run.py` holds `import pkg.sub.mod` at module level
- **THEN** its import-time edges go to `pkg/sub/mod.py`, `pkg/sub/__init__.py` and `pkg/__init__.py`

#### Scenario: Own ancestor package
- **WHEN** `pkg/big.py` holds `import pkg.helpers` at module level
- **THEN** its import-time edge goes to `pkg/helpers.py` only

#### Scenario: Function-body import
- **WHEN** `pkg/a.py` imports `pkg.b` only inside a function
- **THEN** `pkg/a.py` has no import-time edge to `pkg/b.py`

### Requirement: TypeScript load-safe modules
A TypeScript import SHALL run at load when it is a static `import` or `export … from` declaration that is not
type-only (as the runtime-specifier walker decides), or an `import x = require(…)`; a dynamic `import()`, and a
`require()` call inside a function, SHALL NOT. A module SHALL be load-safe when its top level holds only: import and
export declarations; type aliases, interfaces, `declare` forms and namespaces holding no values; function declarations;
enums whose members are literals or absent; classes with no `extends` clause, no decorators and no static blocks, whose
static property initializers are inert and whose computed member names are literal; `var`, `let` and `const` declarations of plain
identifiers with inert or no initializers; `export default` of an inert expression or of a load-safe declaration; and
the `"use strict"` directive. An expression SHALL be inert when it is a literal, a template without substitutions, a
regular expression, a negated numeric literal, a function or arrow function, a class expression that is load-safe as a
class declaration, an object literal with no spread whose keys are literal and whose values are inert (methods and
accessors allowed), an array literal of inert elements with no spread, a type assertion, `satisfies`, non-null or
parenthesized form of an inert expression, or an identifier bound by a top-level declaration of the same module and
not by an import.

#### Scenario: Function declarations and a literal constant
- **WHEN** a module holds an import, `const SEP = ","` and function declarations
- **THEN** it is load-safe

#### Scenario: Top-level call
- **WHEN** a module holds `export const DEFAULT = helper(["x"])`
- **THEN** it is not load-safe

#### Scenario: Class with a base
- **WHEN** a module holds `class Child extends Base`
- **THEN** it is not load-safe

#### Scenario: Value read of an import
- **WHEN** a module holds `export const ALIAS = imported`, where `imported` is bound by an import
- **THEN** it is not load-safe

## MODIFIED Requirements

### Requirement: TypeScript refactors are computed per project
The TypeScript `trmv-refactor` SHALL load the tsconfig named by `index.yaml`'s `typescript.tsconfig` when set;
otherwise, as TypeScript's own tooling does, it SHALL look at the `tsconfig.json` files from the source file's
directory up to `<project>` and take the outermost one whose reference graph contains the file (a solution
config), else the nearest one. It SHALL load every project in that reference graph, each with its own compiler
options. `trmv-compliance` and `trmv-mock-lint` SHALL pick each input file's tsconfig the same way.
An `architecture/index.yaml` that exists but is not valid UTF-8 or not valid YAML SHALL be an error, never a reason
to fall back: a duplicate key SHALL be reported with the `c4.index-duplicate-key` wording, any other problem with
the `c4.index-invalid-yaml` wording, and the command SHALL exit as for a named tsconfig that does not exist. Only a
missing `index.yaml`, or one that names no tsconfig, SHALL fall back.
A source file SHALL belong to the first project in depth-first preorder that contains it; a file in no project
SHALL exit 1. A rename SHALL be computed in every project that contains or references the owning project. One
project's own edits SHALL be kept in that project's order, two inserts at one offset included; edits from several
projects SHALL be merged, identical ones once, and edits from two projects that differ on one span SHALL exit 1. The
whole change set SHALL be computed and validated before any write: overlapping edits, a move onto an existing path, or
a missing destination SHALL exit 1 with nothing written. A dry-run SHALL never write. The TypeScript used SHALL be the
twin's bundled one; target-repo code SHALL never be loaded.

#### Scenario: Rename across project references
- **WHEN** a solution tsconfig references `core` and `app`, `app` imports `foo` from `core`, and `foo` is renamed in `core`
- **THEN** the edits in both projects are printed

#### Scenario: tsconfig below the project root
- **WHEN** `index.yaml` names no tsconfig, `<project>` has no `tsconfig.json`, and `web/tsconfig.json`
  includes `web/src`
- **THEN** `trmv-refactor` and `trmv-compliance` on `web/src/a.ts` use `web/tsconfig.json`'s project and options

#### Scenario: Duplicate key in the index
- **WHEN** `architecture/index.yaml` repeats a key and `trmv-refactor`, `trmv-compliance` or `trmv-mock-lint` runs on a TS
  file
- **THEN** it prints `index.yaml is not valid YAML: ` followed by the duplicate-key message, exits as for a missing
  named tsconfig (1 for `trmv-refactor`, 2 for `trmv-compliance` and `trmv-mock-lint`) and writes nothing

#### Scenario: Invalid index YAML
- **WHEN** `architecture/index.yaml` is not valid YAML or not valid UTF-8 and `trmv-refactor` runs on a TS file
- **THEN** it prints `index.yaml is not valid YAML`, exits 1 and writes nothing

#### Scenario: Projects with different compiler options
- **WHEN** `app` uses a `paths` alias that `core` does not declare
- **THEN** the alias import in `app` is rewritten by the rename

#### Scenario: File outside every project
- **WHEN** `--file` names a TS file no project includes
- **THEN** it exits 1 with the outside-project finding

#### Scenario: Move onto an existing file
- **WHEN** `--apply move-module --module src/a.ts --dest lib` runs and `lib/a.ts` exists
- **THEN** it exits 1 with the collision finding and no file changes

#### Scenario: Two inserts at one offset from one project
- **WHEN** `src/big.ts` starts with `const SEP = ","`, `helper` reads `SEP`, and `move-symbol --file src/big.ts --symbol
  helper --dest src/helpers.ts` runs, so that the project inserts both an import and `export ` at offset 0
- **THEN** `src/big.ts` starts with the import followed by `export const SEP = ","`, and the exit code is not 1 for
  conflicting edits
