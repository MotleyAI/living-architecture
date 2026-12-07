export function top(): string {
  return helper(['a']);
}

const SEP = ',';

export function helper(items: string[]): string {
  return items.join(SEP);
}
