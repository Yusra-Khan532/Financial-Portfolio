import type { HowToRead as H } from "../../lib/answerDoc";
import { Cite } from "./Cite";

/** The method behind the answer, so the reader learns it. */
export function HowToRead({ b }: { b: H }) {
  return <section className="ans-box"><h4 className="ans-h">How to read this</h4><p>{b.text}<Cite src={b.src} /></p></section>;
}
