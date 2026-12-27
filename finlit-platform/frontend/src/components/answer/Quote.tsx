import type { Quote as Q } from "../../lib/answerDoc";
import { Cites } from "./Words";

/** The company's own words, exactly, with who said them and where. */
export function Quote({ b }: { b: Q }) {
  return <div className="ans-quotes">{b.items.map((q, i) => <figure key={i} className="ans-quote"><blockquote>{q.text}</blockquote>
    <figcaption>{q.speaker}<Cites ids={[q.source]} always /></figcaption></figure>)}</div>;
}
