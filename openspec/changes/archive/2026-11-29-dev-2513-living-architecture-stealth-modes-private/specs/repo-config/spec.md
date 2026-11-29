## MODIFIED Requirements

### Requirement: OpenSpec and the plan store in stealth
In stealth mode, `openspec: true` SHALL mean the repo's own `openspec/` when the repo tracks a path under `openspec/`
at `HEAD`, and otherwise a private OpenSpec store outside the repository, at
`<data>/living-architecture/openspec/<id>`. `<id>` SHALL be `la-` followed by the first 12 hex digits of the SHA-256
of the absolute path of `<C>/living-architecture/`. `<data>` SHALL be la's per-user data folder: on Windows
`%LOCALAPPDATA%`, else `AppData/Local` under the home directory; elsewhere `$XDG_DATA_HOME`, else `.local/share`
under the home directory. A variable that is unset, empty or not an absolute path SHALL count as unset. Nothing SHALL
be written into `<C>` or the working tree for the store.

`la-config get openspec_store` SHALL print `<id>` when the private store applies, and an empty line otherwise.
`la-config get openspec_store_path` SHALL print the store's absolute path when the private store applies, and an empty
line otherwise. `la-config show` SHALL list both.

In place of the `openspec: true` without `openspec/` finding, `la-doctor` SHALL report one finding naming
`/la:openspec-init`, and exit 1, when the private store applies and it is not ready. The store is ready iff the
OpenSpec CLI lists `<id>` among its registered stores with a root that is an existing directory and, with symbolic
links resolved on both sides, is the store's path. Every other state SHALL give that one finding and never another
error: the CLI missing or failing, the id not listed or listed at another directory, a root that is missing, not a
string, not a directory or a dangling link. A directory at `<C>/living-architecture/openspec/` SHALL NOT count.

In stealth mode, `la-doctor --require-plan-store` SHALL report no no-plan-store finding for any tracker: with
`openspec: false` the plan is kept in `<C>/living-architecture/plans/`.

#### Scenario: Private store applies
- **WHEN** a stealth config sets `openspec: true`, the repo tracks nothing under `openspec/`, and `la-config get openspec_store` runs
- **THEN** it prints the `la-` id derived from the stealth directory's path

#### Scenario: Repo's own OpenSpec
- **WHEN** a stealth config sets `openspec: true`, the repo tracks `openspec/specs/a/spec.md`, and `la-config get openspec_store` runs
- **THEN** it prints an empty line

#### Scenario: Store path under XDG_DATA_HOME
- **WHEN** the private store applies, `XDG_DATA_HOME` is `/d`, and `la-config get openspec_store_path` runs
- **THEN** it prints `/d/living-architecture/openspec/<id>`

#### Scenario: Store path without XDG_DATA_HOME
- **WHEN** the private store applies, `XDG_DATA_HOME` is unset, the home directory is `/h`, and `la-config get openspec_store_path` runs
- **THEN** it prints `/h/.local/share/living-architecture/openspec/<id>`

#### Scenario: Relative or empty XDG_DATA_HOME
- **WHEN** the private store applies, `XDG_DATA_HOME` is `data` or empty, the home directory is `/h`, and `la-config get openspec_store_path` runs
- **THEN** it prints `/h/.local/share/living-architecture/openspec/<id>`

#### Scenario: Store path on Windows
- **WHEN** the private store applies on Windows and `LOCALAPPDATA` is an absolute path
- **THEN** the store path is `living-architecture\openspec\<id>` under it, and under `AppData\Local` of the home directory when `LOCALAPPDATA` is unset, empty or relative

#### Scenario: Store path when no private store applies
- **WHEN** `la-config get openspec_store_path` runs outside stealth mode, or in a stealth repo with `openspec: false`, or in a stealth repo that tracks `openspec/specs/a/spec.md`
- **THEN** it prints an empty line

#### Scenario: Linked worktrees share the store
- **WHEN** `la-config get openspec_store_path` runs in the main working tree and in a linked worktree of a stealth repo where the private store applies
- **THEN** both print the same path

#### Scenario: Show lists the store
- **WHEN** the private store applies and `la-config show` runs
- **THEN** its output holds `openspec_store` with the id and `openspec_store_path` with the path

#### Scenario: Private store missing
- **WHEN** a stealth config sets `openspec: true`, the repo tracks nothing under `openspec/`, the OpenSpec CLI lists no store, and `la-doctor` runs
- **THEN** it prints the finding naming `/la:openspec-init` and exits 1

#### Scenario: Private store registered
- **WHEN** the OpenSpec CLI lists the id with the store's path as its root, that directory exists, and `la-doctor` runs
- **THEN** it reports no OpenSpec finding

#### Scenario: Registered through a symbolic link
- **WHEN** the data folder is a symbolic link, the OpenSpec CLI lists the id with the resolved directory as its root, and `la-doctor` runs
- **THEN** it reports no OpenSpec finding

#### Scenario: Registered directory deleted
- **WHEN** the OpenSpec CLI lists the id with the store's path as its root, that directory does not exist, and `la-doctor` runs
- **THEN** it prints the finding naming `/la:openspec-init` and exits 1

#### Scenario: Registered at another directory
- **WHEN** the OpenSpec CLI lists the id with an existing directory other than the store's path as its root, and `la-doctor` runs
- **THEN** it prints the finding naming `/la:openspec-init` and exits 1

#### Scenario: Old location does not count
- **WHEN** `<C>/living-architecture/openspec/` exists, the OpenSpec CLI lists the id with that directory as its root, and `la-doctor` runs
- **THEN** it prints the finding naming `/la:openspec-init` and exits 1

#### Scenario: Malformed root
- **WHEN** the OpenSpec CLI lists the id with a root that is not a string, or that is a dangling symbolic link, and `la-doctor` runs
- **THEN** it prints the finding naming `/la:openspec-init`, exits 1 and reports no other error

#### Scenario: The real OpenSpec CLI accepts the store
- **WHEN** in a stealth repo that tracks nothing under `openspec/`, `openspec store setup <id> --path <path> --init-git` runs with the id and path `la-config` prints
- **THEN** it succeeds, `la-doctor --require-config` exits 0, `openspec list --store <id>` exits 0, and no path in the working tree, ignored ones included, was added or changed

#### Scenario: Plan store in stealth without a tracker
- **WHEN** a stealth config sets `tracker: none` and `openspec: false` and `la-doctor --require-plan-store` runs
- **THEN** it reports no no-plan-store finding
