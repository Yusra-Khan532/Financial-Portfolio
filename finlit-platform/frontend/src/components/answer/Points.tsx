import { fmt, type Points as P } from "../../lib/answerDoc";
import { Cite } from "./Cite";

/** A heading that states a finding, then 2 to 5 points: the claim in bold, its figure, what it means. */
export function Points({ b }: { b: P }) {
  return <section className="ans-points"><h4 className="ans-h">{b.head}</h4>
    <ul>{b.items.map((p, i) => <li key={i}><b>{p.claim}</b>{p.fig && <> {fmt(p.fig.v, p.fig.unit, undefined, { loss: p.fig.loss })} ({p.fig.period})</>}<Cite src={[...(p.src ?? []), ...(p.fig?.src ?? [])]} />
      {p.means && <span className="ans-means"> {p.means}</span>}</li>)}</ul>
  </section>;
}
