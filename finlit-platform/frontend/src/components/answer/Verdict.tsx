import type { Verdict as V } from "../../lib/answerDoc";
import { Words } from "./Words";

/** The direct answer: always first, the largest text of the answer, one serif paragraph. */
export function Verdict({ b }: { b: V }) {
  return <p className="ans-verdict"><Words l={b.text} /></p>;
}
