import { SEP } from "./big";

export const NAME = 'helpers';
export function helper(items: string[]): string {
    return items.join(SEP);
}
