// 2 to 4 figures as tiles: the name, the figure as the server wrote it, its change (coloured only where the tile says which way is good, and
// always with its sign or words), a few words. A period every tile shares ("Sep 2026", "last 12 months") is said once above them, so each name
// fits on its line (the coordinator, 27 Dec 2026). In a narrow answer three tiles are one row each, the figure at the right; two stay side by side.
import { toneOf, type KeyFigures as K } from "../../lib/answerDoc";
import { Fig, Words, useDoc } from "./Words";

/** The period every tile's name ends with (", Sep 2026"), or null. */
export function sharedPeriod(names: string[]): string | null {
  const ends = names.map((n) => /,\s*([^,]{3,40})$/.exec(n)?.[1]);
  return names.length >= 2 && ends.every((e) => e && e === ends[0]) ? ends[0]! : null;
}

export function KeyFigures({ b }: { b: K }) {
  const doc = useDoc();
  const per = sharedPeriod(b.items.map((t) => t.name));
  const head = per && (/^[A-Z][a-z]{2} (?:19|20)\d{2}$/.test(per) && doc.type === "results" ? `${per} quarter` : per.charAt(0).toUpperCase() + per.slice(1));
  return <>{head && <p className="ans-tiles-when">{head}</p>}<ul className="ans-tiles" data-n={b.items.length}>{b.items.map((t, i) => <li key={i}>
    <span className="ans-tile-name">{per ? t.name.slice(0, t.name.lastIndexOf(",")) : t.name}</span>
    <b className="ans-tile-fig"><Fig k={t.cell} /></b>
    {(t.change || t.says) && <small className="ans-tile-ch">{t.change && <span className={toneOf(doc.cells[t.change], t.good) || undefined}><Fig k={t.change} /></span>}
      {t.change && t.says ? " · " : ""}{t.says && <Words l={t.says} />}</small>}
  </li>)}</ul></>;
}
