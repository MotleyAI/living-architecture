## REMOVED Requirements

### Requirement: A Python walker gap is refused with a located finding
**Reason**: No Python refactor uses rope's walker any more, so no walker gap can occur.
**Migration**: None needed; a refactor that this requirement refused now runs like any other.

### Requirement: Python rope-walk compliance check
**Reason**: The check reported files rope's walker could not follow; with rope gone, `trmv-refactor` refuses no such file.
**Migration**: Drop `rope-walk` from any `trmv-compliance --select`; selecting it now exits 2 like any id no language lists.

### Requirement: Python refactors walk every source construct
**Reason**: Its walker-coverage clauses and two scenarios concern rope's walker, which is gone; a MODIFIED block cannot drop a scenario.
**Migration**: Replaced by "Python refactors handle every source construct" below: the same constructs, without rope.

### Requirement: A Python dry-run writes nothing
**Reason**: Its scenarios pin the absence of rope's `.ropeproject` folder, which nothing can create any more; a MODIFIED block cannot drop a scenario.
**Migration**: Replaced unchanged in substance by "A Python dry-run leaves the tree unchanged" below, with scenarios on the whole tree.

### Requirement: Cheap checks run before any reference search
**Reason**: Its walker-gap check and scenario concern rope's walker, which is gone; a MODIFIED block cannot drop a scenario.
**Migration**: Replaced unchanged in substance, without the walker-gap check, by "Resolution and checks run before any reference search" below.

### Requirement: Python moves resolve statically without rope
**Reason**: Its rope clauses and its "rope computes nothing" scenario concern a library that is gone; a MODIFIED block cannot drop a scenario.
**Migration**: Replaced unchanged in substance, without the rope clauses, by "Python moves resolve statically" below.

## MODIFIED Requirements

### Requirement: Compliance check sets are per language
Each language's `trmv-compliance` checks SHALL be listed in the language registry. Without `--select`, every
check of each file's language SHALL run. A selected id that no language lists SHALL exit 2; a selected id that
only another language lists SHALL not apply to a file. Python's checks SHALL be `untyped-def`,
`unannotated-attr`, `explicit-any`, `mock`, `attr-blindspot` and `string-blindspot`; TypeScript's SHALL
be `tsconfig`, `explicit-any`, `untyped-def`, `mock`, `attr-blindspot` and `string-blindspot`. The attribute checks,
`attr-blindspot` and `string-blindspot`, SHALL each run only when selected (or no `--select` is given) and `--attr
NAME` is given. A `--select` naming an attribute check without `--attr` SHALL print `compliance.attr-required`,
`{check}` the first attribute check `--select` names, on stderr and exit 2; `--attr` with a `--select` that names
no attribute check SHALL print `compliance.attr-unselected` on stderr and exit 2. Every kind a `trmv-compliance`
finding prints, other than `parse-error`, SHALL be a registry check id. On files that reference no
`Any`, Python's output without `--attr` SHALL be unchanged.

#### Scenario: Python default unchanged
- **WHEN** `trmv-compliance pkg` runs without `--select` and without `--attr` in a Python repo whose files reference no
  `Any`
- **THEN** stdout equals today's golden

#### Scenario: Python default reports Any
- **WHEN** `trmv-compliance pkg/a.py` runs without `--select` and `pkg/a.py` has `def f(x: Any) -> None`
- **THEN** the `explicit-any` finding for that line is printed and the exit code is 1

#### Scenario: Language-specific id
- **WHEN** `trmv-compliance --select tsconfig pkg/a.py` runs
- **THEN** nothing is reported and the exit code is 0

#### Scenario: Python-only id on a TypeScript file
- **WHEN** `trmv-compliance --select unannotated-attr web/a.ts` runs through either twin
- **THEN** nothing is reported and the exit code is 0

#### Scenario: Selecting attr-blindspot
- **WHEN** `trmv-compliance --select attr-blindspot --attr formula pkg` runs on files with untyped `def` parameters
  and untyped `.formula` receivers
- **THEN** only `attr-blindspot` lines are printed and the exit code is 1

#### Scenario: attr-blindspot without --attr
- **WHEN** `trmv-compliance --select attr-blindspot pkg` runs
- **THEN** stderr is `compliance.attr-required` naming `attr-blindspot`, stdout is empty and the exit code is 2

#### Scenario: --attr outside the selection
- **WHEN** `trmv-compliance --select untyped-def --attr formula pkg` runs
- **THEN** stderr is `compliance.attr-unselected`, stdout is empty and the exit code is 2

#### Scenario: Selecting string-blindspot
- **WHEN** `trmv-compliance --select string-blindspot --attr formula pkg` runs on files holding `o.formula` and
  `getattr(o, "formula")` with `o: Any`
- **THEN** only the `string-blindspot` line of the `getattr` call is printed and the exit code is 1

#### Scenario: Selecting attr-blindspot leaves string forms out
- **WHEN** `trmv-compliance --select attr-blindspot --attr formula pkg` runs on the same files
- **THEN** only the `attr-blindspot` line of `o.formula` is printed

#### Scenario: string-blindspot without --attr
- **WHEN** `trmv-compliance --select string-blindspot pkg` runs
- **THEN** stderr is `compliance.attr-required` naming `string-blindspot`, stdout is empty and the exit code is 2

#### Scenario: Both attribute checks by default
- **WHEN** `trmv-compliance --attr formula pkg` runs without `--select` on the same files
- **THEN** both lines are printed, sorted by path, line and column

### Requirement: Every refusal of a run is reported in one report
A run SHALL refuse once, with every refusal it found: those of `resolve` and `checks` as one report before any
reference search, else every refusal found while computing the entries. An unresolved
base SHALL be recorded and the run SHALL go on. Once every entry's edits are final, site resolution
SHALL decide every `--keep`, `--with` and `--without` site exactly (see the `--keep` and stand-in requirements); it
SHALL be skipped after a `--fail-fast` stop and, in the Python twin, when an entry failed while computing. When it
finds a refusing site finding, the run SHALL stop there, before `conflicts`, and report. Otherwise, after
`conflicts`, every site two entries rewrite differently SHALL be reported, or, when there is none, each entry's
first name conflict (each distinct finding once).

Each refusal SHALL be printed once. A group's refusals (its entries' failures while computing, retarget refusals,
blind spots, stand-ins) SHALL be printed under its `[rules]` line only. The final report SHALL hold only what no
`[rules]` line printed: the failures of entries whose group printed no line (a module entry's, or an entry's after
a `--fail-fast` stop before `rules`) by entry index; name conflicts by entry index; map conflicts in path, line
and column order; then the site findings
(`refactor.not-stand-in` for the `--with` and then the `--without` sites, then `refactor.computed-stand-in`, then
the keep findings, each in command-line order); then the `refactor.blindspots` line when blind spots refuse. With
nothing to hold, the final report SHALL print nothing. The run's exit code SHALL be the highest of all its
refusals', wherever they were printed, 2 for an invalid or duplicate map entry (`refactor.map-invalid`,
`refactor.map-duplicate`), a locator or a site finding, and 1 otherwise, `refactor.map-conflict` included. A file
that changed while the run read it, a write that failed, a checker that failed while computing, and a map document
that cannot be read SHALL still stop the run at once.

A refusal of one entry SHALL be printed as `refactor.entry-refusal`: the entry's label (`refactor.progress-entry`, or
`refactor.progress-entries` with every map index merged into it), its locator as the map writes it (`FILE:LINE:COL`,
`FILE:LINE`, `FILE SYMBOL`, `FILE offset N`, or a module entry's path, FILE relative to `--project`), then the
finding. This SHALL hold for every resolution failure, every failure of an entry while computing, and every
`refactor.name-conflict` of `rename`, `retarget` and `rename-map`, whichever check finds it. A name conflict SHALL
belong to the entry whose new name it names; when the renamed declarations of two or more entries meet, to the
latest of them, naming the earliest one's first declaration. Findings that name their entries themselves
(`refactor.map-invalid`, `refactor.map-duplicate`, `refactor.map-conflict`, `refactor.map-module-unsupported`),
a group's other refusals under its `[rules]` line, and findings of the run as a whole (sites, keeps, `--stub`, the
checker, the config, a write) SHALL be printed as they are. `move-symbol` and `move-module` have no entries and
SHALL print their findings as they are.

#### Scenario: Retarget refusal and blind spot together
- **WHEN** a map's retarget entry meets an overriding member and its rename entry meets an untyped receiver
- **THEN** each is printed once, under its group's `[rules]` line, the final report is the `refactor.blindspots`
  line, and the exit code is 1

#### Scenario: Late unmatched keep with other refusals
- **WHEN** `--keep src/a.py:5` names a code line spelling the old name where no edit lands, and an entry meets an
  untyped receiver
- **THEN** stderr holds the blind spot once, under its group's `[rules]` line, no `[conflicts]` line, and a final
  report of the keep finding naming `src/a.py:5` and then the `refactor.blindspots` line; the exit code is 2

#### Scenario: Unneeded keep and unmatched line keep together
- **WHEN** a rename passes an unneeded `--keep src/compat.py` and a line keep `--keep src/a.py:5` that matches nothing
- **THEN** stderr holds `refactor.keep-unneeded` naming `src/compat.py`, then the final report with the line keep's
  finding, no `[conflicts]` line, and the exit code is 2

#### Scenario: Unneeded keep with a blind spot
- **WHEN** a rename passes an unneeded `--keep src/compat.py` and an entry meets an untyped receiver
- **THEN** stderr holds the blind spot under its group's `[rules]` line, then `refactor.keep-unneeded`, then
  `[conflicts]`, then the `refactor.blindspots` line, and the exit code is 1

#### Scenario: Two map conflicts
- **WHEN** two pairs of entries each rewrite one site differently
- **THEN** stderr lists `refactor.map-conflict` for both sites in path order and the exit code is 1

#### Scenario: Stand-in printed once
- **WHEN** a one-entry map renames `A.m` and an unrelated class `B` declares `m`
- **THEN** stderr holds the `refactor.stand-in` line once, under `[rules 1/1]`, then `[conflicts]` and nothing
  after it, and the exit code is 1

#### Scenario: Literal-unresolved printed once
- **WHEN** a `Literal` member rename meets a site the checker needs the old value at
- **THEN** stderr holds that `refactor.literal-unresolved` line once and the exit code is 1

#### Scenario: Entry failing while it is computed
- **WHEN** entries 1 and 2 of a map share an old name and entry 2's new name is a keyword
- **THEN** the group's `[rules]` line is followed by `refactor.entry-refusal` for entry 2 holding
  `refactor.cannot-rename`, printed once, and the exit code is 1

#### Scenario: Name conflict names its entry
- **WHEN** entry 2 of a map renames a module-level `old` to `next` and a function binds a local `next` and reads `old`
- **THEN** stderr ends with `refactor.entry-refusal` for entry 2 and its locator, holding the `refactor.name-conflict`
  finding

#### Scenario: Single rename names entry 1
- **WHEN** `rename --file F --line 2 --col 11 --new-name n` points at a keyword
- **THEN** stderr ends with `refactor.entry-refusal` for `entry 1 (F:2:11)` holding `refactor.cannot-rename`, as the
  one-entry map prints it

### Requirement: Python refactors resolve every occurrence from one occurrence index
A Python `trmv-refactor` `rename`, `rename-map` or `retarget` of symbols other than modules, and Python
`trmv-compliance --attr`, SHALL resolve every occurrence of the old names from one occurrence index of the run: for each
occurrence of an old name in the candidate files (the project's Python sources whose text holds an old name, or a
string constant equal to one under any escaped spelling), its kind (name, member access, keyword argument, dict-literal
key, string-member name, dotted patch target, `Literal`-typed string, forward-reference string, `__all__` entry, import
alias or re-export), the declarations the checker resolves it to (aliases followed, every overload) with every
import-alias or re-export binding it passes through on the way, each with the class declaring it and that class's MRO, and for an access or a string-member object whether the checker types its
receiver. la's language server SHALL export the index in a number of requests that does not depend on the number of
entries or occurrences, and SHALL answer no find-all-references request and no per-occurrence position query for it.

A name, import or
alias occurrence of an old name that the checker resolves to no declaration SHALL be resolved by Python's scoping
rules and the project's own modules, without importing or running them: one that resolves to a declaration the rename
renames SHALL be renamed; one that resolves to another declaration SHALL be left; one that resolves to nothing (a name
bound nowhere, or bound by an import of a module neither the checker nor the project's source folders hold) SHALL be
left and listed with the `refactor.unresolved-name` finding on stderr, which does not change the exit code. These lines
SHALL be printed with the leftovers, sorted by path, line and column, and a `--keep` covering a line SHALL drop its
line.

The export SHALL run under the same verification as la's pyright#11919 patch: a basedpyright version it is not
verified for, or a hook that does not match the bundle exactly, SHALL make `trmv-refactor` print the
`refactor.pyright-failed` finding on stderr, write nothing and exit 1, and `trmv-compliance --attr` print
`compliance.pyright-failed` and exit 2. An exported span that does not slice to the old name's spelling in the file as
read SHALL be refused the same way. The language server SHALL start only when the run needs it, and at most once per
run; a run whose every entry is a module rename, `move-symbol` and `move-module` SHALL NOT start it.

#### Scenario: Export cost does not grow with entries
- **WHEN** a `rename-map` of one entry and a `rename-map` of ten entries run over the same project
- **THEN** both send the same number of export requests, neither sends a references, hover or definition request per
  occurrence, and each prints the same diff as the equivalent single renames merged

#### Scenario: Every member occurrence kind
- **WHEN** field `Model.columns` of a Pydantic model is renamed in a project holding a read `m.columns` with
  `m: Model`, a keyword `Model(columns=[])`, a dict key `Model.model_validate({"columns": []})`,
  `getattr(m, "columns")`, `patch.object(Model, "columns")` and `patch("pkg.mod.Model.columns")`
- **THEN** each of them is renamed, and the output is byte-identical to the output before this change

#### Scenario: Every name occurrence kind
- **WHEN** module-level class `Rec` of `pkg/mod.py` is renamed in a project holding a forward reference `x: "Rec"`, an
  `__all__` entry `"Rec"`, `from pkg.mod import Rec as R`, and a package `__init__.py` re-exporting it with
  `from pkg.mod import Rec` that another module imports from the package
- **THEN** every `Rec` among them is renamed while the alias `R` and its uses stay, and the output is byte-identical
  to the output before this change

#### Scenario: Entry located on an import alias
- **WHEN** `pkg/compat.py`'s `from pkg.core import Model as AcmeModel` is retargeted to `Model`, `pkg/use.py` imports
  `AcmeModel` from `pkg.compat`, and `pkg/other.py` declares its own `from pkg.core import Model as AcmeModel`
- **THEN** the import and the use in `pkg/use.py` are retargeted, `pkg/other.py` is unchanged, and
  `refactor-retarget-reexport-form`'s output is byte-identical to the output before this change

#### Scenario: Overloads, super() and Protocol members
- **WHEN** an overloaded method, a method called through `super().name(...)` in an override, and a member of a
  `Protocol` that a class implements by inheritance are each renamed
- **THEN** every overload signature, the `super()` call and the protocol's and implementer's declarations are renamed

#### Scenario: Import the checker cannot resolve
- **WHEN** `pkg/a.py`'s `foo` is renamed and `scripts/use.py` holds `from pkg.a import foo` and `foo()`, while the
  project's checker configuration does not put the project root on its search path, so basedpyright resolves neither
- **THEN** both occurrences in `scripts/use.py` are renamed, as Python's import rules over the project's source
  folders resolve them

#### Scenario: Name nothing resolves
- **WHEN** `lib/a.py`'s `foo` is renamed and `scripts/use.py` holds `from acme.a import foo` and `foo()`, where no
  source folder of the project holds `acme` and the checker resolves neither
- **THEN** both lines of `scripts/use.py` are unchanged, stderr lists `refactor.unresolved-name` for line 1 and for
  the line of the call after the diff, and the exit code is 0

#### Scenario: Unresolved name kept
- **WHEN** the same rename passes `--keep scripts/use.py`
- **THEN** no `refactor.unresolved-name` line is printed for `scripts/use.py`

#### Scenario: A resolved local is not listed
- **WHEN** `pkg/a.py`'s module-level `foo` is renamed and another function binds its own local `foo` and reads it
- **THEN** the local and its read are unchanged and no `refactor.unresolved-name` line names them

#### Scenario: Unverified checker
- **WHEN** a rename runs with a bundled basedpyright version the export is not verified for
- **THEN** stderr is the `refactor.pyright-failed` finding followed by its cause, the exit code is 1 and every file of
  the project is unchanged

#### Scenario: Positions after astral characters and CRLF in every kind
- **WHEN** each occurrence kind of "Every member occurrence kind" and "Every name occurrence kind" sits in a module with CRLF line endings, a lone `\r`, and
  astral characters before it on its line
- **THEN** exactly the old name is replaced at each, and the line endings are kept

#### Scenario: No server for a module move
- **WHEN** `move-module` or a module rename runs
- **THEN** no language server starts

## ADDED Requirements

### Requirement: Python refactors handle every source construct
The Python `trmv-refactor` SHALL refactor every construct of the Python versions the package supports like any other
code, including:
- annotations of parameters, `*args`, `**kwargs` and returns, in `def` and `async def`;
- `lambda` parameters of every kind;
- PEP 695 type parameters with bounds and defaults;
- class keywords;
- the `else` of `try/except/else/finally`;
- string literals with `rb`-style prefixes;
- f-strings implicitly concatenated with other literals;
- f-strings and t-strings whose text holds quote characters, triple quotes included;
- Python 3.14 t-strings.

Source positions SHALL be compared in characters, so non-ASCII text anywhere in a module SHALL NOT break a
refactor.

#### Scenario: Annotated parameter with a keyword default inside the annotation
- **WHEN** `trmv-refactor rename` runs on a project whose module holds `async def probe(p: Annotated[_Payload | None, Field(description="param text")] = None) -> str:`
- **THEN** it prints the rename's diff and exits 0

#### Scenario: f-string concatenated with a literal holding a parenthesis
- **WHEN** a module of the project holds `c = g(f"{d}" "(")`, or a call whose argument is `"…'QueryFinish' "` followed by `f"AND user = '{u.name}' "` and `"AND query LIKE '%getSetting(%readonly%'"`
- **THEN** a rename in that project prints its diff and exits 0

#### Scenario: f-string holding a triple quote
- **WHEN** a module of the project holds `f"#!/bin/sh\n'''exec' '{sys.executable}' \"$0\" \"$@\"\n' '''\n{body}"`, and another holds `f'{a}"""{b}'`
- **THEN** a rename of a name used in both prints every occurrence and exits 0

#### Scenario: Class keywords and try-else-finally
- **WHEN** a module holds `class A(B, metaclass=M, x=")"):` and a `try` with `except`, `else` and `finally` blocks whose bodies hold strings with parentheses
- **THEN** a rename of a name used in both prints every occurrence and exits 0

#### Scenario: t-string on Python 3.14
- **WHEN** the twin runs on Python 3.14 and a module holds `f(t"{a}(", ")")`
- **THEN** a rename of `a` prints its diff and exits 0

#### Scenario: Non-ASCII text before an annotation
- **WHEN** a module holds `def f(s: str = "😀", p: A[F(d="(")] = None) -> str: ...`
- **THEN** a rename of `p` prints its diff and exits 0

### Requirement: A Python dry-run leaves the tree unchanged
The Python `trmv-refactor` without `--apply` SHALL leave the project tree unchanged. With `--apply`, it SHALL change only the files the refactor rewrites,
creates, moves or deletes, and the type-check baseline it realigns.

#### Scenario: A dry-run leaves the tree unchanged
- **WHEN** `trmv-refactor rename --file pkg/a.py --symbol foo --new-name bar` runs in a committed project
- **THEN** `git status` shows no change: no file is modified, created or deleted

#### Scenario: An apply changes only the refactored files
- **WHEN** the same rename runs with `--apply`
- **THEN** `git status` lists only the renamed files

### Requirement: Resolution and checks run before any reference search
Resolving every entry's locator SHALL search no references. Every resolution failure SHALL be collected with its entry
index, not stop the run: unresolved or ambiguous symbol paths, an out-of-range line, column or offset, a location that
cannot be renamed, a module rename's new name that cannot name a module (Python: no identifier, or a keyword;
TypeScript: as the TypeScript module-rename requirement defines) as `refactor.cannot-rename`, a retarget out of scope,
a literal value that cannot be written, a TypeScript file outside every project. Duplicate entries SHALL be found among
the resolved entries only. Each resolution failure SHALL be printed as `refactor.entry-refusal`, naming its
entry and locator (see the one-report requirement).

The `checks` phase SHALL then run, before any reference search:
- every `--keep`, `--with` and `--without` SHALL name, a relative PATH resolved against `--project`, an existing file
  or directory under the project, and a `:LINE`
  a line of an existing file, else `refactor.site-missing` naming the option and the site;
- every line keep (`--keep PATH:LINE`) SHALL name a line, in a file the run can edit (a source of its language, and
  with `--docs` a prose file), whose text holds an entry's old name or a retarget entry's target name, either as
  written (with identifier escapes decoded, and NFKC-normalized for Python) or in the value of a string literal
  starting on that line; or lie in a file the refactor moves; else `refactor.keep-unmatched`. Without `--docs`, a
  spelling inside a comment SHALL NOT count, except in a Python type comment (a comment whose text after `#` and
  optional whitespace starts with `type:`). When an entry that did not resolve spells no name in its locator, or an
  entry renames a `Literal` member, this check SHALL be skipped. A whole-file or directory keep SHALL get no check
  here beyond the site check;
- when every entry is a module rename, each `--with` and `--without` site SHALL be refused with
  `refactor.not-stand-in`;
- `--stub` SHALL be checked as the Python module-rename requirement defines, and refused in a TypeScript run as the
  TypeScript module-rename requirement defines;
- each module rename whose new name is already taken in the code before the refactor (Python: its package binds it, as
  the Python module-rename requirement defines; TypeScript: as the TypeScript module-rename requirement defines) SHALL
  be refused with `refactor.name-conflict`, exit 1;
- each `new_name` entry of a symbol other than a module SHALL be checked in the scope that declares it (a member:
  the type declaring it, in TypeScript on its own static or instance side; a parameter or local: its own scope; a
  top-level name: its module), and refused with `refactor.name-conflict`, exit 1, when that scope declares the new
  name and no other entry renames every such declaration to another name (naming the first such declaration), or
  when another entry renames a declaration of that scope to the same new name (the later entry's finding, naming the
  earlier entry's first declaration). This check SHALL refuse only what the name-conflict check over the computed
  edits would refuse: declarations that the language lets share a scope under one name (TypeScript declarations
  that merge or whose meanings are disjoint, overloads) SHALL NOT be refused; a pair SHALL be left to `conflicts`
  when a `--keep` covers the line of either declaration, or when the resolved entries do not decide whether the
  name is freed. Conflicts through inheritance, imports or references SHALL be found in `conflicts`;
- Python: the language server SHALL start for `rename`, `retarget` and `rename-map` unless every entry is a module
  rename, or its occurrence index is cached and no entry renames a `Literal` member, and when the baseline phase will run, the configured checker SHALL run once on one source of the refactor; a failure SHALL be reported with its
  cause;
- in both twins, when the refactor's language has its baseline file at the repo root, the repo config SHALL be
  readable and valid, else its error SHALL be reported as the config loader words it, exit 2.

Each `--keep`, `--with` and `--without` argument SHALL get at most one finding; a failure in `checks` SHALL replace its
later exact check. When `resolve` or `checks` found anything, the run SHALL print nothing on stdout, print every
finding on stderr (resolution findings by entry index, site findings in command-line order, the `--stub` finding,
module and own-scope name conflicts by entry index, then checker findings), print no `[references]` line, write
nothing, and exit with the highest exit code of its findings.

#### Scenario: Missing keep path
- **WHEN** a rename passes `--keep src/gone.py`
- **THEN** stderr is `[resolve]`, `[checks]` and `refactor.site-missing` naming `--keep src/gone.py`, the exit code is
  2 and no file changes

#### Scenario: Keep line past the end
- **WHEN** `--keep src/a.py:99` names a line past the end of a 20-line file
- **THEN** stderr ends with `refactor.site-missing` naming `--keep src/a.py:99` and the exit code is 2

#### Scenario: Keep holding no old name
- **WHEN** `--keep architecture` names a directory whose files never spell the renamed name
- **THEN** the checks pass, `refactor.keep-unneeded` naming it is printed at site resolution and the exit code is 0

#### Scenario: Every bad keep at once
- **WHEN** a rename passes three keeps, one missing and two line keeps whose lines hold no old name
- **THEN** stderr lists all three findings in command-line order and the exit code is 2

#### Scenario: Comment-only line keep without --docs
- **WHEN** `--keep src/a.py:9` names a line whose only spelling of the old name is in a comment (a trailing comment
  or a line of a multi-line comment), without `--docs`
- **THEN** stderr ends with `refactor.keep-unmatched` naming `src/a.py:9`, no `[references]` line is printed and the
  exit code is 2

#### Scenario: Comment-only line keep with --docs
- **WHEN** the same keep runs with `--docs` and `--apply`, and the rename's `--docs` pass rewrites mentions of the old
  name in comments
- **THEN** the checks pass, every other mention is rewritten, line 9 is unchanged and the exit code is 0

#### Scenario: Python type comment counts as code
- **WHEN** `--keep src/a.py:4` names a line whose only spelling of the old name is in `# type: Old`, without `--docs`
- **THEN** the check passes and the run goes on to `references`

#### Scenario: Missing classification site
- **WHEN** a member rename passes `--with src/gone.py:3` and `--without src/a.py:400`
- **THEN** stderr lists `refactor.site-missing` for both, no `[references]` line is printed and the exit code is 2

#### Scenario: Unresolved entries listed together
- **WHEN** map entries 2 and 4 name symbols their files do not declare
- **THEN** stderr lists `refactor.symbol-unresolved` for entry 2 and then for entry 4, each inside
  `refactor.entry-refusal` naming its entry and locator, and the exit code is 2

#### Scenario: Taken module name before any search
- **WHEN** a map renames function `f` and module `pkg/a.py` to `b`, where `pkg/b.py` exists; or function `f` and module
  `src/a.ts` to `b`, where `src/b.ts` exists
- **THEN** stderr is `[resolve]`, `[checks]` and `refactor.name-conflict` naming `pkg/b.py` or `src/b.ts` line 1, no
  `[references]` line is printed, the exit code is 1 and nothing changes

#### Scenario: Invalid module new name before any search
- **WHEN** `rename --file pkg/a.py --new-name a/b` or `rename --file src/a.ts --new-name a/b` runs
- **THEN** stderr is `[resolve]`, `[checks]` and `refactor.cannot-rename`, no `[references]` line is printed, the exit
  code is 1 and nothing changes

#### Scenario: Unresolved entry and bad keep
- **WHEN** entry 1 does not resolve and `--keep src/gone.py` is passed
- **THEN** stderr lists the entry's finding and then `refactor.site-missing`, and the exit code is 2

#### Scenario: Keep matched by an escaped spelling
- **WHEN** `--keep src/a.py:7` names a line whose only spelling of the old name is an escaped string literal
- **THEN** the check passes and the run goes on to `references`

#### Scenario: Keep on a retarget's import line
- **WHEN** a TypeScript retarget passes `--keep` on an import of the target that the retarget removes as a duplicate
- **THEN** the check passes and the import line is unchanged

#### Scenario: Keep of a prose file needs --docs
- **WHEN** `--keep README.md:3` names a line of a prose file that mentions the old name
- **THEN** the check passes with `--docs`, and without it stderr is `refactor.keep-unmatched` naming it

#### Scenario: Checker that cannot run
- **WHEN** `commands.typecheck.python` names a command that exits 2 with a message on stderr, and the baseline file
  exists
- **THEN** stderr ends with `refactor.baseline-failed` and its cause, no `[references]` line is printed and the exit
  code is 1

#### Scenario: Unreadable config
- **WHEN** a rename runs where the language's baseline file exists and `living-architecture.yaml` is not valid YAML
- **THEN** stderr ends with the config error, no `[references]` line is printed, the exit code is 2 and no file
  changes

#### Scenario: Entries that cannot be located
- **WHEN** a three-entry map's entry 2 is `{file: pkg/c.py, line: 2, col: 11}` on a keyword and its entry 3 is
  `{file: pkg/c.py, line: 2, col: 5}` on whitespace
- **THEN** stderr is `[resolve]`, `[checks]`, then `refactor.entry-refusal` for `entry 2 (pkg/c.py:2:11)` and for
  `entry 3 (pkg/c.py:2:5)`, each holding `refactor.cannot-rename`, and the exit code is 1

#### Scenario: Collision in the declaring scope found before any search
- **WHEN** a map renames member `Q.measures` to `metrics` where `Q` declares `metrics`, parameter `f(x)` to `y` where
  `f` has a parameter `y`, a local `a` of `g` to `b` where `g` binds `b`, and top-level `one` to `two` where the
  module binds `two`, and no entry renames any of the existing names
- **THEN** stderr is `[resolve]`, `[checks]` and four `refactor.name-conflict` findings, one per entry in entry order,
  each inside `refactor.entry-refusal` and naming the existing declaration's line; no `[references]` line is printed
  and the exit code is 1

#### Scenario: Python member declared through self
- **WHEN** a Python map renames `C.old` to `fresh` where a method of `C` assigns `self.fresh`
- **THEN** the map is refused in `checks` with `refactor.name-conflict` naming the line of that assignment

#### Scenario: Names the language lets share a scope
- **WHEN** a TypeScript map renames interface `A` to `B` where the module declares a function `B` and no type `B`;
  or renames instance method `C.a` to `b` where `C` declares a static `b`; or renames a `let x` of one block to `y`
  where a sibling block declares `y`
- **THEN** the checks pass and each rename applies

#### Scenario: Python scopes that do not collide
- **WHEN** a Python map renames a function's local `a` to `b` where only a nested function, a comprehension in it or
  a class nested in it binds `b` and none of them reads `a`
- **THEN** the checks pass and the rename applies

#### Scenario: Kept declaration left to the conflicts phase
- **WHEN** a map renames `Q.measures` to `metrics` where `Q` declares `metrics`, with `--keep` on the line declaring
  `Q.measures`
- **THEN** stderr holds a `[references]` line: the `checks` phase refuses nothing for that pair

#### Scenario: Sites from outside the project
- **WHEN** `trmv-refactor --project proj rename-map ...` runs from the directory holding `proj` with
  `--keep pkg/a.py:7`, `--with pkg/b.py:5` or `--without pkg/b.py:5`, each a path under `proj`
- **THEN** each site is found; the same run with `--keep proj/pkg/a.py:7` prints `refactor.site-missing`, exit 2

### Requirement: Python moves resolve statically
A Python `move-symbol` or `move-module` SHALL locate the moved symbol or module and resolve every occurrence of its name
by Python's scoping rules over the project's own modules, without importing or running them. It SHALL start no language
server. Output SHALL be byte-identical to the output before this
change on every input that move-symbol's locator rules accept and where that output was valid Python that kept every
reference bound. A move whose source module's name more than one file of the project holds SHALL exit 1 with the
ambiguous-module finding naming the module and its files, and write nothing. When a file's declared encoding cannot hold
the text a move gives it, the move SHALL exit 1 with the unencodable finding naming the file and the encoding, and write
nothing.

#### Scenario: No server for a symbol move
- **WHEN** `move-symbol` runs, with or without `--apply`
- **THEN** no language server starts

#### Scenario: Existing goldens unchanged
- **WHEN** every Python `move-symbol` and `move-module` conformance case that existed before this change runs
- **THEN** its stdout, stderr, files and exit code equal its golden

#### Scenario: Use through a package that binds the module itself
- **WHEN** `move-module` moves `pkg/sql/client.py` to `pkg/database`, `pkg/sql/__init__.py` holds `from . import
  client` (at module level, or inside an `if` or `try` block) or defines a module-level `__getattr__`, and a file
  uses `sql_pkg.client.X` after `import pkg.sql as sql_pkg`
- **THEN** the use is unchanged and no import is added for it

#### Scenario: Use through a submodule attribute only
- **WHEN** the same move runs, `pkg/sql/__init__.py` binds no `client`, and a file has `import pkg.sql` and uses
  `pkg.sql.client.X`
- **THEN** the use becomes `pkg.database.client.X` and `import pkg.database.client` is added on the line after
  `import pkg.sql`

#### Scenario: Module name held twice
- **WHEN** source folders `src1` and `src2` both hold `pkg/a.py`, and `move-module` moves `src1/pkg/a.py`
- **THEN** it exits 1 with the ambiguous-module finding naming `pkg.a` and both files, and no file changes

#### Scenario: Destination encoding cannot hold the moved code
- **WHEN** `move-symbol` moves a function returning `"€"` into a destination declaring `# coding: ascii`
- **THEN** it exits 1 with the unencodable finding naming the destination and `ascii`, and no file changes
