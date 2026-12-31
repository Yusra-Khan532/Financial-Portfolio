import type { Points as P } from "../../lib/answerDoc";
import { Cites, Words, sourcesOf, useDoc, srcOf, useDepth } from "./Words";

/** A heading that states a finding, then 2 to 8 points (the rest past six one press away): the claim in bold, then what it means. */
export function Points({ b }: { b: P }) {
  const doc = useDoc();
  const depth = useDepth();
  const items = depth.detailed ? b.items : b.items.filter((i) => !i.detail);
  const hidden = b.items.length - items.length;
  return <section className="ans-points"><h4 className="ans-h">{b.title}<Cites ids={srcOf(b, sourcesOf(doc, items.flatMap((i) => [i.claim, i.meaning]), items.map((i) => i.source)))} /></h4>
    <ul>{items.map((p, i) => <li key={i}>{p.plain ? <Words l={p.claim} /> : <b><Words l={p.claim} /></b>}{p.meaning && <> <Words l={p.meaning} /></>}</li>)}</ul>
    {hidden > 0 && depth.onDetailed && <p className="ans-more-rows"><button type="button" onClick={depth.onDetailed}>{hidden} more {hidden === 1 ? "point" : "points"} in Detailed</button></p>}
  </section>;
}
