// Task #709 (pack src/components/Masthead.jsx): the title, the four tone cards (they are also the tone filter) and the tone tape.
// The tone counts are read from the filings loaded so far, and the line under the cards says so in plain words.
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { INTRO } from "./content";
import { dayLabel, tapeFit, type NsItem } from "./model";
import { Tip, ToneMeter } from "./primitives";
import { TONES, TONE_ORDER, formatScore, type ToneKey } from "./tone";
import { Info } from "../components/Info";

/** Task #660 T (15-i1): the line behind the tone cards' (i). */
export const TONE_SAYS = "Neutral–positive, Neutral or Neutral–negative: the tone of the filing or news item, read from its own wording. Not scored: too little text to read. The tone describes the words; it is not a recommendation.";

export function Masthead({ counts, countsNote, noneNote, activeTones, onToggleTone, tape, selectedId, onSelect, onJumpDay, today }: {
  counts: Record<ToneKey, number>; countsNote: string; /** task #736: what the Not scored filings loaded are, by reason */ noneNote?: string; activeTones: ToneKey[]; onToggleTone: (k: ToneKey) => void;
  tape: NsItem[]; selectedId: string | null; onSelect: (id: string) => void; onJumpDay: (date: string) => void; today: string }) {
  // the tape shows one tick per filing in view, oldest on the left; when more are in view than fit, it shows the newest that fit and says so
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(1200);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return undefined;
    const ro = new ResizeObserver(([e]) => setWidth(Math.round(e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const shown = tape.slice(0, tapeFit(tape, width));   // newest first
  const groups: { date: string; rows: NsItem[] }[] = [];
  [...shown].reverse().forEach((it) => { const l = groups[groups.length - 1]; if (l && l.date === it.date) l.rows.push(it); else groups.push({ date: it.date, rows: [it] }); });

  return (
    <section className="ns-card ns-masthead" aria-labelledby="ns-h1">
      <div className="ns-masthead__top">
        <div className="ns-masthead__title">
          <h1 className="ui-title ns-h1" id="ns-h1">News sentiments</h1>
          <p className="ns-intro">{INTRO}</p>
        </div>
        <div className="ns-summary" role="group" aria-label="Filter by tone">
          {TONE_ORDER.map((k) => {
            const on = activeTones.includes(k);
            return (
              <Tip key={k} content={TONES[k].desc + (k === "none" && noneNote ? " " + noneNote : "") + " Click to show only this tone."} align="right" width={k === "none" ? 300 : undefined}>
                <button type="button" className={"ns-summary__card" + (on ? " is-on" : "")} style={on ? ({ "--ring": TONES[k].color } as CSSProperties) : undefined} aria-pressed={on} onClick={() => onToggleTone(k)}>
                  <span className="ns-summary__label"><ToneMeter tone={k} />{TONES[k].label}</span>
                  <span className="ns-summary__value ns-num" style={{ color: TONES[k].color }}>{counts[k].toLocaleString("en-IN")}</span>
                </button>
              </Tip>
            );
          })}
        </div>
      </div>
      {/* task #660 T (15-i1): one shared (i) for the tone cards: what the tone is and what it is not (the cards had only a hover tip on each) */}
      <p className="ns-loaded ns-num"><span data-testid="ns-loaded">{countsNote}</span><Info g={{ key: "ns-tone", label: "Tone", what: TONE_SAYS }} /></p>

      <div className="ns-tape" ref={ref}>
        {groups.length === 0 && <div className="ns-tape__empty">No filings in this view.</div>}
        {groups.map((g) => (
          <div key={g.date} className="ns-tape__day" style={{ flexGrow: g.rows.length }}>
            <div className="ns-tape__ticks">
              {g.rows.map((it, i) => {
                const h = it.score === null ? 6 : Math.round(12 + Math.abs(it.score) * 28);
                const lbl = `${it.company} — ${TONES[it.tone].label}${it.score !== null ? " (" + formatScore(it.score) + ")" : ""}: ${it.headline}`;
                return (
                  <Tip key={it.id} content={lbl} placement="up" align={i > g.rows.length / 2 ? "right" : "left"} block>
                    <button type="button" aria-label={lbl} className={"ns-tape__tick" + (it.id === selectedId ? " is-selected" : "")}
                      style={{ height: h, background: TONES[it.tone].color, animationDelay: Math.min(i, 60) * 18 + "ms" }} onClick={() => onSelect(it.id)} />
                  </Tip>
                );
              })}
            </div>
            {/* task #709 (live check): a day with few filings has a narrow column; its foot shortens by its own width (container query, news-sentiments.css)
                instead of clipping ("SUN… 5 filin…"): the count goes first, then the weekday. The whole line stays in its hover text and spoken name. */}
            {(() => {
              const full = dayLabel(g.date, today).replace(/^(Today|Yesterday) · /, ""), short = full.replace(/^[A-Za-z]{3} /, "");
              const n = `${g.rows.length} ${g.rows.length === 1 ? "filing" : "filings"}`;
              return (
                <button type="button" className="ns-tape__foot" onClick={() => onJumpDay(g.date)} title={`${full} · ${n} · jump to this day`} aria-label={`${full}, ${n}: jump to this day in the feed`}>
                  <span className="ns-label ns-tape__d-full">{full}</span><span className="ns-label ns-tape__d-short" aria-hidden="true">{short}</span>
                  <span className="ns-num ns-tape__count">{n} · jump ↓</span>
                </button>);
            })()}
          </div>
        ))}
      </div>
      <p className="ns-legend">Tone tape — one tick per filing, oldest on the left; taller ticks lean further from neutral. Hover to read, click to open.
        {tape.length > shown.length ? ` It shows the ${shown.length} newest of the ${tape.length.toLocaleString("en-IN")} filings in view.` : ""}</p>
    </section>
  );
}
