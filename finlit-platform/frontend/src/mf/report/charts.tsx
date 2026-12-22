// Task #546: the report's charts, drawn as SVG at the real width of their box and again on resize: the NAV area chart (header and section 03, with a
// crosshair tip), the weekly score chart (section 02: total solid with circles, the four parts dotted with their own node shapes, bands behind), the 10
// largest holdings as boxes (section 06) and the asset-type ring (section 06). Every chart has an aria-label and a tip on hover, tap and focus.
import { useMemo, useRef, useState, type CSSProperties } from "react";
import { Link } from "react-router";
import { dateIN, nf } from "../../lib/format";
import { boxShade, linesFor, squarify, type HRow, type Kind, KIND_NAME, KIND_SHORT } from "../../lib/mfReport";
import { useWidth } from "./ui";
import { fundBadgeParts } from "../../components/ScoreBadge";

/** Task #660 L (SW-15): the total score as the badge shows it (a whole number); the parts keep their decimal. */
const pts = (s: Series, v: number) => (s.total ? String(fundBadgeParts(v).n) : v.toFixed(1));

const day = (iso: string) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10));
function niceTicks(a: number, b: number, n = 4): number[] {
  const raw = (b - a) / n || 1, p = Math.pow(10, Math.floor(Math.log10(raw))), step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((s) => s >= raw) || raw;
  const out: number[] = [];
  for (let v = Math.ceil(a / step) * step; v <= b + 1e-9; v += step) out.push(+v.toFixed(4));
  return out;
}
const axisNum = (v: number) => nf(v, Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 10 ? 1 : 2);

/** NAV over a range. `hero`: the header's version (no grid, the start and end NAV written at the ends, drawn in once). `zero`: the scale starts at ₹0 (the
 *  hero's whole history; task #624 MF-19: a shorter range picked on the hero is scaled to its own low and high, as section 03's chart is). */
export function AreaChart({ t, v, height, hero = false, zero = hero, aria }: { t: string[]; v: number[]; height: number; hero?: boolean; zero?: boolean; aria: string }) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const [hi, setHi] = useState<number | null>(null);
  const drawn = useRef(false);
  const n = v.length - 1;
  const g = useMemo(() => {
    if (!W || n < 1) return null;
    const L = hero ? 2 : 44, R = hero ? 2 : 8, T = hero ? 26 : 14, B = hero ? 20 : 26, HT = height;
    let lo = Math.min(...v), top = Math.max(...v);
    const pad = (top - lo) * 0.12 || 1;
    lo = zero ? 0 : Math.max(0, lo - pad); top += pad;
    const t0 = day(t[0]), t1 = day(t[n]);
    const X = (i: number) => L + ((W - L - R) * (day(t[i]) - t0)) / (t1 - t0 || 1), Y = (y: number) => T + (HT - T - B) * (1 - (y - lo) / (top - lo || 1));
    const line = v.map((y, i) => (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(y).toFixed(1)).join("");
    const short = t1 - t0 < 200 * 864e5;
    const lab = (i: number) => dateIN(t[i], short ? { day: "numeric", month: "short" } : { month: "short", year: "numeric" });
    const xs = (W < 430 ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]).map((f) => { const ti = t0 + (t1 - t0) * f; let k = 0; while (k < n && day(t[k]) < ti) k++; return k; });
    return { L, R, T, B, HT, X, Y, line, lab, xs, ticks: hero ? [] : niceTicks(lo, top) };
  }, [W, t, v, n, height, hero, zero]);
  const gid = useMemo(() => "msr-g" + Math.random().toString(36).slice(2, 8), []);
  const pick = (clientX: number) => {
    if (!g || !ref.current) return;
    const x = clientX - ref.current.getBoundingClientRect().left;
    let best = 0, bd = Infinity;
    for (let i = 0; i <= n; i++) { const d = Math.abs(g.X(i) - x); if (d < bd) { bd = d; best = i; } }
    setHi(best);
  };
  const animate = hero && !drawn.current;
  if (g) drawn.current = true;
  return (
    // task #624 MF-19: a touch keeps its tip after the finger lifts (a touch's pointerleave fires on lift, which cleared it at once); tapping elsewhere
    // closes it (blur), as does a mouse leaving the chart
    <div className="msr-chart" ref={ref} style={{ minHeight: height }} onPointerMove={(e) => pick(e.clientX)} onPointerDown={(e) => pick(e.clientX)} onPointerLeave={(e) => { if (e.pointerType !== "touch") setHi(null); }}
      tabIndex={0} aria-label={aria} onKeyDown={(e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); setHi((h) => Math.max(0, Math.min(n, (h ?? n) + (e.key === "ArrowLeft" ? -1 : 1)))); } }} onBlur={() => setHi(null)}>
      {g && (
        <svg width={W} height={g.HT} viewBox={`0 0 ${W} ${g.HT}`} role="img" aria-label={aria}>
          <defs><linearGradient id={gid} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="var(--msr-mint)" stopOpacity=".30" /><stop offset="1" stopColor="var(--msr-mint)" stopOpacity="0" /></linearGradient></defs>
          {g.ticks.map((k) => <g key={k}><line x1={g.L} x2={W - g.R} y1={g.Y(k)} y2={g.Y(k)} stroke="var(--msr-line)" /><text x={g.L - 8} y={g.Y(k) + 4} textAnchor="end">{axisNum(k)}</text></g>)}
          <path d={`${g.line}L${g.X(n)} ${g.HT - g.B}L${g.X(0)} ${g.HT - g.B}Z`} fill={`url(#${gid})`} />
          <path className={animate ? "msr-draw" : undefined} d={g.line} fill="none" stroke="var(--msr-mint)" strokeWidth="2" strokeLinejoin="round" pathLength={1} />
          {hero && <>
            <circle cx={g.X(0) + 3} cy={g.Y(v[0])} r="4" fill="var(--msr-card)" stroke="var(--msr-mint)" strokeWidth="2" />
            <text x="2" y={g.Y(v[0]) - 10} className="msr-el">₹{nf(v[0], 2)}</text>
            {hi == null && <text x={W - 2} y={g.Y(v[n]) - 12} textAnchor="end" className="msr-el">₹{nf(v[n], 2)}</text>}{/* task #624 MF-19: hidden while the tip is up, so the tip never covers it */}
            <text x="2" y={g.HT - 4}>{dateIN(t[0], { month: "short", year: "numeric" })}</text><text x={W - 2} y={g.HT - 4} textAnchor="end">{dateIN(t[n], { month: "short", year: "numeric" })}</text>
          </>}
          {!hero && g.xs.map((k, j) => <text key={j} x={g.X(k)} y={g.HT - 6} textAnchor={j === 0 ? "start" : j === g.xs.length - 1 ? "end" : "middle"}>{g.lab(k)}</text>)}
          <circle cx={g.X(n) - 3} cy={g.Y(v[n])} r="4.5" fill="var(--msr-mint)" stroke="var(--msr-card)" strokeWidth="2" />
          {hi != null && <><line x1={g.X(hi)} x2={g.X(hi)} y1={g.T} y2={g.HT - g.B} stroke="var(--msr-t3)" strokeDasharray="3 3" />
            <circle cx={g.X(hi)} cy={g.Y(v[hi])} r="5" fill="var(--msr-t1)" stroke="var(--msr-card)" strokeWidth="2" /></>}
        </svg>)}
      {/* task #624 MF-19: past 70% of the width the tip flips to the left of the point, so it never runs off the right edge or over the end label */}
      {g && hi != null && (g.X(hi) > W * 0.7
        ? <div className="msr-ctip flip" style={{ left: g.X(hi), top: g.Y(v[hi]) }}>{dateIN(t[hi])}<br /><b>NAV ₹{nf(v[hi], 4)}</b></div>
        : <div className="msr-ctip center" style={{ left: Math.max(70, g.X(hi)), top: g.Y(v[hi]) }}>{dateIN(t[hi])}<br /><b>NAV ₹{nf(v[hi], 4)}</b></div>)}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ weekly score

export type Series = { key: string; name: string; color: string; shape: "o" | "s" | "t" | "d" | "v"; total?: boolean; vals: (number | null)[] };
export function Node({ shape, x, y, color, r = 5 }: { shape: Series["shape"]; x: number; y: number; color: string; r?: number }) {
  const a = { fill: color, stroke: color, strokeWidth: 2 };
  if (shape === "s") return <rect x={x - r + 0.5} y={y - r + 0.5} width={2 * r - 1} height={2 * r - 1} {...a} />;
  if (shape === "t") return <path d={`M${x} ${y - r - 1}L${x + r + 1} ${y + r}L${x - r - 1} ${y + r}Z`} {...a} />;
  if (shape === "v") return <path d={`M${x} ${y + r + 1}L${x + r + 1} ${y - r}L${x - r - 1} ${y - r}Z`} {...a} />;
  if (shape === "d") return <path d={`M${x} ${y - r - 1.5}L${x + r + 1.5} ${y}L${x} ${y + r + 1.5}L${x - r - 1.5} ${y}Z`} {...a} />;
  return <circle cx={x} cy={y} r={r} {...a} />;
}
export const Swatch = ({ s }: { s: Series }) => (
  <svg width="28" height="12" viewBox="0 0 28 12" aria-hidden="true"><line x1="1" x2="27" y1="6" y2="6" stroke={s.color} strokeWidth={s.total ? 3 : 2.5} {...(s.total ? {} : { strokeDasharray: "1 5", strokeLinecap: "round" as const })} /><Node shape={s.shape} x={14} y={6} color={s.color} r={4} /></svg>
);

/** Only stored weeks are drawn (the pack: "do not plot estimated history"); a part with no stored figure that week leaves a gap. */
export function WeeklyChart({ weeks, series, aria }: { weeks: string[]; series: Series[]; aria: string }) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const [hi, setHi] = useState<number | null>(null);
  const n = weeks.length;
  const all = series.flatMap((s) => s.vals).filter((x): x is number => x != null);
  const mn = Math.min(30, Math.floor((Math.min(...all, 100) - 5) / 5) * 5), mx = 100;
  const HT = W < 520 ? 300 : 360, L = 30, R = 40, pad = W >= 620 ? 62 : 16, T = 10, B = 26;
  const X = (i: number) => (n === 1 ? (L + W - R) / 2 : L + pad + ((W - L - R - pad - 8) * i) / (n - 1)), Y = (v: number) => T + (HT - T - B) * (1 - (v - mn) / (mx - mn));
  const bands: [number, number, string, string][] = [[80, 100, "rgba(57,183,124,.10)", "Strong"], [65, 80, "rgba(143,217,181,.07)", "Healthy"], [50, 65, "rgba(232,182,92,.09)", "Average"], [35, 50, "rgba(219,125,79,.08)", "Weak"], [mn, 35, "rgba(228,108,108,.10)", "Poor"]];
  const path = (s: Series) => { let d = "", pen = false; s.vals.forEach((v, i) => { if (v == null) { pen = false; return; } d += (pen ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1); pen = true; }); return d; };
  const last = (s: Series) => { for (let i = n - 1; i >= 0; i--) if (s.vals[i] != null) return i; return -1; };
  const pick = (clientX: number) => { if (!ref.current || !W) return; const x = clientX - ref.current.getBoundingClientRect().left; let b = 0, bd = Infinity; for (let i = 0; i < n; i++) { const d = Math.abs(X(i) - x); if (d < bd) { bd = d; b = i; } } setHi(b); };
  return (
    <div className="msr-chart msr-mt12" ref={ref} style={{ minHeight: 300 }} onPointerMove={(e) => pick(e.clientX)} onPointerDown={(e) => pick(e.clientX)} onPointerLeave={() => setHi(null)}
      tabIndex={0} aria-label={aria} onKeyDown={(e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); setHi((h) => Math.max(0, Math.min(n - 1, (h ?? n - 1) + (e.key === "ArrowLeft" ? -1 : 1)))); } }} onBlur={() => setHi(null)}>
      {W > 0 && n > 0 && (
        <svg width={W} height={HT} viewBox={`0 0 ${W} ${HT}`} role="img" aria-label={aria}>
          {bands.filter(([a, b]) => b > mn && a < b).map(([a, b, c, nm]) => <g key={nm}><rect x={L} y={Y(b)} width={W - L} height={Y(Math.max(a, mn)) - Y(b)} fill={c} />{pad > 16 && Y(Math.max(a, mn)) - Y(b) > 16 && <text x={L + 6} y={Y(b) + 14}>{nm}</text>}</g>)}
          {[35, 50, 65, 80, 100].filter((k) => k > mn).map((k) => <g key={k}><line x1={L} x2={W} y1={Y(k)} y2={Y(k)} stroke="var(--msr-line)" /><text x={L - 6} y={Y(k) + 4} textAnchor="end">{k}</text></g>)}
          {weeks.map((w, i) => (W < 420 && n > 4 && i % 2 === 1 && i !== n - 1 ? null : <text key={w + i} x={X(i)} y={HT - 6} textAnchor="middle">{dateIN(w, { day: "numeric", month: "short" })}</text>))}
          {[...series].reverse().map((s) => (
            <g key={s.key}>
              <path d={path(s)} fill="none" stroke={s.color} strokeWidth={s.total ? 3 : 2.5} strokeLinejoin="round" {...(s.total ? {} : { strokeDasharray: "1 6", strokeLinecap: "round" as const })} />
              {s.vals.map((v, i) => (v == null ? null : <Node key={i} shape={s.shape} x={X(i)} y={Y(v)} color={s.color} r={s.total ? 5.5 : 4.5} />))}
            </g>))}
          {series.map((s) => { const k = last(s); return k < 0 ? null : <text key={s.key} x={X(k) + 10} y={Y(s.vals[k]!) + 4} className={s.total ? "msr-el2 msr-tot" : "msr-el2"}>{pts(s, s.vals[k]!)}</text>; })}
          {hi != null && <line x1={X(hi)} x2={X(hi)} y1={T} y2={HT - B} stroke="var(--msr-t3)" strokeDasharray="3 3" />}
        </svg>)}
      {hi != null && W > 0 && (
        <div className="msr-ctip" style={{ left: X(hi) + 14 + 170 <= W ? X(hi) + 14 : Math.max(0, X(hi) - 14 - 170), top: 28, minWidth: 160 }}>
          <b>Week of {dateIN(weeks[hi])}</b>
          {series.map((s) => <div className="msr-tl" key={s.key}><i style={{ background: s.color }} /><span>{s.total ? "Total" : s.name}</span><b>{s.vals[hi] == null ? "not stored" : pts(s, s.vals[hi]!)}</b></div>)}
        </div>)}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the 10 largest as boxes

let measureCtx: CanvasRenderingContext2D | null | undefined;
const measure = (font: string) => (s: string) => {
  if (measureCtx === undefined) { try { measureCtx = document.createElement("canvas").getContext("2d"); } catch { measureCtx = null; } }
  if (!measureCtx) return s.length * (parseFloat(font.split(" ")[1]) || 12) * 0.58;
  measureCtx.font = font;
  return measureCtx.measureText(s).width;
};

export function Treemap({ top, count }: { top: HRow[]; count: number }) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const [on, setOn] = useState<HRow | null>(null);
  const [at, setAt] = useState<{ x: number; y: number } | null>(null);
  const HT = W < 480 ? 500 : W < 760 ? 420 : 340;
  const hi = top[0]?.pct ?? 1, lo = top[top.length - 1]?.pct ?? 0;
  const boxes = W ? squarify(top.map((o) => ({ v: o.pct, item: o })), 0, 0, W + 3, HT + 3) : [];
  const mates = on ? top.filter((x) => on.industry && x.industry === on.industry) : [];
  return (
    <div className="msr-chart msr-map" ref={ref} style={{ height: W ? HT : 340 }} role="group" aria-label="The 10 largest holdings drawn by share of the fund"
      onPointerLeave={() => { setOn(null); setAt(null); }}>
      {boxes.map((b) => {
        const h = b.item, w = b.w - 3, ht = b.h - 3, iw = w - 18, ih = ht - 14;
        let size = 13, nl = linesFor(h.short, iw, measure("600 13px Inter, sans-serif"));
        if (!nl || nl > 2) { size = 12; nl = linesFor(h.short, iw, measure("600 12px Inter, sans-serif")); }
        const nameH = nl * size * 1.25, bigP = iw >= 62 && nameH + 27 <= ih, pH = bigP ? 25 : 14;
        const ind = h.industry || KIND_NAME[h.kind];
        const il = linesFor(ind, iw, measure("500 11px Inter, sans-serif"));
        const showName = nl > 0 && nameH + pH <= ih, showInd = showName && il > 0 && il <= 2 && nameH + pH + il * 13.75 + 6 <= ih;
        const cls = "msr-tile" + (on ? (on !== h && on.industry && h.industry === on.industry ? " same" : on !== h && (!on.industry || h.industry !== on.industry) ? " dim" : "") : "");
        const style = { left: b.x, top: b.y, width: w, height: ht, background: boxShade(hi === lo ? 1 : (h.pct - lo) / (hi - lo)) };
        const body = <>{showName && <span className="n" style={{ "--fs-msr-tile": `${size}px` } as CSSProperties}>{h.short}</span>}{" "}<span className="b"><span className={"p" + (bigP ? "" : " msr-sm")}>{nf(h.pct, 2)}%</span>{" "}{showInd && <span className="i">{ind}</span>}</span></>;
        const props = {
          className: cls, style, // task #671 (WCAG 2.5.3): the name starts with the words on the tile, in their order (the spaces above keep them apart; the boxes are flex, so
          // the spaces are not drawn), then the full name when the tile shows a short one; was "<name>, <industry>, N percent of the fund"
          "aria-label": `${h.short}, ${nf(h.pct, 2)}%, ${ind}${h.name !== h.short ? ` (${h.name})` : ""}`,
          onPointerEnter: () => setOn(h), onFocus: () => { setOn(h); setAt({ x: b.x + w / 2, y: b.y + ht / 2 }); }, onBlur: () => setOn(null),
          onPointerMove: (e: React.PointerEvent) => { const r = ref.current!.getBoundingClientRect(); setAt({ x: e.clientX - r.left, y: e.clientY - r.top }); },
        };
        return h.symbol ? <Link key={h.i} to={`/stocks/${encodeURIComponent(h.symbol)}`} {...props}>{body}</Link> : <span key={h.i} tabIndex={0} {...props}>{body}</span>;
      })}
      {on && at && (
        <div className="msr-ctip" style={{ left: at.x + 14 + 230 <= W ? at.x + 14 : Math.max(0, at.x - 14 - 230), top: Math.max(0, Math.min(HT - 150, at.y + 14)) }}>
          <b className="msr-tname">{on.name}</b>
          <div className="msr-tl"><span>{on.industry ? "Industry" : "Type"}</span><b>{on.industry || KIND_NAME[on.kind]}</b></div>
          <div className="msr-tl"><span>Share of the fund</span><b>{nf(on.pct, 2)}%</b></div>
          {on.valueLakh != null && <div className="msr-tl"><span>Value</span><b>₹{nf(on.valueLakh, 2)} lakh</b></div>}
          <div className="msr-tl"><span>Size rank</span><b>{on.rank} of {count}</b></div>
          {mates.length > 1 && <div className="msr-tl same"><span>{mates.length} of the 10 largest are {on.industry}</span><b>{nf(mates.reduce((a, x) => a + x.pct, 0), 2)}%</b></div>}
        </div>)}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ asset type ring

export const KIND_COLOR: Record<Kind, string> = { india: "var(--msr-india)", abroad: "var(--msr-abroad)", other: "var(--msr-other)", debt: "var(--msr-debt)", cash: "var(--msr-cash)" };
export function Donut({ kinds, equity }: { kinds: { kind: Kind; n: number; pct: number }[]; equity: { n: number; pct: number } }) {
  const [on, setOn] = useState<Kind | null>(null);
  const tot = kinds.reduce((a, k) => a + k.pct, 0) || 1, C = 100, R = 70, gap = 0.03;
  let a = -Math.PI / 2;
  const arcs = kinds.map((x) => {
    const sw = (x.pct / tot) * 2 * Math.PI, a0 = a + gap / 2, a1 = a + Math.max(sw - gap / 2, gap / 2 + 0.001); a += sw;
    const P = (t: number) => [(C + R * Math.cos(t)).toFixed(2), (C + R * Math.sin(t)).toFixed(2)];
    const [x0, y0] = P(a0), [x1, y1] = P(a1);
    return { x, d: `M${x0} ${y0}A${R} ${R} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${x1} ${y1}` };
  });
  const cur = on ? kinds.find((k) => k.kind === on) : null;
  const centre = cur ? [nf(cur.pct, 2) + "%", KIND_SHORT[cur.kind], `${cur.n} holding${cur.n === 1 ? "" : "s"}`] : [nf(equity.pct, 2) + "%", "Equity", `${equity.n} holdings`];
  return (
    <div className="msr-dn" onPointerLeave={() => setOn(null)}>
      <svg className="msr-pie" viewBox="0 0 200 200" role="img" aria-label={"Asset type: " + kinds.map((k) => `${KIND_NAME[k.kind]} ${nf(k.pct, 2)} percent`).join(", ")}>
        {arcs.map(({ x, d }) => <path key={x.kind} d={d} stroke={KIND_COLOR[x.kind]} className={on === x.kind ? "on" : on ? "dim" : ""} onPointerEnter={() => setOn(x.kind)} onPointerDown={() => setOn(x.kind)} />)}
        <text className="d1" x="100" y="104" textAnchor="middle">{centre[0]}</text><text className="d2" x="100" y="122" textAnchor="middle">{centre[1]}</text><text className="d3" x="100" y="137" textAnchor="middle">{centre[2]}</text>
      </svg>
      <ul className="msr-leg">{kinds.map((x) => (
        <li key={x.kind} className={on === x.kind ? "on" : on ? "dim" : ""} onPointerEnter={() => setOn(x.kind)} onPointerDown={() => setOn(x.kind)} tabIndex={0} onFocus={() => setOn(x.kind)} onBlur={() => setOn(null)}>
          <span className={"msr-dot k-" + x.kind} /><span>{KIND_NAME[x.kind]}<small>{x.n} holding{x.n === 1 ? "" : "s"}</small></span><b>{nf(x.pct, 2)}%</b>
        </li>))}</ul>
    </div>
  );
}
