// TypeScript load safety: a module whose top level runs no code that could read another module's binding.
import ts from 'typescript';
import { describe, expect, it } from 'vitest';
import { firstUnsafeStatement } from '../src/lang/load-safety.js';

/** The 1-based line of the module's first statement that is not load-safe; null when the module is load-safe. */
function unsafeLine(text: string): number | null {
  const file = ts.createSourceFile('x.ts', text, ts.ScriptTarget.Latest, true);
  const found = firstUnsafeStatement(file);
  return found === undefined ? null : file.getLineAndCharacterOfPosition(found.getStart(file)).line + 1;
}

describe('load-safe modules', () => {
  it.each([
    ['an import, a literal constant and function declarations', "import { helper } from './helpers';\nconst SEP = ',';\nexport function top(): string {\n  return helper([SEP]);\n}\n"],
    ['the use strict directive', "'use strict';\nexport {};\n"],
    ['export declarations', "export { a } from './a';\nexport * from './b';\nconst c = 1;\nexport { c };\n"],
    ['types and interfaces', 'export type T = number;\nexport interface I {\n  n: number;\n}\n'],
    ['declare forms', 'declare const g: number;\ndeclare function h(): void;\ndeclare class D {}\n'],
    ['a namespace holding no values', 'export namespace N {\n  export type T = number;\n  export interface I {}\n}\n'],
    ['function declarations and overloads', 'function o(a: string): string;\nfunction o(a: number): number;\nfunction o(a: unknown) {\n  return a;\n}\nexport async function g(): Promise<void> {}\nexport function* h() {}\n'],
    ['an enum of literal or absent members', "export enum E {\n  A,\n  B = 2,\n  C = 'c',\n}\n"],
    ['a class with inert static members and literal computed names', "export class C {\n  static n = 1;\n  static f = () => 1;\n  ['k'] = 2;\n  m(): number {\n    return C.n;\n  }\n}\n"],
    ['declarations with inert or no initializers', "let a;\nvar b = 1;\nexport const c = 'x', d = `t`, e = /r/, f = -1, g = 10n, h = true, i = null;\n"],
    ['function and arrow expressions', 'export const fn = function () {\n  return 1;\n};\nexport const arrow = (n: number) => n + 1;\n'],
    ['a load-safe class expression', 'export const K = class {\n  static x = 1;\n};\n'],
    ['an object literal with literal keys, methods and accessors', "export const o = {\n  a: 1,\n  'b': [2, 3],\n  m() {\n    return 1;\n  },\n  get g() {\n    return 1;\n  },\n};\n"],
    ['assertions, satisfies, non-null and parentheses', 'export const v = 1 as number;\nexport const w = { n: 1 } satisfies { n: number };\nexport const x = (1)!;\nexport const p = (2);\n'],
    ['an identifier bound by a top-level declaration', 'const base = 1;\nexport const alias = base;\nexport const early = later;\nfunction later() {}\n'],
    ['export default of an inert expression', 'export default 1;\n'],
    ['export default of a function declaration', 'export default function () {}\n'],
    ['export default of a load-safe class', 'export default class {\n  static n = 1;\n}\n'],
  ])('%s', (_label, text) => {
    expect(unsafeLine(text)).toBeNull();
  });
});

describe('modules that are not load-safe', () => {
  it.each([
    ['a top-level call', "import { helper } from './helpers';\nexport const DEFAULT = helper(['x']);\n", 2],
    ['a class with a base', "import { Base } from './a';\nexport class Child extends Base {}\n", 2],
    ['a value read of an import', "import { imported } from './a';\nexport const ALIAS = imported;\n", 2],
    ['an expression statement', "console.log('x');\n", 1],
    ['a new expression', 'export const n = new Map();\n', 1],
    ['a template with substitutions', 'export const t = `${1}`;\n', 1],
    ['an object spread', 'const o = {};\nexport const s = { ...o };\n', 2],
    ['an array spread', 'const a = [1];\nexport const s = [...a];\n', 2],
    ['a destructuring declaration', 'const o = { a: 1 };\nexport const { a } = o;\n', 2],
    ['an identifier no top-level declaration binds', 'export const w = globalThis;\n', 1],
    ['a computed key that is no literal', "const k = 'x';\nexport const o = { [k]: 1 };\n", 2],
    ['an enum member that is no literal', 'export enum E {\n  A = Math.max(1, 2),\n}\n', 1],
    ['a decorated class', 'declare function d(t: unknown): void;\n@d\nexport class C {}\n', 2],
    ['a static block', 'export class C {\n  static {\n    C.n = 1;\n  }\n  static n = 0;\n}\n', 1],
    ['a static property initialized by a call', 'export class C {\n  static n = compute();\n}\nfunction compute() {\n  return 1;\n}\n', 1],
    ['a computed member name that is no literal', 'export class C {\n  [Symbol.iterator]() {\n    return [][Symbol.iterator]();\n  }\n}\n', 1],
    ['a computed member name bound to an object whose toString runs code', "const key = {\n  toString() {\n    return 'k';\n  },\n};\nexport class C {\n  [key as unknown as string]() {}\n}\n", 6],
    ['a namespace holding a value', 'export namespace N {\n  export const x = 1;\n}\n', 1],
    ['a control-flow statement', 'if (Math.random() > 1) {\n}\n', 1],
    ['export default of a call', 'export default helper();\nfunction helper() {\n  return 1;\n}\n', 1],
    ['the first of several', 'export const ok = 1;\nexport const a = f();\nexport const b = g();\nfunction f() {\n  return 1;\n}\nfunction g() {\n  return 2;\n}\n', 2],
  ])('%s', (_label, text, line) => {
    expect(unsafeLine(text)).toBe(line);
  });
});
