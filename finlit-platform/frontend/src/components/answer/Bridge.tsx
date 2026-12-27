// "What moved the profit" (the contract's `bridge`): each part as a sideways bar either side of zero, its signed amount beside it as the server
// wrote it, the total last under a rule. The name says the direction ("Lower other income"); the sign is the effect on profit, so a bar is
// green only when it added to profit and red only when it took away, and the words and sign say it without the colour.
import type { Bridge as B } from "../../lib/answerDoc";
import { Cites, Fig, Words, sourcesOf, useDoc, srcOf } from "./Words";

export function Bridge({ b }: { b: B }) {
  const doc = useDoc();
  const all = [...b.items, b.total];
  const max = Math.max(...all.map((i) => Math.abs(doc.cells[i.cell].value as number))) || 1;
  const row = (i: { name: string; cell: string }, total = false) => {
    const v = doc.cells[i.cell].value as number, pct = (Math.abs(v) / max) * 50;   // every non-zero bar at least 3 px
    return <li key={i.cell} className={"ans-br" + (total ? " total" : "")}>
      <span className="ans-br-name">{i.name}</span>
      <span className="ans-br-v"><Fig k={i.cell} /></span>
      <span className="ans-br-track" aria-hidden="true"><i className={v < 0 ? "neg" : "pos"} style={v < 0 ? { right: "50%", width: `max(3px, ${pct}%)` } : { left: "50%", width: `max(3px, ${pct}%)` }} /></span>
    </li>;
  };
  return <figure className="ans-bridge">
    <figcaption className="ans-h">{b.title}<Cites ids={srcOf(b, sourcesOf(doc, [], all.map((i) => doc.cells[i.cell].source)))} /></figcaption>
    <ul>{b.items.map((i) => row(i))}{row(b.total, true)}</ul>
    {b.note && <p className="ans-cap"><Words l={b.note} /></p>}
  </figure>;
}
