# Conformance inventory: living-architecture

Every output and exit branch of every `la-*` command mapped to the case(s) under `cases/` that pin it.
`python/la/tests/test_conformance.py` runs them; `python/la/tests/test_conformance_split.py` checks that every case
is listed here and no case of the other tree is. Cases marked *(new)* pin behaviour introduced after the
restructure; their goldens are hand-written.

## The format check (every command but `la-arch-migrate`, `la-doctor` and the review shims)

| Branch | Exit | Cases |
|---|---|---|
| *(new)* a newer `format`: refused naming the `la` to upgrade to, before anything else (no doc rewritten); a newer unknown key gives no schema error; components of any size | 2 | `arch-check-format-newer`, `arch-diagrams-format-newer`, `config-format-newer-get`, `config-format-newer-unknown-key`, `arch-check-format-huge-components` |
| *(new)* an older or missing `format`: refused naming the current format and `la-arch-migrate` | 2 | `arch-check-format-older`, `arch-diagrams-format-older`, `config-format-older`, `arch-check-format-missing`, `arch-diagrams-format-missing`, `config-format-missing` |
| *(new)* an invalid `format` (`0.4`, `v0.4.0`, `0.04.0`, null, a bool, a list, a mapping): refused showing the value | 2 | `config-format-invalid-short`, `config-format-invalid-v-prefix`, `config-format-invalid-leading-zero`, `config-format-invalid-null`, `config-format-invalid-bool`, `config-format-invalid-list`, `config-format-invalid-mapping` |
| *(new)* the current format passes | 0 | `arch-check-format-current`, `config-get-format`, `config-show-migrated` |
| *(new)* no committed config (with or without the local file), or one that is not valid YAML or not a mapping: no check, the command behaves as before | 0/1 | `config-show-defaults`, `config-local-without-committed`, `config-show-empty-file`, `config-show-comments-only`, `config-error-invalid-yaml`, `config-error-top-level-list`, `config-error-top-level-scalar` |
| *(new)* `--help` and usage errors come before the check | 0/2 | `arch-check-format-help-unversioned`, `arch-check-format-usage-unversioned` |
| *(new)* an exempt review shim runs in an unversioned repo | 0 | `shim-fetch-failed-pr-checks-unversioned` |

## la-arch-check

| Branch | Exit | Cases |
|---|---|---|
| clean model | 0 | `arch-check-ok`, `arch-check-claims-child-module-file`, `arch-check-diagrams-fresh`, `arch-check-parse-spec-inline-statements`, `arch-check-spec-nested-spec-md-counts`, `arch-check-spec-no-openspec-dir-nothing-mapped`, `arch-check-tags-fences`, `arch-check-tags-id-on-next-line` |
| repo root: `--root`, `.git` discovery from a subdir, no `.git` (cwd) | 0 | `arch-check-root-flag`, `arch-check-root-discovery-from-subdir`, `arch-check-root-without-git-is-cwd` |
| `index.yaml` missing (OSError) | 2 | `arch-check-index-missing` |
| *(new)* `index.yaml` unreadable, a directory, under a regular file, or another OS error (its symbolic code): the os.* text naming `architecture/index.yaml`, the same in both twins | 2 | `arch-check-index-permission-denied`, `arch-check-index-is-directory`, `arch-check-index-not-a-directory`, `arch-check-index-loop` |
| `index.yaml` invalid YAML, *(new)* the error naming `architecture/index.yaml` | 2 | `arch-check-index-invalid-yaml` |
| *(new)* `index.yaml` repeats a key: the duplicate-key error naming `architecture/index.yaml` | 2 | `arch-check-index-duplicate-key` |
| *(new)* `index.yaml` top level not a mapping | 2 | `arch-check-index-not-mapping` |
| `root_package` absent / empty / not a string | 2 | `arch-check-root-package-absent`, `arch-check-root-package-empty`, `arch-check-root-package-not-string` |
| `root_package` dir missing (layout validation) | 2 | `arch-check-root-package-dir-missing` |
| invalid `living-architecture.yaml` | 2 | `arch-check-config-invalid`, `arch-check-config-invalid-regex` |
| *(new)* `nodes` in `index.yaml` | 2 | `arch-check-index-nodes-rejected` |
| *(new)* node metadata violates the node schema: no block, no `package`, unknown key, scalar `claims`, the other variety's key | 2 | `arch-check-metadata-no-block`, `arch-check-metadata-missing-package`, `arch-check-metadata-unknown-key`, `arch-check-metadata-proto-key`, `arch-check-metadata-scalar-claims`, `arch-check-metadata-packages-on-precise`, `arch-check-metadata-package-on-virtual`, `arch-check-metadata-claims-on-virtual` |
| *(new)* malformed metadata: repeated key, second block, double-quoted value, unclosed array; a mapping key on a nested element | 2 | `arch-check-metadata-repeated-key`, `arch-check-metadata-second-block`, `arch-check-metadata-double-quoted`, `arch-check-metadata-unclosed-array`, `arch-check-metadata-mapping-key-on-nested` |
| *(new)* the retired `arc42` key on a root, precise node, nested element and virtual node, in model order; before the schema errors of the other keys | 2 | `arch-check-metadata-arc42-key-retired`, `arch-check-metadata-arc42-key-beside-invalid-key` |
| *(new)* an empty metadata block on a nested element | 0 | `arch-check-metadata-empty-on-nested-element` |
| claims-exist: package / claim missing on disk | 1 | `arch-check-claims-missing-package`, `arch-check-claims-missing-claim` |
| claims-exactly-once: claimed twice | 1 | `arch-check-claims-duplicate-claim` |
| claims-exactly-once: unclaimed top-level unit (non-units ignored) | 1 | `arch-check-claims-unclaimed-top-level` |
| claims-exactly-once: a model element's unit overlaps another node's declared unit (first in sorted order) | 1 | `arch-check-claims-child-collides`, `arch-check-model-descendant-collides` |
| claims-exist: a model element's unit missing on disk, at any depth | 1 | `arch-check-claims-child-missing`, `arch-check-claims-model-child-missing`, `arch-check-model-grandchild-missing` |
| claims-exist: virtual node containing elements (one finding; they map to no unit) | 1 | `arch-check-claims-virtual-children` |
| *(new)* model elements governed by convention with no `index.yaml` entry: child, grandchild, virtual kind nested under a precise node; multi-line metadata arrays | 0/1 | `arch-check-model-child-governed`, `arch-check-model-grandchild-governed`, `arch-check-model-virtual-kind-nested`, `arch-check-metadata-multiline-array` |
| *(new)* `model.c4` with empty blocks: the declared language has no root element | 2 | `arch-check-model-without-roots` |
| *(new)* LikeC4 layout: canonical model and views missing (one or both) or not a file; stray `.c4`/`.likec4` at any depth, symlinked file | 2 | `arch-check-layout-model-missing`, `arch-check-layout-views-missing`, `arch-check-layout-index-without-model`, `arch-check-layout-model-is-directory`, `arch-check-layout-stray-c4`, `arch-check-layout-stray-likec4`, `arch-check-layout-nested-stray`, `arch-check-layout-symlinked-stray` |
| *(new)* LikeC4 layout: a canonical or stray source that is not valid UTF-8 is reported only as such | 2 | `arch-check-layout-not-utf8` |
| *(new)* an `index.yaml` that is not valid UTF-8 reads as invalid YAML: a setup error for the arch-check, a blocked regeneration for diagrams, a refused legacy migration | 2, 1, 2 | `arch-check-index-not-utf8`, `arch-diagrams-index-not-utf8`, `arch-migrate-index-not-utf8` |
| *(new)* LikeC4 layout: case-sensitive extensions, symlinked directory not descended, braces in strings and comments | 0 | `arch-check-layout-extension-case-sensitive`, `arch-check-layout-symlinked-dir-not-followed`, `arch-check-layout-braces-in-strings-and-comments` |
| *(new)* LikeC4 layout blocks: block in the wrong file, second block, missing block, top-level text, unclosed block | 2 | `arch-check-layout-views-block-in-model`, `arch-check-layout-model-block-in-views`, `arch-check-layout-two-model-blocks`, `arch-check-layout-no-specification-block`, `arch-check-layout-views-only-comments`, `arch-check-layout-top-level-text`, `arch-check-layout-unclosed-block` |
| *(new)* LikeC4 layout message: every violation in code-point path order, always ending with what to merge by hand (also for a legacy-shaped layout in a current-format repo); an unversioned legacy repo gets the format check's `la-arch-migrate` message instead; `index.yaml` errors first | 2 | `arch-check-layout-every-violation`, `arch-check-layout-code-point-order`, `arch-check-layout-legacy`, `arch-check-layout-legacy-current-format`, `arch-check-layout-legacy-not-migratable`, `arch-check-layout-index-error-first` |
| *(new)* a migrated model checks exactly as its legacy layout did | 0/1 | `arch-check-migrated-ok`, `arch-check-migrated-parse-findings`, `arch-check-migrated-arc42` |
| arc42-exists: system doc / cross-cutting doc missing; orphan doc | 1 | `arch-check-arc42-system-missing`, `arch-check-arc42-cross-cutting-missing`, `arch-check-arc42-orphan` |
| *(new)* arc42 docs named by element id: a nested element's doc (checked by enforced-tags), a root's doc; an element without a doc is fine (`arch-check-ok`) | 0/1 | `arch-check-arc42-nested-element-doc`, `arch-check-arc42-root-doc` |
| *(new)* arc42-exists: a doc named for no element is orphaned; docs in subfolders at any depth, a symlinked file counts, a symlinked directory or broken symlink does not; cross-cutting entry not flat or naming an element's doc; every kind in order | 0/1 | `arch-check-arc42-orphan-element-doc`, `arch-check-arc42-nested-doc`, `arch-check-arc42-nested-doc-symlinked-file`, `arch-check-arc42-nested-doc-symlinked-dir`, `arch-check-arc42-nested-doc-broken-symlink`, `arch-check-arc42-cross-cutting-not-flat`, `arch-check-arc42-cross-cutting-is-element`, `arch-check-arc42-order` |
| spec-mapping: mapped twice; node and cross-cutting; unknown touched element | 1 | `arch-check-spec-mapped-twice`, `arch-check-spec-node-and-cross-cutting`, `arch-check-spec-touches-unknown-element` |
| *(new)* spec groups owned by any element (root, nested, under a virtual node); `touches` naming a nested element or a root; owners in declaration order, then cross-cutting | 0/1 | `arch-check-spec-nested-owner`, `arch-check-spec-root-owner`, `arch-check-spec-virtual-child-owner`, `arch-check-spec-touches-nested-element`, `arch-check-spec-touches-root`, `arch-check-spec-owner-order` |
| spec-mapping: unmapped dir; mapped dir missing; dir without spec.md; no openspec dir | 1 | `arch-check-spec-dir-unmapped`, `arch-check-spec-mapped-dir-missing`, `arch-check-spec-dir-without-spec-md`, `arch-check-spec-no-openspec-dir` |
| *(new)* spec-mapping: groups in a live change count as present (mapped, spec.md only there); an archived change does not; live-change group unmapped; live-change group without spec.md; a group's directories merged (nested spec.md, `archive/specs` and stray files are no groups); one finding per group | 0/1 | `arch-check-spec-mapped-in-live-change`, `arch-check-spec-md-in-live-change`, `arch-check-spec-mapped-only-archived`, `arch-check-spec-live-change-unmapped`, `arch-check-spec-live-change-without-spec-md`, `arch-check-spec-live-changes-merged`, `arch-check-spec-unmapped-in-corpus-and-changes` |
| *(new)* orphan arc42 docs and unmapped spec groups in code-point order | 1 | `arch-check-code-point-order` |
| baseline-ratchet: missing (absent, not a mapping, no key) | 1 | `arch-check-ratchet-missing`, `arch-check-ratchet-not-mapping`, `arch-check-ratchet-no-baseline-key` |
| baseline-ratchet: not a non-negative integer, rendered with `!r` per value type | 1 | `arch-check-ratchet-bad-negative`, `arch-check-ratchet-bad-list`, `arch-check-ratchet-bad-string`, `arch-check-ratchet-bad-string-with-quote`, `arch-check-ratchet-bad-bool`, `arch-check-ratchet-bad-float`, `arch-check-ratchet-bad-null`, `arch-check-ratchet-bad-mapping` |
| baseline-ratchet: count differs | 1 | `arch-check-ratchet-mismatch` |
| model-truth: missing edge with witness; dead arrow; shadowed arrow; internal arrow | 1 | `arch-check-truth-missing-edge`, `arch-check-truth-dead-arrow`, `arch-check-truth-shadowed-arrow`, `arch-check-truth-internal-arrow` |
| model-truth measurement: witness order, TYPE_CHECKING forms, relative imports, root package, unmodelled modules, unclaimed sources | 0/1 | `arch-check-truth-witness-first-file`, `arch-check-truth-type-checking-excluded`, `arch-check-truth-type-checking-counted`, `arch-check-truth-type-checking-scopes`, `arch-check-truth-relative-imports`, `arch-check-truth-root-package-import`, `arch-check-truth-unmodelled-modules`, `arch-check-truth-unclaimed-source-skipped` |
| enforced-tags: unclosed tag; `[review]` with text; no colon; empty id; multi-line id | 1 | `arch-check-tags-unclosed`, `arch-check-tags-review-with-text`, `arch-check-tags-no-colon`, `arch-check-tags-empty-id`, `arch-check-tags-multiline-id` |
| enforced-tags: target id vs `issue_key_pattern` (default, custom, full match, quote repr) | 1 | `arch-check-tags-target-mismatch`, `arch-check-tags-target-quote`, `arch-check-tags-custom-issue-key-pattern`, `arch-check-tags-issue-key-full-match` |
| enforced-tags: unknown enforcement id (incl. the removed `model-identity`) | 1 | `arch-check-tags-unknown-id`, `arch-check-tags-tag-in-node-doc`, `arch-check-tags-model-identity-unknown` |
| enforced-tags: principle item without a status tag (continuations, nesting, headings) | 1 | `arch-check-tags-untagged-item`, `arch-check-tags-item-continuation` |
| diagrams-fresh: no diagrams block; block not a mapping | 1 | `arch-check-diagrams-block-absent`, `arch-check-diagrams-block-not-mapping` |
| diagrams-fresh: bad key, non-list, empty list, invalid ids (`!r`), duplicate ids | 1 | `arch-check-diagrams-entry-errors`, `arch-check-diagrams-bad-view-ids` |
| diagrams-fresh: mapped doc missing; view unknown | 1 | `arch-check-diagrams-doc-missing-and-view-unknown` |
| diagrams-fresh: marker pair missing / duplicate / out of order; orphan markers | 1 | `arch-check-diagrams-marker-missing`, `arch-check-diagrams-marker-duplicate`, `arch-check-diagrams-marker-order`, `arch-check-diagrams-orphan-markers` |
| diagrams-fresh: stale diagram (incl. CRLF bytes) | 1 | `arch-check-diagrams-stale`, `arch-check-diagrams-crlf-is-stale` |
| diagrams-fresh: every model-parse finding | 1 | `arch-check-parse-model-findings`, `arch-check-parse-spec-inline-before-brace` |
| diagrams-fresh: every views-parse finding | 1 | `arch-check-parse-views-findings` |
| diagrams-fresh: `view_depth` not a mapping; unknown view; non-positive / non-integer values | 1 | `arch-check-view-depth-not-mapping`, `arch-check-view-depth-findings`, `arch-check-view-depth-bad-string`, `arch-check-view-depth-bad-bool`, `arch-check-view-depth-bad-float`, `arch-check-view-depth-bad-negative` |
| *(new)* `source_root`: src layout, prefix-free ids, architecture/specs stay at the repo root, `.`, symlink inside the repo | 0/1 | `arch-check-source-root-src-layout`, `arch-check-source-root-src-layout-findings`, `arch-check-source-root-control-findings`, `arch-check-source-root-architecture-stays-at-repo-root`, `arch-check-source-root-dot`, `arch-check-source-root-symlink-inside-repo` |
| *(new)* `source_root` invalid: absolute, `..`, escapes the repo, symlink escape, not a dir, missing, NUL, lacks `root_package`, not a string | 2 | `arch-check-source-root-invalid-absolute`, `arch-check-source-root-invalid-parent-segment`, `arch-check-source-root-invalid-escapes-repo`, `arch-check-source-root-invalid-symlink-escape`, `arch-check-source-root-invalid-not-a-directory`, `arch-check-source-root-invalid-missing`, `arch-check-source-root-invalid-lacks-root-package`, `arch-check-source-root-invalid-nul`, `arch-check-source-root-invalid-not-a-string` |
| *(new)* `root_package` invalid: absolute, `..`, empty or `.` segment, NUL, symlink escape or loop, outside `source_root`, not a dir | 2 | `arch-check-root-package-invalid-absolute`, `arch-check-root-package-invalid-parent-segment`, `arch-check-root-package-invalid-not-canonical`, `arch-check-root-package-invalid-nul`, `arch-check-root-package-invalid-symlink-escape`, `arch-check-root-package-invalid-symlink-loop`, `arch-check-root-package-invalid-outside-source-root`, `arch-check-root-package-invalid-not-a-directory` |
| *(new)* `root_packages` invalid: wrong shape or an empty entry, non-canonical path, symlink escape, not a directory, overlapping or repeated roots, or both config forms | 2 | `arch-check-root-packages-invalid-shape-python`, `arch-check-root-packages-invalid-shape-typescript`, `arch-check-root-packages-invalid-canonical`, `arch-check-root-packages-invalid-escape`, `arch-check-root-packages-invalid-not-directory`, `arch-check-root-packages-overlap`, `arch-check-root-packages-duplicate`, `arch-check-root-packages-exclusive` |
| *(new)* `index.yaml`: repo-owned `x-` keys are ignored | 0 | `arch-check-index-x-key-accepted` |
| *(new)* `index.yaml`: top-level `root_package` / `source_root`, unknown key (key named) | 2 | `arch-check-index-top-level-root-package-rejected`, `arch-check-index-top-level-source-root-rejected`, `arch-check-index-unknown-key-rejected` |
| *(new)* `index.yaml`: no language section (`x-` keys do not count) | 2 | `arch-check-index-no-language-section` |
| *(new)* root elements: undeclared top-level element, declared language without a root, a mapping key on a root | 2 | `arch-check-root-undeclared-top-level`, `arch-check-root-missing-declared-language`, `arch-check-root-mapping-key-on-root` |
| *(new)* root-relative relations: root-prefixed endpoint is unknown; relation outside every root is not recorded | 1 | `arch-check-relation-root-prefixed-endpoint`, `arch-check-relation-outside-root` |
| *(new)* views: unscoped; scoped to a node or an undeclared language | 1 | `arch-check-view-unscoped`, `arch-check-view-scope-not-a-root` |
| *(new)* qualified ids: unqualified `touches` names an unknown node (template audit in the case note) | 1 | `arch-check-qualified-ids-audit` |
| *(new)* single-language findings keep the pre-change order, with qualified ids | 1 | `arch-check-order-single-language` |
| *(new)* enforced-tags `[lang:]`: declared language; undeclared language; second or malformed tag; never a status tag | 0/1 | `arch-check-tags-lang-declared`, `arch-check-tags-lang-undeclared`, `arch-check-tags-lang-duplicate`, `arch-check-tags-lang-malformed`, `arch-check-tags-lang-not-a-status-tag` |
| *(new)* enforced-tags: a non-ASCII target id never matches | 1 | `arch-check-tags-target-non-ascii` |
| *(new)* top-level facts (`--top-level`): no model read and no layout check, no units, edges between top-level units with the first witness | 0 | `arch-check-top-level-facts-python`, `arch-check-top-level-facts-typescript` |
| *(new)* top-level facts: an import inside one top-level unit yields no self-edge | 0 | `arch-check-top-level-facts-intra-unit`, `arch-check-top-level-facts-typescript` |
| *(new)* top-level facts: several modules of one unit importing another give one edge, witnessed by the first sorted source module | 0 | `arch-check-top-level-facts-one-witness` |
| *(new)* disjoint `root_packages`: union top-level facts and cross-root import edges in both native twins | 0 | `arch-check-multiple-root-packages-python`, `arch-check-multiple-root-packages-typescript` |
| *(new)* the arch-scaffold-python output passes the check; with an existing spec directory only the unmapped-spec finding remains | 0/1 | `arch-check-scaffolded-clean`, `arch-check-scaffolded-unmapped-spec` |
| *(new)* a node on the root package claims the top-level units under it; its nested element maps by convention | 0 | `arch-check-root-node-claims` |
| *(new)* a top-level unit claimed through a root-package node and by another node: claimed twice | 1 | `arch-check-root-node-claimed-twice` |
| *(new)* TypeScript nodes on two root packages claim the units under each; one arrow licenses every cross edge | 0 | `arch-check-root-node-ts` |
| *(new)* Python `source_roots`: two packages under their own entries, units by dotted name | 0 | `arch-check-source-roots-workspace` |
| *(new)* Python `source_roots`: top-level facts span every entry with dotted ids and cross-root edges | 0 | `arch-check-source-roots-facts` |
| *(new)* `source_root` and `source_roots` both set: refused naming both keys | 2 | `arch-check-source-roots-both-forms` |
| *(new)* `source_roots` in a `typescript` section or at the top level: refused naming the key | 2 | `arch-check-index-typescript-source-roots-rejected`, `arch-check-index-top-level-source-roots-rejected` |
| *(new)* a root package under no `source_roots` entry, under two, or an entry holding no root package | 2 | `arch-check-source-roots-root-package-in-none`, `arch-check-source-roots-root-package-in-two`, `arch-check-source-roots-unused` |
| *(new)* invalid `source_roots`: empty, not strings, a repeated, absolute, non-canonical, symlink-escaping or non-directory entry, nested entries | 2 | `arch-check-source-roots-invalid-empty`, `arch-check-source-roots-invalid-not-strings`, `arch-check-source-roots-invalid-repeated`, `arch-check-source-roots-invalid-absolute`, `arch-check-source-roots-invalid-non-canonical`, `arch-check-source-roots-invalid-symlink-escape`, `arch-check-source-roots-invalid-not-a-directory`, `arch-check-source-roots-invalid-nested` |

## la-arch-check: multi-language

| Branch | Exit | Cases |
|---|---|---|
| *(new)* disjoint roots, each arrow measured in its own language | 0 | `arch-check-mixed-disjoint-roots-clean` |
| *(new)* an arrow is covered only by its own language's edges (incl. same local ids under two roots) | 1 | `arch-check-mixed-arrow-dead-without-own-edge`, `arch-check-mixed-same-local-ids` |
| *(new)* witness: first sorted source module then target per language; missing edges sorted over the union | 1 | `arch-check-mixed-witness-order` |
| *(new)* claims findings in both languages, python first | 1 | `arch-check-mixed-claims-both-languages` |
| *(new)* fixed output order whatever the model's root order | 1 | `arch-check-mixed-output-order` |

## la-arch-check: TypeScript adapter

| Branch | Exit | Cases |
|---|---|---|
| *(new)* clean TS repo: directory, module-file and derived units, root barrel exempt, type-only import, no tsconfig | 0 | `arch-check-ts-ok` |
| *(new)* a unit is one module file of any source extension (`.ts .tsx .mts .cts .js .jsx .mjs .cjs`) | 0 | `arch-check-ts-unit-module-file` |
| *(new)* ambiguous unit (dir and file, or two extensions): declared and derived templates | 1 | `arch-check-ts-unit-ambiguous-declared`, `arch-check-ts-unit-ambiguous-derived` |
| *(new)* node in path notation; declared and derived units missing on disk | 1 | `arch-check-ts-units-missing` |
| *(new)* invisible files (test globs, `*.d.ts`, `node_modules`) are neither units nor measured sources | 1 | `arch-check-ts-invisible-files` |
| *(new)* top-level units (files, dirs with a visible source); dirs without sources and non-source files are not units | 1 | `arch-check-ts-unclaimed-top-level` |
| *(new)* derived unit collides with a declared unit, segment-wise | 1 | `arch-check-ts-claims-child-collides` |
| *(new)* symlinks followed inside `source_root`, not when escaping; a cycle is walked once | 1 | `arch-check-ts-symlinks` |
| *(new)* `source_root`: prefix-free units and module ids, nearest tsconfig searched from under it | 1 | `arch-check-ts-source-root` |
| *(new)* model-truth over TS edges: missing edge, dead arrow, shadowed arrow; legacy arrows counted by the ratchet | 1 | `arch-check-ts-truth-missing-edge`, `arch-check-ts-truth-dead-arrow`, `arch-check-ts-truth-shadowed-arrow`, `arch-check-ts-ratchet-mismatch` |
| *(new)* runtime edge forms: static import/export forms, `export * as ns`, `import x = require()`, mixed specifiers, empty named lists (`import {}`, `export {}`), value used as a type; literal `import()`/`require()` (also `.cjs`); non-literal and member calls ignored | 1 | `arch-check-ts-edges-static-forms`, `arch-check-ts-edges-dynamic-forms` |
| *(new)* type-only forms never count (`import type`, all-`type` specifiers, `export type`, `export type *`, `import type x = require()`, import types incl. `typeof` and nested, `/// <reference>`, JSDoc) | 0 | `arch-check-ts-edges-type-only` |
| *(new)* resolution: `paths`/`baseUrl`, bundler default, nodenext, node16 per-file format, `.js`/`.mjs` naming TS sources, index barrels | 1 | `arch-check-ts-resolve-paths-baseurl`, `arch-check-ts-resolve-bundler-default`, `arch-check-ts-resolve-nodenext`, `arch-check-ts-resolve-node16` |
| *(new)* tsconfig selection: section key, nearest upward, `extends` | 1 | `arch-check-ts-tsconfig-key`, `arch-check-ts-tsconfig-nearest`, `arch-check-ts-tsconfig-extends` |
| *(new)* tsconfig selection with several roots: each root resolves under its own nearest tsconfig.json | 0 | `arch-check-ts-tsconfig-per-root` |
| *(new)* a tsconfig holding JavaScript: setup error naming it, never executed | 2 | `arch-check-ts-tsconfig-never-executed` |
| *(new)* a tsconfig the compiler rejects (missing `extends` target): setup error naming it | 2 | `arch-check-ts-tsconfig-invalid` |
| *(new)* a `tsconfig` key resolving outside the repo: setup error naming `tsconfig` | 2 | `arch-check-ts-tsconfig-escapes` |
| *(new)* project references: solution root, nested, outDir/declarationDir/rootDir, `.d.mts`/`.d.cts` mapped to sources whether built or not, a stale output is the file it is; owner by depth-first order, overlapping includes, cycle, root fallback | 1 | `arch-check-ts-project-references`, `arch-check-ts-project-references-ownership` |
| *(new)* JS units and targets resolve with `allowJs` off | 1 | `arch-check-ts-allowjs-off` |
| *(new)* externals (npm package, `node:` and bare builtins, subpath, unresolved bare), targets outside `root_package`, root barrel target | 0 | `arch-check-ts-externals` |
| *(new)* unresolved relative specifiers attributed lexically (`..`, `?`/`#` suffix, extension), escape unattributed | 1 | `arch-check-ts-unresolved-relative` |
| *(new)* native TS facts (`--language typescript --emit facts`): units in model order (present, missing, ambiguous with sorted candidates), sorted top-level units, sorted edges with first witnesses | 0 | `arch-check-ts-facts` |

## la-arch-diagrams

| Branch | Exit | Cases |
|---|---|---|
| fresh docs: nothing printed, nothing written | 0 | `arch-diagrams-noop-when-fresh` |
| rewritten docs printed; rendering (nested, flat, predicates, several views and docs, title escape, virtual shape, legacy dashing) | 0 | `arch-diagrams-rewrite-hierarchical`, `arch-diagrams-rewrite-flat-depth-1`, `arch-diagrams-root-flag`, `arch-diagrams-predicates-and-multiple-views`, `arch-diagrams-title-escape-and-virtual-shape`, `arch-diagrams-legacy-only-when-all-contributors-are`, `arch-diagrams-crlf-outside-block-preserved` |
| index missing / invalid YAML / not a mapping / no diagrams block / block not a mapping | 1 | `arch-diagrams-index-missing`, `arch-diagrams-index-invalid-yaml`, `arch-diagrams-index-not-mapping`, `arch-diagrams-no-diagrams-block`, `arch-diagrams-diagrams-not-mapping` |
| *(new)* index repeats a key: invalid YAML with the duplicate-key error, no doc rewritten | 1 | `arch-diagrams-index-duplicate-key` |
| model/views findings block generation (incl. *(new)* malformed metadata) | 1 | `arch-diagrams-parse-findings-block-generation`, `arch-diagrams-malformed-metadata` |
| key not an arc42 path (`!r`) | 1 | `arch-diagrams-key-not-arc42-path` |
| view not defined (incl. string view list) | 1 | `arch-diagrams-view-not-defined`, `arch-diagrams-view-ids-string-iterates` |
| *(new)* a violated LikeC4 layout: the layout message, no doc rewritten | 1 | `arch-diagrams-no-views-file` |
| missing / duplicate / out-of-order markers; earlier docs already written | 1 | `arch-diagrams-marker-missing`, `arch-diagrams-marker-duplicate`, `arch-diagrams-marker-order`, `arch-diagrams-first-error-stops-later-docs` |
| mapped doc missing, unreadable, a directory or under a regular file: the os.* text naming the doc | 1 | `arch-diagrams-doc-missing`, `arch-diagrams-doc-permission-denied`, `arch-diagrams-doc-is-directory`, `arch-diagrams-doc-not-a-directory` |
| *(new)* `architecture/` cannot be listed: the os.* text naming `architecture` | 1 | `arch-diagrams-untraversable` |
| usage error; `--help` | 2/0 | `arch-diagrams-usage-unknown-flag`, `arch-diagrams-help` |
| *(new)* a wrapped model renders as unwrapped: grandchild subgraphs, nested predicate endpoints, legacy roll-up, `view_depth` | 0 | `arch-diagrams-wrapped-nested-predicates-depth` |
| *(new)* nested includes and predicate anchors reach relative to themselves: overlapping includes, anchor equal to an endpoint, descendant vs unrelated sources, self-edge collapse, mixed legacy contributors, nested ids in a flat diagram | 0 | `arch-diagrams-nested-selections` |
| *(new)* same local ids under two roots: one relation per root, each scoped view draws its own | 0 | `arch-diagrams-same-local-ids-two-roots` |
| *(new)* an unscoped view blocks generation | 1 | `arch-diagrams-view-unscoped-refuses` |

## la-arch-scaffold

| Branch | Exit | Cases |
|---|---|---|
| *(new)* `model.c4` with kinds and tags in one `specification` block and, in one `model` block, one node per top-level unit and one relation per measured edge; views, arc42 with diagrams, index additions; written paths in fixed order | 0 | `arch-scaffold-python` |
| *(new)* cycle keeps both arrows; an index already setting `legacy_arrows` gets only `diagrams`, the rest byte-identical | 0 | `arch-scaffold-cycle` |
| *(new)* a unit without edges still gets a node | 0 | `arch-scaffold-unit-without-edges` |
| *(new)* mixed repo: one `specification` block, both language roots in one `model` block, one view per language, both diagrams in `system.arc42.md` | 0 | `arch-scaffold-mixed`, `twin-scaffold-forwarded-top-level` |
| *(new)* id derivation: hyphen to `_` with the raw title; leading digit gets `n_`; order follows unit names | 0 | `arch-scaffold-ts-hyphenated`, `arch-scaffold-leading-digit` |
| *(new)* id collision between two units of one language: names both, writes nothing | 2 | `arch-scaffold-id-collision` |
| *(new)* a unit name containing `'` cannot be a model string: refused by name, nothing written | 2 | `arch-scaffold-unquotable-unit` |
| *(new)* a write failing after earlier writes succeeded undoes them: repo unchanged, no paths printed | 2 | `arch-scaffold-write-failure` |
| *(new)* an index with CRLF lines keeps them byte for byte; the additions use LF | 0 | `arch-scaffold-crlf-index` |
| *(new)* an existing LikeC4 source at any depth (canonical, legacy `model/*.c4`, nested `.likec4`) or `*.arc42.md` refused by name, the first in code-point order; repo unchanged | 2 | `arch-scaffold-existing-model`, `arch-scaffold-existing-legacy-model`, `arch-scaffold-existing-nested-likec4`, `arch-scaffold-existing-views`, `arch-scaffold-existing-arc42`, `arch-scaffold-existing-first-clash-code-point` |
| *(new)* `architecture/index.yaml` missing or not valid YAML, nothing written | 2 | `arch-scaffold-index-missing`, `arch-scaffold-index-invalid` |
| *(new)* `architecture/index.yaml` repeats a key: invalid YAML with the duplicate-key error, nothing written | 2 | `arch-scaffold-index-duplicate-key` |
| *(new)* other twin unreachable: install hint, nothing written | 2 | `arch-scaffold-twin-unavailable` |
| *(new)* other twin returns schema-invalid top-level facts: protocol failure, nothing written | 2 | `twin-scaffold-top-level-schema-invalid` |

## la-arch-migrate

| Branch | Exit | Cases |
|---|---|---|
| *(new)* an unversioned legacy layout merged into one `specification` and one `model` block (several files, one `model/model.c4`); `views.c4` kept or created empty; the format stamped; written paths (layout files, then the config) and deleted paths printed | 0 | `arch-migrate-multi-file`, `arch-migrate-single-file`, `arch-migrate-views-created` |
| *(new)* comments and blank lines outside blocks go to the top; each opening-line comment stays with its interior | 0 | `arch-migrate-comments-outside-blocks` |
| *(new)* no `index.yaml` needed | 0 | `arch-migrate-no-index` |
| *(new)* parse findings inside blocks do not prevent migration; reordered findings compare as a multiset | 0 | `arch-migrate-parse-findings`, `arch-migrate-findings-reordered` |
| *(new)* other files keep `architecture/model/` | 0 | `arch-migrate-keeps-other-files` |
| *(new)* the current format: nothing to migrate, naming the format | 0 | `arch-migrate-already-canonical` |
| *(new)* unversioned without a layout to convert (canonical; no `architecture/`; no LikeC4 source, with or without an index): only the format stamped | 0 | `arch-migrate-unversioned-canonical`, `arch-migrate-no-architecture`, `arch-migrate-no-model`, `arch-migrate-index-without-model` |
| *(new)* unversioned without a LikeC4 source: the index is never read, so a repeated key in it does not block the stamp | 0 | `arch-migrate-index-duplicate-key-without-model` |
| *(new)* stamp placement: after leading comments and blank lines, after a directive and `---`, the file's CRLF, an empty file, a comment-only file without a final line break; a removed key does not block it | 0 | `arch-migrate-stamp-after-comments`, `arch-migrate-stamp-document-marker`, `arch-migrate-stamp-crlf`, `arch-migrate-stamp-empty`, `arch-migrate-stamp-comment-only`, `arch-migrate-schema-errors-kept` |
| *(new)* refused, repo unchanged: no committed config (names `/la:init`); a newer or invalid format (the format check's message); an older format no release used; a config that cannot be read, is not valid YAML or not a mapping; a config the stamp cannot edit (set `format` by hand) | 2 | `arch-migrate-no-config`, `arch-migrate-format-newer`, `arch-migrate-format-invalid`, `arch-migrate-format-unknown-older`, `arch-migrate-config-invalid-yaml`, `arch-migrate-config-not-utf8`, `arch-migrate-config-scalar`, `arch-migrate-config-list`, `arch-migrate-stamp-flow-refused` |
| *(new)* `architecture/` cannot be listed: the os.* text naming `architecture`, config not stamped | 2 | `arch-migrate-untraversable` |
| *(new)* refused, repo unchanged: a legacy layout whose `index.yaml` is not valid UTF-8, not valid YAML, repeats a key (the duplicate-key error) or is not a mapping | 2 | `arch-migrate-index-not-utf8`, `arch-migrate-index-invalid-yaml`, `arch-migrate-index-duplicate-key`, `arch-migrate-index-not-mapping` |
| *(new)* arc42 keys converted: doc moved to its id name, key line removed, emptied metadata block removed, diagrams key renamed, other bytes kept; doc already at its target; a statement or block sharing its line removed alone; cross-cutting docs flattened (a non-string entry left as is); legacy layout and arc42 keys in one run | 0 | `arch-migrate-arc42-keys-canonical`, `arch-migrate-arc42-doc-at-target`, `arch-migrate-arc42-emptied-metadata`, `arch-migrate-arc42-inline-statement`, `arch-migrate-cross-cutting-flattened`, `arch-migrate-cross-cutting-non-string-entry`, `arch-migrate-legacy-and-arc42-keys` |
| *(new)* refused moves, nothing written: source missing (or outside the repo, or a doc already at its target), source moved twice (also a doc already at its target), shared target, target taken (also by another move's source), diagrams key taken; only the first refusal, by plan order then check order | 2 | `arch-migrate-refuse-source-missing`, `arch-migrate-refuse-source-outside-repo`, `arch-migrate-refuse-doc-at-target-missing`, `arch-migrate-refuse-source-moved-twice`, `arch-migrate-refuse-doc-at-target-claimed`, `arch-migrate-refuse-shared-target`, `arch-migrate-refuse-target-taken`, `arch-migrate-refuse-target-is-other-source`, `arch-migrate-refuse-diagrams-key-taken`, `arch-migrate-refuse-check-order`, `arch-migrate-refuse-elements-first` |
| *(new)* not migratable (another LikeC4 source, a `views` block or top-level text in a legacy file): layout message, nothing written, the config not stamped | 2 | `arch-migrate-not-migratable`, `arch-migrate-views-block-in-legacy-file`, `arch-migrate-top-level-text` |
| *(new)* the merged files would parse differently: nothing written | 2 | `arch-migrate-verification-mismatch` |
| *(new)* a failing delete after both writes: created files removed, repo and config unchanged (every failure point and failed restores: the migrate unit tests) | 2 | `arch-migrate-write-failure` |
| *(new)* usage error; `--help` | 2/0 | `arch-migrate-usage-unknown-flag`, `arch-migrate-help` |
| *(new)* 0.4.0 → 0.14.0: `conventions.exempt` moves verbatim (comments kept), dedented, to after the `format` line; an emptied `conventions:` mapping is removed; without it only the format is stamped | 0 | `arch-migrate-exempt-block-sequence`, `arch-migrate-exempt-flow-sequence-emptied`, `arch-migrate-exempt-nothing-to-move` |
| *(new)* 0.4.0 → 0.14.0 not migratable (a flow-style `conventions:` mapping, an alias, anchor or tag on or in the entry, a merge key in `conventions:`): names the manual edit, nothing written | 2 | `arch-migrate-exempt-flow-conventions-refused`, `arch-migrate-exempt-alias-refused`, `arch-migrate-exempt-anchor-refused`, `arch-migrate-exempt-tag-refused`, `arch-migrate-exempt-merge-key-refused` |
| *(new)* the stealth file is migrated and stamped in place, its absolute path printed; the working tree unchanged | 0 | `arch-migrate-stealth-file` |

## la-config

| Branch | Exit | Cases |
|---|---|---|
| `show`: defaults (no file, empty, comments, `{}`), partial, falsy kept, YAML 1.1, full, integer float, non-ASCII, portable pattern | 0 | `config-show-defaults`, `config-show-empty-file`, `config-show-empty-mapping`, `config-show-comments-only`, `config-show-partial-nested`, `config-show-explicit-falsy`, `config-show-yaml11-booleans`, `config-show-full`, `config-show-integer-ratio`, `config-show-non-ascii`, `config-show-portable-patterns` |
| *(new)* `commands.typecheck`: per-language defaults (shown in every `show` golden), explicit `null` kept, `get` of a default | 0 | `config-show-typecheck-null`, `config-get-typecheck-default` |
| *(new)* `commands.typecheck` as a plain string, or with an unknown language key | 1 | `config-error-typecheck-string`, `config-error-typecheck-unknown-language` |
| *(new)* gate keys: `tracker`, `openspec`, `architecture`, `reviewers.codex`, `conventions.rules` with their defaults (shown in every `show` golden), explicit values and falsy values kept, YAML 1.1 `codex: no`, `get` of the rules default | 0 | `config-show-defaults`, `config-show-full`, `config-show-explicit-falsy`, `config-show-yaml11-booleans`, `config-get-conventions-rules-default` |
| *(new)* removed keys `reviewers.coderabbit` and `reviewers.sonar.enabled`; unknown `tracker`; unknown `conventions.rules` id | 1 | `config-error-removed-coderabbit`, `config-error-removed-sonar-enabled`, `config-error-unknown-tracker`, `config-error-unknown-conventions-rule` |
| *(new)* strict scalar types: string/int for a bool, string for a number (pydantic used to coerce) | 1 | `config-error-lax-string-bool`, `config-error-lax-int-bool`, `config-error-lax-string-float` |
| `get`: bool, null (empty line), string, float, list/mapping as JSON, non-ASCII | 0 | `config-get-bool-true`, `config-get-bool-false`, `config-get-null-is-empty`, `config-get-string`, `config-get-float`, `config-get-integer-float`, `config-get-empty-list`, `config-get-list`, `config-get-mapping`, `config-get-non-ascii`, `config-get-non-ascii-in-list` |
| `get`: unknown key; key into a scalar; an object member name | 2 | `config-get-unknown-key`, `config-get-into-scalar`, `config-get-object-member` |
| invalid config (key named) | 1 | `config-error-unknown-top-key`, `config-error-unknown-nested-key`, `config-error-ratio-zero`, `config-error-ratio-above-one`, `config-error-ratio-negative`, `config-error-invalid-regex`, `config-error-pattern-not-string`, `config-error-bool-not-bool`, `config-error-exempt-not-list`, `config-error-command-not-string`, `config-error-null-section`, `config-error-top-level-list`, `config-error-top-level-scalar`, `config-error-invalid-yaml`, `config-error-impossible-date`, `config-error-refused-tag`, `config-get-invalid-config` |
| *(new)* non-portable `issue_key_pattern` | 1 | `config-error-non-portable-lookbehind`, `config-error-non-portable-named-group`, `config-error-non-portable-inline-flag`, `config-error-non-portable-possessive`, `config-error-non-portable-atomic` |
| repo root: `--root`, discovery from a subdir, no `.git` | 0 | `config-root-flag`, `config-root-discovery-from-subdir`, `config-root-without-git-is-cwd` |
| usage errors; `--help`; *(new)* `--` honoured | 2/0 | `config-usage-no-args`, `config-usage-unknown-subcommand`, `config-usage-get-without-key`, `config-usage-root-after-subcommand`, `config-usage-unknown-flag`, `config-usage-show-extra-positional`, `config-help`, `config-double-dash` |
| *(new)* `get languages`: repo languages in registry order (both markers; stray script; `null` keeps the language; explicit command without markers; exempt and git-ignored files not counted) | 0 | `config-get-languages-mixed`, `config-get-languages-stray-script`, `config-get-languages-typecheck-null`, `config-get-languages-explicit`, `config-get-languages-exempt-not-counted` |
| *(new)* `get languages` outside a git repository | 2 | `config-get-languages-not-git` |
| *(new)* `get languages` when git fails to list the repo's files | 2 | `config-get-languages-git-failed` |
| *(new)* `get lang.<language>.<key>`: every public key of both languages, in any repo (lists as JSON, strings as text) | 0 | `config-get-lang-python-source-extensions`, `config-get-lang-python-source-globs`, `config-get-lang-python-test-globs`, `config-get-lang-python-declaration-globs`, `config-get-lang-python-comment-prefix`, `config-get-lang-python-suppression`, `config-get-lang-python-waiver`, `config-get-lang-python-baseline-file`, `config-get-lang-python-markers`, `config-get-lang-typescript-source-extensions`, `config-get-lang-typescript-source-globs`, `config-get-lang-typescript-test-globs`, `config-get-lang-typescript-declaration-globs`, `config-get-lang-typescript-comment-prefix`, `config-get-lang-typescript-suppression`, `config-get-lang-typescript-waiver`, `config-get-lang-typescript-baseline-file`, `config-get-lang-typescript-markers` |
| *(new)* `get lang.…`: internal field, unregistered language, no key | 2 | `config-get-lang-internal-key-refused`, `config-get-lang-unknown-language`, `config-get-lang-without-key` |
| *(new)* `living-architecture.local.yaml`: deep-merged over the committed file (or the defaults), one stderr note per key it sets in schema order (`show` only); an empty file overrides nothing | 0 | `config-local-show-override`, `config-local-deep-merge`, `config-local-without-committed`, `config-local-empty`, `config-get-local-override` |
| *(new)* `living-architecture.local.yaml`: a key outside `tracker`/`reviewers.codex` (top level, nested, `format`), an invalid value, invalid YAML, a non-mapping top level (local file named) | 1 | `config-local-refused-top-key`, `config-local-refused-nested-key`, `config-local-format-refused`, `config-local-invalid-value`, `config-local-invalid-yaml`, `config-local-top-level-list` |
| *(new)* a repeated key in `living-architecture.yaml` or `living-architecture.local.yaml`: a config error naming the file, the key and both lines | 1 | `config-show-duplicate-key`, `config-local-duplicate-key` |
| *(new)* a config that cannot be read (the os.* text) or is not valid UTF-8 (invalid YAML): a config error, never a crash | 1 | `config-unreadable`, `config-not-utf8` |
| *(new)* `format`: `null` in the defaults (shown in every `show` golden), `get format` | 0 | `config-show-defaults`, `config-get-format` |
| *(new)* the top-level `exempt`: default `[]` (also through `trmv-config`), the list as written | 0 | `config-get-exempt-default`, `config-get-exempt-top-level` |
| *(new)* the retired `conventions.exempt`: a config error naming `exempt` | 1 | `config-show-conventions-exempt-retired` |
| *(new)* files under the top-level `exempt` do not make a language (also through `trmv-config`) | 0 | `config-get-languages-exempt-top-level` |
| *(new)* the trmv keys la's schema takes by reference get their defaults (`exempt` `[]`, `commands.typecheck` both languages); an explicit null under them is kept; explicit empty lists and `false` are kept | 0 | `config-show-trmv-keys-referenced`, `config-show-null-through-reference`, `config-show-falsy-top-level-exempt` |

## The committed config files

| Branch | Exit | Cases |
|---|---|---|
| *(new)* both files present: every config-reading command refuses with one message naming both, before the format check | 2 | `conventions-both-config-files-refused`, `config-both-files-refused` |
| *(new)* an la command ignores `trmv.yaml` (no format check, no values) | 0 | `config-trmv-file-ignored-by-la` |

## Stealth mode: the config files

| Branch | Exit | Cases |
|---|---|---|
| *(new)* the la stealth config `<C>/living-architecture/living-architecture.yaml` is read: from a linked worktree, from a subdirectory; `stealth` is true | 0 | `config-stealth-linked-worktree`, `config-stealth-from-subdir`, `config-stealth-get-stealth` |
| *(new)* `stealth` is false: a committed config, no config file, outside git, a submodule (its own common dir), a stealth path that is not a regular file | 0 | `config-get-stealth-committed`, `config-get-stealth-no-config`, `config-stealth-outside-git`, `config-stealth-submodule-own-dir`, `config-stealth-file-is-directory` |
| *(new)* more than one of the four config files: one message naming every file in lookup order, nothing else | 2 | `config-stealth-both-committed-and-stealth`, `config-stealth-three-files` |
| *(new)* `la-config show` notes the stealth file it read on stderr | 0 | `config-stealth-show-note` |
| *(new)* config errors: `stealth` set in a root or stealth file; `architecture: true` in the stealth file; the root local file in stealth; a core leak token (a name, a command) in `leaks.allow`; `leaks` in a root file — each naming the key or token and the file | 1 | `config-stealth-key-refused`, `config-stealth-key-refused-in-stealth-file`, `config-stealth-architecture-refused`, `config-stealth-local-file-refused`, `config-stealth-leaks-core-token-refused`, `config-stealth-leaks-command-token-refused`, `config-leaks-in-root-file-refused` |
| *(new)* `leaks.allow`: a waivable token kept, empty by default | 0 | `config-stealth-leaks-allow`, `config-stealth-leaks-allow-default` |
| *(new)* `openspec_store`: the `la-` id when the private store applies; an empty line when the repo tracks `openspec/`, with `openspec: false`, or outside stealth | 0 | `config-stealth-openspec-store`, `config-stealth-openspec-store-repo-tracks`, `config-stealth-openspec-store-disabled`, `config-openspec-store-not-stealth` |
| *(new)* `openspec_store_path`: the private store under `XDG_DATA_HOME`, normalized as the OpenSpec CLI does, or under `.local/share` of the home directory when it is unset, relative or empty; the same path from a linked worktree; an empty line when the repo tracks `openspec/`, with `openspec: false`, or outside stealth | 0 | `config-stealth-openspec-store-path-xdg`, `config-stealth-openspec-store-path-xdg-unnormalized`, `config-stealth-openspec-store-path-xdg-unset`, `config-stealth-openspec-store-path-xdg-relative`, `config-stealth-openspec-store-path-xdg-empty`, `config-stealth-openspec-store-path-linked-worktree`, `config-stealth-openspec-store-path-repo-tracks`, `config-stealth-openspec-store-path-disabled`, `config-openspec-store-path-not-stealth` |
| *(new)* `la-config show` lists `openspec_store` and `openspec_store_path` when the private store applies | 0 | `config-stealth-show-openspec-store` |
| *(new)* the stealth file stands in for the committed one: its older format is refused naming `la-arch-migrate` | 2 | `conventions-stealth-format-older` |

## la-config and trmv-config

| Branch | Exit | Cases |
|---|---|---|
| *(new)* `get languages` equals `la-config get languages` | 0 | `config-get-languages-la-repo` |

## la-doctor

| Branch | Exit | Cases |
|---|---|---|
| healthy (defaults / config file / `--root`); no config file means no consistency checks | 0 | `doctor-ok-defaults`, `doctor-ok-config-file`, `doctor-root-flag` |
| invalid config; `git`/`gh` missing; all problems in order | 1 | `doctor-config-invalid`, `doctor-missing-git`, `doctor-missing-gh`, `doctor-missing-both`, `doctor-all-problems-in-order` |
| *(new)* a repeated config key: the failure names the file, the key and both lines | 1 | `doctor-config-duplicate-key` |
| *(new)* `architecture/index.yaml` cannot be checked (here under a regular file): a failure with the os.* text, not absence | 1 | `doctor-index-not-a-directory` |
| usage errors (`--expect` is no option); `--help` | 2/0 | `doctor-usage-unknown-flag`, `doctor-usage-expect-removed`, `doctor-help` |
| *(new)* `--plugin DIR` matches the nearest `.claude-plugin/plugin.json` at or above DIR (absolute, past a non-file or dangling `plugin.json`; relative to the cwd) | 0 | `doctor-plugin-match`, `doctor-plugin-relative-dir`, `doctor-plugin-dangling-link` |
| *(new)* `--plugin` DIR with a leading `//` resolves as `/` | 1 | `doctor-plugin-double-slash` |
| *(new)* `--plugin`: the nearest manifest cannot be inspected (any stat or read error but a missing entry) | 1 | `doctor-plugin-unreadable` |
| *(new)* `--plugin`: the installed major.minor, whatever follows (another patch, a prerelease rest, leading zeros, components beyond any float) | 0 | `doctor-plugin-same-series-other-patch`, `doctor-plugin-same-series-prerelease`, `doctor-plugin-same-series-leading-zeros`, `doctor-plugin-huge-components` |
| *(new)* `--plugin` series older than the tools': names the plugin update command | 1 | `doctor-plugin-behind` |
| *(new)* `--plugin` series newer than the tools' (newer minor, other major, a 400-digit minor), naming the plugin's series and the invoking twin's install command at the plugin's version (byte-exact per twin, plain and prerelease) | 1 | `doctor-plugin-newer-minor`, `doctor-plugin-other-major`, `doctor-plugin-huge-component-mismatch`, `doctor-plugin-mismatch-python`, `doctor-plugin-mismatch-typescript`, `doctor-plugin-mismatch-prerelease-python`, `doctor-plugin-mismatch-prerelease-typescript` |
| *(new)* `--plugin`: no manifest at or above DIR; manifest not valid JSON (syntax, `NaN`, BOM, invalid UTF-8), not an object, no or non-string `version`, `version` with a lone surrogate, or not `<digits>.<digits>.<rest>` (two components, `v` prefix, empty rest, non-ASCII digit, an escaped surrogate pair) | 1 | `doctor-plugin-not-found`, `doctor-plugin-invalid-json`, `doctor-plugin-nan`, `doctor-plugin-bom`, `doctor-plugin-invalid-utf8`, `doctor-plugin-not-an-object`, `doctor-plugin-no-version`, `doctor-plugin-version-not-string`, `doctor-plugin-lone-surrogate`, `doctor-plugin-surrogate-pair`, `doctor-plugin-version-two-components`, `doctor-plugin-version-v-prefix`, `doctor-plugin-version-empty-rest`, `doctor-plugin-version-non-ascii-digit` |
| *(new)* `--plugin` without a value | 2 | `doctor-usage-plugin-without-value` |
| *(new)* `--twin` (internal option) prints `<language> <version> <contract-hash>`, per twin | 0 | `doctor-twin-identity-python`, `doctor-twin-identity-typescript` |
| *(new)* `--require-config`: missing file is a finding naming `/la:init`; a valid, consistent file is healthy; an invalid file reports the config error | 1/0/1 | `doctor-require-config-missing`, `doctor-require-config-present`, `doctor-require-config-invalid` |
| *(new)* config vs disk: `openspec` true without / false with `openspec/`; `architecture` true without / false with `architecture/index.yaml`; `tracker: none` with `openspec: false`, reported only with `--require-plan-store`; several findings in a fixed order | 1 | `doctor-openspec-enabled-absent`, `doctor-openspec-disabled-present`, `doctor-architecture-enabled-absent`, `doctor-architecture-disabled-present`, `doctor-no-plan-store`, `doctor-plan-store-not-required`, `doctor-several-inconsistencies` |
| *(new)* an `architecture/` directory without `index.yaml` is not a setup | 0 | `doctor-architecture-unrelated-dir` |
| *(new)* TypeScript repo language: `node` and `npx` required (both missing; only `npx`); a Python-only repo and a non-git directory need neither | 1/0 | `doctor-typescript-missing-node`, `doctor-typescript-missing-npx`, `doctor-python-without-node`, `doctor-not-git-skips-languages` |
| *(new)* git fails to list the repo's files: a problem | 1 | `doctor-git-failed` |
| *(new)* local file: git-ignored is healthy and named as a second source (after the committed file, or after the defaults outside git) | 0 | `doctor-local-ignored-ok`, `doctor-local-not-git` |
| *(new)* local file: tracked (committed, staged), not ignored, git failure; placed after the consistency findings and before the missing executables | 1 | `doctor-local-tracked`, `doctor-local-staged`, `doctor-local-not-ignored`, `doctor-local-git-failed`, `doctor-local-finding-order` |
| *(new)* local file: consistency on the merged config; validated without a committed file; alone it does not satisfy `--require-config`, which still validates it | 1 | `doctor-local-consistency-merged`, `doctor-local-only-invalid`, `doctor-require-config-local-only`, `doctor-require-config-local-invalid` |
| *(new)* a format refusal is the problem line and skips the config checks (no schema error for a newer key, no config-vs-disk findings, no language executables); the version, local-file and required-executable checks still run | 1 | `doctor-format-newer-unknown-key`, `doctor-format-older`, `doctor-format-missing-require-config`, `doctor-format-missing-plugin-mismatch`, `doctor-format-missing-other-checks-run` |

`--contract-hash` *(new)* prints a value that changes with `shared/`; it is pinned by `tests/test_contract.py`.
| *(new)* no `trmv-doctor` on `PATH`: one finding naming it and the invoking twin's la install command, which installs the trmv commands too | 1 | `doctor-la-trmv-missing-python`, `doctor-la-trmv-missing-typescript` |
| *(new)* the first `trmv-doctor` on `PATH` reports another version: one finding naming both versions and the install command | 1 | `doctor-la-trmv-version-mismatch` |
| *(new)* the first `trmv-doctor` on PATH reports another trmv contract hash: one finding naming both identities and the invoking twin's la install command | 1 | `doctor-la-trmv-hash-mismatch` |
| *(new)* the first `trmv-doctor` on `PATH` matches the invoking language, version and trmv hash: no trmv finding | 0 | `doctor-la-trmv-match-python`, `doctor-la-trmv-match-typescript` |
| *(new)* both config files: the both-files problem once, replacing format, schema and consistency checks | 1 | `doctor-la-both-files` |
| *(new)* `--require-config` in a trmv-only repo: the la missing-config finding | 1 | `doctor-la-require-config-trmv-only` |
| *(new)* stealth: `--require-config` accepts the stealth file, the ok line names it; `--require-plan-store` needs no tracker or OpenSpec | 0 | `doctor-stealth-require-config`, `doctor-stealth-plan-store` |
| *(new)* stealth with the private store, ready: the OpenSpec CLI lists the id with the store path as its root, an existing directory, also through a symbolic link; a repo tracking `openspec/` keeps its own | 0 | `doctor-stealth-private-store-registered`, `doctor-stealth-private-store-symlinked-data`, `doctor-stealth-repo-openspec-not-reported` |
| *(new)* stealth with the private store, not ready: one finding naming `/la:openspec-init` (in place of the `openspec/` finding) and no other error, when the id is not listed, its directory is gone, it is listed at another directory or at the old location in the stealth directory, the root is absent, not a string, a regular file or a dangling link, or the CLI is missing or fails | 1 | `doctor-stealth-private-store-unregistered`, `doctor-stealth-private-store-missing`, `doctor-stealth-private-store-elsewhere`, `doctor-stealth-private-store-old-location`, `doctor-stealth-private-store-root-absent`, `doctor-stealth-private-store-root-not-string`, `doctor-stealth-private-store-root-not-directory`, `doctor-stealth-private-store-root-dangling-link`, `doctor-stealth-private-store-cli-missing`, `doctor-stealth-private-store-cli-fails` |
| *(new)* stealth registry findings (la's and trmv's paths): staged as an addition, or untracked and not ignored; paths read NUL-delimited and named verbatim | 1 | `doctor-stealth-staged-baseline`, `doctor-stealth-untracked-openspec`, `doctor-stealth-untracked-openspec-unicode-path`, `doctor-stealth-untracked-openspec-newline-path`, `doctor-stealth-untracked-index` |
| *(new)* a committed and a stealth config together: the multiple-files finding | 1 | `doctor-stealth-multiple-files` |
| *(new)* outside stealth no registry check runs | 0 | `doctor-stealth-not-in-stealth` |

## la-check-conventions

| Branch | Exit | Cases |
|---|---|---|
| gate CLEAR | 0 | `conventions-clean`, `conventions-import-wrappers-in-prologue`, `conventions-missing-file-skipped`, `conventions-text-ratio-empty-file`, `conventions-text-ratio-boundary-equal`, `conventions-test-file-classification-bare-names` |
| import-not-top: after code, in functions, wrappers after code, def in a wrapper, second string | 1 | `conventions-import-after-code`, `conventions-import-in-functions`, `conventions-import-wrappers-after-code`, `conventions-import-wrapper-with-def-ends-prologue`, `conventions-import-after-second-string` |
| composite-assert (tests only); raises-single-throw (every callee form) | 1 | `conventions-composite-assert`, `conventions-raises-single-throw` |
| test-file classification | 1/0 | `conventions-test-file-classification`, `conventions-test-file-classification-bare-names` |
| waivers (valid, compact, wrong rule, no reason, wrong case) | 1 | `conventions-waivers` |
| unreadable (decode error, directory, *(new)* under an unsearchable directory); syntax error | 1 | `conventions-unreadable-binary`, `conventions-unreadable-directory`, `conventions-unreadable-untraversable`, `conventions-syntax-error` |
| text-ratio: source over, tests over, standalone strings; cap from flag / config | 1/0 | `conventions-text-ratio-source-over`, `conventions-text-ratio-tests-over`, `conventions-text-ratio-standalone-strings`, `conventions-text-ratio-cap-flag`, `conventions-text-ratio-config-cap` |
| exempt globs (config + `--exclude`, fnmatch semantics) | 0 | `conventions-exempt-config-and-flag`, `conventions-accepted-invocation-vector`, `conventions-accepted-invocation-vector-with-exempt-file`, `conventions-equals-forms` |
| `--base`: committed, staged, unstaged, untracked, deleted, renamed; origin vs local; *(new)* empty change set labelled `source` | 0/1 | `conventions-base-committed`, `conventions-base-working-tree`, `conventions-base-uses-origin-not-local`, `conventions-base-no-python-changes` |
| `--base` ref missing; not a git repo | 2 | `conventions-base-ref-missing`, `conventions-base-not-a-git-repo` |
| PR lookup: resolves, `--repo`, fails; `--base` wins; `--file` wins | 1/2/0 | `conventions-pr-resolves-base`, `conventions-pr-with-repo`, `conventions-pr-lookup-fails`, `conventions-pr-and-base-prefers-base`, `conventions-file-overrides-base`, `conventions-double-dash-pr` |
| invalid config | 2 | `conventions-config-invalid` |
| usage errors; `--help`; *(new)* abbreviated option rejected | 2/0 | `conventions-usage-no-target`, `conventions-usage-cap-not-a-number`, `conventions-help`, `conventions-usage-abbreviated-option` |
| *(new)* an explicit path with an unknown extension skipped with one warning, not counted (incl. `test_x.txt`, `x_test.pyc`, `test_` in the classification case) | 0/1 | `conventions-file-unknown-extension`, `conventions-test-file-classification` |
| *(new)* NUL-safe `--base` diff: spaces, non-ASCII and a leading dash keep their real names | 1 | `conventions-base-nul-safe-paths` |
| *(new)* language facts emitted natively (`--language L --emit facts`, paths on stdin): ok with detections and line text, missing, unreadable, syntax-error | 0 | `conventions-facts-emit-python`, `conventions-facts-emit-typescript` |
| *(new)* facts request whose stdin is not a JSON array of paths | 2 | `conventions-facts-stdin-invalid` |
| *(new)* `conventions.rules`: only configured rules report; an unconfigured text-ratio prints no ratio line; test-only rules dropped; `[]` keeps only the summary and CLEAR; a waiver for an unconfigured rule does nothing | 1/0 | `conventions-rules-one-rule-dropped`, `conventions-rules-test-only-dropped`, `conventions-rules-gate-off`, `conventions-rules-waiver-unconfigured` |
| *(new)* `conventions.rules`: unreadable/syntax-error reported iff a configured rule applies to the file | 0/1 | `conventions-rules-file-errors-gate-off`, `conventions-rules-syntax-error-rule-on`, `conventions-rules-file-error-test-only-rules` |
| *(new)* a conventions section without `rules` keeps every registry rule | 1 | `conventions-rules-default` |
| *(new)* a diff-derived file under the top-level `exempt` is listed as skipped and not checked | 0 | `conventions-exempt-top-level-key` |
| *(new)* stealth: a ledger entry (path, rule, line text trimmed, trailing CR removed) waives the violations it matches, in Python and TypeScript | 0 | `conventions-stealth-ledger-waives`, `conventions-stealth-ledger-waives-ts`, `conventions-stealth-ledger-trimmed-crlf` |
| *(new)* stealth: an inline `ALLOW` comment waives nothing; an entry on another line text waives nothing; the RED verdict names the ledger in place of the inline example | 1 | `conventions-stealth-inline-waiver-ignored`, `conventions-stealth-ledger-other-line` |
| *(new)* stealth: a ledger failing the schema (entry without `reason`) or naming an unwaivable rule: exit 2 naming the ledger | 2 | `conventions-stealth-ledger-malformed`, `conventions-stealth-ledger-unwaivable-rule` |
| *(new)* outside stealth the ledger is never read (an invalid one changes nothing) and the inline comment waives | 0 | `conventions-stealth-ledger-ignored-outside-stealth` |
| *(new)* shared base resolution: `--base upstream/main` with `upstream` a remote compares with `refs/remotes/upstream/main` | 1 | `conventions-base-remote-tracking` |

## la-check-conventions: multi-language

| Branch | Exit | Cases |
|---|---|---|
| *(new)* one report: path order across languages, ratio groups spanning both, `.py and TS/JS` label, mixed RED waiver line | 1 | `conventions-mixed-one-verdict` |
| *(new)* `--base` routes each file by extension; other files silently ignored; deletions excluded | 1 | `conventions-mixed-base-diff` |
| *(new)* a rename across languages is checked under the new path by the new language | 1 | `conventions-mixed-rename-across-languages` |
| *(new)* the invoking twin filters both languages' facts by `conventions.rules` | 1 | `conventions-rules-mixed` |

## la-check-conventions: TypeScript adapter

| Branch | Exit | Cases |
|---|---|---|
| *(new)* clean TS source and test files: CLEAR with the TS/JS label | 0 | `conventions-ts-clean` |
| *(new)* import-not-top: late static import, `import type`, `import x = require()`, `export … from` before an import; directive prologue; a string after an import; a top-level `require()` ends the prologue | 1 | `conventions-ts-import-after-code`, `conventions-ts-import-directive-prologue`, `conventions-ts-import-require-ends-prologue` |
| *(new)* `require()` outside module scope by the n/global-require ancestor allow-list | 1 | `conventions-ts-require-not-top` |
| *(new)* never flagged: dynamic `import()`, type-position `import('x')`, `declare module` and namespace bodies, a bottom barrel `export … from` | 0 | `conventions-ts-import-allowed-forms` |
| *(new)* composite-assert (`expect`, `assert`, `assert.ok`, parenthesized `&&`; not `||`, not outside tests) | 1 | `conventions-ts-composite-assert` |
| *(new)* raises-single-throw: each `toThrow*` matcher, `.rejects`, `assert.throws`/`rejects`, `new` counted, multi-line; one call and `.not.toThrow` clean | 1 | `conventions-ts-raises-single-throw` |
| *(new)* `// ALLOW(<rule>): <reason>` waivers per rule incl. a multi-line construct; wrong rule, no reason, lowercase, `#` form, later line do not waive | 1 | `conventions-ts-waivers` |
| *(new)* syntax error (first parse diagnostic), excluded from text-ratio; invalid UTF-8, a directory, or a file under an unsearchable directory unreadable | 1 | `conventions-ts-syntax-error`, `conventions-ts-unreadable-invalid-utf8`, `conventions-ts-unreadable-directory`, `conventions-ts-unreadable-untraversable` |
| *(new)* every ScriptKind: `.js .jsx .mjs .cjs .tsx .mts .cts` | 1 | `conventions-ts-script-kinds` |
| *(new)* TS test globs decide where tests-only rules apply | 1 | `conventions-ts-test-file-classification` |
| *(new)* text-ratio at and just over the cap, per group | 0/1 | `conventions-ts-text-ratio-source-at-cap`, `conventions-ts-text-ratio-source-over`, `conventions-ts-text-ratio-tests-at-cap`, `conventions-ts-text-ratio-tests-over` |
| *(new)* text-only lines (block comments beside code, trailing comments and JSDoc, blank lines inside a block, comment-like strings); BOM, CRLF, lone CR, no final newline | 1 | `conventions-ts-text-lines`, `conventions-ts-line-breaks` |
| *(new)* `--base` diff of TS files: committed, staged, unstaged, renamed, non-ASCII; untracked and deleted not checked | 1 | `conventions-ts-base-diff` |
| *(new)* `conventions.rules` on TS/JS files: one rule dropped, test-only rules dropped, `expect(a && b)` with only text-ratio, `[]`, unconfigured-rule waiver, default | 1/0 | `conventions-rules-ts-one-rule-dropped`, `conventions-rules-ts-test-only-dropped`, `conventions-rules-ts-test-file`, `conventions-rules-ts-gate-off`, `conventions-rules-ts-waiver-unconfigured`, `conventions-rules-ts-default` |
| *(new)* `conventions.rules` on TS/JS file errors: none reported with `[]`, syntax-error reported with text-ratio | 0/1 | `conventions-rules-ts-file-errors-gate-off`, `conventions-rules-ts-syntax-error-rule-on` |

## la-affected-tests

| Branch | Exit | Cases |
|---|---|---|
| *(new)* nothing changed; only a non-source file changed in a repo without TypeScript files: empty stdout | 0 | `affected-no-changes`, `affected-non-source-only` |
| *(new)* changed tests: committed, staged-only, unstaged-only, untracked (an ignored one left out); a deleted test not printed | 0 | `affected-py-changed-test-only`, `affected-ts-changed-test-only`, `affected-py-staged-and-unstaged`, `affected-py-untracked-and-ignored`, `affected-py-deleted-test` |
| *(new)* import reach: transitive with an unrelated test absent, a changed test helper, a type-only edge, a cycle, a deleted or renamed module still imported | 0 | `affected-py-transitive`, `affected-ts-transitive`, `affected-py-changed-helper`, `affected-py-type-only-edge`, `affected-ts-type-only-edge`, `affected-py-cycle`, `affected-py-deleted-module`, `affected-ts-deleted-module`, `affected-py-rename` |
| *(new)* Python resolution: the same module under two roots, a parent package initializer, a relative import in a package initializer, a file the interpreter cannot parse | 0 | `affected-py-same-module-two-roots`, `affected-py-parent-init`, `affected-py-relative-from-init`, `affected-py-relative-from-init-sibling`, `affected-py-unparseable-test` |
| *(new)* TypeScript resolution: a paths alias, a JSON-only change (`imports_non_source`), a deleted JSON module still imported, a deleted directory index | 0 | `affected-ts-path-alias`, `affected-ts-json-module`, `affected-ts-deleted-json-module`, `affected-ts-deleted-directory-index` |
| *(new)* output independent of the working directory and of an architecture index; real names in code-point order; a base branch with a slash | 0 | `affected-py-nested-cwd`, `affected-py-with-architecture-index`, `affected-py-unusual-names`, `affected-py-base-branch-with-slash` |
| *(new)* both languages: the union, identical through either twin | 0 | `affected-two-languages` |
| *(new)* missing `--base`; base ref missing; not a git repo; unborn HEAD; a changed path with a line break: exit 2, empty stdout | 2 | `affected-usage-no-base`, `affected-base-ref-missing`, `affected-not-a-git-repo`, `affected-unborn-head`, `affected-newline-path` |
| *(new)* internal request (`--language L`, change list on stdin): the native selection as a JSON response, also with `--base`; another language or an unsafe path refused | 0/2 | `affected-internal-request-python`, `affected-internal-request-typescript`, `affected-internal-request-with-base-python`, `affected-internal-request-with-base-typescript`, `affected-internal-request-non-native-python`, `affected-internal-request-non-native-typescript`, `affected-internal-request-unsafe-path-python`, `affected-internal-request-unsafe-path-typescript` |
| *(new)* the other twin: never probed for an own-language change; its selection unioned; unreachable or an invalid response: exit 2, empty stdout | 0/2 | `twin-affected-own-language-python`, `twin-affected-own-language-typescript`, `twin-affected-folded-python`, `twin-affected-folded-typescript`, `twin-affected-unavailable`, `twin-affected-response-invalid-python`, `twin-affected-response-invalid-typescript` |
| *(new)* a fork: `--base upstream/main` computes the change against the merge base with `upstream/main` (a plain name and a slash branch stay on origin: `affected-no-changes`, `affected-py-base-branch-with-slash`) | 0 | `affected-fork-upstream-base` |
| *(new)* a remote-tracking base that does not exist: the shared git error naming `refs/remotes/upstream/nope`, empty stdout | 2 | `affected-remote-base-ref-missing` |

## la-leak-check

| Branch | Exit | Cases |
|---|---|---|
| *(new)* `--base`: the branch name, the commit messages (merge commits included), the added and renamed-to paths and the added lines since the merge base; one line per hit | 1 | `leak-check-branch-name`, `leak-check-commit-message`, `leak-check-commit-body`, `leak-check-merge-commit`, `leak-check-added-line-and-path`, `leak-check-renamed-path`, `leak-check-path-token` |
| *(new)* hit order: branch, commits oldest first, paths in code-point order each followed by its added lines; at one position the longer token first | 1 | `leak-check-hit-order`, `leak-check-path-token` |
| *(new)* a detached HEAD has no branch line | 1 | `leak-check-detached-head` |
| *(new)* nothing leaks: clean change; only removed lines name a token; OpenSpec in a repo that tracks `openspec/` | 0 | `leak-check-clean`, `leak-check-removed-lines`, `leak-check-openspec-tracked` |
| *(new)* `leaks.allow` drops a waivable token, the others still hit | 1 | `leak-check-allowed-token` |
| *(new)* `--base upstream/main` scans from the merge base with the remote-tracking ref | 1 | `leak-check-remote-tracking-base` |
| *(new)* `--text -`: each stdin line; case-insensitive whole tokens in contract spelling; a token inside a word does not match; every core and every waivable token | 0/1 | `leak-check-stdin-text`, `leak-check-case-and-punctuation`, `leak-check-token-inside-word`, `leak-check-core-tokens`, `leak-check-waivable-tokens` |
| *(new)* usage: both modes, neither mode | 2 | `leak-check-usage-both-modes`, `leak-check-usage-no-mode` |
| *(new)* the base ref does not resolve: the shared git error | 2 | `leak-check-base-missing` |
| *(new)* outside stealth mode: a note on stderr, nothing on stdout | 0 | `leak-check-not-stealth` |
| *(new)* without a stealth config file an invalid root config, or one with no format, is no stealth mode: the note, exit 0 | 0 | `leak-check-root-config-invalid`, `leak-check-root-config-format-missing` |
| *(new)* in stealth mode the stealth config's format is checked: a format refusal | 2 | `leak-check-stealth-format-older` |

## la-count-comments

| Branch | Exit | Cases |
|---|---|---|
| per-file counts and total (comments, every docstring owner) | 0 | `count-comments-files` |
| missing file, syntax error, tokenize error | 0 | `count-comments-missing-file`, `count-comments-syntax-error`, `count-comments-tokenize-error` |
| passthrough argv (`--`, `--help` are paths); *(new)* both skipped with the unknown-extension warning | 0 | `count-comments-double-dash-is-a-path`, `count-comments-help-is-a-path` |
| *(new)* unknown extension skipped with one warning | 0 | `count-comments-unknown-extension` |
| *(new)* TS: JSDoc as doc, other comments incl. trailing and `/**/`, distinct lines, shebang neither, BOM+CRLF, missing file; syntax error still counted; `--range` | 0 | `count-comments-ts-files`, `count-comments-ts-syntax-error`, `count-comments-ts-range` |
| *(new)* multi-language: files in argument order across languages; `--range` | 0 | `count-comments-mixed-files`, `count-comments-mixed-range` |
| `--range`: added, removed, unchanged, new file; repo-relative ref paths | 0 | `count-comments-range`, `count-comments-range-paths-are-repo-relative` |
| usage: no args; `--range` with too few args | 2 | `count-comments-usage-no-args`, `count-comments-range-too-few-args` |

## la-typecheck (deprecated alias of trmv-typecheck)

| Branch | Exit | Cases |
|---|---|---|
| *(new)* the alias: `trmv-typecheck`'s stdout and exit, its stderr after one deprecation line naming `trmv-typecheck` and `0.14.0` | 1 | `typecheck-alias-python-new-errors` |
| *(new)* the line once on a mixed repo, before the python header (forwarded section silent) | 1 | `typecheck-alias-mixed-deprecation-once` |
| *(new)* write mode through the alias | 0 | `typecheck-alias-write-baseline` |
| *(new)* no line under `LA_FORWARDED=1`, plain or with the internal `--language` | 0 | `typecheck-alias-forwarded-no-line`, `typecheck-alias-forwarded-language-no-line` |
| *(new)* `--help`: no line | 0 | `typecheck-alias-help` |
| *(new)* a usage error: `trmv-typecheck`'s, no line | 2 | `typecheck-alias-usage-error` |

## Review shims and their bundled scripts

| Branch | Exit | Cases |
|---|---|---|
| review shims ignore the config (no config, invalid config) | 0 | `shim-fetch-review-comments-disabled`, `shim-reply-invalid-coderabbit-disabled`, `shim-fetch-review-comments-config-invalid`, `shim-reply-invalid-coderabbit-config-invalid`, `shim-reply-to-pr-thread-ignores-config`, `shim-fetch-failed-pr-checks-ignores-config`, `shim-wait-for-reviews-ignores-config` |
| fetch-review-comments: threads (every author) + nitpicks + outside-diff; argument and repo errors | 0/2 | `shim-fetch-review-comments-ok`, `shim-fetch-review-comments-bad-pr`, `shim-fetch-review-comments-bad-repo`, `shim-fetch-review-comments-unknown-flag`, `shim-fetch-review-comments-repo-autodetect-fails`, `shim-fetch-review-comments-pr-zero`, `shim-fetch-review-comments-repo-extra-slash` |
| *(new)* fetch-review-comments: every author but the logged-in user (review bodies, conversation comments; CodeRabbit's review body and whitespace-only bodies left out); a thread answered by its last comment; a comment answered by a later `Re: <url>` first line, not by a mention or an older one; a deleted account is `ghost`; every page read | 0 | `shim-fetch-review-comments-every-author`, `shim-fetch-review-comments-thread-answered`, `shim-fetch-review-comments-re-line-answered`, `shim-fetch-review-comments-older-reply`, `shim-fetch-review-comments-ghost`, `shim-fetch-review-comments-several-pages`, `shim-fetch-review-comments-reply-same-second` |
| *(new)* fetch-review-comments: `--all-authors` is a usage error; the logged-in user unreadable fails the command | 2/1 | `shim-fetch-review-comments-all-authors-rejected`, `shim-fetch-review-comments-self-unreadable` |
| reply-invalid-coderabbit: mention prepended; empty body | 0/2 | `shim-reply-invalid-coderabbit-ok`, `shim-reply-invalid-coderabbit-empty-body` |
| reply-to-pr-thread: URL (to github.com); explicit ids; bad URL; empty body; bad id; PR 0 | 0/2 | `shim-reply-to-pr-thread-ok`, `shim-reply-to-pr-thread-explicit-ids`, `shim-reply-to-pr-thread-bad-url`, `shim-reply-to-pr-thread-empty-body`, `shim-reply-to-pr-thread-bad-comment-id`, `shim-reply-to-pr-thread-pr-zero` |
| *(new)* reply-to-pr-thread: a review-body or conversation-comment URL posts a `Re: <url>` conversation comment; an empty body is refused for it too | 0/2 | `shim-reply-to-pr-thread-review-body`, `shim-reply-to-pr-thread-conversation-comment`, `shim-reply-to-pr-thread-review-empty-body` |
| fetch-failed-pr-checks: failures with logs; full-log fallback; none; argument errors | 0/2 | `shim-fetch-failed-pr-checks-ok`, `shim-fetch-failed-pr-checks-full-log-fallback`, `shim-fetch-failed-pr-checks-none`, `shim-fetch-failed-pr-checks-bad-pr`, `shim-fetch-failed-pr-checks-bad-max-log`, `shim-fetch-failed-pr-checks-pr-zero` |
| *(new)* fetch-failed-pr-checks: job-log API excerpt of the failed step (to its last `##[error]` and that message's untimestamped continuation) | 0 | `shim-fetch-failed-pr-checks-api-step`, `shim-fetch-failed-pr-checks-api-step-error-continuation` |
| *(new)* fetch-failed-pr-checks: job-log API `##[error]` lines + tail (no failed step; step metadata unreadable) | 0 | `shim-fetch-failed-pr-checks-api-errors-tail`, `shim-fetch-failed-pr-checks-api-no-metadata` |
| *(new)* fetch-failed-pr-checks: no excerpt, each attempt with its reason (job; run only) | 0 | `shim-fetch-failed-pr-checks-no-log`, `shim-fetch-failed-pr-checks-run-only` |
| *(new)* fetch-failed-pr-checks: log fetching off (`--max-log-lines 0`) | 0 | `shim-fetch-failed-pr-checks-max-log-zero` |
| *(new)* fetch-failed-pr-checks `--check`: by Details URL among same-named checks; by name; no match (another value; an empty value, either form); missing value | 0/2 | `shim-fetch-failed-pr-checks-check-by-url`, `shim-fetch-failed-pr-checks-check-by-name`, `shim-fetch-failed-pr-checks-check-no-match`, `shim-fetch-failed-pr-checks-check-empty-value`, `shim-fetch-failed-pr-checks-check-empty-equals`, `shim-fetch-failed-pr-checks-check-missing-value` |
| wait-for-reviews: CodeRabbit absent (no check, no comment); summary covers HEAD; rate limited (latest status on HEAD, beside stale summary text and a newer reply); gate fails closed (gh error; malformed rollup); no, non-numeric or zero PR; repo auto-detect fails | 0/3/1/64/2 | `shim-wait-for-reviews-coderabbit-absent`, `shim-wait-for-reviews-summary-covers-head`, `shim-wait-for-reviews-rate-limited`, `shim-wait-for-reviews-gate-fails-closed`, `shim-wait-for-reviews-malformed-rollup`, `shim-wait-for-reviews-requires-pr`, `shim-wait-for-reviews-bad-pr`, `shim-wait-for-reviews-pr-zero`, `shim-wait-for-reviews-repo-autodetect-fails` |
| *(new)* wait-for-reviews: CodeRabbit present by comment only runs the settle; `--skip-coderabbit` is an unknown flag | 0/64 | `shim-wait-for-reviews-coderabbit-by-comment`, `shim-wait-for-reviews-skip-coderabbit-rejected` |
| *(new)* pr-reviewers: CodeRabbit by status check / by comment; no bots | 0 | `shim-pr-reviewers-coderabbit-by-status`, `shim-pr-reviewers-coderabbit-by-comment`, `shim-pr-reviewers-no-bots` |
| *(new)* pr-reviewers: Sonar check (run or status context, case-insensitive); key from config, properties file, check URL, none | 0 | `shim-pr-reviewers-sonar-key-from-config`, `shim-pr-reviewers-sonar-key-from-properties`, `shim-pr-reviewers-sonar-key-from-url`, `shim-pr-reviewers-sonar-status-context`, `shim-pr-reviewers-sonar-without-key` |
| *(new)* pr-reviewers: gh failure relayed, no JSON; missing, non-numeric or zero PR | 2 | `shim-pr-reviewers-gh-fails`, `shim-pr-reviewers-requires-pr`, `shim-pr-reviewers-bad-pr`, `shim-pr-reviewers-pr-zero` |
| *(new)* pr-reviewers: Sonar by a check suite on HEAD alone (no Sonar check run yet) | 0 | `shim-pr-reviewers-sonar-suite-only` |
| *(new)* wait-for-reviews gate: a Sonar check suite on HEAD that is not `completed` is pending (alone, beside a completed Sonar check); a failed suites read never clears the gate | 1 | `shim-wait-for-reviews-sonar-suite-queued`, `shim-wait-for-reviews-sonar-suite-beside-completed-check`, `shim-wait-for-reviews-suite-read-fails` |
| *(new)* wait-for-reviews CodeRabbit reviewed: `Review completed` status on HEAD; CodeRabbit review on HEAD; completed, then rate limited on the same HEAD | 0 | `shim-wait-for-reviews-status-completed`, `shim-wait-for-reviews-review-on-head`, `shim-wait-for-reviews-reviewed-then-rate-limited` |
| *(new)* wait-for-reviews CodeRabbit: prior review carried forward | 0 | `shim-wait-for-reviews-carried-forward` |
| *(new)* wait-for-reviews CodeRabbit: paused; the latest status decides between paused and rate limited | 3 | `shim-wait-for-reviews-paused`, `shim-wait-for-reviews-latest-status-decides` |
| *(new)* wait-for-reviews CodeRabbit: a skipped review ("Incremental review skipped") exits 3; the newest status decides between skipped and rate limited; a completed review on HEAD wins | 3/0 | `shim-wait-for-reviews-skipped`, `shim-wait-for-reviews-skipped-latest-status-decides`, `shim-wait-for-reviews-skipped-reviewed-wins` |
| *(new)* wait-for-reviews CodeRabbit without HEAD evidence reaches the cap: placeholder summary; empty-body review; stale rate-limit text with a newer reply; failed statuses read | 0 | `shim-wait-for-reviews-placeholder-summary`, `shim-wait-for-reviews-empty-review-ignored`, `shim-wait-for-reviews-stale-summary-fresh-reply`, `shim-wait-for-reviews-statuses-read-fails` |
| *(new)* wait-for-reviews: HEAD moves after its checks cleared, the wait restarts for the new HEAD | 0 | `shim-wait-for-reviews-head-moves` |
| *(new)* wait-for-reviews: a check pending again on the same HEAD reopens the gate; the settle cap counts from the later clearance | 0 | `shim-wait-for-reviews-gate-recleared` |
| *(new)* wait-for-reviews items: a failed check printed once (progress on stderr); a re-run job and a re-reported external status are new items; same-named checks are distinct; fallback keys (a check run without a Details URL, a status without `startedAt`); CodeRabbit and Sonar checks are not CI; `head-moved` before the new HEAD's items | 0 | `shim-wait-for-reviews-failed-job-once`, `shim-wait-for-reviews-rerun-job`, `shim-wait-for-reviews-status-rereported`, `shim-wait-for-reviews-same-named-checks`, `shim-wait-for-reviews-fallback-keys`, `shim-wait-for-reviews-bots-not-ci`, `shim-wait-for-reviews-head-moved-first` |
| *(new)* wait-for-reviews items: CodeRabbit's review comments, review with a body and summary comment (not the logged-in user's, not an empty body); an edited comment is not printed again; HEAD's finished Sonar analysis | 0 | `shim-wait-for-reviews-coderabbit-items`, `shim-wait-for-reviews-edited-comment`, `shim-wait-for-reviews-sonar-done` |
| *(new)* wait-for-reviews comment items from every author but the logged-in user, without CodeRabbit; a deleted account is `ghost`; none until the logged-in user is read; every page of each list | 0 | `shim-wait-for-reviews-every-author`, `shim-wait-for-reviews-ghost`, `shim-wait-for-reviews-self-unread`, `shim-wait-for-reviews-multi-page` |
| *(new)* wait-for-reviews merge conflict: only `merge-conflict` and exit 4 (a check running; during the settle; after `UNKNOWN`; beside a failed check and a comment; after `head-moved`; past the gate timeout; with a state file naming it) | 4 | `shim-wait-for-reviews-conflict-check-running`, `shim-wait-for-reviews-conflict-during-settle`, `shim-wait-for-reviews-unknown-then-conflict`, `shim-wait-for-reviews-conflict-no-other-item`, `shim-wait-for-reviews-head-moved-onto-conflict`, `shim-wait-for-reviews-conflict-beats-timeout`, `shim-wait-for-reviews-conflict-reported-again` |
| *(new)* wait-for-reviews: `UNKNOWN` or a missing `mergeable` is no conflict | 0 | `shim-wait-for-reviews-unknown-keeps-polling`, `shim-wait-for-reviews-mergeable-missing` |
| *(new)* wait-for-reviews state: a malformed or unreadable state file warns and counts as empty; one with no printed keys is empty; a failed write warns and the run continues; outside a git repository the keys are not persisted | 0 | `shim-wait-for-reviews-malformed-state`, `shim-wait-for-reviews-unreadable-state`, `shim-wait-for-reviews-empty-state`, `shim-wait-for-reviews-state-write-fails`, `shim-wait-for-reviews-outside-git` |
| *(new)* wait-for-reviews: rate limited while checks run exits 3 once they finish; rate limited, then reviewed before they finish | 3/0 | `shim-wait-for-reviews-rate-limited-while-checks-run`, `shim-wait-for-reviews-rate-limited-then-reviewed` |

The scripts are shared byte-for-byte between the twins. Their remaining internal branches (thread and
comment pagination, the polling loops' sleep-and-retry paths, the default 10-minute CodeRabbit cap) depend on wall
time or many paged responses. Those branches are pinned by `tests/test_review_scripts.py`, not by the corpus.
| *(new)* in stealth mode a reply body naming a leak token is refused with the hits on stderr, before any `gh` call | 1 | `shim-reply-to-pr-thread-stealth-leak-refused`, `shim-reply-invalid-coderabbit-stealth-leak-refused` |
| *(new)* a stealth config that cannot be read refuses the reply with the config error, before any `gh` call | 2 | `shim-reply-to-pr-thread-stealth-config-broken`, `shim-reply-invalid-coderabbit-stealth-config-broken` |
| *(new)* outside stealth mode a root config with no format does not stop the reply | 0 | `shim-reply-to-pr-thread-root-format-missing` |
| *(new)* in stealth mode a clean body is posted as before; outside stealth mode a body naming a token is posted as before | 0 | `shim-reply-to-pr-thread-stealth-clean`, `shim-reply-invalid-coderabbit-stealth-clean`, `shim-reply-to-pr-thread-stealth-off` |

## Twin forwarding

| Branch | Exit | Cases |
|---|---|---|
| *(new)* other twin found by identity: a mismatching twin earlier on PATH is probed and skipped; `<repo>/node_modules/.bin` when no PATH dir qualifies | 0 | `twin-shadowed-twin-found`, `twin-found-in-node-modules-bin` |
| *(new)* discovery skips a PATH dir whose real path was already probed, a dir without `la-doctor` and a non-executable `la-doctor`; the first qualifying dir serves | 0 | `twin-discovery-dedup-and-skip` |
| *(new)* version / contract mismatch skipped, runner probed (`uvx --from …==<version>`, `npx -y -p …@<version>`), command run through it, exit and streams passed through | 1/0 | `twin-contract-mismatch-runner-probed` |
| *(new)* twin unavailable (install hint): no twin and no runner; runner probe fails; runner probe reports another identity | 2 | `twin-unavailable-typescript`, `twin-unavailable-python`, `twin-runner-probe-fails`, `twin-runner-probe-wrong-identity` |
| *(new)* conventions commands through the npm twin on Python files: Python facts from the PyPI twin, output equals its own run | 0 | `twin-conventions-python-files-from-npm-twin`, `twin-count-comments-python-files-from-npm-twin` |
| *(new)* conventions facts folded into one report (carried-text waiver, tests-only filter, stdin path list); comment counts from facts | 1/0 | `twin-conventions-facts-folded`, `twin-conventions-facts-folded-from-python`, `twin-count-comments-facts-folded` |
| *(new)* conventions facts protocol failure: malformed, schema-invalid, wrong version, killed by a signal; non-zero exit relayed | 2 | `twin-conventions-facts-malformed`, `twin-conventions-facts-schema-invalid`, `twin-conventions-facts-wrong-version`, `twin-conventions-facts-killed-by-signal`, `twin-conventions-facts-nonzero-exit-relayed` |
| *(new)* conventions facts: twin unreachable for a mixed diff; request for a non-owned language; `LA_FORWARDED=1` refusal | 2 | `twin-conventions-facts-unavailable`, `twin-conventions-facts-non-native-typescript`, `twin-conventions-facts-non-native-python`, `twin-conventions-facts-refused-when-forwarded` |
| *(new)* conventions commands on own-language files never probe the other twin | 0 | `twin-conventions-own-language-typescript`, `twin-conventions-own-language-python`, `twin-count-comments-own-language-typescript` |
| *(new)* neutral commands never forward (other twin unreachable) | 0 | `twin-neutral-config-show`, `twin-neutral-doctor`, `twin-neutral-arch-diagrams`, `twin-neutral-arch-migrate` |
| *(new)* own-language inputs never probe or run the other twin | 0 | `twin-own-language-python`, `twin-own-language-typescript` |
| *(new)* facts emitted natively (Python): unit statuses in model order, sorted top-level units, sorted edges with first witness | 0 | `twin-facts-emit-python` |
| *(new)* facts request for a non-owned language, no process started | 2 | `twin-facts-non-native-typescript`, `twin-facts-non-native-python` |
| *(new)* foreign facts folded into one report (per-language claims incl. ambiguity, union model-truth) | 1 | `twin-facts-folded` |
| *(new)* facts run exits non-zero: its stderr relayed verbatim | 2 | `twin-facts-setup-error-relayed`, `twin-facts-nonzero-exit-relayed` |
| *(new)* facts protocol failure: malformed, truncated, missing, schema-invalid, wrong language / version / contract hash, killed by a signal; from either twin | 2 | `twin-facts-malformed-json`, `twin-facts-truncated-json`, `twin-facts-missing-document`, `twin-facts-schema-invalid`, `twin-facts-wrong-language`, `twin-facts-wrong-version`, `twin-facts-wrong-contract-hash`, `twin-facts-killed-by-signal`, `twin-facts-malformed-json-from-python` |
| *(new)* `LA_FORWARDED=1`: forwarding refused without probing (wholesale command, facts request) | 2 | `twin-forward-refused-wholesale`, `twin-forward-refused-facts` |
| *(new)* the npm twin refuses a Python top-level facts request without starting any process | 2 | `twin-facts-top-level-non-native-python` |
| *(new)* `la-arch-scaffold` through the PyPI twin gets TypeScript top-level facts from the npm twin | 0 | `twin-scaffold-forwarded-top-level` |
| *(new)* schema-invalid top-level facts from the npm twin: protocol failure | 2 | `twin-scaffold-top-level-schema-invalid` |
| *(new)* an la twin with la's version and la hash but another trmv hash is skipped; the runner is probed | 0 | `twin-la-other-trmv-runner-probed` |

## Excluded: crashes

These inputs crash today's tool with a traceback (exit 1). A traceback's module paths and line numbers cannot
survive the restructure, so the corpus does not pin them, and the post-change behaviour is not part of the
contract:

- `la-arch-check`: a syntax error in a measured `.py` file
- `la-arch-diagrams`: a `diagrams` entry whose view list is neither a list nor a string

## Excluded from byte comparison

- `--help` text and parser error wording: the exit code is pinned and the streams are `ignore`.
- Config validation wording: the exit code and the offending key are pinned (`contains`).
- Wording from git.
