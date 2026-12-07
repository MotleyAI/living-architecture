export function top(): string {
  return helper(['a']);
}

const SEP = ',';

export const helper = (items: string[]): string => items.join(SEP);

export const DEFAULT = helper(['x']);
