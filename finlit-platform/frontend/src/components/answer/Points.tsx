import type { Points as P } from "../../lib/answerDoc";
import { Cites, Claimed, Words, sourcesOf, useDoc } from "./Words";

/** A heading that states a finding, then 2 to 5 points: the claim in bold, then what it means. */
export function Points({ b }: { b: P }) {
  const doc = useDoc();
  return <section className="ans-points"><h4 className="ans-h">{b.title}<Cites ids={sourcesOf(doc, b.items.flatMap((i) => [i.claim, i.meaning]))} /></h4>
    <ul>{b.items.map((p, i) => <li key={i}>{p.meaning ? <><b><Words l={p.claim} /></b> <Words l={p.meaning} /></> : <Claimed l={p.claim} />}</li>)}</ul>
  </section>;
}
