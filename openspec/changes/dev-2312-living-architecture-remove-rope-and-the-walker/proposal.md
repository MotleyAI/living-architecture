## Why

No Python refactor calls rope any more: renames and moves resolve through basedpyright and la's static resolver. rope is
still installed for one job, the walker-gap check, and that check only guards rope's own parser. Its dependency, its
477-line patch layer and the contract built around its walker (two findings, a compliance check, spec requirements,
a phase check and conformance cases) guard nothing that can still fail.

## What Changes

- `rope` leaves the Python dr package's dependencies and the lockfile; nothing under `python/` imports it.
- `refactor/rope_patches.py` and its tests are deleted; `refactor/rope_refactor.py` becomes `refactor/python_refactor.py`,
  the Python `dr-refactor` handler.
- A move's `checks` phase no longer walks candidate files for walker gaps; the `refactor.rope-walk` refusal can no
  longer happen.
- **BREAKING** `dr-compliance` loses its Python `rope-walk` check: `--select rope-walk` exits 2 like any id no language
  lists. `shared/dr/findings.yaml` loses `refactor.rope-walk` and `compliance.rope-walk`.
- The construct guarantee that rope's walker requirement carried (annotations, lambda parameters, PEP 695 type
  parameters, class keywords, `try/else/finally`, string prefixes, f-strings and t-strings holding quotes, character
  positions) stays specified, without rope.
- Docstrings, docs, the Python language reference and conformance notes stop describing behaviour by reference to rope.
  The project's `[tool.rope]` table keeps setting source folders, the Python path and ignored resources, and is
  documented.
- Ships in 0.13.0 together with DEV-2320; no version bump of its own while 0.13.0 is untagged.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `refactor`: the walker-gap refusal, the `rope-walk` compliance check and every rope clause leave the spec; the
  construct requirement and the static-move requirement are renamed and restated without rope; the compliance check
  list, dry-run, cheap-checks, one-report and occurrence-index requirements drop their rope and walker-gap clauses.

## Impact

- Code: `python/dr/src/deterministic_refactor/refactor/` (`rope_patches.py` removed, `rope_refactor.py` renamed,
  `compliance.py`, `rename_map.py`, docstrings), `python/dr/tests/`, comments in `node/dr/src/refactor/diff.ts`.
- Contract: `shared/dr/findings.yaml`, `cli.yaml`, `languages.yaml`, `vectors/diff.yaml`; every snapshot and the dr
  contract hash.
- Dependencies: `python/dr/pyproject.toml`, `python/uv.lock`.
- Conformance: `conformance/dr/cases` (three converted cases, the `.ropeproject` entries, notes), `INVENTORY.md`.
- Docs: `docs/refactoring-internals.md`, `docs/deterministic-refactoring.md`, `docs/python-refactoring-design.md`,
  `plugin/dr/languages/python.md`.
- Users: anything scripting `dr-compliance --select rope-walk` gets exit 2.
