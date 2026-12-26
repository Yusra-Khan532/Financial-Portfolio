import { useLayoutEffect, useRef } from "react";
import { NoteDot } from "../../components/DotNote";
import { ChartHelp } from "../../components/ChartHelp";
import { CMP_OPTIONS, pc, type Moves } from "../../lib/ownView";
import { evenWidths } from "../../lib/evenWidths";

/** Before and after bars for the chosen window, with neutral badges and the note on whether new shares were issued. */
export function OwnMoves({ moves, q, sel, onQ }: { moves: Moves; q: number; sel: number; onQ: (q: number) => void }) {
  const activeQ = Math.min(q, sel);
  const box = useRef<HTMLElement>(null);
  // Task #725 (change 34): the Raised / Cut labels down the right side are one width in the list (the widest one's), so their left edges line up
  const words = moves.rows.map((r) => r.badge).join("|");
  useLayoutEffect(() => {
    const run = () => { if (box.current) evenWidths(box.current.querySelectorAll<HTMLElement>(".ow-move .ow-badge")); };
    run(); document.fonts?.ready.then(run).catch(() => {});   // again once the web font is in, as it changes the widths
  }, [words]);
  return (
    <section className="ow-card" aria-labelledby="ow-moves" ref={box}>
      <div className="ow-sec-h"><h3 id="ow-moves" className="ow-h2">Who raised and who cut their stake<ChartHelp id="own-bought-sold" />{sel !== 0 && moves.note ? <NoteDot>{moves.note}</NoteDot> : null}</h3><span className="ow-small ow-muted">{sel === 0 ? `${moves.to}, no earlier filing to compare` : `${moves.from} → ${moves.to}`}</span></div>
      <div className="ow-seg" role="group" aria-label="Compare with">
        {CMP_OPTIONS.map((o) => <button key={o.q} type="button" aria-pressed={o.q === activeQ} disabled={sel - o.q < 0} aria-label={o.label} onClick={() => onQ(o.q)}><span className="ow-lg" aria-hidden="true">{o.label}</span><span className="ow-sh" aria-hidden="true">{o.short}</span></button>)}
      </div>
      {moves.rows.map((r) => (
        <div className="ow-move" key={r.key}>
          <div className="ow-mvt"><span className="ow-nm"><span className="ow-dot" style={{ background: r.color }} aria-hidden="true" />{r.name}</span>{sel !== 0 && <span className="ow-badge">{r.badge}</span>}</div>
          <div className="ow-bars">
            {/* the first filing has nothing before it: one bar, not the same bar twice */}
            {sel !== 0 && <><span className="ow-muted">{moves.from}</span><span className="ow-track"><i style={{ width: `${r.barBefore.toFixed(1)}%`, background: r.color, opacity: 0.35 }} /></span><span className="ow-r">{pc(r.before)}</span></>}
            <span className="ow-muted">{moves.to}</span><span className="ow-track"><i style={{ width: `${r.barNow.toFixed(1)}%`, background: r.color }} /></span><b className="ow-r">{pc(r.now)}</b>
          </div>
        </div>
      ))}
      {/* Task #725 (change 29): the note on new shares is behind the grey dot at the end of the card title; the first-filing line stays in view */}
      {sel === 0 && <p className="ow-note" role="status">This is the first filing on record, so there is nothing earlier to compare with.</p>}
    </section>
  );
}
