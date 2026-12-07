// The import-time mode of the specifier walker: the imports that run when a module loads.
import ts from 'typescript';
import { describe, expect, it } from 'vitest';
import { allSpecifiers, importTimeSpecifiers, runtimeSpecifiers } from '../src/lang/specifiers.js';

const source = (text: string): ts.SourceFile => ts.createSourceFile('x.ts', text, ts.ScriptTarget.Latest, true);
const texts = (found: ts.StringLiteral[]): string[] => found.map((s) => s.text);

describe('importTimeSpecifiers', () => {
  it.each([
    ["import { v } from 'a';", ['a']],
    ["import d from 'a';", ['a']],
    ["import * as ns from 'a';", ['a']],
    ["import 'a';", ['a']],
    ["import { type T, v } from 'a';", ['a']],
    ["import d, { type T } from 'a';", ['a']],
    ["import type { T } from 'a';", []],
    ["import { type T, type U } from 'a';", []],
    ["export { v } from 'a';", ['a']],
    ["export * from 'a';", ['a']],
    ["export * as ns from 'a';", ['a']],
    ["export type { T } from 'a';", []],
    ["export { type T } from 'a';", []],
    ["export type * from 'a';", []],
    ["import x = require('a');", ['a']],
    ["import type x = require('a');", []],
    ["export const m = import('a');", []],
    ["export async function f() {\n  return import('a');\n}", []],
    ["export function f() {\n  return require('a');\n}", []],
    ["export const f = () => require('a');", []],
    ["let t: typeof import('a');", []],
  ])('%s', (text, expected) => {
    expect(texts(importTimeSpecifiers(source(text)))).toEqual(expected);
  });

  it('lists static imports in source order', () => {
    expect(texts(importTimeSpecifiers(source("import 'b';\nexport * from 'a';\nimport c = require('c');\n")))).toEqual(['b', 'a', 'c']);
  });
});

describe('the existing modes are unchanged', () => {
  const text = "import type { T } from 't';\nimport { v } from 'v';\nexport function f() {\n  return [import('d'), require('r')];\n}\n";

  it('runtimeSpecifiers keeps dynamic import() and require() in a function', () => {
    expect(texts(runtimeSpecifiers(source(text)))).toEqual(['v', 'd', 'r']);
  });

  it('allSpecifiers keeps every form', () => {
    expect(texts(allSpecifiers(source(text)))).toEqual(['t', 'v', 'd', 'r']);
  });
});
