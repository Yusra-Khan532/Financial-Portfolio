// 2 to 4 figures as tiles: the name (with its period), the figure as the server wrote it, its change (coloured only where the tile says which way
// is good, and always with its sign or words), a few words. In a narrow answer three tiles are one row each, the figure at the right; two stay side by side.
import { toneOf, type KeyFigures as K } from "../../lib/answerDoc";
import { Fig, Words, useDoc } from "./Words";

export function KeyFigures({ b }: { b: K }) {
  const doc = useDoc();
  return <ul className="ans-tiles" data-n={b.items.length}>{b.items.map((t, i) => <li key={i}>
    <span className="ans-tile-name">{t.name}</span>
    <b className="ans-tile-fig"><Fig k={t.cell} /></b>
    {(t.change || t.says) && <small className="ans-tile-ch">{t.change && <span className={toneOf(doc.cells[t.change], t.good) || undefined}><Fig k={t.change} /></span>}
      {t.change && t.says ? " · " : ""}{t.says && <Words l={t.says} />}</small>}
  </li>)}</ul>;
}
