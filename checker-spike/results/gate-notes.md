# Item 4: the gate and the index on different checkers (in progress)

Findings so far; the item 4 comment is not posted yet. Still to do:
- explain the 54 attribute lines only basedpyright reports;
- the dangling fixture as a gate on each candidate (counts are in `dangling.json`);
- what baseline alignment and `--realign-from` need from each candidate's baseline;
- each option's consequences;
- the runner `py/gate_run.py`.

## Gate stays basedpyright, index from a core

Each item 3 class where basedpyright is right was tried with the ty index and the basedpyright gate:

| Class | Result |
|---|---|
| K. `functools.partial` keyword | The gate catches it: `No parameter named "model_name"` (`reportCallIssue`). Case `refactor-rename-param-keyword-only-apply` under ty, `--apply`, then basedpyright on the result. |
| T. Type comment | The gate catches it: `"Storage" is not defined` (`reportUndefinedVariable`). The rename itself reported "clean". Fixture `fixtures/classes`, `type_comment.py`. |
| U. Dict key into `kind(**{...})` | No checker sees it, with either index. basedpyright's index reports it as a leftover; ty's is silent. This weakens "every site not renamed is reported", not "green means no dangling reference". |
| D, A. Refusals | Nothing is edited. |

So with the gate on basedpyright, "green means no dangling reference that basedpyright can see" holds. No counter-example was found in items 3's classes.

## Can a candidate be the gate

Probe fixture: an implicit override, an unknown attribute, and a name listed in `__all__` that does not exist.

| | basedpyright | ty 1.2.0 | Pyrefly 1.5.2 (preset default) |
|---|---|---|---|
| Implicit override | `reportImplicitOverride` (error when configured) | `missing-override-decorator` (`--error` to enable) | `missing-override-decorator` (default `ignore`; error when configured) |
| Unknown attribute | `reportAttributeAccessIssue` | `missing-attribute` | `missing-attribute` |
| Name in `__all__` but not in the module | `reportUnsupportedDunderAll`, a **warning**: a no-new-errors gate passes | **nothing reported** | `bad-dunder-all`, an **error** |
| Baseline | basedpyright's baseline file (trmv's `lang/baseline.py`: rule plus range) | `--baseline` / `--update-baseline`, JSON, marked preview | `--baseline` |

## The in-memory edit (DEV-2587's 43% gap)

`SlayerModel.measures` renamed at its declaration only (`slayer/core/models.py:797`), on a scratch copy of the SLayer
copy, each checker's CLI run over `slayer` and `tests` (`py/gate_edit.py`, `results/gate-edit.json`):

| | Errors before | After | New | New by rule | Files |
|---|---|---|---|---|---|
| basedpyright (SLayer's config, `basic`) | 109 | 483 | 374 | `reportAttributeAccessIssue` 273, `reportCallIssue` 101 | 140 |
| ty (unconfigured) | 2,438 | 2,647 | 219 | `missing-attribute` 219 | 84 |
| Pyrefly (migrated config) | 2,486 | 2,736 | 250 | `missing-attribute` 250 | 85 |

- **Every new error line the cores report, basedpyright reports too.** ty's 219 lines and Pyrefly's 250 are all
  among basedpyright's.
- **basedpyright alone reports 155 lines** against ty, 124 against Pyrefly.
- **The cores report no constructor error.** basedpyright's 101 `reportCallIssue` are `SlayerModel(measures=...)`:
  `No parameter named "measures"`. ty and Pyrefly model pydantic's default `extra="ignore"`: the constructor takes
  `**extra: Any`, so an unknown keyword is accepted. That matches pydantic at runtime, where the keyword is silently
  dropped. A renamed field with a stale keyword is therefore not an error to them. It is a dangling reference all the
  same: the value is lost.
- **The remaining 54 attribute lines** that only basedpyright reports are not explained yet.
- **The "before" counts are not comparable.** ty does not read `[tool.basedpyright]`, so it checks at its own
  defaults, not SLayer's `basic` mode. The cores' counts also vary with where the copy sits (a hand-made copy gave
  1,541 and 1,669); the new errors do not.
