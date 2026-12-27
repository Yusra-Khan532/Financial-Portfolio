// A chart of the answer (section 3, `chart`), drawn here rather than by the general chart, because it has its own phone drawing (the coordinator,
// 27 Dec 2026): quiet bars with the marked ones (the chart's `marks`, else the latest) in the accent and their values written on them; no value
// axis, one base line; on a narrow answer only the first, marked and last periods are named under it. A gap stays a gap (a quarter not held is
// never a zero); a bar below zero hangs under the base line and, on a loss series, reads "loss of". Every value is in its tooltip and in a list
// a screen reader reads. The source number and the unit sit under it; the chart's note (one-offs inside) under that.
import { useEffect, useRef, useState } from "react";
import { UNIT_CAPTION, chartValue, type Chart } from "../../lib/answerDoc";
import { Cites, Words } from "./Words";

function useWidth(): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement | null>(null);
  const [w, setW] = useState(320);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => { const n = Math.round(el.getBoundingClientRect().width); if (n > 0) setW(n); };
    read();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

/** "Sep 2025" as "Sep 25" where room is short; other labels as written. */
const shortX = (p: string) => p.replace(/^([A-Z][a-z]{2}) (?:19|20)(\d\d)$/, "$1 $2");

export function AnswerBars({ b }: { b: Chart }) {
  const [box, width] = useWidth();
  const [pick, setPick] = useState<number | null>(null);
  const W = Math.max(240, width), narrow = W < 560, n = b.x.length;
  const H = narrow ? 168 : 200, TOP = 24, BOT = 26, plotH = H - TOP - BOT;
  const all = b.series.flatMap((s) => s.values.filter((v): v is number => v != null));
  const lo = Math.min(0, ...all), hi = Math.max(0, ...all), span = hi - lo || 1;
  const y = (v: number) => TOP + ((hi - v) / span) * plotH;
  const band = W / n;
  const last = b.series[0].values.reduce<number>((m, v, i) => (v != null ? i : m), n - 1);
  const marks = new Set(b.marks?.length ? b.marks : [last]);
  const label = (i: number) => (narrow || n > 6 ? shortX(b.x[i]) : b.x[i]);
  // which periods are named under the chart: all where they fit, else the first, the marked and the last, never two that would touch
  const room = Math.max(...b.x.map((_, i) => label(i).length)) * 6.6 + 10;
  const wanted = band >= room && !narrow ? b.x.map((_, i) => i) : [...new Set([0, ...[...marks].sort((a, c) => a - c), n - 1])];
  const named: number[] = [];
  for (const i of wanted) if (!named.length || (i - named[named.length - 1]) * band >= room) named.push(i);
  const multi = b.series.length > 1;
  const cap = [UNIT_CAPTION[b.unit]].filter(Boolean).join(", ");
  const tip = (i: number) => b.series.map((s) => `${multi ? s.name + ", " : ""}${b.x[i]}: ${chartValue(s.values[i], b.unit, s.loss, true)}`).join("; ");
  const bw = Math.min(56, (band * (multi && b.form === "bar" ? 0.8 : 0.62)) / (b.form === "bar" ? b.series.length : 1));
  return <figure className="ans-chart">
    <figcaption className="ans-h">{b.title}</figcaption>
    <div ref={box} className="ans-chart-box">
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={b.title}>
        <line className="ans-base" x1={0} x2={W} y1={y(0)} y2={y(0)} />
        {b.form === "bar" ? b.series.map((s, si) => s.values.map((v, i) => {
          if (v == null) return null;                                       // a quarter not held: a gap, never a zero
          const x = band * i + (band - bw * b.series.length) / 2 + bw * si, top = Math.min(y(v), y(0)), h = Math.max(1, Math.abs(y(v) - y(0)));
          const on = !multi && marks.has(i), neg = v < 0;
          return <g key={`${si}-${i}`} className={"ans-bar" + (on ? " on" : "") + (neg && s.loss ? " lossbar" : "") + (multi ? ` s${si}` : "")}
            onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((p) => (p === i ? null : i))}>
            <title>{tip(i)}</title>
            <rect x={x} y={top} width={bw} height={h} rx={3} />
            {on && (() => { const t = chartValue(v, b.unit, s.loss), half = t.length * 3.9 + 2;     // kept inside the chart's edges
              return <text className="ans-v" x={Math.min(W - half, Math.max(half, x + bw / 2))} y={neg ? top + h + 15 : top - 6} textAnchor="middle">{t}</text>; })()}
          </g>;
        })) : b.series.map((s, si) => {
          const pts = s.values.map((v, i) => (v == null ? null : [band * i + band / 2, y(v)] as const));
          const segs: string[] = [];
          let cur = "";
          pts.forEach((p) => { if (!p) { if (cur) segs.push(cur); cur = ""; } else cur += `${cur ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`; });
          if (cur) segs.push(cur);
          return <g key={si} className={"ans-line s" + si}>{segs.map((d, k) => <path key={k} d={d} />)}
            {pts.map((p, i) => p && <g key={i} onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((q) => (q === i ? null : i))}>
              <title>{tip(i)}</title><circle cx={p[0]} cy={p[1]} r={marks.has(i) ? 4 : 2.5} />
              {si === 0 && marks.has(i) && (() => { const t = chartValue(s.values[i], b.unit, s.loss), half = t.length * 3.9 + 2;
                return <text className="ans-v" x={Math.min(W - half, Math.max(half, p[0]))} y={p[1] - 9} textAnchor="middle">{t}</text>; })()}</g>)}</g>;
        })}
        {named.map((i) => <text key={i} className="ans-x" x={band * i + band / 2} y={H - 8} textAnchor={i === n - 1 && narrow ? "end" : i === 0 && narrow ? "start" : "middle"}
          dx={i === n - 1 && narrow ? band / 2 - 2 : i === 0 && narrow ? -band / 2 + 2 : 0}>{label(i)}</text>)}
      </svg>
    </div>
    <p className="ans-tip" aria-live="polite">{pick != null ? tip(pick) : ""}</p>
    {multi && <ul className="ans-legend">{b.series.map((s, si) => <li key={si}><i className={"s" + si} aria-hidden="true" />{s.name}</li>)}</ul>}
    <ul className="ans-sr">{b.x.map((_, i) => <li key={i}>{tip(i)}</li>)}</ul>
    <p className="ans-cap">{cap}{cap ? " " : ""}<Cites ids={[b.source]} always /></p>
    {b.note && <p className="ans-cap"><Words l={b.note} /></p>}
  </figure>;
}
