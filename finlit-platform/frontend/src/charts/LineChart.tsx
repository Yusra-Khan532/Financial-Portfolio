import { useId, useState, useRef, useLayoutEffect } from "react";
import { labelEvery, niceTicks } from "../lib/chartAxis";
import { ChartZoom } from "../components/ChartZoom";

export type LSeries = { key: string; label: string; /** the words beside the line's end; its first word when not given */ short?: string; color: string; values: (number | null)[] };

/** Multi-line chart (25 Dec 2026: straight lines between the years; the smoothed curve rose and dipped between two years, showing values that never were) with grid, end labels, optional area and average line, and a hover read-out.
 *  Plain React SVG on a fixed viewBox that scales with its container. */
/** `avgColor` (developer file 45): the average line's colour; the company report draws it grey (a comparison), other pages keep the palette's second colour. */
export function LineChart({ periods, series, fmt, height = 260, area = false, avg, avgLabel = "Average", domain, avgColor = "var(--c2)", avgAt = "end", minStep = 0 }: {
  periods: string[]; series: LSeries[]; fmt: (v: number) => string; height?: number; area?: boolean; avg?: number | null; avgLabel?: string; domain?: [number, number]; avgColor?: string; /** task #725 (change 9): "start" puts the average label at the left end of its line */ avgAt?: "start" | "end"; /** the smallest step between two axis labels (1 for a scale shown without decimals, so no label repeats) */ minStep?: number;
}) {
  const id = useId().replace(/:/g, "");
  const [hover, setHover] = useState<number | null>(null);
  // 25 Dec 2026: drawn at the width it has (it was drawn 720 wide and scaled, so its 12 px labels read 9 px in a half card and it was cut off on a phone)
  const box = useRef<HTMLDivElement>(null), [cw, setCw] = useState(0);
  useLayoutEffect(() => {
    const el = box.current; if (!el) return;
    const upd = () => { const x = Math.round(el.clientWidth); if (x > 0) setCw((o) => (Math.abs(o - x) > 1 ? x : o)); };
    upd(); const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(upd) : null; ro?.observe(el);
    return () => ro?.disconnect();
  }, []);
  const W = cw || 720, H = W < 480 ? Math.min(height, 240) : W > 900 ? Math.round(height * Math.min(1.7, W / 800)) : height, pl = 44, pr = series.length > 1 ? Math.max(92, Math.min(132, 26 + 7 * Math.max(...series.map((s) => (s.short ?? s.label.split(" ")[0]).length + 6)))) : 28, pt = 18, pb = 30, n = periods.length;
  const all = series.flatMap((s) => s.values).filter((v): v is number => v != null);
  const none = n < 2 || !all.length; if (none) all.push(0, 1);
  let lo = domain ? domain[0] : Math.min(...all), hi = domain ? domain[1] : Math.max(...all);
  if (avg != null) { lo = Math.min(lo, avg); hi = Math.max(hi, avg); }
  if (!domain) { const padv = (hi - lo || 1) * 0.15; const t = niceTicks(Math.min(...all) >= 0 ? Math.max(0, lo - padv) : lo - padv, Math.max(hi + padv, lo + minStep * 3), 4); lo = t[0]; hi = t[t.length - 1]; }
  const every = labelEvery(n, W - pl - pr, Math.max(...periods.map((p) => p.length), 1));
  const marks = domain ? [0, 1, 2, 3, 4].map((k) => domain[0] + ((domain[1] - domain[0]) * k) / 4) : niceTicks(lo, hi, 4).filter((v) => v >= lo - 1e-9 && v <= hi + 1e-9), X = (i: number) => pl + (i * (W - pl - pr)) / (n - 1), Y = (v: number) => pt + (1 - (v - lo) / (hi - lo || 1)) * (H - pt - pb);
  const path = (vals: (number | null)[]) => {
    const pts = vals.map((v, i) => (v == null ? null : ([X(i), Y(v)] as const)));
    let d = "", prev: readonly [number, number] | null = null;
    pts.forEach((p) => {
      if (!p) { prev = null; return; }
      if (!prev) d += `M${p[0]},${p[1]}`;
      else d += `L${p[0]},${p[1]}`;
      prev = p;
    });
    return d;
  };
  /** The shaded part: one shape under each unbroken run, so a year without a figure leaves a gap and nothing is drawn under it. */
  const under = (vals: (number | null)[]) => { const base = Y(Math.max(lo, Math.min(hi, 0))); let d = "", run: number[] = []; const close = () => { if (run.length > 1) d += `M${X(run[0])},${base}` + run.map((i) => `L${X(i)},${Y(vals[i] as number)}`).join("") + `L${X(run[run.length - 1])},${base}Z`; run = []; }; vals.forEach((v, i) => { if (v == null) close(); else run.push(i); }); close(); return d; };
  const ends = series.map((s) => { const li = s.values.map((v) => v != null).lastIndexOf(true); return { s, y: li < 0 ? 0 : Y(s.values[li] as number), v: li < 0 ? null : (s.values[li] as number) }; }).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 15) ends[i].y = ends[i - 1].y + 15;
  /** Where the average's label is clear of the line: the left or the right end of the dashed line, above or below it. */
  const avgSpot = (() => {
    if (avg == null) return null;
    const y0 = Y(avg), wide = 104, near = (x1: number, x2: number, y1: number, y2: number) => { let d = 999; for (const s of series) for (let i = 1; i < n; i++) { const a = s.values[i - 1], b = s.values[i]; if (a == null || b == null) continue; for (let k = 0; k <= 12; k++) { const x = X(i - 1) + ((X(i) - X(i - 1)) * k) / 12, y = Y(a) + ((Y(b) - Y(a)) * k) / 12; if (x >= x1 - 6 && x <= x2 + 6) d = Math.min(d, y < y1 ? y1 - y : y > y2 ? y - y2 : 0); } } return d; };
    const spots = [["start", -6], ["end", -6], ["start", 16], ["end", 16]].map(([at, dy]) => { const x1 = at === "start" ? pl + 6 : W - pr - wide, top = y0 + (dy as number) - 11; return { at: at as "start" | "end", dy: dy as number, d: near(x1, x1 + wide, top, top + 14) + (at === avgAt ? 1 : 0) + (dy === -6 ? 2 : 0) }; });
    return spots.reduce((a, b) => (Math.min(b.d, 14) > Math.min(a.d, 14) ? b : a));
  })();
  const onMove = (e: React.PointerEvent<SVGRectElement>) => { const r = e.currentTarget.getBoundingClientRect(); const x = ((e.clientX - r.left) / r.width) * (W - pl - pr); setHover(Math.max(0, Math.min(n - 1, Math.round((x / (W - pl - pr)) * (n - 1))))); };
  if (none) return null;
  return (
    <ChartZoom label={series.map((s) => s.label).join(", ")}><div className="lc" ref={box}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={series.map((s) => s.label).join(", ") + " over time"}>
        <defs>{series.map((s) => <linearGradient key={s.key} id={`${id}-${s.key}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={s.color} stopOpacity=".22" /><stop offset="1" stopColor={s.color} stopOpacity="0" /></linearGradient>)}</defs>
        {marks.map((v, k) => { return <g key={k}><line x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} stroke="var(--border)" strokeDasharray={k ? "3 5" : ""} /><text x={pl - 8} y={Y(v) + 4} textAnchor="end" fontSize="12" fill="var(--faint)" fontFamily="Inter Variable, Inter, monospace">{fmt(v)}</text></g>; })}
        {periods.map((p, i) => ((n - 1 - i) % every === 0) && <text key={p} x={X(i)} y={H - 8} textAnchor="middle" fontSize="12" fill="var(--faint)">{p}</text>)}
        {/* task #725 (change 9): the average label sits at the left end of the dashed line, on a halo of the card colour, clear of the curve */}
        {avg != null && <g><line x1={pl} x2={W - pr} y1={Y(avg)} y2={Y(avg)} stroke={avgColor} strokeDasharray="6 5" strokeWidth="1.6" /><text x={avgSpot!.at === "start" ? pl + 6 : W - pr} y={Y(avg) + avgSpot!.dy} textAnchor={avgSpot!.at} fontSize="12" fontWeight="600" fill={avgColor} stroke="var(--s1)" strokeWidth="4" paintOrder="stroke" strokeLinejoin="round">{avgLabel.toUpperCase()} {fmt(avg)}</text></g>}
        {series.map((s) => <g key={s.key}>
          {area && <path d={under(s.values)} fill={`url(#${id}-${s.key})`} />}
          <path className="lc-line" pathLength={1} d={path(s.values)} fill="none" stroke={s.color} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          {s.values.map((v, i) => v != null && (n <= 14 || i === n - 1) && <circle key={i} cx={X(i)} cy={Y(v)} r={i === hover ? 6 : 3.6} fill="var(--s1)" stroke={s.color} strokeWidth="2.4" />)}
        </g>)}
        {series.length > 1 && ends.map(({ s, y, v }) => v != null && <text key={s.key} x={W - pr + 10} y={y + 4} fontSize="12" fontWeight="600" style={{ fill: `color-mix(in srgb, ${s.color} 55%, var(--text))` }}>{s.short ?? s.label.split(" ")[0]} {fmt(v)}</text>)}
        {hover != null && <line x1={X(hover)} x2={X(hover)} y1={pt} y2={H - pb} stroke="var(--border-strong)" />}
        <rect x={pl} y={pt} width={W - pl - pr} height={H - pt - pb} fill="transparent" onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
      </svg>
      {hover != null && <div className="lc-tip" style={{ left: `${Math.min(88, Math.max(12, (X(hover) / W) * 100))}%` }}><b>{periods[hover]}</b>{series.map((s) => s.values[hover] != null && <span key={s.key}><i style={{ background: s.color }} />{s.label}<em>{fmt(s.values[hover] as number)}</em></span>)}</div>}
    </div></ChartZoom>
  );
}
