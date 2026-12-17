// One FinLit gauge as a tile (Global Desk Part 26, task #581; docs/WORLD.md D45-D48). Reusable: the /world/gauges page shows it in full, and
// Part 7 (the world page) can show it `compact` (label, figure, change, as-of, credit line and the link to its method, nothing else). Every tile
// says "Computed by FinLit from <sources>", its as-of date and links to its method; a gauge with no figure shows a dash and the reason, never a
// guess. The full tile adds how it is computed: the latest day's sum written out, the lines beside it, and (opened by the reader) each input, the
// method in words, the sources with their credit lines, and the history, where any stored day can be picked and worked through again.
// Data: lib/gauges.ts. Styles: styles/world.css (classes wd-g-*).
import { useId, useMemo, useRef, useState, type PointerEvent } from "react";
import { Link } from "react-router";
import { Info } from "../Info";
import { changeTone, gaugeChange, gaugeDate, gaugeValue, isMonthly, useGauge, type Gauge, type GaugeExplain, type GaugeHead } from "../../lib/gauges";

/** Task #660 part R (24-i2, "One line on what the gauge reads and what high/low means"): the i on each gauge's name carries its one line and what a high
 *  or a low figure means, from each gauge's method (backend finlit/world/gauges). A gauge not listed here keeps its line alone. Describes, never advises. */
const HIGH_LOW: Record<string, string> = {
  overnight_india: "Above 0: India's shares rose in New York after India closed; below 0, they fell.",
  adr_premium: "Above 0: the ADRs cost more in New York than the same shares on the NSE; below 0, less.",
  dollar: "Higher: US dollar deposits pay more than euro, pound and yen ones; lower: the gap is narrower.",
  import_basket: "2025 = 100. Above 100: what India imports most costs more than in 2025; below 100, less.",
  shipping_stress: "Above 0: fewer ships pass these lanes than in 2025; below 0, more.",
  nifty_realised_vol: "Higher: the Nifty 50 has swung more from day to day; lower: it has been calmer.",
};
const gaugeTip = (g: Pick<Gauge, "id" | "label" | "line">) => ({ key: "wd-g-" + g.id, label: g.label, what: [g.line, HIGH_LOW[g.id]].filter(Boolean).join(" ") });

const ARROW = { up: "▲", down: "▼", flat: "■" } as const;
const TONE_WORD = { up: "Up", down: "Down", flat: "No change" } as const;

export interface GaugeTileProps {
  g: Gauge;
  /** Label, figure, change, as-of, credit and the method link only (for a strip of gauges on another page). */
  compact?: boolean;
  /** Open "the inputs and the method" from the start (the page does so for the gauge named in the address, /world/gauges#<id>). */
  open?: boolean;
  /** The heading level of the gauge's name (3 on the gauges page, under its h2). */
  level?: 2 | 3 | 4;
}

export function GaugeTile({ g, compact = false, open = false, level = 3 }: GaugeTileProps) {
  const hid = useId();
  const H = `h${level}` as "h2" | "h3" | "h4";
  const monthly = isMonthly(g);
  const has = g.value != null;
  const ch = has ? gaugeChange(g) : null;
  const tone = changeTone(g.change);
  const asOf = gaugeDate(g.asOf, monthly);
  return (
    <article className={"card wd-g" + (compact ? " wd-g-compact" : "") + (has ? "" : " wd-g-blank")} id={compact ? undefined : g.id} aria-labelledby={hid}>
      <div className="wd-g-head">
        <H id={hid} className="wd-g-name">{g.label}<Info g={gaugeTip(g)} /></H>
        {!compact && <span className="wd-pill wd-pill-s wd-t-info" title="How often it is worked out"><i aria-hidden="true" />{g.cadence}</span>}
      </div>
      {!compact && <p className="wd-g-line">{g.line}</p>}
      <div className="wd-g-fig">
        <span className="wd-g-val" aria-label={has ? undefined : "No figure"}>{gaugeValue(g, g.value)}</span>
        {ch && <span className={`wd-g-chg wd-g-${tone}`}><span aria-hidden="true">{ARROW[tone]}</span><span className="sr-only">{TONE_WORD[tone]}: </span>{ch}</span>}
      </div>
      {!has && <p className="wd-g-why"><b>Why it is blank:</b> {g.why || "No figure is stored yet."}</p>}
      {has && g.note && <p className="wd-g-note">{g.note}</p>}
      <p className="wd-g-meta">
        {asOf ? <>As of <b>{asOf}</b>{g.complete === false ? " (the US session is still open; its latest prices are used)" : ""}</> : "No as-of date yet"}
      </p>
      <p className="wd-g-credit">{g.credit}</p>
      {compact ? <Link className="wd-g-link" to={g.methodUrl}>How it is computed</Link>
        : <How g={g} explain={g.explain} asOf={asOf} open={open} />}
    </article>
  );
}

function Rows({ e }: { e: GaugeExplain }) {
  if (!e.rows.length) return null;
  return <dl className="wd-g-rows">{e.rows.map(([k, v], i) => <div key={i}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

function Sources({ g }: { g: GaugeHead }) {
  return (
    <ul className="wd-g-srcs">
      {g.sources.map((s) => (
        <li key={s.id}>{s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer">{s.name}</a> : <b>{s.name}</b>}
          {s.attribution ? <span> {s.attribution}</span> : null}</li>))}
    </ul>
  );
}

function How({ g, explain, asOf, open }: { g: Gauge; explain?: GaugeExplain; asOf: string; open: boolean }) {
  const [shown, setShown] = useState(open);
  return (
    <div className="wd-g-how" id={`${g.id}-how`}>
      <p className="wd-g-how-h">How it is computed</p>
      {explain?.sum ? <p className="wd-g-sum">{explain.sum}</p> : <p className="wd-g-sum wd-g-sum-none">{g.method[0]}</p>}
      {explain?.lines.map((l, i) => <p key={i} className="wd-g-aside">{l}</p>)}
      <details className="wd-g-more" open={open} onToggle={(e) => setShown((e.currentTarget as HTMLDetailsElement).open)}>
        <summary>{explain ? `The inputs of ${asOf || "the latest day"}, the method and the history` : "The method and the sources"}</summary>
        <div className="wd-g-body">
          {explain && <Rows e={explain} />}
          {g.method.map((p, i) => <p key={i} className="wd-g-method">{p}</p>)}
          <p className="wd-g-formula">Formula <code>{g.formula}</code>. A new version is saved beside the old one, never over it.</p>
          <Sources g={g} />
          {shown && g.value != null && <History g={g} />}
        </div>
      </details>
    </div>
  );
}

/** The stored figures (current version) as a thin line, with the day under the pointer, and a picker that works any stored day out again. */
function History({ g }: { g: Gauge }) {
  const [day, setDay] = useState("");
  const q = useGauge(g.id, true, day);
  const monthly = isMonthly(g);
  const pts = useMemo(() => (q.data?.history || []).filter((h) => h.version === g.version), [q.data, g.version]);
  if (q.isLoading) return <div className="skeleton wd-g-skel" />;
  if (q.isError || !q.data) return <p className="wd-g-why">The history could not be loaded. Please try again shortly.</p>;
  const d = q.data.day;
  return (
    <div className="wd-g-hist">
      <p className="wd-g-how-h">History</p>
      {pts.length >= 2 ? <Spark g={g} pts={pts} monthly={monthly} onPick={setDay} /> : <p className="wd-g-aside">One figure stored so far; the line starts with the second.</p>}
      <label className="wd-sel wd-g-pick"><span>Work out a stored day again</span>
        <select value={day || d?.date || ""} onChange={(e) => setDay(e.target.value)}>
          {[...pts].reverse().map((h) => <option key={h.date} value={h.date}>{gaugeDate(h.date, monthly)}: {gaugeValue(g, h.value)}</option>)}
        </select></label>
      {d && day && d.date === day && (d.explain ? <div className="wd-g-day" aria-live="polite">
          <p className="wd-g-sum">{d.explain.sum || d.explain.why}</p>
          <Rows e={d.explain} />
          {d.explain.lines.map((l, i) => <p key={i} className="wd-g-aside">{l}</p>)}
          <p className="wd-g-credit">{d.credit}</p>
        </div> : <p className="wd-g-aside">That day was worked out with an earlier version of the formula; its inputs are kept as stored.</p>)}
    </div>
  );
}

function Spark({ g, pts, monthly, onPick }: { g: Gauge; pts: { date: string; value: number }[]; monthly: boolean; onPick: (d: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState<number | null>(null);
  const W = 300, Hh = 64, pad = 4;
  const vs = pts.map((p) => p.value);
  const lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
  const x = (i: number) => (i / (pts.length - 1)) * W;
  const y = (v: number) => pad + (1 - (v - lo) / span) * (Hh - 2 * pad);
  const path = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join("");
  const zero = lo < 0 && hi > 0 ? y(0) : null;
  const pick = (e: PointerEvent<HTMLDivElement>) => {
    const r = ref.current?.getBoundingClientRect();
    if (!r || !r.width) return;
    setAt(Math.max(0, Math.min(pts.length - 1, Math.round(((e.clientX - r.left) / r.width) * (pts.length - 1)))));
  };
  const cur = at == null ? pts.length - 1 : at;
  const p = pts[cur];
  return (
    <figure className="wd-g-spark">
      <figcaption className="wd-g-spark-cap">
        <b>{gaugeDate(p.date, monthly)}</b>: {gaugeValue(g, p.value)}
        <span> · {pts.length} figures from {gaugeDate(pts[0].date, monthly)}; low {gaugeValue(g, lo)}, high {gaugeValue(g, hi)}</span>
      </figcaption>
      <div ref={ref} className="wd-g-plot" onPointerMove={pick} onPointerLeave={() => setAt(null)} onClick={() => onPick(p.date)}
        role="img" aria-label={`${g.label}: ${pts.length} stored figures, from ${gaugeValue(g, pts[0].value)} on ${gaugeDate(pts[0].date, monthly)} to ${gaugeValue(g, pts[pts.length - 1].value)} on ${gaugeDate(pts[pts.length - 1].date, monthly)}`}>
        <svg viewBox={`0 0 ${W} ${Hh}`} preserveAspectRatio="none" aria-hidden="true">
          {zero != null && <line x1="0" x2={W} y1={zero} y2={zero} className="wd-g-zero" vectorEffect="non-scaling-stroke" />}
          <path d={path} className="wd-g-path" vectorEffect="non-scaling-stroke" />
          {at != null && <line x1={x(cur)} x2={x(cur)} y1="0" y2={Hh} className="wd-g-cross" vectorEffect="non-scaling-stroke" />}
        </svg>
        <i className="wd-g-dot" style={{ left: `${(cur / (pts.length - 1)) * 100}%`, top: `${(y(p.value) / Hh) * 100}%` }} aria-hidden="true" />
      </div>
    </figure>
  );
}
