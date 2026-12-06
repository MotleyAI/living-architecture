## Why

Stealth mode with `openspec: true`, in a repo that tracks no `openspec/`, cannot be set up. la puts the private
OpenSpec store at `<C>/living-architecture/openspec/` (`<C>` = the git common directory), and `openspec store setup`
refuses any path inside a git repository (OpenSpec 1.11.0, a deliberate safeguard). `la-doctor --require-config` then
fails for good, and `/la:openspec-init` cannot fix it (DEV-2513).

The location was spelled by hand in four places that had to agree (the shared `openspec_store` path, two skills, the
docs), and no test ran the real OpenSpec CLI: the doctor cases use a fake one.

## What Changes

- The private store lives in la's per-user data folder: `<data>/living-architecture/openspec/<store-id>`. Linked
  worktrees still share one store, since the store id still derives from `<C>/living-architecture/`.
- `la-config get openspec_store_path` is a new derived key printing that path; it is the only source of the location.
  `la-config show` lists it.
- `la-doctor`'s private-store check reads the store's root from the OpenSpec CLI and requires it to be the store path.
  A directory at the old location is ignored.
- `shared/la/config.yaml` drops the in-stealth-directory `openspec_store` path and gains the data-folder names.
- `/la:openspec-init` Step 1b and the `/la:pr` stealth rules take the path from `la-config get openspec_store_path`.
- `docs/configuration.md` "Stealth mode" describes the new location.
- Integration tests in both twins run Step 1b against the real OpenSpec CLI, and a new CI job runs them with the CLI
  pinned to the version `/la:openspec-init` pins.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `repo-config`: the requirement "OpenSpec and the plan store in stealth" changes the private store's location, adds
  `openspec_store_path` and tightens the doctor's readiness check.

## Impact

- `shared/la/config.yaml`, `shared/la/cli.yaml` and both twins' snapshots (`scripts/sync-shared`).
- `python/la` and `node/la`: the `config` and `doctor` elements. No new import edge; `architecture/` is unchanged.
- `plugin/la/skills/openspec-init/SKILL.md`, `plugin/la/skills/pr/SKILL.md`, `docs/configuration.md`.
- `conformance/la/cases/` and `conformance/la/INVENTORY.md`: new `config-*` cases, reworked `doctor-stealth-private-store-*` cases.
- `.github/workflows/ci.yml`: one new job; `node/la/package.json` and `node/package.json`: a `test:integration` script for la.
- Tool inputs change, so the next release raises the minor version; this change bumps no version.
