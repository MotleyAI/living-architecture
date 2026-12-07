# Item 3: the difference classes

Runs:
- **Corpus:** every Python-side `trmv-refactor` and `trmv-compliance --attr` conformance case (689 runs, 472 with a
  language-server session).
- **SLayer:** the DEV-1607 map and nine single renames on the SLayer copy (10 runs).

Each run is recorded under basedpyright 1.40.2. Its sessions are replayed request for request to each core, then the
command runs end to end on each core. Data: `differential-corpus.json`, `differential-slayer.json`
(`py/differential_run.py`). Adjudicating fixtures: `fixtures/classes`, `fixtures/keywords`; tests:
`tests/test_classes.py`, `tests/test_keywords.py`.

## Output (what a user sees: exit, edits, written files, findings)

| | ty | Pyrefly |
|---|---|---|
| Corpus runs with the same output | 673 of 689 (658 identical in every field, 15 more differ only in checker diagnostics) | 670 of 689 (653 + 17) |
| SLayer runs with the same output | 9 of 10 | 8 of 10 |
| Blind spots lost | 0 | 0 |

| Class | Verdict | ty | Pyrefly | Example | Fixture |
|---|---|---|---|---|---|
| H. The case injects a basedpyright failure (broken preload, no patch). The core does not fail. | not a resolution difference | 4 | 4 | `refactor-rename-pyright-failed` | (the case itself) |
| K. A keyword passed through `functools.partial(f, k=...)` | basedpyright right | 5 | 5 | `partial(kwonly, model_name="x")` is not renamed with `kwonly`'s parameter | `partial_kw.py`, plus a runtime test: the half-renamed call raises `TypeError` |
| T. A PEP 484 type comment (`# type: Storage`) | basedpyright right | 1 | 1 | `refactor-rename-keep-type-comment` | `type_comment.py` |
| D. Declarations of a symbol bound more than once (overloads, property getter and setter, global or local re-binding) | basedpyright right: a rename needs every declaration. The candidate makes trmv refuse, which is safe. | 0 | 5 corpus, 1 SLayer (the map: 3 entries) | `refactor-symbol-overloads`: Pyrefly answers one declaration per occurrence | `overloads.py` |
| A. An assignment to a declared member (`self.model = ...` in a pydantic validator) | basedpyright right: the assignment declares no new member. trmv refuses on a false stand-in, which is safe. | 1 SLayer | 1 SLayer | `ColumnRef.model`, `slayer/core/query.py:572` | SLayer |
| L1. An unannotated class constant (`FORMULA = "formula"`) | both defensible: basedpyright infers `Literal['formula']`, the cores `str` and report the valid call | 1 | 1 | `refactor-literal-class-constant-loop`: a leftover is reported | `class_const.py` |
| L2. Where a diagnostic of the Literal probe sits (a parameter default on the whole parameter, a list on the list) | both defensible: trmv refuses (`literal-unresolved`), which is safe | 2 | 0 | `refactor-literal-contexts` | the case |
| F. A pytest fixture parameter | both defensible: the cores resolve it to the fixture pytest injects | 1 | 1 | `refactor-stand-in-fixture-with` | `fixtures_test.py` |
| S. A keyword into an overriding `__init__(**kw)` of a pydantic subclass | both defensible: basedpyright answers the base's field, the cores the `**kw` carrier | 1 | 0 | `refactor-rename-field-kwargs-unrelated` | the case |
| U. A `type[T]` parameter's definition includes the TypeVar's declaration | basedpyright right: trmv then misses the key of `kind(**{"columns": []})` (a silent leftover) | 1 | 0 | `refactor-rename-keys-untyped-targets` | `type_var.py` |
| N. A receiver verdict `Never` (basedpyright) against `Unknown` (Pyrefly) | both defensible: the same sites are blind spots, only the label differs | 0 | 2 | `compliance-attr-blindspot-never` | the case |

Diagnostics-only differences, with no effect on output (ty 15 runs, Pyrefly 17):
- **Checker text:** rule names and messages (`reportArgumentType` against `invalid-argument-type`). ty 9 runs, Pyrefly 9.
- **Spans of probe diagnostics** that trmv does not act on. ty 6 runs, Pyrefly 8.

## Requests (the replay, request for request)

The 472 corpus runs with a session replay 2,924 calls per core. The fields that differ (ty 18,396, Pyrefly 18,335)
group into these causes, read from the sampled diffs:
- **Declaration extents.** basedpyright's span of an annotated parameter covers its annotation, the cores' the name.
  trmv reads only the start, so there is no effect. Both defensible. This is the largest group (`span.end`).
- **The bundled typeshed.** Each checker answers into its own typeshed copy, so paths and offsets in `builtins.pyi`,
  `typing.pyi` and the like differ. No effect.
- **Index cascade.** Answers are lists compared by position. One answer more or fewer shifts every later element.
  This is a consequence of the classes above, not a cause.
- **The classes of the output table**, at the request that produces them.

## What the cores map, so that the contract holds

Each item answers basedpyright's contract from the candidate's own API. These are not resolution differences.

- **ty:**
  - an attribute target `self.x` narrowed to its name;
  - a stub kept, not mapped to its source;
  - a callee's `__call__` overloads dropped;
  - an unresolved import's own binding dropped;
  - `*args` / `**kwargs` spans start at the stars;
  - a keyword taken by `**kwargs` is defined by its function;
  - `undefined-reveal` filtered;
  - basedpyright's `venvPath` / `venv`, `pythonVersion`, `extraPaths` and `stubPath` (default `typings`) translated into
    ty options.
- **Pyrefly:**
  - keyword declarations rebuilt from the callee's types (decision 23), a pydantic `**data` keyword to its field;
  - preset `default` (unconfigured, Pyrefly runs `basic`, which reports no Literal mismatch);
  - the project root as search path;
  - basedpyright's venv, else the project's `.venv`, as the interpreter;
  - an unresolved import's own binding dropped;
  - type definitions limited to the value's own classes;
  - `reveal_type` spans narrowed to the operand;
  - `unimported-directive` filtered;
  - lambda parameters typed from the trace;
  - every file the export reaches run to `Require::Everything`.
