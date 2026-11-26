# Why Python refactoring doesn't use rope

The Python `trmv-refactor` is built from three parts: basedpyright for everything a type decides, la's own static
resolver for everything that needs no types, and la's own edit writer. This page explains why that is the design
to choose for a verified refactoring tool, and why a general refactoring library such as
[rope](https://github.com/python-rope/rope) doesn't belong in it. rope is being removed from the Python twin; for
how `trmv-refactor` works today, see [Inside trmv-refactor](refactoring-internals.md).

## What the tool must be

`trmv-refactor` is a mutator whose output is never trusted, only verified: the type checker, the mock lint and the
tests decide whether a refactor left anything dangling. That requirement fixes the parts:

1. **A resolver that agrees with the gate.** Which occurrences of a name mean the renamed symbol must be decided
   by the same checker that later verifies the rename. Otherwise the rename and its check can disagree, and the
   disagreement shows up as noise the user has to sort out.
2. **A resolver for code the checker can't type or can't see.** A move only touches bare names, imports and
   module attribute chains (`pkg.mod.name`); a rename must also check that it doesn't change what any name means
   after the edit. Both are questions of Python's scoping and imports, not of types, and the second one is asked
   of edited text that exists only in memory.
3. **A writer of minimal edits.** Every edit replaces exactly a reference's span and never reflows a file, so the
   diff shows the refactor and nothing else, and a run writes every file or none.

## Why each part is what it is

### Types: basedpyright

basedpyright is the checker the gate runs, so a rename it resolves is a rename the gate agrees with. It runs once
per refactor in la's own environment, reads the project's configuration and interpreter, and exports every
occurrence of the renamed names with the declarations each one resolves to, its class's method resolution order
and whether its receiver is typed. Hierarchies, stand-ins, blind spots, keyed fields and member strings are all
read from that one export.

A library with its own inference resolves less. On a real 1,600-file project, rope's inference missed 1,677 sites
basedpyright resolves (keyword arguments, typed receivers, forward references) and found none basedpyright missed.
Jedi has the same limitation. A second type resolver only adds a second answer that must agree with the first.

### Names and imports: la's static resolver

The static resolver reads the project's own sources with Python's `ast` and resolves a name by its scope, its
`import` and `from` bindings, star imports with `__all__`, and attribute chains whose receiver is a module. It
never decides a member access; those need types and belong to basedpyright.

The tool needs this resolver regardless of anything else, because the check that a rename changes no name's
meaning has to run on edited text that isn't on disk. Once it exists, it is the right resolver for three more
jobs:

- **Names the checker resolves to nothing**, such as a script outside the checker's search path that imports from
  the project. The static resolver decides them. A site it can't resolve either is printed as a `leftover` line
  rather than silently skipped, because the gate can't catch that miss: the checker can't see the name before the
  rename or after it.
- **Moves.** `move-symbol` and `move-module` rewrite only bare names and module attribute chains, which is exactly
  this resolver's domain. Moves start no language server, so a move takes seconds, not a full type check.
- **Module renames.** A module is named only in imports and attribute chains. An alias that spells the module's
  own name (`import pkg.client as client`) follows the module, so the old name leaves the code entirely.

The alternatives are weaker here. A refactoring library brings a second scope model next to `ast` that must agree
with the first, and rope's model in particular is hand-listed per grammar node, so each new Python construct it
misreads refuses a file or produces a wrong edit until it is patched. LibCST's scope analysis is sound within a
module, but it is also a second syntax model, and its cross-module import resolution is thinner.

### Edits: la's writer

Every edit is a span replacement at a reference, computed over one snapshot of the files, identical edits merged,
written all or nothing with a check that no file changed since it was read. The imports a moved definition needs
at its destination come from the syntax tree: the source module's imports that the moved code reads, made
absolute, plus an import of the names it still reads from its old module, grouped as `__future__`, standard
library, third-party and project.

A library's change sets rewrite whole files and reformat imports, which hides the refactor in the diff. They also
work in the library's own view of the text, which for rope means line endings normalised to `\n` and offsets
converted back and forth.

## What a refactoring library would still offer

Speed to a first version, mostly through ready-made import handling for moves. That is a one-off saving. Its cost
is permanent: a patch layer over the library's internals, refusals that exist only because its parser can fail on
valid Python, and a third answer to "what does this name mean" next to the checker's and the static resolver's.

The design keeps one rule instead: basedpyright decides what a type decides, the static resolver decides what
scoping and imports decide, and neither does the other's job.

## How the change is made safely

Each part replaces rope's role beside the rope path it replaces. Both run over every Python refactor conformance
case, the unit fixtures and a real project's rename map, and their edit and finding sets are compared. Any
difference stops the work until it is explained; no golden is regenerated to absorb one. Renames move first, then
moves, and only then is rope removed with its patch layer and the `rope-walk` refusal and compliance check.

The output stays the same except for those `rope-walk` refusals, which can no longer happen, and the `leftover`
line for a name no resolver can resolve.
