// The TypeScript language adapter: units, import edges and conventions facts (TypeScript 6.0 API), the tsc ratchet,
// and a checker environment for another revision.
import { Tree } from './files.js';
import type { TsLayout, UnitStatus } from './types.js';

export { CheckoutError, withMergeBaseCheckout } from './checkout.js';
export { conventionsFacts, type ConventionsFileFacts, type Detection } from './conventions.js';
export { dependencyEdges } from './edges.js';
export { moduleImports } from './imports.js';
export {
  checkTypescript,
  type Counts as BaselineCounts,
  keyOf as baselineKey,
  load as loadBaseline,
  parse as parseBaseline,
  parseTscOutput,
  posixRel,
  render as renderBaseline,
  rooted,
  type TscDiagnostic,
  type TscRun,
  tscCounts,
} from './tsc.js';
export { canonical, DECLARATION_RE, posix, stripSourceExtension } from './files.js';
export { firstUnsafeStatement } from './load-safety.js';
export { loadProjectsFrom, owner, type Project, type Projects } from './projects.js';
export { importTimeSpecifiers } from './specifiers.js';
export { ts } from './ts.js';
export { LangError, type ModuleImports, type TsLayout, type UnitStatus } from './types.js';

/** Whether `unit` (a sourceRoot-relative extensionless path) is present, missing or ambiguous (sorted candidates). */
export function unitStatus(layout: TsLayout, unit: string): UnitStatus {
  return new Tree(layout).unitStatus(unit);
}

/** The top-level units under every root, sorted. */
export function topLevelUnits(layout: TsLayout): string[] {
  return new Tree(layout).topLevelUnits();
}
