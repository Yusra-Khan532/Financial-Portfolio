// Task #621, pack 01: the Track record chart. Both lines (the list and NIFTY 500 since the first saved close, with the whole list as a thin gold line on
// Top 10 only) or The gap (the list minus NIFTY 500, green above zero and red below). Each set of rules is a shaded band, labelled Rules 1…N; the lines
// carry end labels with their own dates (NIFTY 500 can be a close behind). A tooltip follows the pointer or a touch. Only p1 classes and site tokens.
import { useEffect, useId, useLayoutEffect, useRef, useState, type PointerEvent as RPointerEvent } from "react";
import { MINUS, nf } from "../../lib/format";
import { dd, pct, pts, tone, type RecDay, type RecPoint } from "./data";

type Mode = "both" | "gap";
const PHONE = 600;

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(1000);
  useLayoutEffect(() => {
    const el = ref.current; if (!el) return;
    const run = () => { const v = el.clientWidth; if (v > 0) setW(v); };
    run();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(run); ro.observe(el); return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

export function RecordChart({ points, days, label, top, mode }: { points: RecPoint[]; days: RecDay[]; label: string; top: boolean; mode: Mode }) {
  const [box, width] = useWidth();
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const [at, setAt] = useState<number | null>(null);
  useEffect(() => { setAt(null); }, [mode, points]);
  const n = points.length;
  if (n < 2) return <p className="p1-sm p1-mut">The chart starts after the second saved close.</p>;
  const ph = width < PHONE;
  const W = Math.max(300, Math.round(width)), H = ph ? 250 : 310, L = ph ? 44 : 56, R = ph ? 96 : 150, T = 28, B = 30;
  const v = points.map((p) => p.list_index - 100);
  const b = points.map((p) => (p.bench_index == null ? null : p.bench_index - 100));
  const wl = top ? points.map((p) => (p.whole_index == null ? null : p.whole_index - 100)) : null;
  const gp = v.map((x, i) => (b[i] == null ? null : x - (b[i] as number)));
  const shown = (mode === "gap" ? gp : [...v, ...b, ...(wl ?? [])]).filter((x): x is number => x != null);
  let lo = Math.min(0, ...shown), hi = Math.max(0, ...shown);
  const pad = Math.max(0.3, (hi - lo) * 0.12); lo -= pad; hi += pad;
  const X = (i: number) => L + (i * (W - L - R)) / (n - 1);
  const Y = (x: number) => T + ((hi - x) / (hi - lo)) * (H - T - B);
  const ib = b.reduce<number>((acc, x, i) => (x != null ? i : acc), -1);
  // rule periods: runs of the same rules number
  const runs: { s: number; e: number; no: number }[] = [];
  points.forEach((p, i) => { const last = runs[runs.length - 1]; if (last && last.no === p.rules) last.e = i; else runs.push({ s: i, e: i, no: p.rules }); });
  const step = hi - lo > 8 ? 2 : hi - lo > 4 ? 1 : 0.5;
  const ticks: number[] = []; for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) ticks.push(Math.round(t * 100) / 100);
  const xIdx = ph ? [0, Math.round((n - 1) / 2), n - 1] : [0, Math.round((n - 1) / 4), Math.round((n - 1) / 2), Math.round((3 * (n - 1)) / 4), n - 1];
  const path = (a: (number | null)[]) => { let d = "", on = false; a.forEach((x, i) => { if (x == null) { on = false; return; } d += `${on ? "L" : "M"}${X(i).toFixed(1)} ${Y(x).toFixed(1)}`; on = true; }); return d; };
  const lab = (x: number) => `${x > 0 ? "+" : x < 0 ? MINUS : ""}${nf(Math.abs(x), step < 1 ? 1 : 0)}${mode === "gap" ? " pt" : "%"}`;
  const byDay = new Map(days.map((d) => [d.date, d] as const));
  const pick = (e: RPointerEvent<SVGRectElement>) => {
    const r = (e.currentTarget.ownerSVGElement ?? e.currentTarget).getBoundingClientRect();
    const x = ((e.clientX - r.left) / (r.width || 1)) * W;
    setAt(Math.max(0, Math.min(n - 1, Math.round(((x - L) / (W - L - R)) * (n - 1)))));
  };
  const last = n - 1, endV = v[last], endB = ib >= 0 ? (b[ib] as number) : null, endG = ib >= 0 ? gp[ib] : null;
  const yv = Y(endV), yb = endB == null ? 0 : Y(endB), clash = endB != null && Math.abs(yb - yv) < 16;
  const tip = at == null ? null : (() => {
    const p = points[at], d = byDay.get(p.date), px = (X(at) / W) * 100;
    return (
      <div className="p1tr-tip" role="status" style={px > 50 ? { right: `${100 - px + 2}%` } : { left: `${px + 2}%` }}>
        <b>{dd(p.date)}</b>{d?.rulesUpdated && <em> rules updated</em>}
        {wl && <div><span>Whole list</span><b className={tone(wl[at])}>{pct(wl[at])}</b></div>}
        <div><span>{top ? "Top 10" : "List"}</span><b className={tone(v[at])}>{pct(v[at])}</b></div>
        <div><span>NIFTY 500</span><b>{b[at] == null ? "not in yet" : pct(b[at])}</b></div>
        {gp[at] != null && <div><span>Gap</span><b className={tone(gp[at])}>{pts(gp[at])}</b></div>}
        <div><span>Companies</span><b>{p.count}{at > 0 && d ? ` · +${d.joined.length} / ${MINUS}${d.left.length}` : ""}</b></div>
      </div>);
  })();
  return (
    <div ref={box} className="p1tr-plot" onPointerLeave={() => setAt(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img" aria-label={`${label} against the NIFTY 500 since ${dd(points[0].date)}`}>
        {runs.map((r, k) => {
          const x0 = k ? (X(r.s - 1) + X(r.s)) / 2 : L, x1 = k < runs.length - 1 ? (X(r.e) + X(r.e + 1)) / 2 : X(last);
          return <g key={r.s}>{k % 2 === 0 && <rect x={x0} y={T} width={Math.max(0, x1 - x0)} height={H - T - B} fill="var(--s2)" opacity={0.7} />}
            {x1 - x0 > 34 && <text x={(x0 + x1) / 2} y={T - 10} fontSize={12} textAnchor="middle" fill="var(--muted)">Rules {r.no}</text>}</g>;
        })}
        {ticks.map((t) => <g key={t}><line x1={L} x2={X(last)} y1={Y(t)} y2={Y(t)} stroke={Math.abs(t) < 1e-9 ? "var(--border-strong, var(--border))" : "var(--border)"} strokeWidth={Math.abs(t) < 1e-9 ? 1.6 : 1} />
          <text x={L - 8} y={Y(t) + 4} textAnchor="end" fontSize={12} fill="var(--muted)">{lab(t)}</text></g>)}
        {[...new Set(xIdx)].map((i, k, a) => <text key={i} x={X(i)} y={H - 8} fontSize={12} fill="var(--muted)" textAnchor={k === 0 ? "start" : k === a.length - 1 ? "end" : "middle"}>{dd(points[i].date)}</text>)}
        {mode === "gap" ? <>
          <clipPath id={`p1a${uid}`}><rect x={0} y={0} width={W} height={Y(0)} /></clipPath>
          <clipPath id={`p1b${uid}`}><rect x={0} y={Y(0)} width={W} height={H} /></clipPath>
          {ib > 0 && (() => { const area = `M${X(0)} ${Y(0)}` + gp.slice(0, ib + 1).map((x, i) => (x == null ? "" : `L${X(i).toFixed(1)} ${Y(x).toFixed(1)}`)).join("") + `L${X(ib)} ${Y(0)}Z`;
            return <><path d={area} fill="var(--gain)" opacity={0.22} clipPath={`url(#p1a${uid})`} /><path d={area} fill="var(--loss)" opacity={0.22} clipPath={`url(#p1b${uid})`} /></>; })()}
          <path d={path(gp)} fill="none" stroke="var(--text)" strokeWidth={2.2} />
          {endG != null && <text x={X(ib) + 8} y={Y(endG) + 4} fontSize={13} fontWeight={700} fill={endG >= 0 ? "var(--gain)" : "var(--loss)"}>{pts(endG)} <tspan fontWeight={500} fill="var(--muted)">{dd(points[ib].date)}</tspan></text>}
        </> : <>
          <path d={path(b)} fill="none" stroke="var(--muted)" strokeWidth={1.8} strokeDasharray="6 4" />
          {wl && <path d={path(wl)} fill="none" stroke="var(--gold)" strokeWidth={1.6} />}
          <path d={path(v)} fill="none" stroke="var(--gain)" strokeWidth={2.6} strokeLinejoin="round" />
          <text x={X(last) + 8} y={yv + 4} fontSize={13} fontWeight={700} fill="var(--gain)">{ph ? "" : top ? "Top 10 " : "List "}{pct(endV)} <tspan fontWeight={500} fill="var(--muted)">{dd(points[last].date)}</tspan></text>
          {endB != null && <text x={X(ib) + 8} y={yb + (clash ? (yb >= yv ? 18 : -10) : 4)} fontSize={13} fontWeight={700} fill="var(--muted)">{ph ? "" : "NIFTY 500 "}{pct(endB)} <tspan fontWeight={500}>{dd(points[ib].date)}</tspan></text>}
        </>}
        {at != null && <line x1={X(at)} x2={X(at)} y1={T} y2={H - B} stroke="var(--text)" strokeWidth={1} />}
        {at != null && (mode === "gap" ? gp[at] : v[at]) != null && <circle cx={X(at)} cy={Y((mode === "gap" ? gp[at] : v[at]) as number)} r={4.5} fill="var(--gain)" stroke="var(--s1)" strokeWidth={2} />}
        <rect className="p1tr-hit" x={L} y={0} width={Math.max(0, X(last) - L + 2)} height={H} fill="transparent" onPointerMove={pick} onPointerDown={pick} />
      </svg>
      {tip}
    </div>);
}
