import type { NotHold as N } from "../../lib/answerDoc";
import { Words } from "./Words";

/** What was asked that FinLit doesn't hold, and where it is published. */
export function NotHold({ b }: { b: N }) {
  return <p className="ans-not"><Words l={b.text} /></p>;
}
