import type { Side, TwoSides as T } from "../../lib/answerDoc";
import { Cite } from "./Cite";

function Col({ s, k }: { s: Side; k: "l" | "r" }) {
  return <div className={"ans-side ans-side-" + k}><h4 className="ans-h">{s.head}</h4>
    {s.items.length > 0 && <ul>{s.items.map((x, i) => <li key={i}>{x.text}<Cite src={x.src} /></li>)}</ul>}
    {s.empty && <p className="ans-empty">{s.empty}</p>}</div>;
}

/** Two lists side by side (one above the other on a phone): went well / did not, strengths / risks. The headings carry the meaning, not colour. */
export function TwoSides({ b }: { b: T }) {
  return <section className="ans-two"><Col s={b.left} k="l" /><Col s={b.right} k="r" /></section>;
}
