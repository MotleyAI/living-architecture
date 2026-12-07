import { Base } from './a';
import { foo } from "./solo";

export class Child extends Base {
  override run(): number {
    return foo() + 1;
  }
}
