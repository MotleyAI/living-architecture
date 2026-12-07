// A move's new import cycles: the imports that run at load which a move adds, whose target reaches their importer, in a
// strongly connected component holding a module that is not load-safe.
import { resolve } from 'node:path';
import type * as TS from 'typescript';
import { byCodePoint, message, readFile } from '../contract/index.js';
import { DECLARATION_RE, firstUnsafeStatement, importTimeSpecifiers, ts } from '../lang/index.js';
import { applyEdits, type Edit, RefactorError, splitBom } from './edits.js';
import { refusal, Refused } from './progress.js';
import { languageFiles } from './routing.js';
import type { Refactor } from './session.js';

/** One file edge of an import that runs at load, in project-relative paths. */
interface ImportEdge {
  importer: string;
  target: string;
  name: string | undefined;
  line: number;
}

type Graph = Map<string, Set<string>>;

const lineOf = (source: TS.SourceFile, node: TS.Node): number => source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1;

/** The names an import-time declaration imports: `default`, `*`, each named value binding; [undefined] for none. */
function importedNames(declaration: TS.Node): (string | undefined)[] {
  const t = ts();
  let names: string[] = ['*'];
  if (t.isImportDeclaration(declaration)) {
    const clause = declaration.importClause;
    const bindings = clause?.namedBindings;
    names = clause?.name === undefined ? [] : ['default'];
    if (bindings !== undefined && t.isNamespaceImport(bindings)) names.push('*');
    else if (bindings !== undefined) names.push(...bindings.elements.filter((e) => !e.isTypeOnly).map((e) => (e.propertyName ?? e.name).text));
  } else if (t.isExportDeclaration(declaration) && declaration.exportClause !== undefined && t.isNamedExports(declaration.exportClause)) {
    names = declaration.exportClause.elements.filter((e) => !e.isTypeOnly).map((e) => (e.propertyName ?? e.name).text);
  }
  return names.length > 0 ? names : [undefined];
}

/** The project's sources on one side of a move: each source's text at its path on that side, by absolute path. */
class Side {
  private readonly sources = new Map<string, TS.SourceFile>();
  private readonly host: TS.ModuleResolutionHost;

  constructor(
    private readonly r: Refactor,
    private readonly texts: Map<string, string>,
    gone: Set<string>,
  ) {
    const own = (name: string): string | undefined => texts.get(resolve(name));
    this.host = {
      fileExists: (name) => own(name) !== undefined || (!gone.has(resolve(name)) && ts().sys.fileExists(name)),
      readFile: (name) => own(name) ?? (gone.has(resolve(name)) ? undefined : ts().sys.readFile(name)),
      getCurrentDirectory: () => r.root,
    };
  }

  /** The source at `path`, parsed once, in the module format `options` imply. */
  source(path: string, options: TS.CompilerOptions = {}): TS.SourceFile {
    let found = this.sources.get(path);
    if (found === undefined) {
      const impliedNodeFormat = ts().getImpliedNodeFormatForFile(path, undefined, this.host, options);
      found = ts().createSourceFile(path, this.texts.get(path) ?? '', { languageVersion: ts().ScriptTarget.Latest, impliedNodeFormat }, true);
      this.sources.set(path, found);
    }
    return found;
  }

  /** The options of the project governing `governed`; TypeScript's defaults when its tsconfig cannot be loaded. */
  private options(governed: string): TS.CompilerOptions {
    try {
      return this.r.workspace.governing(governed).options;
    } catch (error) {
      if (error instanceof RefactorError) return {};
      throw error;
    }
  }

  /** The import-time edges of the source at `path` to the side's sources, resolved with the options of the project
   * governing `governed`. */
  edges(path: string, governed: string): ImportEdge[] {
    const options = this.options(governed);
    const source = this.source(path, options);
    return importTimeSpecifiers(source).flatMap((literal) => {
      const mode = ts().getModeForUsageLocation(source, literal, options);
      const found = ts().resolveModuleName(literal.text, path, options, this.host, undefined, undefined, mode).resolvedModule;
      const target = found === undefined || found.isExternalLibraryImport ? undefined : resolve(found.resolvedFileName);
      if (target === undefined || !this.texts.has(target)) return [];
      const declaration = ts().isExternalModuleReference(literal.parent) ? literal.parent.parent : literal.parent;
      const line = lineOf(source, declaration);
      return importedNames(declaration).map((name) => ({ importer: this.r.rel(path), target: this.r.rel(target), name, line }));
    });
  }
}

const identity = (e: ImportEdge): string => `${e.importer}\0${e.target}\0${e.name ?? ''}`;

/** The shortest path from `start` to `goal`, by breadth-first search over neighbours in path order. */
function shortestPath(graph: Graph, start: string, goal: string): string[] | null {
  const parent = new Map<string, string | null>([[start, null]]);
  let frontier = [start];
  while (frontier.length > 0 && !parent.has(goal)) {
    const found: string[] = [];
    for (const node of frontier) {
      for (const next of [...(graph.get(node) ?? [])].sort(byCodePoint)) {
        if (parent.has(next)) continue;
        parent.set(next, node);
        found.push(next);
      }
    }
    frontier = found;
  }
  if (!parent.has(goal)) return null;
  const out: string[] = [];
  for (let at: string | null = goal; at !== null; at = parent.get(at) ?? null) out.unshift(at);
  return out;
}

function reach(graph: Graph, start: string): Set<string> {
  const seen = new Set([start]);
  const pending = [start];
  for (let node = pending.pop(); node !== undefined; node = pending.pop()) {
    for (const next of graph.get(node) ?? []) {
      if (seen.has(next)) continue;
      seen.add(next);
      pending.push(next);
    }
  }
  return seen;
}

const add = (graph: Graph, from: string, to: string): Graph => graph.set(from, (graph.get(from) ?? new Set()).add(to));

const shorter = (a: string[], b: string[]): number => a.length - b.length || byCodePoint(a.join('\0'), b.join('\0'));

/** Refused with `refactor.import-cycle-at-load` for each import the move (`edits`, then `moves`) adds that closes an
 * import cycle whose strongly connected component holds a module that is not load-safe; sorted by path then line. */
export function refuseNewCycles(r: Refactor, edits: Map<string, Edit[]>, moves: [string, string][]): void {
  const moved = new Map(moves.map(([from, to]) => [resolve(from), resolve(to)]));
  const final = (path: string): string => moved.get(path) ?? path;
  const changed = new Map([...edits].map(([path, own]) => [resolve(path), own]));
  const files = languageFiles(r.root, 'typescript').map((path) => resolve(path)).filter((path) => !DECLARATION_RE.test(path));
  const texts = new Map(files.map((path) => [path, splitBom(readFile(path, 'utf8'))[1]]));
  const after = new Map(files.map((path) => [final(path), applyEdits(texts.get(path) ?? '', changed.get(path) ?? [])]));
  const before = new Side(r, texts, new Set());
  const afterSide = new Side(r, after, new Set([...moved.keys()].filter((path) => !after.has(path))));
  const mapped = (rel: string): string => r.rel(final(resolve(r.root, rel)));
  const old = new Set(files.flatMap((path) => before.edges(path, path)).map((e) => identity({ ...e, importer: mapped(e.importer), target: mapped(e.target) })));
  const graph: Graph = new Map();
  const backward: Graph = new Map();
  const added = new Map<string, ImportEdge[]>();
  for (const path of files) {
    for (const edge of afterSide.edges(final(path), path)) {
      add(graph, edge.importer, edge.target);
      add(backward, edge.target, edge.importer);
      if (old.has(identity(edge))) continue;
      const key = `${edge.importer}\0${edge.line}\0${edge.target}\0${edge.name ?? ''}`;
      added.set(key, [...(added.get(key) ?? []), edge]);
    }
  }
  const found = new Map<string, [string, number]>();
  for (const group of added.values()) {
    const { importer, line } = group[0] as ImportEdge;
    const cycle = group
      .flatMap((e) => {
        const path = shortestPath(graph, e.target, importer);
        return path === null ? [] : [[importer, ...path]];
      })
      .sort(shorter)[0];
    if (cycle === undefined) continue;
    const forward = reach(graph, importer);
    const component = [...reach(backward, importer)].filter((m) => forward.has(m)).sort(byCodePoint);
    const at = component.flatMap((m) => {
      const source = afterSide.source(resolve(r.root, m));
      const unsafe = firstUnsafeStatement(source);
      return unsafe === undefined ? [] : [`${m}:${lineOf(source, unsafe)}`];
    })[0];
    if (at === undefined) continue;
    found.set(message('refactor.import-cycle-at-load', { path: importer, line, cycle: cycle.join(' -> '), at }), [importer, line]);
  }
  const sorted = [...found].sort(([, [a, x]], [, [b, y]]) => byCodePoint(a, b) || x - y);
  if (sorted.length > 0) throw new Refused(sorted.map(([text]) => refusal(text)));
}
