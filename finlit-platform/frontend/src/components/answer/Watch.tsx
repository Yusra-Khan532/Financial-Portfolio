import type { Watch as W } from "../../lib/answerDoc";
import { Cites, Words, sourcesOf, useDepth, useDoc, useNarrow, srcOf } from "./Words";

/** The measures, and the dated event, that will show the next change. Never a price level. A narrow answer on Auto keeps two of them, the
 *  rest in "Detailed" (the coordinator, 27 Dec 2026). */
export function Watch({ b }: { b: W }) {
  const doc = useDoc();
  const narrow = useNarrow(), depth = useDepth();
  const items = narrow && !depth.detailed && depth.onDetailed ? b.items.slice(0, 2) : b.items;
  const more = b.items.length - items.length;
  return <section className="ans-watch"><h4 className="ans-h">{b.title || "What to watch"}<Cites ids={srcOf(b, sourcesOf(doc, b.items.flatMap((i) => [i.measure, i.why])))} /></h4>
    <ul>{items.map((w, i) => <li key={i}><Words l={w.measure} />{w.date && <span className="ans-when"> · {w.date}</span>}{w.why && <span className="ans-means"> <Words l={w.why} /></span>}</li>)}</ul>
    {more > 0 && <p className="ans-more-rows"><button type="button" onClick={depth.onDetailed}>{more} more in Detailed</button></p>}</section>;
}
