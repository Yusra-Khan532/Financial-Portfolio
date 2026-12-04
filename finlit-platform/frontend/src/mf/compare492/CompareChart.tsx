// Task #492: the "Growth of ₹100" chart of the compare page. The lines are the rebased NAV series /api/mf/compare sends (unchanged); this file only draws
// them at the card's real width and a fixed height (320 px on a desktop, 240 on a phone, the room the dialog has when enlarged), with a labelled ₹100 start
// line, one colour AND one dash pattern per scheme, a legend whose buttons highlight one line, and a read-out that follows the pointer or the arrow keys.
import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { buildLines, nearestIndex, type LineSeries } from "../../lib/mf";
import { dateIN, nf } from "../../lib/format";
import { useZoomHeight } from "../../components/ChartZoom";
import { SERIES_STYLE } from "../FundChart";

const rupee = (v: number) => "₹" + nf(v, 1);

/** The scheme's line sample (colour and dash), the same in the scheme cards, the legend, the table and the chart. */
export function Swatch({ i, w = 22 }: { i: number; w?: number }) {
  const s = SERIES_STYLE[i % 4];
  return <svg className="fcx-sw" width={w} height="8" viewBox={`0 0 ${w} 8`} aria-hidden="true"><line x1="1" x2={w - 1} y1="4" y2="4" stroke={s.color} strokeWidth="2.6" strokeDasharray={s.dash || undefined} strokeLinecap="round" /></svg>;
}

export function CompareChart({ series, focus, label }: { series: LineSeries[]; focus: string | null; label: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(760);
  useEffect(() => {
    const el = box.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => { const n = Math.round(el.getBoundingClientRect().width); if (n > 0) setW((o) => (Math.abs(o - n) > 1 ? n : o)); });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const phone = w < 560;
  const [, h] = useZoomHeight<HTMLDivElement>(phone ? 240 : 320, box);
  const g = useMemo(() => buildLines(series, w, h, { l: phone ? 40 : 52, r: 12, t: 12, b: 26 }), [series, w, h, phone]);
  const [cursor, setCursor] = useState<number | null>(null);
  if (!g) return <div className="mf-chart-empty">Not enough NAV history to draw a chart.</div>;

  const xsOf = (i: number) => g.lines[i].xy.map((p) => p[0]);
  const read = cursor == null ? null : series.map((s, i) => { const k = nearestIndex(xsOf(i), cursor); return { s, i, k, t: s.t[k], v: s.v[k] }; });
  const move = (e: PointerEvent<SVGRectElement>) => {
    const r = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
    setCursor(Math.max(g.pad.l, Math.min(w - g.pad.r, ((e.clientX - r.left) / r.width) * w)));
  };
  const key = (e: KeyboardEvent) => {
    if (e.key === "Escape") { setCursor(null); return; }
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    const xs = xsOf(0), cur = cursor == null ? xs[xs.length - 1] : xs[nearestIndex(xs, cursor)];
    const k = nearestIndex(xs, cur) + (e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0);
    setCursor(e.key === "Home" ? xs[0] : e.key === "End" ? xs[xs.length - 1] : xs[Math.max(0, Math.min(xs.length - 1, k))]);
  };
  const xt = phone ? g.xTicks.filter((_, i) => i % 2 === 0) : g.xTicks;
  const first = series[0];
  const summary = `${label}. ` + series.map((s) => `${s.label}: ${rupee(s.v[0])} on ${dateIN(s.t[0])} to ${rupee(s.v[s.v.length - 1])} on ${dateIN(s.t[s.t.length - 1])}`).join("; ") + ".";
  const tipLeft = cursor == null ? 0 : cursor > w * 0.6 ? undefined : cursor + 14;
  const tipRight = cursor == null ? 0 : cursor > w * 0.6 ? w - cursor + 14 : undefined;
  return (
    <div className="fcx-chart" tabIndex={0} role="group" aria-label={`${label}. Use the left and right arrow keys to read values.`} onKeyDown={key} onBlur={() => setCursor(null)} data-focus={focus ?? undefined}>
      <div className="fcx-draw" ref={box}>
      <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={summary}>
        {g.yTicks.map((t) => <g key={t.v}><line x1={g.pad.l} x2={w - g.pad.r} y1={t.at} y2={t.at} className="fcx-grid" />{Math.abs(g.Y(100) - t.at) > 12 && <text x={g.pad.l - 8} y={t.at + 4} textAnchor="end" className="fcx-ax">{nf(t.v, Number.isInteger(t.v) ? 0 : 1)}</text>}</g>)}
        {xt.map((t, i) => <text key={i} x={t.at} y={h - 6} textAnchor={i === 0 ? "start" : i === xt.length - 1 ? "end" : "middle"} className="fcx-ax">{t.label}</text>)}
        {g.lo < 100 && g.hi > 100 && <g className="fcx-base"><line x1={g.pad.l} x2={w - g.pad.r} y1={g.Y(100)} y2={g.Y(100)} /><text x={g.pad.l - 8} y={g.Y(100) + 4} textAnchor="end" className="fcx-ax fcx-base-t">₹100</text></g>}
        {g.lines.map((l, i) => (
          <path key={l.key} d={l.d} fill="none" stroke={SERIES_STYLE[i % 4].color} strokeDasharray={SERIES_STYLE[i % 4].dash || undefined} strokeLinejoin="round" strokeLinecap="round"
            className={"fcx-line" + (focus == null ? "" : focus === l.key ? " fcx-on" : " fcx-off")} data-key={l.key} />))}
        {read && <line x1={cursor!} x2={cursor!} y1={g.pad.t} y2={h - g.pad.b} className="fcx-cur" />}
        {read && read.map((r) => <circle key={r.s.key} cx={g.lines[r.i].xy[r.k][0]} cy={g.lines[r.i].xy[r.k][1]} r="4.2" fill="var(--s1)" stroke={SERIES_STYLE[r.i % 4].color} strokeWidth="2.2" />)}
        <rect x={g.pad.l} y={g.pad.t} width={Math.max(0, w - g.pad.l - g.pad.r)} height={Math.max(0, h - g.pad.t - g.pad.b)} fill="transparent" onPointerMove={move} onPointerDown={move} onPointerLeave={() => setCursor(null)} />
      </svg>
      {read && (
        <div className="fcx-tip" role="presentation" style={{ left: tipLeft, right: tipRight }}>
          <b>{dateIN(read[0].t)}</b>
          {read.map((r) => <span key={r.s.key} className={focus && focus !== r.s.key ? "fcx-off" : ""}><Swatch i={r.i} w={16} /><span className="fcx-tl">{r.s.label}</span><strong>{rupee(r.v)}</strong></span>)}
        </div>)}
      </div>
      <p className="fcx-readout" aria-live="polite">
        {read ? read.map((r) => `${r.s.label} ${rupee(r.v)} on ${dateIN(r.t)}`).join("; ")
          : `${first.t.length} points from ${dateIN(first.t[0])} to ${dateIN(first.t[first.t.length - 1])}. Point at the chart, or focus it and use the arrow keys, to read values.`}
      </p>
    </div>
  );
}
