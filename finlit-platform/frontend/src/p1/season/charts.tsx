// Task #621, pack 03 (Seasonality and cycles): the two charts of the page. Each draws at its box's real width, so its 12px labels stay 12px on a
// phone; there is no site enlarge arrow (Phase 1 parts carry only p1 classes), and every figure is also written in a table on the page.
// MonthBars: per month the average move (bar), every full year (a dot), a thin line from the worst year to the best, "N/4" years higher under
// the month, NOW and NEXT shaded, and a compared index as a gold bar; hovering or focusing a month lists every year.
// CycleLine: a sector's 12-month move minus the NIFTY 500's, shaded green above zero (leading) and red below (lagging).
import { useId, useLayoutEffect, useRef, useState } from "react";
import { MON, MONL, pc, tone, val, type Series } from "./data";

const H = 320, L = 52, R = 10, B = 34;

/** The chart box's width in CSS pixels (1000 until measured): each chart draws at 1:1, so its 12px labels stay 12px and never crowd on a phone. */
function useWidth(on = true): [React.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(1000);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const set = () => { const x = Math.round(el.clientWidth); if (x > 0) setW(Math.max(300, x)); };
    set();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, [on]);
  return [ref, w];
}

export function MonthBars({ s, cmp, years, now, next }: { s: Series; cmp: Series | null; years: number[]; now: number; next: number }) {
  const [hover, setHover] = useState<number | null>(null);
  const [box, W] = useWidth();
  const L = W < 600 ? 44 : 52;                       // MonthBars' own left margin: a little narrower on a phone
  const gw = (W - L - R) / 12;
  const narrow = gw < 44, T = narrow ? 42 : 26;       // a narrow month: NOW and NEXT on two rows, so they never overlap
  const all: number[] = [0];
  years.forEach((y) => { for (let m = 1; m <= 12; m++) { const v = s.months.find((x) => x.y === y && x.m === m)?.pct; if (v != null) all.push(v); } });
  if (cmp) cmp.stats.forEach((x) => { if (x.avg != null) all.push(x.avg); });
  let lo = Math.min(...all), hi = Math.max(...all);
  const pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
  const Y = (v: number) => T + ((hi - v) / (hi - lo)) * (H - T - B);
  const step = [1, 2, 2.5, 5, 10, 20].find((q) => (hi - lo) / q <= 8) ?? 20;
  const ticks: number[] = []; for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) ticks.push(+t.toFixed(4));
  const full = (y: number, m: number) => s.months.find((x) => x.y === y && x.m === m)?.pct ?? null;
  const tipM = hover;
  return (
    <>
      <div className="p1sn-chart" ref={box} onMouseLeave={() => setHover(null)}>
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Average move of ${s.name} in each month, with every year shown`} className="p1sn-svg">
          {[now, next].map((m, k) => <g key={k}>
            <rect x={L + (m - 1) * gw} y={narrow ? 2 : T - 20} width={gw} height={H - B - (narrow ? 2 : T - 20)} className="p1sn-nowbg" />
            <text x={Math.min(W - R - 16, Math.max(L + 16, L + (m - 1) * gw + gw / 2))} y={narrow ? (k ? 32 : 16) : T - 7} textAnchor="middle" fontSize="12" fontWeight="700" className="p1sn-gold">{k ? "NEXT" : "NOW"}</text></g>)}
          {ticks.map((t) => <g key={t}>
            <line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} className={Math.abs(t) < 1e-9 ? "p1sn-zero" : "p1sn-grid"} />
            <text x={L - 6} y={Y(t) + 4} fontSize="12" textAnchor="end" className="p1sn-axis">{pc(t, step < 1 ? 1 : step % 1 ? 1 : 0)}</text></g>)}
          {MON.map((name, i) => {
            const st = s.stats[i], cx = L + i * gw + gw / 2, bw = gw * (cmp ? 0.3 : 0.44), x0 = cmp ? cx - bw - 2 : cx - bw / 2, lx = cmp ? cx - bw / 2 - 2 : cx;
            const c = cmp?.stats[i]?.avg ?? null;
            return <g key={name}>
              {st.avg != null && <rect x={x0} y={Math.min(Y(st.avg), Y(0))} width={bw} height={Math.max(1, Math.abs(Y(st.avg) - Y(0)))} rx="3" className={st.avg >= 0 ? "p1sn-up" : "p1sn-dn"} />}
              {st.min != null && st.max != null && <line x1={lx} x2={lx} y1={Y(st.min)} y2={Y(st.max)} className="p1sn-range" />}
              {years.map((y) => { const v = full(y, i + 1); return v == null ? null : <circle key={y} cx={lx} cy={Y(v)} r="3.6" className="p1sn-dot" data-y={y} data-m={i + 1}><title>{`${name} ${y}: ${pc(v)}`}</title></circle>; })}
              {c != null && <rect x={cx + 2} y={Math.min(Y(c), Y(0))} width={bw} height={Math.max(1, Math.abs(Y(c) - Y(0)))} rx="3" className="p1sn-cmp" />}
              <text x={cx} y={H - 20} fontSize="12" fontWeight="600" textAnchor="middle" className="p1sn-cnt">{st.n ? `${st.up}/${st.n}` : ""}</text>
              <text x={cx} y={H - 5} fontSize="12" textAnchor="middle" className="p1sn-axis">{gw < 30 ? name[0] : name}</text>
              <rect x={L + i * gw} y={0} width={gw} height={H} fill="transparent" tabIndex={0} role="button" aria-label={`${MONL[i]}: every year`}
                onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} className="p1sn-hit" />
            </g>;
          })}
        </svg>
        {tipM != null && <div className="p1sn-tip" role="status" style={{ left: `${Math.min(78, Math.max(2, ((L + tipM * gw + gw / 2) / W) * 100 + (tipM > 5 ? -24 : 3)))}%` }}>
          <b>{MONL[tipM]}</b>
          <div><span>Average</span><b className={tone(s.stats[tipM].avg)}>{pc(s.stats[tipM].avg)}</b></div>
          {years.map((y) => <div key={y}><span>{y}</span><b className={tone(full(y, tipM + 1))}>{pc(full(y, tipM + 1))}</b></div>)}
          {s.months.filter((x) => x.m === tipM + 1 && !years.includes(x.y)).map((x) => <div key={x.y} className="p1m-part"><span>{x.y}, not in the average</span><b className={tone(x.pct)}>{pc(x.pct)}</b></div>)}
          {s.so_far && s.so_far.m === tipM + 1 && <div className="p1m-part"><span>{s.so_far.y} so far, not in the average</span><b className={tone(s.so_far.pct)}>{pc(val(s, s.so_far.y, tipM + 1))}</b></div>}
          {cmp && <div><span>{cmp.name}</span><b className={tone(cmp.stats[tipM].avg)}>{pc(cmp.stats[tipM].avg)}</b></div>}
        </div>}
        <p className="p1-xs p1-fnt">Under each month: years it ended higher, of the years shown. The thin line runs from the worst year to the best.</p>
      </div>
    </>
  );
}

const CH = 260, CB = 28, CT = 18;

export function CycleLine({ name, rel }: { name: string; rel: { month: string; pts: number }[] }) {
  const id = useId().replace(/:/g, "");
  const [box, W] = useWidth(rel.length >= 2);
  if (rel.length < 2) return <p className="p1-sm p1-mut">Not enough history yet for a 12-month line.</p>;
  const vals = rel.map((r) => r.pts);
  let lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
  const pad = (hi - lo) * 0.1 || 1; lo -= pad; hi += pad;
  const N = rel.length, X = (i: number) => L + (i * (W - L - 12)) / (N - 1), Y = (v: number) => CT + ((hi - v) / (hi - lo)) * (CH - CT - CB);
  const step = [5, 10, 20, 25, 50, 100].find((q) => (hi - lo) / q <= 7) ?? 100;
  const ticks: number[] = []; for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) ticks.push(t);
  const d = rel.map((r, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(r.pts).toFixed(1)}`).join("");
  const area = `M${X(0)} ${Y(0)}${rel.map((r, i) => `L${X(i).toFixed(1)} ${Y(r.pts).toFixed(1)}`).join("")}L${X(N - 1)} ${Y(0)}Z`;
  const lab = (m: string) => `${MON[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
  // the first and last month, and each December between, never closer than 80px to the label before it or to the last one
  const marks: { r: { month: string; pts: number }; i: number }[] = [];
  rel.forEach((r, i) => {
    if (i === N - 1) return;
    const prev = marks[marks.length - 1];
    if ((i === 0 || r.month.endsWith("-12")) && (!prev || X(i) - X(prev.i) >= 80) && X(N - 1) - X(i) >= 80) marks.push({ r, i });
  });
  marks.push({ r: rel[N - 1], i: N - 1 });
  return (
    <>
      <div className="p1sn-chart" ref={box}>
        <svg viewBox={`0 0 ${W} ${CH}`} role="img" aria-label={`${name}: 12-month move against the NIFTY 500, ${lab(rel[0].month)} to ${lab(rel[N - 1].month)}`} className="p1sn-svg">
          <defs>
            <clipPath id={`a${id}`}><rect x="0" y="0" width={W} height={Y(0)} /></clipPath>
            <clipPath id={`b${id}`}><rect x="0" y={Y(0)} width={W} height={CH} /></clipPath>
          </defs>
          {ticks.map((t) => <g key={t}>
            <line x1={L} x2={W - 12} y1={Y(t)} y2={Y(t)} className={t === 0 ? "p1sn-zero" : "p1sn-grid"} />
            <text x={L - 6} y={Y(t) + 4} fontSize="12" textAnchor="end" className="p1sn-axis">{pc(t, 0).replace(/%/g, " pt")}</text></g>)}
          <path d={area} className="p1sn-lead" clipPath={`url(#a${id})`} />
          <path d={area} className="p1sn-lag" clipPath={`url(#b${id})`} />
          <path d={d} className="p1sn-line" />
          <text x={L + 6} y={CT + 12} fontSize="12" fontWeight="700" className="p1sn-gtext">LEADING THE MARKET</text>
          <text x={L + 6} y={CH - CB - 6} fontSize="12" fontWeight="700" className="p1sn-rtext">LAGGING THE MARKET</text>
          {marks.map(({ r, i }) => <text key={r.month} x={X(i)} y={CH - 8} fontSize="12" textAnchor={i === 0 ? "start" : i === N - 1 ? "end" : "middle"} className="p1sn-axis">{lab(r.month)}</text>)}
          {rel.map((r, i) => <circle key={r.month} cx={X(i)} cy={Y(r.pts)} r="6" fill="transparent"><title>{`${lab(r.month)}: ${pc(r.pts).replace(/%/g, " pts")} against the NIFTY 500 over 12 months`}</title></circle>)}
        </svg>
      </div>
    </>
  );
}
