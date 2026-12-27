import type { Verdict as V } from "../../lib/answerDoc";
import { Cite } from "./Cite";

/** The direct answer: always first, the largest text of the answer, one serif paragraph. */
export function Verdict({ b }: { b: V }) {
  return <p className="ans-verdict">{b.text}<Cite src={b.src} /></p>;
}
