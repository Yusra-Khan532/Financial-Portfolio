import type { Watch as W } from "../../lib/answerDoc";
import { Cites, Words, sourcesOf, useDoc, srcOf } from "./Words";

/** The measures, and the dated event, that will show the next change. Never a price level. */
export function Watch({ b }: { b: W }) {
  const doc = useDoc();
  return <section className="ans-watch"><h4 className="ans-h">{b.title || "What to watch"}<Cites ids={srcOf(b, sourcesOf(doc, b.items.flatMap((i) => [i.measure, i.why])))} /></h4>
    <ul>{b.items.map((w, i) => <li key={i}><Words l={w.measure} />{w.date && <span className="ans-when"> · {w.date}</span>}{w.why && <span className="ans-means"> <Words l={w.why} /></span>}</li>)}</ul></section>;
}
