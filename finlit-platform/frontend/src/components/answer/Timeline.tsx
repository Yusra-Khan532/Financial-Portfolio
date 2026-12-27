import type { Timeline as T } from "../../lib/answerDoc";
import { Cite } from "./Cite";

/** Dated events, newest first: the date, what happened, why it matters. */
export function Timeline({ b }: { b: T }) {
  return <ol className="ans-time">{b.items.map((e, i) => <li key={i}><span className="ans-date">{e.date}</span>
    <span className="ans-what">{e.what}<Cite src={e.src} />{e.why && <span className="ans-means"> {e.why}</span>}</span></li>)}</ol>;
}
