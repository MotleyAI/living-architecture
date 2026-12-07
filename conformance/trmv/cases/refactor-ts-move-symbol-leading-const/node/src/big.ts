const SEP = ',';

export function helper(items: string[]): string {
  return items.join(SEP);
}

export function top(): string {
  return helper(['a']);
}
