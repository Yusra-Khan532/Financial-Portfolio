import { NoteDot } from "../components/DotNote";
import { Children, cloneElement, isValidElement, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { HScroll } from "../components/HScroll";
import { ChartHelp } from "../components/ChartHelp";
import { Icon } from "../lib/icons";
import { useSection, type Financials } from "../lib/api";
import { MINUS, nf, num } from "../lib/format";
import { fyLabel, profitReality, type ProfitReality as PrModel } from "../lib/profitReality";
import { EarningsIntel } from "./EarningsIntel";
import "../styles/profitreality.css";
import { ChartZoom } from "../components/ChartZoom";
import { PeriodCut } from "./PeriodCut";   // task #660 (13-ph3)

/** Task #725 (change 12): a missing figure is "—" (em dash); "−" was a minus sign standing alone, which read as a negative. */
export const NA = "—";
const sn = (v: number | null, d = 0, suffix = "") => (v == null ? NA : (v < 0 ? MINUS : "") + nf(v, d) + suffix);
const sg = (v: number | null, suffix = "%") => (v == null ? NA : (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(v, 1) + suffix);
const tone = { Strong: "good", Mixed: "mid", "Needs a closer look": "bad" } as const;

/** Task #725 (change 44): the scale for the reported/normalized chart: zero included, about four steps of 1, 2, 2.5 or 5 × 10ⁿ. */
export function prScale(values: number[]): { top: number; bot: number; step: number; ticks: number[] } {
  const mx = Math.max(0, ...values), mn = Math.min(0, ...values);
  const raw = (mx - mn) / 4 || 1;
  const p = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= raw - 1e-9) ?? 10 * p;
  const top = Math.ceil(mx / step - 1e-9) * step, bot = Math.floor(mn / step + 1e-9) * step;
  const ticks: number[] = [];
  for (let v = bot; v <= top + step * 1e-6; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
  return { top, bot: top === bot ? bot - step : bot, step, ticks };
}
/** Whole crore with Indian grouping and a true minus sign. */
export const prIN = (v: number) => (Math.round(v) < 0 ? MINUS : "") + Math.abs(Math.round(v)).toLocaleString("en-IN");

function useBoxW(): [(el: HTMLDivElement | null) => void, number] {
  const [w, setW] = useState(640);
  const ro = useRef<ResizeObserver | null>(null);
  const ref = useCallback((el: HTMLDivElement | null) => {
    ro.current?.disconnect(); ro.current = null;
    if (!el) return;
    const r = Math.round(el.getBoundingClientRect().width); if (r > 0) setW(r);
    if (typeof ResizeObserver === "undefined") return;
    ro.current = new ResizeObserver(([e]) => { const v = Math.round(e.contentRect.width); if (v > 0) setW(v); });
    ro.current.observe(el);
  }, []);
  useEffect(() => () => ro.current?.disconnect(), []);
  return [ref, w];
}

/** Reported and normalized profit as paired bars on a ₹ Cr axis with grid lines; years sit below the chart and the normalized figure above each pair. */
export function PrBars({ ys }: { ys: PrModel["years"] }) {
  const [ref, W] = useBoxW();
  const rows = ys.map((y) => ({ y: y.period, r: y.netProfit, v: y.normalized }));
  const vals = rows.flatMap((x) => [x.r, x.v]).filter((v): v is number => v != null && Number.isFinite(v));
  const { top, bot, ticks } = prScale(vals.length ? vals : [0]);
  const phone = W < 480, H = phone ? 200 : 236;
  const ml = 8 + 7 * Math.max(...ticks.map((t) => prIN(t).length)), mr = 6, mt = 24, mb = 28;
  const pw = Math.max(40, W - ml - mr), ph = H - mt - mb;
  const Y = (v: number) => mt + ((top - v) / (top - bot || 1)) * ph;
  const gw = pw / Math.max(1, rows.length), bw = Math.max(8, Math.min(30, gw * 0.28)), showV = gw >= 64;
  return (
    <div ref={ref} className="pr-svgbox">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} aria-hidden="true" style={{ display: "block", overflow: "visible" }}>
        {ticks.map((v) => { const y = Y(v); return (<g key={v} className={v === 0 ? "pr-zero" : "pr-grid"}>
          <line x1={ml} x2={W - mr} y1={y} y2={y} stroke={v === 0 ? "var(--border-strong)" : "var(--border)"} strokeWidth={v === 0 ? 1.4 : 1} />
          <text x={ml - 8} y={y + 4} textAnchor="end" fontSize={12} fill="var(--faint)">{prIN(v)}</text></g>); })}
        <text className="pr-unit" x={0} y={mt - 12} fontSize={12} fill="var(--faint)">₹ Cr</text>
        {rows.map((x, i) => { const cx = ml + gw * (i + 0.5); const hi = Math.max(x.r ?? 0, x.v ?? 0, 0); return (<g key={x.y}>
          {([[x.r, "rep", cx - bw - 2, "Reported"], [x.v, "nrm", cx + 2, "Normalized"]] as const).map(([v, cls, bx, lab]) => v == null ? null : (
            <rect key={cls} className={"pr-r " + cls} x={bx} y={Y(Math.max(v, 0))} width={bw} height={Math.max(1, Y(Math.min(v, 0)) - Y(Math.max(v, 0)))} rx={3}><title>{`${fyLabel(x.y)} · ${lab} ₹${prIN(v)} Cr`}</title></rect>))}
          {x.v != null && (showV || i === rows.length - 1) && <text className="pr-val" x={cx} y={Y(hi) - 7} textAnchor="middle" fontSize={12} fontWeight={600} stroke="var(--s1)" strokeWidth={4} paintOrder="stroke">{prIN(x.v)}</text>}
          {(gw >= 40 || (rows.length - 1 - i) % 2 === 0) && <text className="pr-yr" x={cx} y={H - 8} textAnchor="middle" fontSize={12} fill="var(--muted)">{fyLabel(x.y)}</text>}
        </g>); })}
      </svg>
    </div>);
}

type El = React.ReactElement<{ className?: string; children?: React.ReactNode }>;
const isEl = (n: React.ReactNode): n is El => isValidElement(n);
const hasCls = (n: El, c: string) => (n.props.className ?? "").split(/\s+/).includes(c);
/** Task #725 (change 45): rows marked "sub" fold under the main row above them. An arrow button with a count opens them; a group holding a warning opens by itself. */
export function FoldRows({ children }: { children: React.ReactNode }) {
  const rows = Children.toArray(children).filter(isEl);
  const groups: { par: El; kids: El[] }[] = [];
  rows.forEach((r) => { if (hasCls(r, "sub") && groups.length) groups[groups.length - 1].kids.push(r); else groups.push({ par: r, kids: [] }); });
  const folds = groups.some((g) => g.kids.length);   // a row without a fold button lines its name up with those that have one
  return <>{groups.map((g, i) => <FoldGroup key={i} par={g.par} kids={g.kids} flat={folds} />)}</>;
}
function FoldGroup({ par, kids, flat }: { par: El; kids: El[]; flat?: boolean }) {
  const warn = kids.some((k) => Children.toArray(k.props.children).some((c) => isEl(c) && hasCls(c, "warn")));
  const [open, setOpen] = useState(warn);
  if (!kids.length) return flat ? cloneElement(par, { className: ((par.props.className ?? "") + " pr-flat").trim() }) : par;
  const cells = Children.toArray(par.props.children).filter(isEl);
  const lab = String(Children.toArray(cells[0]?.props.children).filter((c) => typeof c === "string").join("")).trim();
  const say = (open ? "Hide " : "Show ") + kids.length + " row" + (kids.length > 1 ? "s" : "") + " under " + lab;
  const tog = () => setOpen((o) => !o);
  const first = cloneElement(cells[0], {}, <>
    <button type="button" className="pr-rt" aria-expanded={open} aria-label={say} onClick={tog}><svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M3.5 2 6.5 5 3.5 8" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" /></svg></button>
    {cells[0].props.children}
    <span className="pr-rt-n" aria-hidden="true" onClick={tog}>{kids.length}</span></>);
  return <>
    {cloneElement(par, { className: ((par.props.className ?? "") + " pr-rpar" + (open ? " pr-ropen" : "")).trim() }, first, ...cells.slice(1))}
    {kids.map((k, i) => cloneElement(k as React.ReactElement<{ className?: string; hidden?: boolean }>, { key: i, hidden: !open, className: (k.props.className ?? "") + " pr-rkid" }))}
  </>;
}

type View = { r: PrModel; lender: boolean };
function dv(r: PrModel, lender: boolean) {
  const ys = r.years;
  return { ys, hasOneOff: ys.some((y) => y.exceptional != null || y.discontinued != null), hasOi: ys.some((y) => y.otherIncomeShare != null),
    hasWc: !lender && ys.some((y) => y.receivablesGrowth != null || y.inventoryGrowth != null), hasCash: !lender && ys.some((y) => y.cfoToProfit != null) };
}

/** The numbered parts of the Earnings & cash quality section, each drawn once: profit against cash, collections and stock, the one-off items and the clean profit. */
export function PrChart({ r, lender }: View) { const { ys, hasOneOff, hasOi } = dv(r, lender); return (<>
      <h4 className="pr-h">Reported profit against normalized profit<NoteDot>Exceptional items are taxed at the company's effective tax rate for that year (not below 0%, not above 40%; 25% when it cannot be worked out). A dash means nothing to remove or no data.</NoteDot></h4>
      <p className="pr-say">Normalized profit takes out discontinued operations, exceptional items after tax, and other income above {20}% of pre-tax profit. It is a cleaner guide to what the core business earns, not a forecast.</p>
      <ChartZoom label="Reported and normalized profit by year" className="cz-top">
      <div className="pr-chart pr-svg" role="img" aria-label={"Reported and normalized net profit by year: " + ys.map((y) => `${fyLabel(y.period)} reported ${sn(y.netProfit)}, normalized ${sn(y.normalized)}`).join("; ")}>
        <PrBars ys={ys} />
      </div>
      <p className="pr-legend"><i className="rep" />Reported<i className="nrm" />Normalized</p>
      </ChartZoom>
      <PeriodCut periods={ys.length}><HScroll head={<h4 className="pr-h">Year by year, ₹ crore</h4>} className="" zoomClass="cz-in" label="reported and normalized profit">
        <table className="pr-t pr-box pr-plain"><thead><tr><th className="fp-l">Item</th>{ys.map((y) => <th key={y.period}>{fyLabel(y.period)}</th>)}</tr></thead>
          <tbody><FoldRows>
            <tr><td className="fp-l">Reported net profit</td>{ys.map((y) => <td key={y.period}>{sn(y.netProfit)}</td>)}</tr>
            {hasOneOff && <tr className="sub"><td className="fp-l">less discontinued operations</td>{ys.map((y) => <td key={y.period}>{y.discontinued ? sn(y.discontinued) : NA}</td>)}</tr>}
            {hasOneOff && <tr className="sub"><td className="fp-l">less exceptional items (after tax)</td>{ys.map((y) => <td key={y.period}>{y.exceptionalAfterTax ? sn(y.exceptionalAfterTax) : NA}</td>)}</tr>}
            {hasOi && <tr className="sub"><td className="fp-l">less other income above threshold (after tax)</td>{ys.map((y) => <td key={y.period}>{y.otherIncomeAdjustment ? sn(y.otherIncomeAdjustment) : NA}</td>)}</tr>}
            <tr className="tot"><td className="fp-l">Normalized profit</td>{ys.map((y) => <td key={y.period}>{sn(y.normalized)}</td>)}</tr>
            {hasOi && <tr className="sub"><td className="fp-l">Other income share of pre-tax profit</td>{ys.map((y) => <td key={y.period} className={y.otherIncomeAdjustment ? "warn" : ""}>{y.otherIncomeShare == null ? NA : num(y.otherIncomeShare, 0) + "%"}</td>)}</tr>}
          </FoldRows></tbody></table>
      </HScroll></PeriodCut>


  </>); }
export function PrCash({ r, lender }: View) { const { ys, hasCash } = dv(r, lender); return (<>
      {lender ? null : hasCash ? (<>
                <PeriodCut periods={ys.length}><HScroll head={<h4 className="pr-h">Cash conversion</h4>} className="" zoomClass="cz-in" label="cash conversion">
          <table className="pr-t pr-box"><thead><tr><th className="fp-l">Item</th>{ys.map((y) => <th key={y.period}>{fyLabel(y.period)}</th>)}</tr></thead>
            <tbody>
              <tr><td className="fp-l">Net profit</td>{ys.map((y) => <td key={y.period}>{sn(y.netProfit)}</td>)}</tr>
              <tr><td className="fp-l">Operating cash flow</td>{ys.map((y) => <td key={y.period}>{sn(y.cfo)}</td>)}</tr>
              <tr className="tot"><td className="fp-l">Operating cash flow / profit</td>{ys.map((y) => <td key={y.period} className={y.cashGap ? "warn" : ""}>{y.cfoToProfit == null ? NA : sn(y.cfoToProfit * 100, 0, "%")}{y.cashGap && <sup className="pr-flag" title="Below 80% of profit">⚑</sup>}</td>)}</tr>
              <tr className="sub"><td className="fp-l">Free cash flow / profit</td>{ys.map((y) => <td key={y.period}>{y.fcfToProfit == null ? NA : sn(y.fcfToProfit * 100, 0, "%")}</td>)}</tr>
            </tbody></table>
        </HScroll></PeriodCut>
        <div className="pr-tiles" role="list">
          {r.cumulative && <div className={"pr-tile " + (r.cumulative.ratio != null && r.cumulative.ratio < 0.8 ? "warn" : "")} role="listitem"><span className="k">{r.cumulative.years}-year total</span><b>{rsCr(r.cumulative.cfo)} cash against {rsCr(r.cumulative.profit)} profit</b><small>{r.cumulative.ratio == null ? "Profit total is not positive" : r.cumulative.ratio < 0 ? `Operating cash flow was negative over the ${r.cumulative.years} years (${sn(r.cumulative.ratio * 100, 0, "%")} of profit)` : `Cash is ${num(r.cumulative.ratio * 100, 0)}% of profit`}</small></div>}
          <div className={"pr-tile " + (r.gapYears >= 2 ? "warn" : "")} role="listitem"><span className="k">Years below 80% cash conversion</span><b>{r.gapYears} of {r.gapEvaluated}</b><small>{r.gapYears >= 2 ? "The gap repeats" : "Not a repeated pattern"}</small></div>
        </div>
      </>) : <p className="faint pr-note">Operating cash flow was not reported for these years, so cash conversion cannot be shown.</p>}

  </>); }
const rsCr = (x: number | null) => (x == null ? "—" : `${x < 0 ? MINUS : ""}₹${num(Math.abs(x), 0)} Cr`);
export function PrOneOff({ r, lender }: View) { const { ys, hasOneOff } = dv(r, lender); void lender; return (<>
      {hasOneOff && (<>
                <PeriodCut periods={ys.length}><HScroll head={<h4 className="pr-h">One-off gains and losses</h4>} className="" zoomClass="cz-in" label="one-off items">
          <table className="pr-t pr-box"><thead><tr><th className="fp-l">Item</th>{ys.map((y) => <th key={y.period}>{fyLabel(y.period)}</th>)}</tr></thead>
            <tbody><FoldRows>
              <tr><td className="fp-l">Exceptional items (before tax)</td>{ys.map((y) => <td key={y.period}>{y.exceptional == null ? NA : sn(y.exceptional)}</td>)}</tr>
              <tr className="sub"><td className="fp-l">… % of pre-tax profit</td>{ys.map((y) => <td key={y.period}>{y.exceptionalPctPretax == null ? NA : num(y.exceptionalPctPretax, 0) + "%"}</td>)}</tr>
              <tr><td className="fp-l">Discontinued operations (after tax)</td>{ys.map((y) => <td key={y.period}>{y.discontinued == null ? NA : sn(y.discontinued)}</td>)}</tr>
              <tr className="sub"><td className="fp-l">… % of net profit</td>{ys.map((y) => <td key={y.period}>{y.discontinuedPctNet == null ? NA : num(y.discontinuedPctNet, 0) + "%"}</td>)}</tr>
              <tr className="tot"><td className="fp-l">15% or more of profit?</td>{ys.map((y) => <td key={y.period} className={y.oneOffFlag ? "warn" : ""}>{y.oneOffFlag ? "⚑ Yes" : "No"}</td>)}</tr>
            </FoldRows></tbody></table>
        </HScroll></PeriodCut>
      </>)}

  </>); }
export function PrWorking({ r, lender }: View) { const { ys, hasWc } = dv(r, lender); return (<>
      {lender ? null : hasWc ? (<>
                <PeriodCut periods={ys.length}><HScroll head={<h4 className="pr-h">Receivables and inventory against sales</h4>} className="" zoomClass="cz-in" label="working capital growth">
          <table className="pr-t pr-box pr-plain"><thead><tr><th className="fp-l">Yearly growth</th>{ys.map((y) => <th key={y.period}>{fyLabel(y.period)}</th>)}</tr></thead>
            <tbody>
              <tr><td className="fp-l">Revenue</td>{ys.map((y) => <td key={y.period}>{sg(y.revenueGrowth)}</td>)}</tr>
              <tr><td className="fp-l">Receivables</td>{ys.map((y) => <td key={y.period} className={y.receivablesFlag ? "warn" : ""}>{sg(y.receivablesGrowth)}{y.receivablesFlag && <sup className="pr-flag" title="10 or more points faster than revenue">⚑</sup>}</td>)}</tr>
              <tr><td className="fp-l">Inventory</td>{ys.map((y) => <td key={y.period} className={y.inventoryFlag ? "warn" : ""}>{sg(y.inventoryGrowth)}{y.inventoryFlag && <sup className="pr-flag" title="10 or more points faster than revenue">⚑</sup>}</td>)}</tr>
            </tbody></table>
        </HScroll></PeriodCut>
        <p className="faint pr-note">Flagged when receivables or inventory grew 10 or more points faster than revenue in the latest year, or two years running. Growth is not worked out when the earlier year is zero or missing.</p>
      </>) : <p className="faint pr-note">Receivables and inventory are not reported, so the working-capital test cannot be shown.</p>}

  </>); }
export const useProfitReality = (symbol: string, lender: boolean) => {
  const f = useSection<Financials>(symbol, "financials", !!symbol);
  return useMemo(() => profitReality(f.data?.yearly.pl, f.data?.yearly.bs, f.data?.yearly.cf, lender), [f.data, lender]);
};

/** Profit Reality Check: reported profit against normalized profit, cash conversion, one-off items and working capital, from the company's own statements. */
export function ProfitReality({ symbol, lender, sector, industry }: { symbol: string; lender: boolean; sector?: string | null; industry?: string | null }) {
  const f = useSection<Financials>(symbol, "financials", !!symbol);
  const r = useMemo(() => profitReality(f.data?.yearly.pl, f.data?.yearly.bs, f.data?.yearly.cf, lender), [f.data, lender]);
  const ys = r.years;
  if (!ys.length) return null;
  return (
    <div className="card pr-card" aria-label="Is the profit clean?">
      <div className="card-h"><h3><span className="ci"><Icon name="shield" /></span>Is the profit clean?<ChartHelp id="profit-reality" /></h3><span className="s">Is the profit real, repeatable and backed by cash? · ₹ crore</span></div>

      <EarningsIntel pr={r} sector={sector} industry={industry} />

      <div className={"pr-verdict " + (r.verdict ? tone[r.verdict] : "none")} role="status">
        <span className="k">Earnings quality</span>
        <b>{r.verdict ?? "Not enough data to judge"}</b>
        {r.findings.length > 0 && <ul>{r.findings.map((t, i) => <li key={i}>{t}</li>)}</ul>}
        {r.verdict === "Strong" && !r.findings.length && <p>Profit is backed by cash, one-off items are small and receivables and inventory are keeping pace with sales.</p>}
      </div>
      {r.notes.map((t, i) => <p className="faint pr-note" key={i}>{t}</p>)}

      <PrChart r={r} lender={lender} />
      <PrCash r={r} lender={lender} />
      <PrOneOff r={r} lender={lender} />
      <PrWorking r={r} lender={lender} />

      <p className="faint pr-note">Worked out from the company's own yearly statements. These are warning signs to investigate, not proof of anything, and not investment advice.</p>
    </div>
  );
}
