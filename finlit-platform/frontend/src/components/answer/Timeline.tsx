import type { Timeline as T } from "../../lib/answerDoc";
import { Cites, Words } from "./Words";

/** Dated events in the document's order (newest first): the date, what happened, why it matters. */
export function Timeline({ b }: { b: T }) {
  return <section>{b.title && <h4 className="ans-h">{b.title}{b.sources && <Cites ids={b.sources} />}</h4>}
    <ol className="ans-time">{b.items.map((e, i) => <li key={i}><span className="ans-date">{e.date}</span>
      <span><Words l={e.what} />{e.why && <span className="ans-means"> <Words l={e.why} /></span>}<Cites ids={[e.source]} /></span></li>)}</ol></section>;
}
