// Task #548: the compare page's charts (the pack's drawLine, VIZ.ladder, VIZ.scatter, VIZ.cost, bars() and the score-part lanes), drawn as SVG at the
// container's real width and redrawn on resize. Every value comes from the page's model (lib/fundCompare548.ts); a chart never works out a new figure.
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { MINUS, dateIN, nf } from "../../lib/format";
import { niceTicks } from "../../lib/mf";
import { PARTS, atOrBefore, dayIso, sgn, type Fund } from "../../lib/fundCompare548";
import { Dot, FName, markPath, tip } from "./ui";

/** The width of a box, kept current on resize. */
export function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [w, setW] = useState(0);
  useLayoutEffect(() => {
    const el = ref.current; if (!el) return;
    setW(Math.round(el.clientWidth));
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setW(Math.round(el.clientWidth)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}

// ------------------------------------------------------------------------------------------------ line chart (growth of ₹100, score over time)

export type LSeries = { f: Fund; t: number[]; v: number[]; faded?: boolean };
export type LineProps = {
  series: LSeries[]; height: number; aria: string; fmt: (v: number) => string; head: (day: number) => string;
  base?: number; bands?: boolean; nodes?: boolean; lo?: number; hi?: number; xLabel?: (day: number, span: number) => string;
  zoom?: { zoomed: boolean; onZoom: (how: "in" | "out" | "reset", centre?: number) => void };
  empty?: string;
};
const BANDS: [number, number, string, string][] = [[80, 100, "rgba(47,164,108,.10)", "Strong"], [65, 80, "rgba(121,194,133,.08)", "Healthy"], [50, 65, "rgba(232,182,92,.08)", "Average"], [35, 50, "rgba(219,125,79,.09)", "Weak"], [0, 35, "rgba(185,78,78,.08)", "Poor"]];
const defX = (d: number, span: number) => dateIN(dayIso(d), span > 800 ? { month: "short", year: "numeric" } : { month: "short", year: "2-digit" });

export function LineChart(p: LineProps) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const [at, setAt] = useState<number | null>(null);
  const H = p.height;
  const all = p.series.flatMap((s) => s.v);
  if (!all.length) return <div className="mfc-chart" ref={ref} style={{ height: H }}><p className="mfc-empty">{p.empty ?? "Every scheme is hidden. Use the legend to show one."}</p></div>;
  const x0 = Math.min(...p.series.map((s) => s.t[0])), x1 = Math.max(...p.series.map((s) => s.t[s.t.length - 1]));
  let lo = p.lo ?? Math.min(...all), hi = p.hi ?? Math.max(...all);
  if (p.lo == null) { const pad = (hi - lo) * 0.1 || 1; lo -= pad; hi += pad; }
  const L = 36, R = 74, T = p.zoom ? 32 : 12, B = 26, P = p.bands ? 72 : 0;
  const w = Math.max(W, 200);
  const X = (d: number) => L + P + ((w - L - R - P) * (d - x0)) / (x1 - x0 || 1), Y = (v: number) => T + (H - T - B) * (1 - (v - lo) / (hi - lo || 1));
  const ticks = niceTicks(lo, hi, 4);
  const span = x1 - x0;
  const xl = p.xLabel ?? defX;
  const xs = p.nodes ? [...new Set(p.series.flatMap((s) => s.t))].sort((a, b) => a - b).filter((_, i, arr) => w >= 420 || i % 2 === 0 || i === arr.length - 1)
    : (w < 480 ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]).map((f) => Math.round(x0 + f * span));
  const ends = p.series.map((s) => ({ s, y: Y(s.v[s.v.length - 1]) })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 14) ends[i].y = ends[i - 1].y + 14;
  const day = at == null ? null : at;
  const rows = day == null ? [] : p.series.map((s) => { const i = atOrBefore(s.t, day); return { s, i, v: s.v[i] }; }).sort((a, b) => b.v - a.v);
  const pick = (clientX: number) => { const r = ref.current!.getBoundingClientRect(); const f = (clientX - r.left - L - P) / (w - L - R - P); setAt(Math.round(x0 + Math.max(0, Math.min(1, f)) * span)); };
  const onKey = (e: React.KeyboardEvent) => {
    if (p.zoom && (e.key === "+" || e.key === "=" || e.key === "-")) { e.preventDefault(); p.zoom.onZoom(e.key === "-" ? "out" : "in", day ?? undefined); }
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      const ts = [...new Set(p.series.flatMap((s) => s.t))].sort((a, b) => a - b);
      const cur = day == null ? ts.length - 1 : ts.findIndex((t) => t >= day);
      setAt(ts[Math.max(0, Math.min(ts.length - 1, cur + (e.key === "ArrowRight" ? 1 : -1)))]);
    }
  };
  const tx = day == null ? 0 : X(day);
  const tipLeft = tx + 16 + 190 <= w ? tx + 16 : Math.max(0, tx - 16 - 190);
  return (
    <div className="mfc-chart" ref={ref} style={{ height: H }} tabIndex={0} role="img" aria-label={p.aria}
      onPointerMove={(e) => pick(e.clientX)} onPointerDown={(e) => pick(e.clientX)} onPointerLeave={() => setAt(null)}
      onFocus={() => setAt(x1)} onBlur={() => setAt(null)} onKeyDown={onKey}>
      {W > 0 && <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`}>
        {p.bands && BANDS.map(([a, b, c, n]) => { const y1 = Y(Math.min(b, hi)), y2 = Y(Math.max(a, lo)); return y2 > y1 ? <g key={n}><rect x={L} y={y1} width={w - L - R} height={y2 - y1} fill={c} /><text className="mfc-bl" x={L + 6} y={y1 + 13}>{n}</text></g> : null; })}
        {ticks.map((t) => <g key={t}><line x1={L} x2={w - R} y1={Y(t)} y2={Y(t)} stroke="var(--mfc-line)" /><text x={L - 8} y={Y(t) + 4} textAnchor="end">{p.fmt(t).replace("₹", "")}</text></g>)}
        {p.base != null && p.base > lo && p.base < hi && <line x1={L} x2={w - R} y1={Y(p.base)} y2={Y(p.base)} stroke="var(--mfc-t3)" strokeDasharray="3 4" />}
        {xs.map((d, i) => <text key={d} x={X(d)} y={H - 6} textAnchor={i === 0 ? "start" : i === xs.length - 1 ? "end" : "middle"}>{xl(d, span)}</text>)}
        {p.series.map((s) => (
          <g key={s.f.code} opacity={s.faded ? 0.22 : 1}>
            <path d={s.t.map((t, i) => `${i ? "L" : "M"}${X(t).toFixed(1)} ${Y(s.v[i]).toFixed(1)}`).join("")} fill="none" stroke={s.f.color} strokeWidth={s.faded ? 1.5 : 2} strokeLinejoin="round" />
            {p.nodes ? s.t.map((t, i) => <g key={t}>{markPath(s.f.shape, X(t), Y(s.v[i]), s.f.color, 4)}</g>) : markPath(s.f.shape, X(s.t[s.t.length - 1]), Y(s.v[s.v.length - 1]), s.f.color, 4)}
          </g>))}
        {ends.map(({ s, y }) => <text key={s.f.code} className="mfc-end" x={w - R + 10} y={y + 4}>{p.fmt(s.v[s.v.length - 1])}</text>)}
        {day != null && <><line x1={tx} x2={tx} y1={T} y2={H - B} stroke="var(--mfc-t2)" strokeDasharray="3 3" />
          {rows.map((r) => <g key={r.s.f.code}>{markPath(r.s.f.shape, X(r.s.t[r.i]), Y(r.v), r.s.f.color, 5.5)}</g>)}</>}
      </svg>}
      {day != null && rows.length > 0 && (
        <div className="mfc-tip" style={{ left: tipLeft, top: 8 }} aria-hidden="true">
          <b className="mfc-th">{p.head(day)}</b>
          {rows.map((r) => <div className="mfc-tl" key={r.s.f.code}><Dot f={r.s.f} /><span>{r.s.f.short}</span><b>{p.fmt(r.v)}</b></div>)}
        </div>)}
      {p.zoom && (
        <div className="mfc-zc" role="group" aria-label="Zoom the chart">
          <button type="button" aria-label="Zoom in" title="Zoom in" onClick={(e) => { e.stopPropagation(); p.zoom!.onZoom("in", day ?? undefined); }}>+</button>
          <button type="button" aria-label="Zoom out" title="Zoom out" disabled={!p.zoom.zoomed} onClick={(e) => { e.stopPropagation(); p.zoom!.onZoom("out", day ?? undefined); }}>{MINUS}</button>
          {p.zoom.zoomed && <button type="button" className="mfc-zr" onClick={(e) => { e.stopPropagation(); p.zoom!.onZoom("reset"); }}>Reset</button>}
        </div>)}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the boxes the panel draws in

function Viz({ h, aria, children }: { h: number; aria: string; children: (w: number) => ReactNode }) {
  const [ref, W] = useWidth<HTMLDivElement>();
  return <div className="mfc-viz" ref={ref} style={{ height: h }} role="img" aria-label={aria}>{W > 0 && children(W)}</div>;
}

/** Returns ladder: periods across, one bar per scheme; the picked period is lit. */
export function Ladder({ funds, period, faded }: { funds: Fund[]; period: string; faded: (f: Fund) => boolean }) {
  const P = ["1m", "6m", "1y", "3y", "5y"] as const, PL = ["1M", "6M", "1Y", "3Y a yr", "5Y a yr"];
  return (
    <Viz h={240} aria="Returns for each period, each scheme">{(W) => {
      const H = 240, L = 34, T = 10, B = 24;
      const all = funds.flatMap((f) => P.map((p) => f.ret[p].v).filter((v): v is number => v != null));
      const hi = Math.max(0, ...all) * 1.1 || 1, lo = Math.min(0, ...all) * 1.1, Y = (v: number) => T + ((H - T - B) * (hi - v)) / (hi - lo || 1);
      const gw = (W - L) / P.length, bw = Math.min(16, (gw - 16) / Math.max(1, funds.length));
      return <svg width={W} height={H}>
        {niceTicks(lo, hi, 4).map((t) => <g key={t}><line x1={L} x2={W} y1={Y(t)} y2={Y(t)} stroke="var(--mfc-line)" /><text x={L - 6} y={Y(t) + 4} textAnchor="end">{t}%</text></g>)}
        {P.map((p, pi) => { const gx = L + pi * gw; return <g key={p}>
          {period === p && <rect x={gx + 2} y={T} width={gw - 4} height={H - T - B} rx={4} className="mfc-lit" />}
          {funds.map((f, i) => { const v = f.ret[p].v; const x = gx + (gw - bw * funds.length - 2 * (funds.length - 1)) / 2 + i * (bw + 2);
            if (v == null) return <text key={f.code} x={x + bw / 2} y={Y(0) - 4} textAnchor="middle" {...tip(`${f.short}, ${PL[pi]}`, `Return\tno figure`, f.ret[p].why)}>·</text>;
            const y0 = Y(Math.max(0, v)), h = Math.abs(Y(v) - Y(0));
            return <rect key={f.code} x={x} y={y0} width={bw} height={Math.max(1, h)} rx={2} fill={f.color} opacity={faded(f) ? 0.25 : 1} {...tip(`${f.short}, ${PL[pi]}`, `Return\t${sgn(v)}`)} />; })}
          <text x={gx + gw / 2} y={H - 6} textAnchor="middle" className={period === p ? "mfc-on" : ""}>{PL[pi]}</text></g>; })}
        <line x1={L} x2={W} y1={Y(0)} y2={Y(0)} stroke="var(--mfc-t3)" />
      </svg>;
    }}</Viz>
  );
}

/** Return against risk over 3 years, with average lines and the shaded "more return, steadier" corner. */
export function Scatter({ funds, faded }: { funds: Fund[]; faded: (f: Fund) => boolean }) {
  const pts = funds.filter((f) => f.ret["3y"].v != null && f.vol3y.v != null);
  if (pts.length < 1) return <p className="mfc-muted mfc-small">No compared scheme has both a 3-year return and a 3-year volatility yet.</p>;
  return (
    <Viz h={300} aria="3-year return against 3-year volatility">{(W) => {
      const H = 300, L = 40, R = 16, T = 16, B = 34;
      const xs = pts.map((f) => f.vol3y.v!), ys = pts.map((f) => f.ret["3y"].v!);
      const x0 = Math.floor(Math.min(...xs) - 1), x1 = Math.ceil(Math.max(...xs) + 1), y0 = Math.floor(Math.min(...ys) - 1), y1 = Math.ceil(Math.max(...ys) + 1);
      const X = (v: number) => L + ((W - L - R) * (v - x0)) / (x1 - x0), Y = (v: number) => T + ((H - T - B) * (y1 - v)) / (y1 - y0);
      const mx = xs.reduce((a, b) => a + b) / xs.length, my = ys.reduce((a, b) => a + b) / ys.length;
      const lab = pts.map((f) => ({ f, px: X(f.vol3y.v!), py: Y(f.ret["3y"].v!), ly: undefined as number | undefined })).sort((a, b) => a.py - b.py);
      for (let i = 1; i < lab.length; i++) if (Math.abs(lab[i].py - lab[i - 1].py) < 15 && Math.abs(lab[i].px - lab[i - 1].px) < 90) lab[i].ly = (lab[i - 1].ly ?? lab[i - 1].py) + 15;
      return <svg width={W} height={H}>
        <rect x={L} y={T} width={Math.max(0, X(mx) - L)} height={Math.max(0, Y(my) - T)} className="mfc-q1" />
        <text x={L + 6} y={T + 14} className="mfc-q">More return, steadier</text>
        <text x={W - R - 6} y={H - B - 8} textAnchor="end" className="mfc-q">Less return, bumpier</text>
        {niceTicks(y0, y1, 4).map((t) => <g key={"y" + t}><line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} stroke="var(--mfc-line)" /><text x={L - 6} y={Y(t) + 4} textAnchor="end">{t}%</text></g>)}
        {niceTicks(x0, x1, 4).map((t) => <text key={"x" + t} x={X(t)} y={H - B + 16} textAnchor="middle">{t}%</text>)}
        <text x={(L + W - R) / 2} y={H - 4} textAnchor="middle" className="mfc-ax">Volatility, 3 years (ups and downs)</text>
        <line x1={X(mx)} x2={X(mx)} y1={T} y2={H - B} stroke="var(--mfc-t3)" strokeDasharray="3 4" />
        <line x1={L} x2={W - R} y1={Y(my)} y2={Y(my)} stroke="var(--mfc-t3)" strokeDasharray="3 4" />
        {lab.map(({ f, px, py, ly }) => { const right = px > W - 110; return (
          <g key={f.code} className="mfc-sp" opacity={faded(f) ? 0.3 : 1} {...tip(f.short, `3 years, a year\t${sgn(f.ret["3y"].v!)}`, `Volatility, 3 years\t${nf(f.vol3y.v!, 2)}%`, `Return per 1% of swing\t${nf(f.ret["3y"].v! / f.vol3y.v!, 2)}`)}>
            {markPath(f.shape, px, py, f.color, 7)}<text x={px + (right ? -12 : 12)} y={(ly ?? py) + 4} textAnchor={right ? "end" : "start"} className="mfc-pl">{f.short}</text></g>); })}
      </svg>;
    }}</Viz>
  );
}

/** Rupees a year on ₹1 lakh: Regular (full bar) and Direct (thin bar) per scheme, from the facts' expense ratios. */
export function CostBars({ funds }: { funds: Fund[] }) {
  const vals = funds.flatMap((f) => [f.terReg.v, f.terDir.v]).filter((v): v is number => v != null);
  if (!vals.length) return <p className="mfc-muted mfc-small">No compared scheme has an expense ratio on file yet.</p>;
  const mx = Math.max(...vals) * 1000 || 1;
  return (
    <Viz h={12 + funds.length * 52} aria="Yearly cost on one lakh rupees, Regular and Direct">{(W) => {
      const L = Math.min(130, W * 0.32), R = 92, w = (v: number) => Math.max(2, ((W - L - R) * v) / mx);
      return <svg width={W} height={12 + funds.length * 52}>{funds.map((f, i) => {
        const y = 8 + i * 52, rg = f.terReg.v != null ? f.terReg.v * 1000 : null, dr = f.terDir.v != null ? f.terDir.v * 1000 : null;
        return <g key={f.code}>
          <text x={0} y={y + 14} className="mfc-nm">{f.short.length > 18 ? f.short.slice(0, 17) + "…" : f.short}</text>
          {rg != null ? <><rect x={L} y={y} width={w(rg)} height={16} rx={3} fill={f.color} {...tip(f.short, `Regular\t₹${nf(rg, 0)} a year`, dr != null ? `Direct\t₹${nf(dr, 0)} a year` : null, dr != null ? `Less with Direct\t₹${nf(rg - dr, 0)} a year` : null)} />
            <text x={L + w(rg) + 6} y={y + 12} className="mfc-vl">₹{nf(rg, 0)} Regular</text></>
            : <text x={L} y={y + 12} className="mfc-vs" {...tip(f.short, "Regular\tno figure", f.terReg.why)}>Regular: not on file</text>}
          {dr != null ? <><rect x={L} y={y + 20} width={w(dr)} height={10} rx={3} fill={f.color} opacity={0.45} {...tip(f.short, `Direct\t₹${nf(dr, 0)} a year`)} />
            <text x={L + w(dr) + 6} y={y + 29} className="mfc-vs">₹{nf(dr, 0)} Direct</text></>
            : <text x={L} y={y + 29} className="mfc-vs" {...tip(f.short, "Direct\tno figure", f.terDir.why)}>Direct: not on file</text>}
        </g>; })}</svg>;
    }}</Viz>
  );
}

/** Horizontal bars, one per scheme, for any one measure; the leader is marked "leads". Schemes with no figure are listed with the reason. */
export function Bars({ funds, get, fmt, label, low, abs, sort, signed, extra, leadWord = "leads" }: {
  funds: Fund[]; get: (f: Fund) => { v: number | null; why: string | null }; fmt: (v: number) => string; label: string; low?: boolean; abs?: boolean; sort?: boolean; signed?: boolean;
  extra?: (f: Fund) => string | null; leadWord?: string | null;
}) {
  const have = funds.filter((f) => get(f).v != null), miss = funds.filter((f) => get(f).v == null);
  const k = (f: Fund) => (abs ? Math.abs(get(f).v!) : get(f).v!);
  const mx = Math.max(...have.map((f) => Math.abs(get(f).v!)), 0) || 1;
  const lead = have.length > 1 ? (low ? Math.min(...have.map(k)) : Math.max(...have.map(k))) : null;
  const order = sort ? [...have].sort((a, b) => (low ? k(a) - k(b) : k(b) - k(a)) || a.slot - b.slot) : have;
  return (
    <div className="mfc-bars">
      {order.map((f) => { const v = get(f).v!, isL = lead != null && Math.round(k(f) * 100) === Math.round(lead * 100) && !!leadWord; return (
        <div className="mfc-br" key={f.code} {...tip(f.short, `${label}\t${fmt(v)}`, isL ? "Leads the compared schemes on this past figure" : null, extra?.(f))}>
          <FName f={f} /><span className="mfc-bt"><i style={{ width: `${Math.max(2, (Math.abs(v) / mx) * 100)}%`, background: f.color }} /></span>
          <span className={"mfc-bv" + (signed ? (v < 0 ? " mfc-down" : v > 0 ? " mfc-up" : "") : "")}>{fmt(v)}{isL && <em>{leadWord}</em>}</span>
        </div>); })}
      {miss.map((f) => <div className="mfc-br mfc-brn" key={f.code}><FName f={f} /><span className="mfc-why">{get(f).why}</span></div>)}
    </div>
  );
}

/** The four score parts: one lane per scheme on a 0 to 100 strip with the label bands, so markers never overlap. `hl` lights one part. */
export function PartsLanes({ funds, hl = -1 }: { funds: Fund[]; hl?: number }) {
  const scored = funds.filter((f) => f.score.state === "ok");
  if (!scored.length) return null;
  const lane = 100 / (scored.length + 1);
  return (
    <div className="mfc-parts">{PARTS.map(([k, name], pi) => (
      <div key={k} className={"mfc-prow" + (hl >= 0 && hl !== pi ? " mfc-dimr" : "")}>
        <div className="mfc-pn"><b>{name}</b></div>
        <div className="mfc-pstrip">{[50, 65, 80].map((t) => <i key={t} className="mfc-pt" style={{ left: `${t}%` }} />)}
          {scored.map((f, i) => { const p = f.score.parts[pi]; return p.v == null ? null : (
            <span key={f.code} className="mfc-pm" style={{ left: `${p.v}%`, top: `${lane * (i + 1)}%` }} {...tip(`${f.short}: ${name}`, `Part score\t${nf(p.v, 1)}`, p.word ? `Reads\t${p.word}` : null)}>
              <svg width={14} height={14} viewBox="0 0 14 14" aria-hidden="true">{markPath(f.shape, 7, 7, f.color, 4.5)}</svg></span>); })}
        </div>
      </div>))}
    </div>
  );
}

/** A 1-year sparkline for a column head. */
export function Spark({ f }: { f: Fund }) {
  if (!f.spark) return <span className="mfc-spk mfc-spk-none" aria-hidden="true" />;
  const v = f.spark, lo = Math.min(...v), hi = Math.max(...v), w = 120, h = 28;
  const d = v.map((y, i) => `${i ? "L" : "M"}${((i / (v.length - 1)) * w).toFixed(1)} ${(h - 2 - ((y - lo) / (hi - lo || 1)) * (h - 4)).toFixed(1)}`).join("");
  return <svg className="mfc-spk" width={w} height={h} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" aria-hidden="true"><path d={d} fill="none" stroke={f.color} strokeWidth={1.5} vectorEffect="non-scaling-stroke" /></svg>;
}

/** Scroll a chart's parent into view after it mounts (phones: the panel stacks above the table). */
export function useScrollIntoView(on: boolean, ref: React.RefObject<HTMLElement | null>, key: unknown) {
  useEffect(() => { if (on && ref.current && window.matchMedia?.("(max-width:1100px)").matches) ref.current.scrollIntoView({ block: "start" }); }, [on, key]);   // eslint-disable-line react-hooks/exhaustive-deps
}
