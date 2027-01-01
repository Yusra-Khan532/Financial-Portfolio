// Phase 2 pack 01 (task #632): Market breadth inside Sector Pulse, step 1 "Today in one minute" (pack README §1 and §2; reference viewBreadth in p2c.js/p2L.js).
// A link under "N of every 100 stocks rising" and one band, closed by default with the answer in one line, opening to the past year and the company sizes.
// Every figure is the server's (lib/p2breadth.ts); each part lives in its own <div class="p2-root" data-p2="breadth"> and carries only p2 classes.
// Styles: styles/p2-breadth.css. Describes past prices; never advice.
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type PointerEvent as RPointerEvent, type ReactNode } from "react";
import {
  AVG_WORD, SIZE_WORD, above, avgTake, bandLine, dlabel, ends, hlTake, int, monthTicks, netSeries, netTake, pc, pts, signed, simpleWords, weeks,
  type Breadth, type BreadthSize, type Which,
} from "../../../lib/p2breadth";
import { Info } from "./Info";
import "../../../styles/p2-breadth.css";
import { NewTag } from "../../NewTag";

export const BAND_ID = "p2L-br";
export const LINK_TEXT = "How this has moved over a year, and by company size ↓";

/** The link under "N of every 100 stocks rising · N counted" (README §1): opens the band and scrolls to it. */
export function BreadthLink({ onOpen }: { onOpen: () => void }) {
  return (
    <div className="p2-root" data-p2="breadth">
      <button type="button" className="p2L-brl" aria-controls={BAND_ID} onClick={onOpen}>{LINK_TEXT}</button>
    </div>
  );
}

/** The band (README §2): full width, between the two columns and "Two pages, two time spans". The whole closed row is the button. */
export function BreadthBand({ b, open, onToggle, nifty, allStep = "3 All sectors", noun = "sector" }: { b: Breadth; open: boolean; onToggle: () => void; nifty: number | null;
  /** the page's All step, number and name ("3 All sectors"; "2 All groups" when the step bar has no Your step) */ allStep?: string; noun?: "sector" | "industry" }) {
  const line = bandLine(b);
  return (
    <div className="p2-root" data-p2="breadth">
      <div className="p2L-br" id={BAND_ID}>
        <button type="button" className="p2L-brh" aria-expanded={open} aria-controls="p2L-brb" onClick={onToggle}>
          <span className="p2L-brt">Market breadth</span><NewTag of="breadth" className="p2-new" />
          <span className="p2L-brs"><b>{line.rising}</b> of counted stocks rising{line.change ? `, ${line.change}` : ""} · <b>{line.above200}</b> above their 200-day average</span>
          <span className="p2L-grow" />
          <span className="p2L-bro">{open ? "Hide" : "Show a year of it"}</span><span className="p2L-cv" aria-hidden="true" />
        </button>
        <div className="p2L-brb" id="p2L-brb" hidden={!open}>{open && <BreadthBody b={b} nifty={nifty} allStep={allStep} noun={noun} />}</div>
      </div>
    </div>
  );
}

function Kpi({ label, tip, value, sub }: { label: string; tip: string; value: ReactNode; sub: ReactNode }) {
  return <div className="p2-kpi"><small className="p2-kl">{label}<Info text={tip} label={`About “${label}”`} /></small><b className="p2-kv">{value}</b><span className="p2-ks">{sub}</span></div>;
}
const cl = (v: number) => (v >= 0 ? "p2m-up" : "p2m-dn");

function BreadthBody({ b, nifty, allStep, noun }: { b: Breadth; nifty: number | null; allStep: string; noun: string }) {
  const { last, month } = ends(b);
  const tile = (k: Which, label: string, tip: string) => {
    const nw = above(last, k), mo = month ? above(month, k) : null;
    return <Kpi label={label} tip={tip} value={nw == null ? "—" : `${nw.toFixed(1)}%`}
      sub={nw != null && mo != null ? <><span className={cl(nw - mo)}>{pts(nw - mo)}</span> on a month ago</> : "no reading a month ago"} />;
  };
  const day = dlabel(last.d);
  return (
    <div className="p2-brb">
      <p className="p2-brw">After the {day} close · {int(b.traded)} counted stocks traded</p>
      <div className="p2-kpis">
        {tile(0, "Rising", "Above their own 20-day average. The same measure as “stocks rising” elsewhere on this page.")}
        {tile(1, "Above 50-day average", "Share of counted stocks closing above their own 50-day average: the trend of the last few months.")}
        {tile(2, "Above 200-day average", "Share of counted stocks closing above their own 200-day average: the long-term trend.")}
        <Kpi label="Rose · fell" tip="Counted stocks that closed higher, and lower, than the session before." value={<><span className="p2m-up">{int(last.rose)}</span> <em className="p2-sl">/</em> <span className="p2m-dn">{int(last.fell)}</span></>} sub={`on ${day}`} />
        <Kpi label="52-week highs · lows" tip="Counted stocks that reached a new 52-week high, or a new 52-week low, that session." value={<><span className="p2m-up">{int(last.hi52)}</span> <em className="p2-sl">/</em> <span className="p2m-dn">{int(last.lo52)}</span></>} sub={`new on ${day}`} />
      </div>
      <div className="p2-read"><b>In simple words.</b> {simpleWords(b, nifty)}</div>
      <BreadthChart b={b} />
      <SizeTable b={b} allStep={allStep} noun={noun} />
      <p className="p2-foot">Describes past prices; not a forecast and not a recommendation. The list of counted stocks is today’s; it is reviewed once a month.</p>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the chart
type Mode = "avg" | "ad" | "hl";
function Seg<T extends string | number>({ name, opts, cur, onPick, small }: { name: string; opts: [T, string][]; cur: T; onPick: (v: T) => void; small?: boolean }) {
  return <div className={"p2-seg" + (small ? " p2m-sm" : "")} role="group" aria-label={name}>{opts.map(([k, t]) =>
    <button key={String(k)} type="button" className="p2-sb" aria-pressed={k === cur} onClick={() => onPick(k)}>{t}</button>)}</div>;
}
function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [w, setW] = useState(0);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    setW(el.clientWidth);
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setW(el.clientWidth));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, w];
}
const phone = () => typeof window !== "undefined" && window.innerWidth < 760;

export function BreadthChart({ b }: { b: Breadth }) {
  const [mode, setMode] = useState<Mode>("avg");
  const [ma, setMa] = useState<Which>(1);
  const [per, setPer] = useState(0);
  const [host, hostW] = useWidth<HTMLDivElement>();
  const [tip, setTip] = useState<{ j: number; x: number; y: number } | null>(null);
  useEffect(() => setTip(null), [mode, ma, per]);
  const days = useMemo(() => (per ? b.days.slice(Math.max(0, b.days.length - per)) : b.days), [b.days, per]);
  const N = days.length;
  const W = Math.max(300, (hostW || 700) - 24), Hh = phone() ? 220 : 280, pl = 50, pr = 10, pt = 12, pb = 26, iw = W - pl - pr, ih = Hh - pt - pb;
  const X = (i: number) => pl + (N > 1 ? (i * iw) / (N - 1) : iw / 2);
  // month labels that stay readable: every month for 3 or 6 months on a desktop, otherwise every second (every third on a phone for a year), always counting from January
  const step = N < 140 ? (phone() ? 2 : 1) : phone() ? 3 : 2;
  const ticks = monthTicks(days).filter((t) => (+days[t.i].d.slice(5, 7) - 1) % step === 0);
  const wk = useMemo(() => weeks(days), [days]);
  const ns = useMemo(() => netSeries(days), [days]);
  let take: ReactNode = null, legend: ReactNode = null;
  const g: ReactNode[] = [];
  if (mode === "avg") {
    const Y = (v: number) => pt + ih - (v / 100) * ih;
    [0, 25, 50, 75, 100].forEach((v) => g.push(<g key={"y" + v}><line x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} className={v === 50 ? "p2m-mid" : "p2m-grid"} /><text x={pl - 6} y={Y(v) + 4} textAnchor="end" className="p2m-ax">{v}%</text></g>));
    let d = "";
    days.forEach((r, j) => { const v = above(r, ma); if (v == null) return; d += (d ? "L" : "M") + X(j).toFixed(1) + " " + Y(v).toFixed(1); });
    g.push(<path key="ln" d={d} fill="none" className="p2m-line" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />);
    const t = avgTake(b, ma);
    take = t && <><b>{t.bold}</b>{t.rest}</>;
    legend = <div className="p2-leg"><span className="p2-lg"><i className="p2m-sw p2m-gold" />{["Share of counted stocks rising (above their 20-day average)", "Share above their own 50-day average", "Share above their own 200-day average"][ma]}</span><span className="p2-lg"><i className="p2m-sw p2m-dash" />Half of all stocks</span></div>;
  } else if (mode === "ad") {
    const mx = Math.max(250, Math.ceil(Math.max(...ns.net.map((v) => Math.abs(v)), 1) / 250) * 250), Y = (v: number) => pt + ih / 2 - (v / mx) * (ih / 2), z = Y(0), bw = Math.max(1, iw / N - 1);
    [-mx, -mx / 2, 0, mx / 2, mx].forEach((v) => g.push(<g key={"y" + v}><line x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} className={v === 0 ? "p2m-mid" : "p2m-grid"} /><text x={pl - 6} y={Y(v) + 4} textAnchor="end" className="p2m-ax">{signed(v)}</text></g>));
    ns.net.forEach((v, j) => g.push(<rect key={"b" + j} x={(X(j) - bw / 2).toFixed(1)} y={Y(Math.max(v, 0)).toFixed(1)} width={bw.toFixed(1)} height={Math.max(0.5, Math.abs(Y(v) - z)).toFixed(1)} className={v >= 0 ? "p2m-fup" : "p2m-fdn"} opacity={0.22} />));
    let d2 = "", f0 = -1;
    ns.avg.forEach((v, j) => { if (v == null) return; if (f0 < 0) f0 = j; d2 += (d2 ? "L" : "M") + X(j).toFixed(1) + " " + Y(v).toFixed(1); });
    if (d2) {
      const ar = `${d2}L${X(N - 1).toFixed(1)} ${z.toFixed(1)}L${X(f0).toFixed(1)} ${z.toFixed(1)}Z`;
      g.push(<defs key="defs"><clipPath id="p2m-cu"><rect x={0} y={0} width={W} height={z} /></clipPath><clipPath id="p2m-cd"><rect x={0} y={z} width={W} height={Hh - z} /></clipPath></defs>,
        <path key="au" d={ar} className="p2m-fup" opacity={0.26} clipPath="url(#p2m-cu)" />, <path key="ad" d={ar} className="p2m-fdn" opacity={0.26} clipPath="url(#p2m-cd)" />,
        <path key="lu" d={d2} fill="none" className="p2m-sup" strokeWidth={2.2} strokeLinejoin="round" clipPath="url(#p2m-cu)" />,
        <path key="ld" d={d2} fill="none" className="p2m-sdn" strokeWidth={2.2} strokeLinejoin="round" clipPath="url(#p2m-cd)" />);
    }
    g.push(<text key="t1" x={pl + 8} y={pt + 14} className="p2m-ax p2m-zl">More rose ↑</text>, <text key="t2" x={pl + 8} y={pt + ih - 6} className="p2m-ax p2m-zl">More fell ↓</text>);
    const t = netTake(days);
    take = t && <>{t.lead}<b>{t.bold}</b>{t.rest}</>;
    legend = <div className="p2-leg"><span className="p2-lg"><i className="p2m-sw p2m-ln p2m-gup" />10-session average: more rose</span><span className="p2-lg"><i className="p2m-sw p2m-ln p2m-gdn" />10-session average: more fell</span><span className="p2-lg"><i className="p2m-sw p2m-faint" />Each day</span></div>;
  } else {
    const m2 = Math.max(100, Math.ceil(Math.max(...wk.map((w) => Math.max(w.hi, w.lo)), 1) / 100) * 100), Y = (v: number) => pt + ih / 2 - (v / m2) * (ih / 2);
    [-m2, -m2 / 2, 0, m2 / 2, m2].forEach((v) => g.push(<g key={"y" + v}><line x1={pl} x2={W - pr} y1={Y(v)} y2={Y(v)} className={v === 0 ? "p2m-mid" : "p2m-grid"} /><text x={pl - 6} y={Y(v) + 4} textAnchor="end" className="p2m-ax">{v ? int(Math.abs(v)) : "0"}</text></g>));
    wk.forEach((w, q) => {
      const x0 = X(w.a) - (iw / N) * 0.45, x1 = X(w.b) + (iw / N) * 0.45, bw3 = Math.max(2, (x1 - x0) * 0.78), xc = (x0 + x1) / 2 - bw3 / 2;
      g.push(<rect key={"h" + q} x={xc.toFixed(1)} y={Y(w.hi).toFixed(1)} width={bw3.toFixed(1)} height={Math.max(0.5, Y(0) - Y(w.hi)).toFixed(1)} rx={1.5} className="p2m-fup" opacity={0.9} />,
        <rect key={"l" + q} x={xc.toFixed(1)} y={(Y(0) + 1).toFixed(1)} width={bw3.toFixed(1)} height={Math.max(0.5, Y(-w.lo) - Y(0)).toFixed(1)} rx={1.5} className="p2m-fdn" opacity={0.9} />);
    });
    g.push(<text key="t1" x={pl + 8} y={pt + 14} className="p2m-ax p2m-zl">New highs ↑</text>, <text key="t2" x={pl + 8} y={pt + ih - 6} className="p2m-ax p2m-zl">New lows ↓</text>);
    const t = hlTake(wk);
    take = t && <>Last 4 weeks: <b>{int(t.h4)} new 52-week highs</b> and <b>{int(t.l4)} new lows</b>{t.rest}</>;
    legend = <div className="p2-leg"><span className="p2-lg"><i className="p2m-sw p2m-gup" />New 52-week highs in the week</span><span className="p2-lg"><i className="p2m-sw p2m-gdn" />New 52-week lows in the week</span></div>;
  }
  const move = (e: RPointerEvent<SVGRectElement>) => {
    const svg = e.currentTarget.ownerSVGElement, hb = host.current;
    if (!svg || !hb || !Number.isFinite(e.clientX)) return;
    const r = svg.getBoundingClientRect(), j = Math.max(0, Math.min(N - 1, Math.round((((e.clientX - r.left) * W) / r.width - pl) / iw * (N - 1))));
    setTip({ j, x: (X(j) / W) * r.width + (r.left - hb.getBoundingClientRect().left), y: e.clientY - hb.getBoundingClientRect().top });
  };
  const tipBody = (j: number): ReactNode => {
    const a = days[j];
    if (mode === "hl") {
      const w = wk.find((x) => j >= x.a && j <= x.b) ?? { a: j, b: j, hi: a.hi52, lo: a.lo52, k: a.d };
      return <><b className="p2-tt">Week to {dlabel(days[w.b].d, true)}</b><span className="p2-tr p2m-mut">{w.b - w.a + 1} session{w.b > w.a ? "s" : ""}</span>
        <span className="p2-tr">New 52-week highs <em className="p2m-up">{int(w.hi)}</em></span><span className="p2-tr">New 52-week lows <em className="p2m-dn">{int(w.lo)}</em></span></>;
    }
    const av = ns.avg[j];
    return <><b className="p2-tt">{dlabel(a.d, true)}</b>
      {mode === "avg" ? <><span className="p2-tr">Rising <em>{pc(a.a20, a.n)}</em></span><span className="p2-tr">Above 50-day <em>{pc(a.a50, a.n)}</em></span><span className="p2-tr">Above 200-day <em>{pc(a.a200, a.n200)}</em></span></>
        : <><span className="p2-tr">Rose <em className="p2m-up">{int(a.rose)}</em></span><span className="p2-tr">Fell <em className="p2m-dn">{int(a.fell)}</em></span>{av != null && <span className="p2-tr">10-session average <em>{signed(Math.round(av))}</em></span>}</>}
      <span className="p2-tr p2m-mut">{int(a.n)} stocks traded</span></>;
  };
  const hostWidth = host.current?.clientWidth ?? W;
  return (
    <>
      <div className="p2-row p2-ctl">
        <Seg name="Chart" opts={[["avg", "Above averages"], ["ad", "Rose minus fell"], ["hl", "Highs and lows"]]} cur={mode} onPick={setMode} />
        <span className="p2-sp" />
        {mode === "avg" && <Seg name="Average" small opts={[[0, "Rising (20-day)"], [1, "50-day"], [2, "200-day"]] as [Which, string][]} cur={ma} onPick={setMa} />}
        <label className="p2m-per"><span className="p2-pl">Period</span><select className="p2-sel" value={per} onChange={(e) => setPer(+e.target.value)}>
          <option value={63}>3 months</option><option value={126}>6 months</option><option value={0}>1 year</option></select></label>
      </div>
      <div className="p2-chart" ref={host} onPointerLeave={() => setTip(null)}>
        <p className="p2m-take">{take}</p>
        {legend}
        <svg className="p2-svg" viewBox={`0 0 ${W} ${Hh}`} width={W} height={Hh} role="img" aria-label={`Market breadth over the ${per === 63 ? "past 3 months" : per === 126 ? "past 6 months" : "past year"}: ${mode === "avg" ? `share ${AVG_WORD[ma]}` : mode === "ad" ? "stocks that rose minus stocks that fell" : "new 52-week highs and lows, week by week"}`}>
          {g}
          {ticks.map((t) => <text key={"x" + t.i} x={X(t.i).toFixed(1)} y={Hh - 6} textAnchor="middle" className="p2m-ax">{t.label}</text>)}
          {tip && <line className="p2m-cross" x1={X(tip.j)} x2={X(tip.j)} y1={pt} y2={pt + ih} />}
          <rect className="p2m-hit" x={pl} y={pt} width={iw} height={ih} fill="transparent" onPointerMove={move} onPointerDown={move} />
        </svg>
        {tip && <div className="p2-tip" role="status" style={tipPos(tip.x, tip.y, hostWidth)}>{tipBody(tip.j)}</div>}
      </div>
    </>
  );
}
function tipPos(x: number, y: number, w: number): React.CSSProperties {
  const tw = 200, left = x + 14 + tw > w - 4 ? Math.max(4, x - tw - 14) : x + 14;
  return { left, top: Math.max(4, y - 110) };
}

// ------------------------------------------------------------------------------------------------ by company size
function Spark({ vals }: { vals: (number | null)[] }) {
  const w = 96, h = 26, n = vals.length;
  let d = "";
  vals.forEach((v, i) => { if (v == null) return; d += (d ? " " : "") + ((i * (w - 2)) / Math.max(1, n - 1) + 1).toFixed(1) + "," + (h - 1 - (v / 100) * (h - 2)).toFixed(1); });
  const mid = (h - 1 - 0.5 * (h - 2)).toFixed(1);
  return <svg className="p2-spark" width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden="true"><line x1={0} x2={w} y1={mid} y2={mid} className="p2m-half" /><polyline points={d} fill="none" className="p2m-spl" strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" /></svg>;
}
const goStep3 = () => document.dispatchEvent(new CustomEvent("finlit:step", { detail: "all" }));

function SizeTable({ b, allStep, noun }: { b: Breadth; allStep: string; noun: string }) {
  const day = dlabel(ends(b).last.d);
  const th = (t: string, tip: string, left = false) => <th className={"p2-th" + (left ? "" : " p2m-r")} scope="col">{t}<Info text={tip} label={`About “${t}”`} /></th>;
  const row = (z: BreadthSize) => {
    const a50 = above(z, 1), ch = a50 != null && z.a50_month_ago_pct != null ? a50 - z.a50_month_ago_pct : null;
    const p0 = (v: number | null) => (v == null ? "—" : `${v.toFixed(0)}%`);
    return (
      <tr key={z.band} className="p2-trw">
        <th className="p2-td p2m-name" scope="row">{SIZE_WORD[z.band]}</th>
        <td className="p2-td p2m-r">{int(z.n)}</td>
        <td className="p2-td p2m-r">{p0(above(z, 0))}</td>
        <td className="p2-td p2m-r p2m-bar"><span className="p2-hb" aria-hidden="true"><i className="p2-hbf" style={{ width: `${(a50 ?? 0).toFixed(1)}%` }} /><b className="p2-hbm" /></span><span>{p0(a50)}</span></td>
        <td className={"p2-td p2m-r" + (ch == null ? "" : " " + cl(ch))}>{ch == null ? "—" : pts(ch)}</td>
        <td className="p2-td p2m-r">{p0(above(z, 2))}</td>
        <td className="p2-td p2m-r"><span className="p2m-up">{int(z.rose)}</span> · <span className="p2m-dn">{int(z.fell)}</span></td>
        <td className="p2-td p2m-r"><span className="p2m-up">{int(z.hi52)}</span> · <span className="p2m-dn">{int(z.lo52)}</span></td>
        <td className="p2-td p2m-r p2m-spk"><Spark vals={z.a50_3m_pct} /></td>
      </tr>
    );
  };
  return (
    <>
      <div className="p2-row p2-szh"><h3 className="p2-h3">By company size</h3><Info text="Sizes by FinLit’s rule, the same as in this page’s footnote." label="About “By company size”" /><span className="p2-sp" />
        <button type="button" className="p2-lk" onClick={goStep3}>By {noun}: the bars in {allStep}</button></div>
      <div className="p2-tw" role="region" aria-label="Market breadth by company size" tabIndex={0}>
        <table className="p2-t">
          <thead><tr className="p2-trw">
            {th("Company size", "Sizes by FinLit’s rule, the same as in this page’s footnote.", true)}{th("Stocks", "Counted stocks of this size that traded on " + day + ".")}{th("Rising", "Share above their own 20-day average.")}{th("Above 50-day", "Share above their own 50-day average.")}
            {th("50-day vs a month ago", "Change in points against the close a month earlier.")}{th("Above 200-day", "Share above their own 200-day average.")}
            {th("Rose · fell", `Closed higher, and lower, than the session before, on ${day}.`)}{th("Highs · lows", `New 52-week highs and lows on ${day}.`)}
            {th("50-day, 3 months", "Share above the 50-day average for each of the last 60 sessions; the faint line is half.")}
          </tr></thead>
          <tbody>{b.sizes.map(row)}</tbody>
        </table>
      </div>
      <p className="p2-note">Last column: share above the 50-day average over the past three months; the faint line is half.{b.unsized > 0 ? ` ${int(b.unsized)} counted ${b.unsized === 1 ? "stock has" : "stocks have"} no market value on file and ${b.unsized === 1 ? "is" : "are"} not in a size.` : ""}</p>
    </>
  );
}
