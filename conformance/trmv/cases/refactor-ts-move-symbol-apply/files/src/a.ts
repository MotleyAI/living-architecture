import { foo } from "./solo";

export class Base {
  run(): number {
    return foo();
  }
}
