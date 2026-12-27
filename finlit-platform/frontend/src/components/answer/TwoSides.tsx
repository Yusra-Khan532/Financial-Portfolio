import type { Side, TwoSides as T } from "../../lib/answerDoc";
import { Cites, Claimed, Words, sourcesOf, useDoc } from "./Words";

function Col({ s, k }: { s: Side; k: "g" | "r" }) {
  const doc = useDoc();
  return <section className={"ans-side " + k}><h4 className="ans-h">{s.title}<Cites ids={sourcesOf(doc, [...s.points, s.emptyWhy])} /></h4>
    {s.points.length > 0 && <ul>{s.points.map((p, i) => <li key={i}><Claimed l={p} /></li>)}</ul>}
    {s.emptyWhy && <p className="ans-empty"><Words l={s.emptyWhy} /></p>}</section>;
}

/** Two lists side by side (one above the other in a narrow answer): went well / did not. The headings say which; their colour only echoes it. */
export function TwoSides({ b }: { b: T }) {
  return <div className="ans-twow">{b.title && <h4 className="ans-h">{b.title}</h4>}<div className="ans-two"><Col s={b.left} k="g" /><Col s={b.right} k="r" /></div></div>;
}
