// A refactor's change set: text edits merged across projects, validated, then applied.
import { message } from '../contract/index.js';

/** The refactor cannot be computed or applied; the message is user-facing, exit 1. */
export class RefactorError extends Error {}

/** One text edit of a file, in UTF-16 offsets of its current text; `project` names the project that computed it. */
export interface Edit {
  path: string;
  start: number;
  length: number;
  newText: string;
  project?: string;
}

const end = (edit: Edit): number => edit.start + edit.length;
const span = (edit: Edit): string => `${edit.start}:${edit.length}`;

/** One project's edits of one file by span, in its order, identical ones once; RefactorError when two differ on a
 * span that is not an insert. */
function spans(path: string, edits: Edit[]): Map<string, Edit[]> {
  const out = new Map<string, Edit[]>();
  for (const edit of edits) {
    const kept = out.get(span(edit)) ?? [];
    if (kept.some((e) => e.newText === edit.newText)) continue;
    if (kept.length > 0 && edit.length > 0) throw new RefactorError(message('refactor.conflicting-edits', { path }));
    out.set(span(edit), [...kept, edit]);
  }
  return out;
}

const sameTexts = (a: Edit[], b: Edit[]): boolean => a.length === b.length && a.every((e, i) => e.newText === b[i]?.newText);

/** One file's edits merged across projects: each project's in its own order, a span the projects agree on once;
 * RefactorError when two spans overlap or two projects differ on one. */
function mergeFile(path: string, byProject: Map<string, Edit[]>): Edit[] {
  const merged = new Map<string, Edit[]>();
  for (const edits of byProject.values()) {
    for (const [key, own] of spans(path, edits)) {
      const kept = merged.get(key);
      if (kept !== undefined && !sameTexts(kept, own)) throw new RefactorError(message('refactor.conflicting-edits', { path }));
      merged.set(key, kept ?? own);
    }
  }
  const out = [...merged.values()].flat();
  for (const [i, a] of out.entries()) {
    if (out.slice(i + 1).some((b) => span(a) !== span(b) && a.start < end(b) && b.start < end(a))) {
      throw new RefactorError(message('refactor.conflicting-edits', { path }));
    }
  }
  return out.sort((a, b) => a.start - b.start);
}

/** Each file's edits in offset order (ties keep input order), merged across projects as `mergeFile` merges them. */
export function mergeEdits(edits: Edit[]): Map<string, Edit[]> {
  const byPath = new Map<string, Map<string, Edit[]>>();
  for (const edit of edits) {
    const byProject = byPath.get(edit.path) ?? new Map<string, Edit[]>();
    byProject.set(edit.project ?? '', [...(byProject.get(edit.project ?? '') ?? []), edit]);
    byPath.set(edit.path, byProject);
  }
  return new Map([...byPath].map(([path, byProject]) => [path, mergeFile(path, byProject)]));
}

/** `text` with `edits` (offset order, as mergeEdits returns them) applied. */
export function applyEdits(text: string, edits: Edit[]): string {
  let out = text;
  for (const edit of [...edits].reverse()) out = out.slice(0, edit.start) + edit.newText + out.slice(end(edit));
  return out;
}

/** A file's text as its byte-order mark and the rest, the language service's offsets being in the rest. */
export function splitBom(text: string): [string, string] {
  return text.startsWith('\uFEFF') ? ['\uFEFF', text.slice(1)] : ['', text];
}
