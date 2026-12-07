// The TypeScript cycle fixtures against Node: each moved result, compiled and loaded from every module as entry.
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import ts from 'typescript';
import { describe, expect, it } from 'vitest';

type Modules = Record<string, string>;

const HELPERS_FUNCTION = 'import { SEP } from "./big";\n\nexport const NAME = \'helpers\';\nexport function helper(items: string[]): string {\n    return items.join(SEP);\n}\n';

// The moved results the corpus's cases leave or would leave (refactor-ts-move-symbol-cycle-*, -leading-const).
const LOAD_SAFE: Record<string, Modules> = {
  'cycle-load-safe': {
    big: 'import { helper } from "./helpers";\n\nexport function top(): string {\n  return helper([\'a\']);\n}\n\nexport const SEP = \',\';\n\n',
    helpers: HELPERS_FUNCTION,
  },
  'leading-const': {
    big: 'import { helper } from "./helpers";\n\nexport const SEP = \',\';\n\nexport function top(): string {\n  return helper([\'a\']);\n}\n',
    helpers: HELPERS_FUNCTION,
  },
};
const REFUSED: Record<string, Modules> = {
  'cycle-at-load': {
    big: 'import { helper } from "./helpers";\n\nexport function top(): string {\n  return helper([\'a\']);\n}\n\nexport const SEP = \',\';\n\nexport const DEFAULT = helper([\'x\']);\n',
    helpers: 'import { SEP } from "./big";\n\nexport const NAME = \'helpers\'.toUpperCase();\nexport const helper = (items: string[]): string => items.join(SEP);\n',
  },
  'cycle-extends': {
    a: 'import { foo } from "./b";\n\nexport class Base {\n  run(): number {\n    return foo();\n  }\n}\n',
    b: "import { Base } from './a';\n\nexport class Child extends Base {\n  override run(): number {\n    return foo() + 1;\n  }\n}\n\nexport function foo(): number {\n    return 1;\n}\n",
  },
};

/** Each module compiled to an ES module in a new directory; the exit status and stderr of loading each as entry. */
function loads(modules: Modules): Record<string, { status: number | null; stderr: string }> {
  const dir = mkdtempSync(join(tmpdir(), 'cycle-load-'));
  for (const [name, text] of Object.entries(modules)) {
    const js = ts.transpileModule(text, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
    writeFileSync(join(dir, `${name}.mjs`), js.replace(/from (["'])\.\/(\w+)\1/g, 'from "./$2.mjs"'));
  }
  return Object.fromEntries(
    Object.keys(modules).map((name) => {
      const run = spawnSync(process.execPath, [join(dir, `${name}.mjs`)], { encoding: 'utf8' });
      return [name, { status: run.status, stderr: run.stderr }];
    }),
  );
}

describe('a cycle the move proceeds with loads from every entry', () => {
  it.each(Object.entries(LOAD_SAFE))('%s', (_name, modules) => {
    for (const [entry, run] of Object.entries(loads(modules))) expect([entry, run.status, run.stderr]).toEqual([entry, 0, '']);
  });
});

describe('a cycle the move refuses throws from some entry', () => {
  it.each(Object.entries(REFUSED))('%s', (_name, modules) => {
    const failed = Object.values(loads(modules)).filter((run) => run.status !== 0);
    expect(failed.length).toBeGreaterThan(0);
    for (const run of failed) expect(run.stderr).toContain('ReferenceError');
  });
});
