## Why

A Python `move-symbol` can write an import cycle that fails at import: moving `helper` out of `pkg/big.py`, where it
reads the module-private `_SEP`, gives `helpers.py` `from pkg.big import _SEP` and `big.py` `from pkg.helpers import
helper`, exits 0, and `import pkg` then raises `ImportError`. Move verification proves that every name resolves as
before, but never looks at load order, so the type check and the resolver comparison both pass. TypeScript moves can
leave cycles that break at load the same way (a top-level read of a binding in its temporal dead zone).

## What Changes

- Both twins' `move-symbol` and `move-module` refuse a move that adds an import closing an import-time cycle, in dry run
  and `--apply`, naming the import and the cycle's modules. A cycle the project already had, with no new import on
  it, is not a refusal.
- Python: every new import closing a cycle is refused; imports in a function body, under `if TYPE_CHECKING:` or
  under `if __name__ == "__main__":` do not count.
- TypeScript: a new import closing a cycle is refused unless every module of its strongly connected component is
  load-safe (its top level runs no code that could read another module's binding); type-only imports and imports
  inside functions do not count.
- Two new findings in `shared/trmv/findings.yaml`: `refactor.import-cycle` and `refactor.import-cycle-at-load`.
- npm twin: one project's own edits at the same offset (two inserts at offset 0, say) merge in that project's order;
  only edits on which two projects disagree are refused as conflicting.

## Capabilities

### New Capabilities

### Modified Capabilities
- `refactor`: moves refuse a new import cycle (new requirement); TypeScript per-project edit merging keeps one
  project's same-offset inserts (modified requirement "TypeScript refactors are computed per project").

## Impact

- PyPI `trmv`: `trmv.lang` gains an import-time mode of its import walker (its existing mode unchanged);
  `trmv.refactor.move_verify` runs the cycle check on the project as the move leaves it.
- npm `trmv`: `lang/specifiers.ts` gains an import-time mode (existing modes unchanged); the move path checks the
  post-move file set before `emit`; `refactor/edits.ts` merges per project.
- `shared/trmv/findings.yaml` and every twin's vendored snapshot (`scripts/sync-shared`); new adapter conformance
  cases under `conformance/trmv/cases/`, listed in its `INVENTORY.md`; existing goldens whose move now closes a cycle
  are aligned.
