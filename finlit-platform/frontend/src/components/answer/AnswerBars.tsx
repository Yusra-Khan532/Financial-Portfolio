// A chart of the answer (section 3, `chart`), drawn here rather than by the general chart, because it has its own phone drawing (the coordinator,
// 27 Dec 2026). Bars: quiet, with the chart's `marks` (the latest and the same quarter a year earlier; else the latest) in the brand green and
// their values written on them; a bar below zero on a loss series in red, under the base line; no value axis. Lines (2 or 3 series): each named
// at its line's right end (a long name wraps, never cut), a gap where a value is not held. Periods under it: all where they fit, else the first,
// the marked and the last, the last one right-aligned; none ever cut by the edge. Every value is in its tooltip and in a list a screen reader
// reads; the source number and unit under it, then the chart's note.
// A chart of companies (or any names, not periods): every bar named and valued, the highlight on the one the answer's first line names (none if
// it names none); where the names don't fit under their bars (a phone), the bars lie on their side, each name, value and bar on its own line.
import { useEffect, useRef, useState } from "react";
import { UNIT_CAPTION, chartValue, lineText, periodLabel, type Chart } from "../../lib/answerDoc";
import { ChartZoom } from "../ChartZoom";
import { Cites, Words, nb, useDoc } from "./Words";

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
/** "Sep 2025" as "Sep 25" and "28 Aug 2026" as "28 Aug" where room is short (the tooltip keeps the whole date); other labels as written. */
const shortX = (p: string) => p.replace(/^([A-Z][a-z]{2}) (?:19|20)(\d\d)$/, "$1 $2").replace(/^(\d{1,2} [A-Z][a-z]{2}) (?:19|20)\d\d$/, "$1");   // "Sep 25"; a day, "28 Aug"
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
  const doc = useDoc();
  const [box, width] = useWidth();
  const [pick, setPick] = useState<number | null>(null);
  const W = Math.max(240, width), narrow = W < 560, n = b.x.length, line = b.form === "line";
  const multi = b.series.length > 1;
  // a line chart: each line's first value at its left end; its last value at its right end, with its name there on a wide answer (on a phone
  // the names stand in a legend under the chart, so both values keep their room); long names wrap, never cut
  const firstOf = (v: (number | null)[]) => v.findIndex((x) => x != null), lastOf = (v: (number | null)[]) => v.reduce<number>((m, x, i) => (x != null ? i : m), -1);
  const vText = (si: number, i: number) => (i < 0 ? "" : chartValue(b.series[si].values[i], b.unit, b.series[si].loss));
  const startT = line ? b.series.map((s, si) => vText(si, firstOf(s.values))) : [];
  const endT = line ? b.series.map((s, si) => vText(si, lastOf(s.values))) : [];
  const named2 = line && !narrow;
  const names = line ? b.series.map((s) => (named2 ? wrap(s.name, Math.min(W * 0.34, 190)) : [])) : [];
  // a narrow line chart: its first and last values stand above the plot, so the line has the full width (the coordinator, 27 Dec 2026)
  const above = line && narrow;
  const LG = line && !above ? Math.max(...startT.map((t) => t.length)) * CHB + 10 : 0;
  const endW = line ? Math.max(...b.series.map((_, si) => Math.max(endT[si].length * CHB, ...names[si].map((t) => t.length * CHB)))) + 26 : 0;
  const gutter = line && !above ? Math.min(W * (named2 ? 0.46 : 0.3), endW) : line ? 6 : 0;
  const PW = W - gutter;
  // a marked bar below zero has its value under it, so the plot leaves a line of room above the periods
  const lowMark = !line && b.series.some((s) => s.values.some((v) => v != null && v < 0));
  const H = narrow ? 172 : 204, TOP = line ? 12 : 22, BOT = lowMark ? 46 : 28, plotH = H - TOP - BOT;
  // stacked bars (the contract's `stacked`): one bar a period, its series standing on each other, the first at the base
  const stack = !line && !!b.stacked && b.series.length > 1;
  const sums = stack ? b.x.map((_, i) => b.series.reduce((t, s) => t + Math.max(0, s.values[i] ?? 0), 0)) : [];
  const all = stack ? [...sums, 0] : b.series.flatMap((s) => s.values.filter((v): v is number => v != null));
  let lo = Math.min(...all), hi = Math.max(...all);
  if (!line) { lo = Math.min(0, lo); hi = Math.max(0, hi); } else { const pad = (hi - lo) * 0.12 || Math.abs(hi) * 0.1 || 1; lo -= pad; hi += pad; }
  const span = hi - lo || 1;
  const y = (v: number) => TOP + ((hi - v) / span) * plotH;
  // each point at its true place on the time axis when the document gives it (`at`, years from the first: FY19 six years before FY25);
  // else evenly spaced
  const slot = (PW - LG) / n, at = b.at && b.at.length === n && b.at[n - 1] > b.at[0] ? b.at : null;
  const cx = (i: number) => (at ? LG + slot / 2 + ((at[i] - at[0]) / (at[n - 1] - at[0])) * (PW - LG - slot) : LG + slot * i + slot / 2);
  const band = at ? Math.min(slot, ...b.x.slice(1).map((_, i) => cx(i + 1) - cx(i))) : slot;
  const dense = n > 24 || band < 8;
  const last = b.series[0].values.reduce<number>((m, v, i) => (v != null ? i : m), n - 1);
  // names, not periods: the bar the verdict names first is the one marked
  const cat = !line && !stack && !b.x.every(periodLabel);
  const said = cat ? lineText(doc.blocks[0]?.kind === "verdict" ? doc.blocks[0].text : undefined, doc.cells) : "";
  // (a name named whole: "8%" is not named by "8.8%", nor "Beta" by "Betamax")
  const at0 = (x: string) => { const m = new RegExp(`(?<![\\w.,])${x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\w])`).exec(said); return m ? m.index : -1; };
  const firstNamed = cat ? b.x.map((x, i) => [at0(x), i] as const).filter(([at]) => at >= 0).sort((a, c) => a[0] - c[0])[0]?.[1] : undefined;
  // the marked bars: the chart's own marks; for a "how it changed" answer, which sets the first year against the latest, the first and the last
  const marks = new Set(line ? [] : b.marks?.length ? b.marks : cat ? (firstNamed != null ? [firstNamed] : []) : stack ? [0, last]
    : doc.type === "change" ? [b.series[0].values.findIndex((v) => v != null), last] : [last]);
  // the ends of a time axis keep their year ("24 Dec 2021" … "Dec 2026"); the marks between may be short ("Sep 25")
  const label = (i: number) => (i === 0 || i === n - 1 ? b.x[i] : narrow || n > 6 ? shortX(b.x[i]) : b.x[i]);
  const room = Math.max(...b.x.map((_, i) => label(i).length)) * CH + 12;
  // a long line on a wide answer: a mark every year, or every two or three, where they fit (a monthly line: a whole number of years apart)
  const monthly = line && n > 24 && b.x.every((p) => /^[A-Z][a-z]{2} (?:19|20)\d\d$/.test(p));
  const every = monthly && !narrow ? [12, 24, 36, 60].find((k) => k * band >= room) : undefined;
  const wanted = band >= room ? b.x.map((_, i) => i) : every ? [...b.x.map((_, i) => i).filter((i) => i % every === 0), n - 1]
    : [...new Set([0, ...[...marks].sort((a, c) => a - c), n - 1])];
  // names that don't fit under their bars, or values wider than their slot: the bars lie on their side
  // a chart of names with values either side of zero: a gain carries its "+" as a fall its "−" (calc-prepay-or-invest)
  const both = cat && b.series.some((s) => s.values.some((v) => v != null && v < 0)) && b.series.some((s) => s.values.some((v) => v != null && v > 0));
  const cv = (v: number | null) => (both && v != null && v > 0 ? "+" : "") + chartValue(v, b.unit, b.series[0].loss);
  // two or three series of bars side by side (not stacked): grouped, each series its own tone and named (the coordinator, 27 Dec 2026)
  const group = !line && !stack && b.series.length > 1, k = group ? b.series.length : 1;
  const lying = cat && (band < room || b.series.some((s) => s.values.some((v) => cv(v).length * CHB > band / k - 4)));
  const named: number[] = [];
  for (const i of wanted) { if (named.length && cx(i) - cx(named[named.length - 1]) < room) { if (i === n - 1) named[named.length - 1] = i; continue; } named.push(i); }
  // (a few pixels to spare: a label's width is estimated, and the end ones are the longest, "Sep 2025")
  const xAnchor = (i: number) => { const half = (label(i).length * CH) / 2 + 4; return cx(i) + half > PW ? ["end", PW] as const : cx(i) - half < LG ? ["start", LG] as const : ["middle", cx(i)] as const; };
  const tip = (i: number) => b.series.map((s) => `${multi ? s.name + ", " : ""}${b.x[i]}: ${chartValue(s.values[i], b.unit, s.loss, true)}`).join("; ");
  const valueAt = (t: string, x: number) => { const half = (t.length * CH) / 2 + 1; return Math.min(PW - half, Math.max(LG + half, x)); };
  const bw = Math.min(56, band * 0.62);
  // where each line's name sits: at its last value, pushed apart so two names never touch
  const place = (at: (si: number) => number, lines: (si: number) => string[]) => {
    const list = line ? b.series.map((s, si) => { const i = at(si); return { si, y: i >= 0 ? y(s.values[i] as number) : TOP, lines: lines(si) }; }).sort((a, c) => a.y - c.y) : [];
    for (let k = 1; k < list.length; k++) { const need = list[k - 1].lines.length * 16 + 2; if (list[k].y - list[k - 1].y < need) list[k].y = list[k - 1].y + need; }
    const over = list.length ? list[list.length - 1].y + (list[list.length - 1].lines.length - 1) * 16 + 6 - (H - BOT) : 0;
    if (over > 0) list.forEach((e) => { e.y -= over; });
    const under = list.length ? TOP + 4 - list[0].y : 0;
    if (under > 0) list.forEach((e) => { e.y += under; });
    return list;
  };
  const ends = place((si) => lastOf(b.series[si].values), (si) => [endT[si], ...names[si]]);
  const startsAll = place((si) => firstOf(b.series[si].values), (si) => [startT[si]]);
  // equal first values ("100" for every line indexed to a hundred) are written once
  const starts = startsAll.filter((e, k) => !startsAll.slice(0, k).some((o) => o.lines[0] === e.lines[0] && Math.abs(o.y - e.y) < 24));
  // a line's lowest point, when it is below zero, is written beside it
  const lows = line ? b.series.flatMap((s, si) => { const vs = s.values.map((v, i) => [v, i] as const).filter((x): x is readonly [number, number] => x[0] != null);
    const m = vs.reduce((a, c) => (c[0] < a[0] ? c : a), vs[0]); return m && m[0] < 0 && m[1] !== lastOf(s.values) && m[1] !== firstOf(s.values) ? [{ si, i: m[1], v: m[0] }] : []; }) : [];
  const endY = (si: number) => { const i = lastOf(b.series[si].values); return i >= 0 ? y(b.series[si].values[i] as number) : TOP; };
  return <figure className="ans-chart">
    <figcaption className="ans-h">{nb(b.title)}{UNIT_CAPTION[b.unit] && <span className="ans-unit"> · <span className="nobr">{UNIT_CAPTION[b.unit]}</span></span>}<Cites ids={b.sources?.length ? b.sources : [b.source]} always /></figcaption>
    {above && <div className="ans-ends" aria-hidden="true">{([["first", startT], ["last", endT]] as const).map(([k, vals]) =>
      <ul key={k} className={"ans-ends-" + k}>{vals.map((t, si) => t && <li key={si}>{multi && <svg width="16" height="8" className={"ans-line s" + si}><path d="M1,4H15" /></svg>}{t}</li>)}</ul>)}</div>}
    <ChartZoom label={b.title}><div ref={box} className="ans-chart-box">
      {lying && group ? (() => {
        // grouped, lying on their side: each name, then one line a series with its name, figure and bar (named at the bar, never by colour alone)
        const vs = b.series.flatMap((s) => s.values);
        const neg = Math.max(0, ...vs.map((v) => -(v ?? 0))), pos = Math.max(0, ...vs.map((v) => v ?? 0)), tot = neg + pos || 1, zero = (neg / tot) * 100;
        return <ul className="ans-hbars ans-hbars-g" aria-label={b.title}>{b.x.map((x, i) => <li key={i} className="ans-hbg" title={tip(i)}>
          <span className="ans-hbg-name">{x}</span>
          <ul>{b.series.map((s, si) => { const v = s.values[i];
            return <li key={si} className={"ans-hb s" + si}>
              <span className="ans-hb-name">{s.name}</span>
              <span className="ans-hb-v">{v == null ? "not held" : cv(v)}</span>
              <span className={"ans-hb-track" + (neg > 0 && pos > 0 ? " two" : "")} aria-hidden="true" style={{ ["--z" as string]: `${zero}%` }}>{v != null && <i className={v < 0 ? "neg" : undefined}
                style={v < 0 ? { right: `${100 - zero}%`, width: `max(3px, ${(-v / tot) * 100}%)` } : { left: `${zero}%`, width: `max(3px, ${(v / tot) * 100}%)` }} />}</span>
            </li>; })}</ul></li>)}</ul>; })() :
      lying ? (() => { const vs = b.series[0].values;
        // from a zero line: its place is the share of the track the falls take (at the left edge when nothing falls, at the right when all do)
        const neg = Math.max(0, ...vs.map((v) => -(v ?? 0))), pos = Math.max(0, ...vs.map((v) => v ?? 0)), tot = neg + pos || 1, zero = (neg / tot) * 100;
        return <ul className="ans-hbars" aria-label={b.title}>{b.x.map((x, i) => { const v = vs[i];
          return <li key={i} className={"ans-hb" + (marks.has(i) ? " on" : "") + (v != null && v < 0 && b.series[0].loss ? " lossbar" : "")} title={tip(i)}>
            <span className="ans-hb-name">{x}</span>
            <span className="ans-hb-v">{v == null ? "not held" : cv(v)}</span>
            <span className={"ans-hb-track" + (neg > 0 && pos > 0 ? " two" : "")} aria-hidden="true" style={{ ["--z" as string]: `${zero}%` }}>{v != null && <i className={v < 0 ? "neg" : undefined}
              style={v < 0 ? { right: `${100 - zero}%`, width: `max(3px, ${(-v / tot) * 100}%)` } : { left: `${zero}%`, width: `max(3px, ${(v / tot) * 100}%)` }} />}</span>
          </li>; })}</ul>; })() :
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={b.title}>
        {(!line || (lo < 0 && hi > 0)) && <line className="ans-base" x1={LG} x2={PW} y1={y(0)} y2={y(0)} />}
        {stack ? b.x.map((_, i) => {
          let base = 0;
          const t = chartValue(sums[i], b.unit), x = cx(i) - bw / 2;
          return <g key={i} className="ans-stack" onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((p) => (p === i ? null : i))}>
            <title>{tip(i)}</title>
            {b.series.map((s, si) => { const v = Math.max(0, s.values[i] ?? 0), top = y(base + v), h = y(base) - top; base += v;
              return <g key={si} className={"ans-bar s" + si}><rect x={x} y={top} width={bw} height={Math.max(0, h)} /></g>; })}
            {marks.has(i) && <text className="ans-v" x={i === 0 ? Math.max(LG, x) : i === n - 1 ? Math.min(PW, x + bw) : cx(i)} y={Math.max(13, y(sums[i]) - 7)}
              textAnchor={i === 0 && t.length * CHB > band - 4 ? "start" : i === n - 1 && t.length * CHB > band - 4 ? "end" : "middle"}>{t}</text>}
          </g>;
        }) : group ? b.x.map((_, i) => {
          // side by side in each slot, a tone a series; every bar its figure where there are six bars or fewer
          const gw = Math.min(band * 0.8, 44 * k), sw = gw / k, label = n * k <= 6;
          return <g key={i} onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((p) => (p === i ? null : i))}><title>{tip(i)}</title>
            {b.series.map((s, si) => { const v = s.values[i]; if (v == null) return null;
              const x = cx(i) - gw / 2 + si * sw + 1, top = Math.min(y(v), y(0)), h = Math.max(1, Math.abs(y(v) - y(0))), t = cv(v);
              return <g key={si} className={"ans-bar s" + si + (v < 0 && s.loss ? " lossbar" : "")}><rect x={x} y={top} width={Math.max(2, sw - 2)} height={h} rx={2} />
                {label && <text className="ans-v" x={valueAt(t, x + (sw - 2) / 2)} y={v < 0 ? y(v) + 15 : Math.max(13, top - 6)} textAnchor="middle">{t}</text>}</g>; })}</g>;
        }) : !line ? b.series[0].values.map((v, i) => {
          if (v == null) return null;                                       // a quarter not held: a gap, never a zero
          const s = b.series[0], x = cx(i) - bw / 2, top = Math.min(y(v), y(0)), h = Math.max(1, Math.abs(y(v) - y(0)));
          const on = marks.has(i), neg = v < 0, t = cv(v);
          return <g key={i} className={"ans-bar" + (on ? " on" : "") + (neg && s.loss ? " lossbar" : "")}
            onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((p) => (p === i ? null : i))}>
            <title>{tip(i)}</title>
            <rect x={x} y={top} width={bw} height={h} rx={3} />
            {(on || cat || n <= 5) && (() => {                    // five bars or fewer: every bar carries its figure
              // a value wider than its slot may stand centred, from its bar's left edge or to its right edge; a value that reaches over a neighbour's
              // bar is lifted above that bar's top, never drawn into it; of the three, the one nearest its own bar; a loss's value stands under its
              // own red bar, above the periods; the outer edges first for the first and last bars
              const w = t.length * CHB, wide = w > band - 4, base = neg ? y(v) + 15 : top - 7;
              const tries = (wide ? (i === 0 ? ["start", "middle"] : i === n - 1 ? ["end", "middle"] : ["middle", "start", "end"]) : ["middle"]) as ("start" | "middle" | "end")[];
              const at = tries.map((anchor) => {
                const tx = anchor === "start" ? Math.max(LG, x) : anchor === "end" ? Math.min(PW, x + bw) : valueAt(t, cx(i));
                const l = anchor === "start" ? tx : anchor === "end" ? tx - w : tx - w / 2, rgt = l + w;
                const over = b.series[0].values.flatMap((u, j) => { if (j === i || u == null || (neg && u >= 0)) return []; const bx = cx(j) - bw / 2;
                  return bx < rgt && bx + bw > l ? [neg ? y(u) : Math.min(y(u), y(0))] : []; });
                // a loss's value under its own bar, below any neighbour loss it reaches; a profit's above, over any neighbour it reaches
                return { anchor, tx, ty: neg ? Math.max(base, ...over.map((o) => o + 15)) : Math.min(base, ...over.map((o) => o - 7)), fits: l >= LG - 1 && rgt <= PW + 1 };
              });
              const best = at.filter((c) => c.fits).sort((c, d) => (neg ? c.ty - d.ty : d.ty - c.ty))[0] ?? at[0];
              return <text className="ans-v" x={best.tx} y={Math.max(13, best.ty)} textAnchor={best.anchor}>{t}</text>; })()}
          </g>;
        }) : b.series.map((s, si) => {
          const pts = s.values.map((v, i) => (v == null ? null : [cx(i), y(v)] as const));
          const segs: string[] = [];
          let cur = "";
          pts.forEach((p) => { if (!p) { if (cur) segs.push(cur); cur = ""; } else cur += `${cur ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`; });
          if (cur) segs.push(cur);
          return <g key={si} className={"ans-line s" + si}>{segs.map((d, k) => <path key={k} d={d} />)}
            {pts.map((p, i) => p && <g key={i} onMouseEnter={() => setPick(i)} onMouseLeave={() => setPick(null)} onClick={() => setPick((q) => (q === i ? null : i))}>
              <title>{tip(i)}</title>{/* more than 24 points, or closer than 8 px: a dot only at the end; the rest are hover targets alone */}
              <circle cx={p[0]} cy={p[1]} r={i === n - 1 ? 3.5 : dense ? Math.max(1.5, band / 2) : 2.5} className={dense && i !== n - 1 ? "ans-hit" : undefined} /></g>)}</g>;
        })}
        {!above && ends.map((e) => <g key={"e" + e.si}>
          {Math.abs(e.y - endY(e.si)) > 3 && <path className="ans-leader" d={`M${PW + 1},${endY(e.si)}L${PW + 6},${e.y}`} />}{/* a thin leader when the label had to move */}
          <text className="ans-end" x={PW + 8} y={e.y + 5}>{e.lines.map((t, k) => <tspan key={k} x={k === 1 && e.lines.length === 2 && (endT[e.si].length + t.length) * CHB + 14 < gutter ? undefined : PW + 8}
            dx={k === 1 && e.lines.length === 2 && (endT[e.si].length + t.length) * CHB + 14 < gutter ? 6 : undefined}
            dy={k && !(k === 1 && e.lines.length === 2 && (endT[e.si].length + t.length) * CHB + 14 < gutter) ? 16 : 0} className={k ? "nm" : "val"}>{t}</tspan>)}</text></g>)}
        {lows.map((l) => { const t = chartValue(l.v, b.unit, b.series[l.si].loss); return <text key={"l" + l.si} className="ans-end val" x={valueAt(t, cx(l.i))} y={y(l.v) + 18} textAnchor="middle">{t}</text>; })}
        {!above && starts.map((e) => <text key={"s" + e.si} className="ans-end val" x={LG - 6} y={e.y + 5} textAnchor="end">{e.lines[0]}</text>)}
        {named.map((i) => { const [anchor, x] = xAnchor(i); return <text key={i} className="ans-x" x={x} y={H - 8} textAnchor={anchor}>{label(i)}</text>; })}
      </svg>}
    </div></ChartZoom>
    <p className="ans-tip" aria-live="polite">{pick != null ? tip(pick) : ""}</p>
    {(stack || (group && !lying)) && <ul className="ans-legend">{b.series.map((s, si) => <li key={si}><svg width="14" height="10" aria-hidden="true" className={"ans-bar s" + si}><rect x="1" y="1" width="12" height="8" rx="2" /></svg>{s.name}</li>)}</ul>}
    {line && !named2 && b.series.length > 1 && <ul className="ans-legend">{b.series.map((s, si) => <li key={si}><svg width="22" height="10" aria-hidden="true" className={"ans-line s" + si}><path d="M1,5H21" /></svg>{s.name}</li>)}</ul>}
    <ul className="ans-sr">{b.x.map((_, i) => <li key={i}>{tip(i)}</li>)}</ul>
    
    {b.note && <p className="ans-cap"><Words l={b.note} /></p>}
  </figure>;
}
