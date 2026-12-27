import type { Points as P } from "../../lib/answerDoc";
import { Cites, Words, sourcesOf, useDoc } from "./Words";

/** A heading that states a finding, then 2 to 5 points: the claim in bold, then what it means. */
export function Points({ b }: { b: P }) {
  const doc = useDoc();
  return <section className="ans-points"><h4 className="ans-h">{b.title}<Cites ids={sourcesOf(doc, b.items.flatMap((i) => [i.claim, i.meaning]), b.items.map((i) => i.source))} /></h4>
    <ul>{b.items.map((p, i) => <li key={i}><b><Words l={p.claim} /></b>{p.meaning && <> <Words l={p.meaning} /></>}</li>)}</ul>
  </section>;
}
