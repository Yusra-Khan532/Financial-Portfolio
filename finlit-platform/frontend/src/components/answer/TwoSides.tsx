import type { Side, TwoSides as T } from "../../lib/answerDoc";
import { Cites, Claimed, Words, sourcesOf, splitClaim, useDoc } from "./Words";

function Col({ s, k, ids, bold }: { s: Side; k: "g" | "r"; ids?: string[] | null; bold: boolean }) {
  const doc = useDoc();
  return <section className={"ans-side " + k}><h4 className="ans-h">{s.title}{ids !== null && <Cites ids={ids ?? sourcesOf(doc, [...s.points, s.emptyWhy])} />}</h4>
    {s.points.length > 0 && <ul>{s.points.map((p, i) => <li key={i}><Claimed l={p} bold={bold} /></li>)}</ul>}
    {s.emptyWhy && <p className="ans-empty"><Words l={s.emptyWhy} /></p>}</section>;
}

/** Two lists side by side (one above the other in a narrow answer): went well / did not. The headings say which; their colour only echoes it. */
export function TwoSides({ b }: { b: T }) {
  // the block's own sources: on its title; with no title, on both sides' headings, so neither side reads as unsourced
  const own = b.sources;
  // one box, one form (the coordinator, 27 Dec 2026): every point's claim bold, or none; the document says (`claims`), else bold only when
  // every point of both sides opens with a claim
  const all = [...b.left.points, ...b.right.points];
  const bold = b.claims ?? (all.length > 0 && all.every((p) => !!splitClaim(p)));
  return <div className="ans-twow">{b.title && <h4 className="ans-h">{b.title}{own && <Cites ids={own} />}</h4>}<div className="ans-two">
    <Col s={b.left} k="g" ids={own ? (b.title ? null : own) : undefined} bold={bold} /><Col s={b.right} k="r" ids={own ? (b.title ? null : own) : undefined} bold={bold} /></div></div>;
}
