// One tile of the world markets screen (Global Desk Part 7, task #588; docs/WORLD.md D57-D60): the market's name and what the figure is (index,
// future, currency ...), the figure with its change and a word for the direction (colour is never the only sign), the week's and month's moves, a
// small line of the month, "source · delay · as of", whether it is trading, and FinLit's one line on how it reaches India with the driver behind
// it (linked only while the driver pages are open). A tile without a figure shows a dash and the reason, never a guess; when every source has failed
// and FinLit still holds an older figure, that figure is shown greyed with its day and age beside the reason, never as current. Styles:
// styles/world-markets.css.
import { Link } from "react-router";
import { asOfText, d1Label, moveText, moveTone, stateText, tileSource, tileValue, unitWords, type MarketTile as Tile } from "../../lib/worldMarkets";

const WORD = { up: "Up", down: "Down", flat: "Flat" } as const;

/** The month's closes as one thin line (no axis: the moves are written beside it). Nothing for fewer than two points. */
export function MonthLine({ points, label }: { points: [string, number][]; label: string }) {
  if (points.length < 2) return null;
  const w = 120, h = 28, vs = points.map((p) => p[1]);
  const lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
  const d = points.map(([, v], i) => `${i ? "L" : "M"}${((i / (points.length - 1)) * w).toFixed(1)},${(h - 2 - ((v - lo) / span) * (h - 4)).toFixed(1)}`).join(" ");
  const tone = vs[vs.length - 1] >= vs[0] ? "wmk-line-up" : "wmk-line-down";
  return (
    <svg className={`wmk-line ${tone}`} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" role="img"
      aria-label={`${label}: ${points.length} closes from ${points[0][0]} to ${points[points.length - 1][0]}`}>
      <path d={d} />
    </svg>
  );
}

export function MarketTile({ t, drivers = false }: { t: Tile; drivers?: boolean }) {
  const has = t.value != null;
  const tone = moveTone(t.d1);
  const per = unitWords(t.unit);
  const state = stateText(t.state);
  const old = !has && t.last ? t.last : null;
  const days = old ? (old.ageDays === 1 ? "1 day" : `${old.ageDays} days`) : "";
  return (
    <article className={"wmk-tile" + (has ? "" : " wmk-blank")} data-key={t.key} aria-label={t.label}>
      <header className="wmk-th">
        <h4 className="wmk-name">{t.label}</h4>
        <span className="wmk-class">{t.class}</span>
      </header>
      <div className="wmk-fig">
        {old
          ? <span className="wmk-val wmk-old num" aria-label={`Last figure ${tileValue({ value: old.value, unit: old.unit, class: t.class })}, ${days} old`}>
            {tileValue({ value: old.value, unit: old.unit, class: t.class })}</span>
          : <span className="wmk-val num" aria-label={has ? undefined : "No figure"}>{tileValue(t)}</span>}
        {has && per && <span className="wmk-per">{per}</span>}
        {has && <span className={`wmk-d1 num wmk-${tone}`}><span className="wmk-sr">{WORD[tone]}: </span>{moveText(t.d1, t.unit)} <small>{d1Label(t)}</small></span>}
      </div>
      {has && (t.w1 != null || t.m1 != null || t.y1 != null) && (
        <p className="wmk-moves num">
          {t.w1 != null && <span>1 week {moveText(t.w1, t.unit)}</span>}
          {t.m1 != null && <span>1 month {moveText(t.m1, t.unit)}</span>}
          {t.y1 != null && <span>1 year {moveText(t.y1, t.unit)}</span>}
        </p>)}
      {has && !!t.line?.length && <MonthLine points={t.line} label={`${t.label}, the month`} />}
      {has ? (
        <p className="wmk-src" title={t.attribution ?? undefined}>
          {state && <span className={"wmk-state wmk-state-" + t.state}><i aria-hidden="true" />{state}</span>}
          <span>{tileSource(t)}</span>
        </p>)
        : <>
          {old && <p className="wmk-old-line">Last figure: {asOfText({ asOf: old.asOf, asOfKind: "day" })}, {old.source}; {days} old, so not shown as current.</p>}
          <p className="wmk-why"><b>{old ? "Why it is not current:" : "Why it is blank:"}</b> {t.why || "No figure from the source yet."}</p>
        </>}
      {has && t.instrument && <p className="wmk-inst">{t.instrument}{t.historySource ? `; week and month from ${t.historySource}` : ""}</p>}
      <p className="wmk-india"><b>India:</b> {t.india}{drivers && t.driverUrl && <> <Link to={t.driverUrl} aria-label={`The driver behind ${t.label}`}>The driver</Link></>}</p>
    </article>
  );
}

/** "As of 11:46 am IST, 7 Dec" for a block that is not a tile (GIFT Nifty, the ADR table). */
export const asOfLine = (t: Pick<Tile, "asOf" | "asOfKind">) => (t.asOf ? `as of ${asOfText(t)}` : "");
