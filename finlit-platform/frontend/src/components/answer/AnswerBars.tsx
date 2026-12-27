// A chart of the answer (section 3, `chart`), drawn here rather than by the general chart, because it has its own phone drawing (the coordinator,
// 27 Dec 2026). Bars: quiet, with the chart's `marks` (the latest and the same quarter a year earlier; else the latest) in the brand green and
// their values written on them; a bar below zero on a loss series in red, under the base line; no value axis. Lines (2 or 3 series): each named
// at its line's right end (a long name wraps, never cut), a gap where a value is not held. Periods under it: all where they fit, else the first,
// the marked and the last, the last one right-aligned; none ever cut by the edge. Every value is in its tooltip and in a list a screen reader
// reads; the source number and unit under it, then the chart's note.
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

const CH = 7.6;                                                        // a character of 14 px text, for room (labels are measured generously)
const CHB = 8.6;                                                       // a character of the series' names (14 px, semibold)
/** "Sep 2025" as "Sep 25" where room is short; other labels as written. */
const shortX = (p: string) => p.replace(/^([A-Z][a-z]{2}) (?:19|20)(\d\d)$/, "$1 $2");
/** A name in at most two lines that fit `room` px (a long name wraps at a space, never cut). */
function wrap(name: string, room: number): string[] {
  if (name.length * CHB <= room || !name.includes(" ")) return [name];
  const words = name.split(" ");
  let best = [name];
  for (let i = 1; i < words.length; i++) {
    const a = words.slice(0, i).join(" "), b = words.slice(i).join(" ");
    if (Math.max(a.length, b.length) < Math.max(...best.map((x) => x.length))) best = [a, b];
  }
  return best;
}

export function AnswerBars({ b }: { b: Chart }) {
  const [box, width] = useWidth();
  const [pick, setPick] = useState<number | null>(null);
  const W = Math.max(240, width), narrow = W < 560, n = b.x.length, line = b.form === "line";
  const multi = b.series.length > 1;
  // a line chart keeps a gutter at the right for its series' names
  const names = line ? b.series.map((s) => wrap(s.name, Math.min(W * 0.4 - 30, 150))) : [];
  const gutter = line ? Math.min(W * 0.42, Math.max(...names.flat().map((t) => t.length)) * CHB + 30) : 0;
  const PW = W - gutter;
  const H = narrow ? 172 : 204, TOP = line ? 12 : 22, BOT = 28, plotH = H - TOP - BOT;
  const all = b.series.flatMap((s) => s.values.filter((v): v is number => v != null));
  let lo = Math.min(...all), hi = Math.max(...all);
  if (!line) { lo = Math.min(0, lo); hi = Math.max(0, hi); } else { const pad = (hi - lo) * 0.12 || Math.abs(hi) * 0.1 || 1; lo -= pad; hi += pad; }
  const span = hi - lo || 1;
  const y = (v: number) => TOP + ((hi - v) / span) * plotH;
  const band = PW / n, cx = (i: number) => band * i + band / 2;
  const last = b.series[0].values.reduce<number>((m, v, i) => (v != null ? i : m), n - 1);
  const marks = new Set(line ? [] : b.marks?.length ? b.marks : [last]);
  const label = (i: number) => (narrow || n > 6 ? shortX(b.x[i]) : b.x[i]);
  const room = Math.max(...b.x.map((_, i) => label(i).length)) * CH + 12;
  const wanted = band >= room ? b.x.map((_, i) => i) : [...new Set([0, ...[...marks].sort((a, c) => a - c), n - 1])];
  const named: number[] = [];
  for (const i of wanted) { if (named.length && (i - named[named.length - 1]) * band < room) { if (i === n - 1) named[named.length - 1] = i; continue; } named.push(i); }
  const xAnchor = (i: number) => { const half = (label(i).length * CH) / 2; return cx(i) + half > PW ? ["end", PW] as const : cx(i) - half < 0 ? ["start", 0] as const : ["middle", cx(i)] as const; };
  const tip = (i: number) => b.series.map((s) => `${multi ? s.name + ", " : ""}${b.x[i]}: ${chartValue(s.values[i], b.unit, s.loss, true)}`).join("; ");
  const valueAt = (t: string, x: number) => { const half = (t.length * CH) / 2 + 1; return Math.min(PW - half, Math.max(half, x)); };
  const bw = Math.min(56, band * 0.62);
  // where each line's name sits: at its last value, pushed apart so two names never touch
  const ends = line ? b.series.map((s, si) => {
    const li = s.values.reduce<number>((m, v, i) => (v != null ? i : m), -1);
    return { si, y: li >= 0 ? y(s.values[li] as number) : TOP, lines: names[si] };
  }).sort((a, c) => a.y - c.y) : [];
  for (let k = 1; k < ends.length; k++) { const need = ends[k - 1].lines.length * 16 + 2; if (ends[k].y - ends[k - 1].y < need) ends[k].y = ends[k - 1].y + need; }
  const overflow = ends.length ? ends[ends.length - 1].y + ends[ends.length - 1].lines.length * 16 - (H - BOT) : 0;
  if (overflow > 0) ends.forEach((e) => { e.y -= overflow; });
  return <figure className="ans-chart">
    <figcaption className="ans-h">{b.title}</figcaption>
    <div ref={box} className="ans-chart-box">
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={b.title}>
        {(!line || (lo < 0 && hi > 0)) && <line className="ans-base" x1={0} x2={PW} y1={y(0)} y2={y(0)} />}
        {!line ? b.series[0].values.map((v, i) => {
          if (v == null) return null;                                       // a quarter not held: a gap, never a zero
          const s = b.series[0], x = cx(i) - bw / 2, top = Math.min(y(v), y(0)), h = Math.max(1, Math.abs(y(v) - y(0)));
          const on = marks.has(i), neg = v < 0, t = chartValue(v, b.unit, s.loss);
          return <g key={i} className={"ans-bar" + (on ? " on" : "") + (neg && s.loss ? " lossbar" : "")}
            onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((p) => (p === i ? null : i))}>
            <title>{tip(i)}</title>
            <rect x={x} y={top} width={bw} height={h} rx={3} />
            {on && <text className="ans-v" x={valueAt(t, cx(i))} y={neg ? y(0) - 7 : top - 7} textAnchor="middle">{t}</text>}{/* a loss's value above the base line, clear of the periods */}
          </g>;
        }) : b.series.map((s, si) => {
          const pts = s.values.map((v, i) => (v == null ? null : [cx(i), y(v)] as const));
          const segs: string[] = [];
          let cur = "";
          pts.forEach((p) => { if (!p) { if (cur) segs.push(cur); cur = ""; } else cur += `${cur ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`; });
          if (cur) segs.push(cur);
          return <g key={si} className={"ans-line s" + si}>{segs.map((d, k) => <path key={k} d={d} />)}
            {pts.map((p, i) => p && <g key={i} onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((q) => (q === i ? null : i))}>
              <title>{tip(i)}</title><circle cx={p[0]} cy={p[1]} r={i === n - 1 ? 3.5 : 2.5} /></g>)}</g>;
        })}
        {ends.map((e) => <g key={e.si} className={"ans-line s" + e.si}><path d={`M${PW + 6},${e.y}H${PW + 20}`} />{/* the line's own stroke, as its key */}
          <text className="ans-end" x={PW + 25} y={e.y + 5}>{e.lines.map((t, k) => <tspan key={k} x={PW + 25} dy={k ? 16 : 0}>{t}</tspan>)}</text></g>)}
        {named.map((i) => { const [anchor, x] = xAnchor(i); return <text key={i} className="ans-x" x={x} y={H - 8} textAnchor={anchor}>{label(i)}</text>; })}
      </svg>
    </div>
    <p className="ans-tip" aria-live="polite">{pick != null ? tip(pick) : ""}</p>
    <ul className="ans-sr">{b.x.map((_, i) => <li key={i}>{tip(i)}</li>)}</ul>
    <p className="ans-cap">{UNIT_CAPTION[b.unit]}{UNIT_CAPTION[b.unit] ? " " : ""}<Cites ids={[b.source]} always /></p>
    {b.note && <p className="ans-cap"><Words l={b.note} /></p>}
  </figure>;
}
