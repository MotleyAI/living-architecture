import type { Shape } from './a';

function compute(): number {
  return 1;
}

export const LIMIT = compute();

export function check(s: Shape): boolean {
  return s.n < LIMIT;
}
