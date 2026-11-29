## Context

See proposal.md for the motivation. Facts probed on OpenSpec 1.11.0, in an isolated home:

- `openspec store setup` requires `--path`, refuses a path inside a git repository (`store_setup_inside_git_repo`,
  also under `.git`) and a non-empty folder that is no healthy OpenSpec root; `--init-git` needs a git identity.
- The CLI keeps its registry in `$XDG_DATA_HOME/openspec/stores/registry.yaml` (id to `local_path`).
  `openspec store list --json` prints `{"stores": [{"id", "root"}], "status": []}`; `root` is absolute with symbolic
  links resolved. A store whose folder was deleted is still listed.
- One id has one path per machine: the same id at another path is `store_id_conflict`, at the same path
  `store_already_registered`. A refused `setup` exits 1, with or without `--json`.
- The store root holds `openspec/` and `.openspec-store/store.yaml`, and is its own git repository.

Principles of `architecture/system.arc42.md` that apply: 1 (twins identical: the path rule and the doctor check are
conformance-tested through both twins) and 2 (the data-folder names come only from `shared/la/config.yaml`; no skill
or doc-driven command spells the path). The `config` and `doctor` elements keep their arrows; no model or arc42 edit.

Structural cause: the location had four hand-kept copies and no test against the real CLI. The design gives it one
source, `la-config get openspec_store_path`, computed by `la.config` in both twins from the shared contract.

## Goals / Non-Goals

**Goals:**

- A store location the OpenSpec CLI accepts, shared by every linked worktree of a clone.
- One source for the location; skills and docs name the key, never the path.
- A CI test against the real CLI that fails when the CLI rejects la's path.

**Non-Goals:**

- No migration: no store could be created at the old path.
- No reference file in `<C>`; a moved or renamed clone gets a new id and needs a new setup.
- No modelling of OpenSpec's registry states beyond ready or not ready.
- No version bump; the release PR raises the minor.

## Decisions

1. **Location: la's per-user data folder**, `<data>/living-architecture/openspec/<id>`. Weighed against
   `~/openspec/<id>` (OpenSpec's suggested place: easy to browse, no platform logic, but a visible folder of opaque
   `la-<hash>` directories mixed with the user's own stores). Taken because the store is la's private state, hidden,
   and follows the convention of trmv's index cache and of OpenSpec's own registry. (user)
2. **Link: the computed id, no reference file.** Weighed against a file in `<C>/living-architecture/` holding the id
   (the store would follow a moved clone, but it is a second record beside the registry, needs a writer command, gives
   no id before setup, and a `cp -r` copy would share the original's store). (user)
3. **Real-CLI test: integration tests in both twins plus a CI job with a pinned CLI.** Weighed against default-suite
   tests with a pinned devDependency (the Python suite would need `npm ci`, or skip silently). The default suites stay
   network-free; the CI job cannot skip. (user)
4. **One source for the path: a derived `openspec_store_path` key** beside `openspec_store`, computed in `la.config`.
   The only alternative, spelling the folder rule in the skills, is the defect being fixed. (default)
5. **The doctor compares directories with symbolic links resolved on both sides**, since the CLI stores `root`
   resolved, so a linked home or data folder would otherwise never be ready. (default)
6. **One finding for every not-ready state**, the existing `doctor.private-store-missing` with its text unchanged,
   including an id registered at another directory. la does not model OpenSpec's registry states; Step 1b stops and
   shows the CLI's own error, which names the other path. (default)
7. **An empty or relative `XDG_DATA_HOME` counts as unset**, per the XDG rule, so the store never depends on the
   working directory. (default)
8. **No migration**; a directory left at the old location is ignored by every command. (default)
9. **No version bump in this change.** (default)
10. `/la:openspec-init` Step 1b item 2 reads, verbatim: "Run `$OPENSPEC_CMD store setup $(la-config get
    openspec_store) --path "$(la-config get openspec_store_path)" --init-git`. If it fails, STOP and show me its
    output." It replaces the item naming `<C>/living-architecture/openspec` and its "where `<C>` is" clause.
    (user, approved wording)
11. `/la:pr`, "Stealth mode", the "No la files in the repo" bullet: `git -C "$(la-config get openspec_store_path)"`
    replaces `git -C <C>/living-architecture/openspec`; the rest of the sentence is unchanged. (user, approved wording)
12. **Two additions beyond the issue**: an integration test that the real CLI still refuses the old `<C>` path, and a
    structural test that the CI job's OpenSpec version equals the one `/la:openspec-init` pins. (user)
13. The requirement "OpenSpec and the plan store in stealth" is rewritten in the delta, with the path rule, the new
    key and the readiness check. (codex)
14. The integration test proves nothing was written by comparing a listing of the working tree before and after and
    by `git status --porcelain --ignored`, since plain `--porcelain` omits ignored files. (codex)
15. Every integration test sets both `HOME` and `XDG_DATA_HOME` to its own temporary directories, so neither the
    store nor the CLI's registry reaches the real data folder, and each test has its own registry. (codex)
16. The integration tests set `GIT_AUTHOR_*` and `GIT_COMMITTER_*`, so a failure means a rejected path, not a missing
    identity. (codex)
17. A third integration test deletes the store folder after setup and expects the doctor's finding, proving against
    the real CLI that a stale registration is caught. (codex)
18. Any failure of the root comparison (missing root, dangling link, non-string root, resolution error) gives the one
    finding, never an internal error; conformance cases cover a non-string root and a dangling link. (codex)
19. Every new or reworked conformance case is listed in `conformance/la/INVENTORY.md`. (codex)
20. `LOCALAPPDATA` empty or relative counts as unset, the same rule as `XDG_DATA_HOME`. (codex)

## Risks / Trade-offs

- [A future OpenSpec release changes `store list --json` or its path rules] → the CI job pins the CLI to the skill's
  version; raising the pin reruns the real-CLI tests.
- [A moved or renamed clone leaves its store behind under the old id] → accepted with decision 2; the doctor reports
  the new id as not set up and `/la:openspec-init` creates a fresh store.
- [The conformance fake `openspec` drifts from the real output shape] → the integration tests run the same doctor
  check against the real CLI.
