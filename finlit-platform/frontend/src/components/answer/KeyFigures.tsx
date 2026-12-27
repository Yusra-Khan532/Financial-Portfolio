// 2 to 4 figures as tiles: its name (with its period), the figure, its change as written (never coloured: its sign and words carry it), a few words.
// On a phone each tile is one row, the figure at the right.
import type { KeyFigures as K } from "../../lib/answerDoc";
import { Fig, Words } from "./Words";

export function KeyFigures({ b }: { b: K }) {
  return <ul className="ans-tiles" data-n={b.items.length}>{b.items.map((t, i) => <li key={i}>
    <span className="ans-tile-name">{t.name}</span>
    <b className="ans-tile-fig"><Fig k={t.cell} /></b>
    {(t.change || t.says) && <small className="ans-tile-ch">{t.change && <Fig k={t.change} />}{t.change && t.says ? " · " : ""}{t.says && <Words l={t.says} />}</small>}
  </li>)}</ul>;
}
