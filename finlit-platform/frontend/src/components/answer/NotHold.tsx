import type { NotHold as N } from "../../lib/answerDoc";

/** What was asked that FinLit doesn't hold, and where it is published. */
export function NotHold({ b }: { b: N }) {
  return <section className="ans-not"><h4 className="ans-h">Not held by FinLit</h4><p>{b.text}{b.where && <> {b.where}</>}</p></section>;
}
