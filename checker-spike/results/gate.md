# Item 4: the gate and the index on different checkers

Data: `results/gate.json`, written by `py/gate_run.py --tools <tools>/bin` (the dangling fixture, the `fixtures/gate`
edit cases, the SLayer edit). `py/gate_edit.py` runs the SLayer edit alone.

## Gate stays basedpyright, index from a core

Each item 3 class where basedpyright is right, with the ty index and the basedpyright gate:

| Class | Result |
|---|---|
| K. `functools.partial` keyword | The gate catches it: `No parameter named "model_name"` (`reportCallIssue`). Case `refactor-rename-param-keyword-only-apply` under ty, `--apply`, then basedpyright on the result. |
| T. Type comment | The gate catches it: `"Storage" is not defined` (`reportUndefinedVariable`). The rename itself reported "clean". Fixture `fixtures/classes`, `type_comment.py`. |
| U. Dict key into `kind(**{...})` | No checker sees it. basedpyright's index reports it as a leftover; ty's is silent. This weakens "every site not renamed is reported", not "green means no dangling reference". |
| D, A. Refusals | Nothing is edited. |

No counter-example to "green means no dangling reference that basedpyright can see" in item 3's classes.

## The edit cases (`fixtures/gate`)

Each case: the checker writes its own baseline on `before.py`, then checks `after.py` against it. Expected: the edit's
error shows, except in `shifted`, which has none.

| Case | basedpyright | ty | Pyrefly `column` (default) | Pyrefly `column-ordered` | Pyrefly `concise-description` |
|---|---|---|---|---|---|
| `unknown_attribute` | shown | shown | shown | shown | shown |
| `implicit_override` (rule set to error) | shown | shown | shown | shown | shown |
| `optional_receiver`: `m.measures` on `Model \| None`, field renamed | shown | shown | **hidden** | **hidden** | shown |
| `repeated_site`: a second `m.missing` beside a baselined one | shown | shown | **hidden** | shown | **hidden** |
| `shifted`: the baselined error moves down | hidden | hidden | hidden | hidden | hidden |
| `dunder_all`: `measures` deleted, still in `__all__` | **nothing** (a warning) | **nothing** (no rule) | error | error | error |

- **Pyrefly's baseline cannot be a sound gate in any mode.** Its entries are (path, rule, start column), plus the message
  in `concise-description`. There is no line count or end column.
  - `column` matches by membership: any number of new errors with a baselined key pass.
  - `optional_receiver`: Pyrefly reports the `None` member access and the renamed field under one rule,
    `missing-attribute`, at one column. So the dangling reference has the key of the error that was already there.
  - `concise-description` keys on the message, so a repeated site with the same message passes.
- **ty's baseline is basedpyright's format:** rule, start and end column, line count, matched in order per file. It is
  marked preview.
- **`__all__`:** basedpyright reports `reportUnsupportedDunderAll` as a warning. ty 1.2.0 has no rule for it. Pyrefly
  reports `bad-dunder-all` as an error.

## The dangling fixture

`results/gate.json` `dangling`: basedpyright `standard` 5 of 6. Pyrefly reaches 5 with `preset = "default"`. ty reaches
5 with `analysis.return-type-inference = "always"`. The sixth is a `getattr` string, which no checker sees.

## The SLayer edit (DEV-2587's 43% gap)

`SlayerModel.measures` renamed at its declaration only (`slayer/core/models.py:797`), on a scratch copy of the SLayer
copy, each checker's CLI over `slayer` and `tests`:

| | Before | After | New | New by rule | Files | basedpyright-only lines |
|---|---|---|---|---|---|---|
| basedpyright (SLayer's config, `basic`) | 109 | 483 | 374 | `reportAttributeAccessIssue` 273, `reportCallIssue` 101 | 140 | – |
| ty (unconfigured) | 2,438 | 2,647 | 219 | `missing-attribute` 219 | 84 | 155 |
| ty, `return-type-inference = "always"` | 2,505 | 2,759 | 264 | `missing-attribute` 259, `missing-union-attribute` 4, `invalid-assignment` 1 | 86 | 110 |
| ty as a gate: `always`, and `--error pydantic-discarded-extra-argument` | | | 365 | the above, plus `pydantic-discarded-extra-argument` 101 | | 110, of which 101 are reported at the call |
| Pyrefly (migrated config) | 2,486 | 2,736 | 250 | `missing-attribute` 250 | 85 | 124 |

Every new line a core reports, basedpyright reports too. Each basedpyright-only line, by cause:

| Cause | ty | ty, always | ty as a gate | Pyrefly |
|---|---|---|---|---|
| Stale constructor keyword `SlayerModel(measures=...)`, no error | 101 (a warning) | 101 (a warning) | 0 | 101 |
| The same, reported as an error at the call's first line, not the keyword's | 0 | 0 | 101 | 0 |
| The receiver comes from an unannotated function's return | 45 | 0 | 0 | 0 |
| The receiver needs call-site return inference (`_by_name(result)`, an unannotated parameter) | 7 | 7 | 7 | 7 |
| The receiver comes from an unannotated `async def` (ty infers `CoroutineType[Any, Any, Unknown]` even with `always`) | 2 | 2 | 2 | 0 |
| A repeat access after a narrowing on the same attribute (`if m.measures:`, `len(m.measures) == 1`) | 0 | 0 | 0 | 6 |
| The line already had a `missing-attribute` error (`None` member access) | 0 | 0 | 0 | 10 |

- **Constructor keywords.** Both cores model pydantic's default `extra="ignore"`, where an unknown keyword is silently
  dropped at runtime. ty reports it all the same, as the warning `pydantic-discarded-extra-argument`, which
  `--error pydantic-discarded-extra-argument` makes an error; it anchors the diagnostic at the call's first line.
  Pyrefly reports nothing unless the class is declared `extra="forbid"`. A stale keyword is a dangling reference: the
  value is lost.
- **Narrowing.** Pyrefly reports the first access and not the narrowed repeats. The reference is still caught on the
  earlier line, so the gate goes red.
- **Same-line errors.** The 10 Pyrefly lines are the `optional_receiver` case at scale: a gate keyed on rule and
  position hides them.
- **The "before" counts are not comparable.** ty does not read `[tool.basedpyright]`, so it checks at its own defaults,
  not SLayer's `basic` mode. The cores' counts also vary with where the copy sits; the new errors do not.
