// 2 to 4 tiles: the figure, its period, its change with its sign, and a few words. A change is coloured only where up is good or bad for the
// measure (profit up is good; bad loans up is bad; "none" stays plain), and its sign and words say it without the colour.
import { fmt, tone, type KeyFigures as K } from "../../lib/answerDoc";
import { Cite } from "./Cite";

export function KeyFigures({ b }: { b: K }) {
  return <ul className="ans-tiles" data-n={b.tiles.length}>{b.tiles.map((t, i) => <li key={i} className="ans-tile">
    <span className="ans-tile-name">{t.name}<span className="ans-tile-per">{t.fig.period}<Cite src={t.fig.src} /></span></span>
    <b className="ans-tile-fig">{fmt(t.fig.v, t.fig.unit, undefined, { loss: t.fig.loss })}</b>
    {t.change && <span className={"ans-tile-ch " + tone(t.change.v, t.good)}>{fmt(t.change.v, t.change.unit, 1, { signed: true })} {t.change.vs}</span>}
    {t.says && <span className="ans-tile-says">{t.says}</span>}
  </li>)}</ul>;
}
