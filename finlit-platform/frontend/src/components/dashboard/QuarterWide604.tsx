// Task #604 (Chinmay, 7 Dec 2026, /dashboard): "make it like this as shown in 2nd image". The expanded view of Latest quarter results, laid out as
// the team's picture: a heading with the quarter to show, three figures (companies reporting, the average revenue growth and the average profit
// growth against the same quarter a year earlier), the table with each company's logo, a chart of revenue and profit growth side by side for each
// company, and the links to the full results. The picture's "Quarterly takeaway" panel is crossed out in red, so it is not drawn.
// Every figure comes from the same quarterly results the card already reads (GET /api/stocks/<symbol>/financials); nothing is estimated.
import { useEffect, useMemo, useRef, useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { Link } from "react-router";
import { type Financials } from "../../lib/api";
import { Icon } from "../../lib/icons";
import { MINUS, cr, nf } from "../../lib/format";
import { CoLogo } from "../CoLogo";
import { ChartZoom, useChartZoomed, useZoomHeight } from "../ChartZoom";
import "../../styles/quarter604.css";
import { financialsOf } from "../../lib/finBatch";   // task #660 (A1c): one call for all the companies on the Dashboard

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "Sep 2026" → 2026 * 12 + 8, so quarters sort by date; null for a label that is not a month and year. */
export const qKey = (p: string) => { const m = /^([A-Z][a-z]{2}) (\d{4})$/.exec(p); const i = m ? MON.indexOf(m[1]) : -1; return m && i >= 0 ? +m[2] * 12 + i : null; };
export const chg = (a?: number | null, b?: number | null) => (a == null || b == null || !b ? null : ((a - b) / Math.abs(b)) * 100);
const sgn = (v: number | null | undefined, d = 1) => (v == null ? "—" : (v > 0 ? "+" : v < 0 ? MINUS : "") + nf(Math.abs(v), d) + "%");
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? "up" : "down");
const crore = (v: number | null | undefined) => (v == null ? "—" : (v < 0 ? MINUS : "") + "₹" + cr(Math.abs(v)) + " Cr");

export type QLine = { symbol: string; name: string | null; period: string; revenue: number | null; revYoy: number | null; revQoq: number | null;
  profit: number | null; profitYoy: number | null; profitQoq: number | null };

/** One company's chosen quarter: its revenue and net profit, against the same quarter a year earlier (YoY, only when that quarter is on file) and
 *  the quarter just before (QoQ, only when it is the quarter three months earlier). Null when the company has not reported that quarter. */
const sold = (x: number | null) => (x != null && x > 0 ? x : null);   // task #940: no growth to or from a zero or negative revenue
export function lineFor(symbol: string, name: string | null, f: Financials | undefined, quarter: string): QLine | null {
  const q = f?.quarterly.pl; const k = qKey(quarter);
  if (!q || k == null) return null;
  const at = (key: number) => q.periods.findIndex((p) => qKey(p) === key);
  const i = at(k); if (i < 0) return null;
  const y = at(k - 12), m = at(k - 3);
  const v = (row: string, j: number) => (j < 0 ? null : ((q.rows[row] as (number | null)[] | undefined)?.[j] ?? null));
  const rev = v("revenue", i), np = v("net_profit", i);
  return { symbol, name, period: q.periods[i], revenue: rev, revYoy: chg(sold(rev), sold(v("revenue", y))), revQoq: chg(sold(rev), sold(v("revenue", m))),
    profit: np, profitYoy: chg(np, v("net_profit", y)), profitQoq: chg(np, v("net_profit", m)) };
}
const mean = (xs: (number | null)[]) => { const v = xs.filter((x): x is number => x != null); return v.length ? { avg: v.reduce((a, b) => a + b, 0) / v.length, n: v.length } : null; };

/** A tidy step for the chart's scale (1, 2, 2.5 or 5 times a power of ten) giving about four lines. */
export function niceStep(span: number) {
  const raw = span / 4 || 1, p = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 2.5, 5, 10].map((s) => s * p).find((s) => s >= raw)!;
}

/** The chart's room in pixels, so its text keeps its size at every width (a fixed viewBox would shrink it on a phone). */
function useWidth() {
  const ref = useRef<HTMLDivElement>(null); const [w, setW] = useState(0);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const set = () => setW(Math.round(el.clientWidth)); set();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(set); ro.observe(el); return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

/** Room each company needs so its two value labels never meet; a narrower screen scrolls the chart sideways. */
export const PER_CO = 104;

const Key = () => <p className="q6-keys"><span className="q6-key"><i className="q6-rev" aria-hidden="true" />Revenue YoY</span><span className="q6-key"><i className="q6-np" aria-hidden="true" />Profit YoY</span></p>;

function GrowthChart({ lines }: { lines: QLine[] }) {
  const [box, room] = useWidth();
  const [, tall] = useZoomHeight(260, box);   // in the enlarged dialog the chart fills the screen's height
  const zoomed = useChartZoomed();
  const rows = lines.filter((l) => l.revYoy != null || l.profitYoy != null);
  if (!rows.length) return <div ref={box}><p className="q6-none">Growth against a year earlier shows once a company has the same quarter of last year on file.</p></div>;
  const vals = rows.flatMap((l) => [l.revYoy, l.profitYoy]).filter((x): x is number => x != null);
  const step = niceStep(Math.max(...vals, 0) - Math.min(...vals, 0));
  const top = Math.max(step, Math.ceil(Math.max(...vals, 0) / step) * step), bot = Math.min(0, Math.floor(Math.min(...vals, 0) / step) * step);
  const L = 44, W = Math.max(room || 640, L + 8 + rows.length * PER_CO), H = zoomed && tall > 260 ? tall - 32 : tall, R = 8, T = 22, B = 30, pw = W - L - R, ph = H - T - B;
  const y = (v: number) => T + ((top - v) / (top - bot)) * ph;
  const ticks: number[] = []; for (let t = bot; t <= top + 1e-9; t += step) ticks.push(+t.toFixed(6));
  const band = pw / rows.length, bw = Math.min(46, band * 0.32);
  const bar = (v: number | null, x: number, cls: string, who: string) => v == null ? null : <g key={cls}>
    <rect className={cls} x={x} y={Math.min(y(v), y(0))} width={bw} height={Math.max(1, Math.abs(y(v) - y(0)))} rx={3}><title>{`${who}: ${sgn(v)}`}</title></rect>
    <text className="q6-val" x={x + bw / 2} y={v >= 0 ? y(v) - 6 : y(v) + 14} textAnchor="middle">{sgn(v)}</text></g>;
  const said = rows.map((l) => `${l.symbol}: revenue ${sgn(l.revYoy)}, profit ${sgn(l.profitYoy)}`).join("; ");
  return (
    <div className="q6-chart-w" ref={box}>{zoomed && <Key />}<svg className="q6-chart" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Growth against the same quarter a year earlier. ${said}`}>
      {ticks.map((t) => <g key={t}><line className={t === 0 ? "q6-zero" : "q6-grid"} x1={L} x2={W - R} y1={y(t)} y2={y(t)} />
        <text className="q6-tick" x={L - 8} y={y(t) + 4} textAnchor="end">{t > 0 ? `${nf(t, step < 1 ? 1 : 0)}%` : t < 0 ? `${MINUS}${nf(-t, step < 1 ? 1 : 0)}%` : "0%"}</text></g>)}
      {rows.map((l, i) => { const cx = L + band * i + band / 2;
        return <g key={l.symbol}>{bar(l.revYoy, cx - bw - 3, "q6-rev", `${l.symbol} revenue`)}{bar(l.profitYoy, cx + 3, "q6-np", `${l.symbol} net profit`)}
          <text className="q6-x" x={cx} y={H - 8} textAnchor="middle">{l.symbol.length > 12 ? l.symbol.slice(0, 11) + "…" : l.symbol}</text></g>; })}
    </svg></div>
  );
}

export function QuarterWide({ symbols, names }: { symbols: string[]; names: Map<string, string | null> }) {
  const list = symbols.slice(0, 8);
  const res = useQueries({ queries: list.map((s) => ({ queryKey: ["stock", s, "/financials"], queryFn: () => financialsOf<Financials>(s), staleTime: 60_000, retry: false })) });
  const loading = res.some((r) => r.isLoading);
  // the quarters on file, newest first (the last two years); the newest one is shown first
  const quarters = useMemo(() => {
    const keys = new Map<number, string>();
    for (const r of res) for (const p of r.data?.quarterly.pl?.periods ?? []) { const k = qKey(p); if (k != null) keys.set(k, p); }
    return [...keys.entries()].sort((a, b) => b[0] - a[0]).slice(0, 8).map(([, p]) => p);
  }, [res]);
  const [picked, setPicked] = useState<string | null>(null);
  const quarter = picked && quarters.includes(picked) ? picked : quarters[0] ?? null;
  const lines = quarter ? list.map((s, i) => lineFor(s, names.get(s) ?? null, res[i].data, quarter)) : [];
  const shown = lines.filter((l): l is QLine => l != null);
  const missing = quarter ? list.filter((_, i) => !lines[i] && res[i].data) : [];
  const rev = mean(shown.map((l) => l.revYoy)), np = mean(shown.map((l) => l.profitYoy));
  const name = (l: QLine) => (/^\d+$/.test(l.symbol) && l.name ? l.name : l.symbol);
  const sub = (l: QLine) => (/^\d+$/.test(l.symbol) ? `BSE ${l.symbol}` : l.name ?? "");

  return (
    <div className="q6">
      <div className="q6-head">
        <div><h3>Quarterly performance</h3><p>Key financials and growth for the companies you follow</p></div>
        {quarters.length > 0 && <label className="q6-pick"><span className="dx-sr">Quarter</span>
          <select value={quarter ?? ""} onChange={(e) => setPicked(e.target.value)}>{quarters.map((p) => <option key={p} value={p}>{p}</option>)}</select></label>}
      </div>

      <div className="q6-figs">
        <div className="q6-fig"><span className="q6-ic" aria-hidden="true"><Icon name="building" /></span><div><span>Companies reporting</span>
          <b>{loading && !quarter ? "…" : shown.length}</b><small>{list.length > shown.length ? `of ${list.length} in this view` : "In this view"}</small></div></div>
        <div className="q6-fig"><span className="q6-ic" aria-hidden="true"><Icon name="growth" /></span><div><span>Revenue growth</span>
          <b className={tone(rev?.avg)}>{rev ? sgn(rev.avg) : "—"}</b><small>Average YoY*</small></div></div>
        <div className="q6-fig"><span className="q6-ic" aria-hidden="true"><Icon name="coins" /></span><div><span>Profit growth</span>
          <b className={tone(np?.avg)}>{np ? sgn(np.avg) : "—"}</b><small>Average YoY*</small></div></div>
      </div>

      <div className="dx-tw"><table className="dx-t q6-t">
        <caption className="dx-sr">{quarter ? `${quarter} results of the companies you follow` : "Quarter results of the companies you follow"}</caption>
        <thead><tr><th scope="col" className="fp-l">Company</th><th scope="col" className="n">Revenue</th><th scope="col" className="n">YoY</th><th scope="col" className="n">QoQ</th>
          <th scope="col" className="n">Net profit</th><th scope="col" className="n">YoY</th><th scope="col" className="n">QoQ</th></tr></thead>
        <tbody>
          {loading && !shown.length && <tr><th scope="row"><i className="skeleton sk-n" /></th><td colSpan={6}><i className="skeleton sk-n" /></td></tr>}
          {shown.map((l) => <tr key={l.symbol}>
            <th scope="row" className="fp-l"><Link className="q6-co" to={`/stocks/${l.symbol}#quarter`}><CoLogo symbol={l.symbol} name={l.name ?? l.symbol} size={30} />
              <span><b>{name(l)}</b>{sub(l) && <small>{sub(l)}</small>}</span></Link></th>
            <td className="n">{crore(l.revenue)}</td><td className={"n " + tone(l.revYoy)}>{sgn(l.revYoy)}</td><td className={"n " + tone(l.revQoq)}>{sgn(l.revQoq)}</td>
            <td className="n">{crore(l.profit)}</td><td className={"n " + tone(l.profitYoy)}>{sgn(l.profitYoy)}</td><td className={"n " + tone(l.profitQoq)}>{sgn(l.profitQoq)}</td>
          </tr>)}
          {missing.map((s) => <tr key={s} className="q6-miss"><th scope="row" className="fp-l"><span className="q6-co"><CoLogo symbol={s} name={names.get(s) ?? s} size={30} />
            <span><b>{/^\d+$/.test(s) && names.get(s) ? names.get(s) : s}</b><small>No {quarter} results on file yet</small></span></span></th><td colSpan={6} /></tr>)}
        </tbody>
      </table></div>

      <section className="q6-cmp" aria-labelledby="q6-cmp-h">
        <div className="q6-cmp-h"><h3 id="q6-cmp-h">Quarterly growth comparison</h3>
          <Key /></div>
        <ChartZoom label="Quarterly growth comparison"><GrowthChart lines={shown} /></ChartZoom>
      </section>

      <p className="q6-note">* A simple average of each company's change against the same quarter a year earlier
        {rev && np && (rev.n < shown.length || np.n < shown.length) ? `; ${Math.min(rev.n, np.n)} of ${shown.length} companies have that quarter on file` : ""}. Information only, not investment advice.</p>
      <div className="q6-foot">
        <Link className="q6-all" to="/results">See all quarter results <Icon name="arrow" /></Link>
        <span className="q6-btns"><Link className="btn" to="/results?view=industries"><Icon name="layers" /> Filter by sector</Link>
          <Link className="btn" to="/results?view=companies"><Icon name="bars" /> View all companies</Link></span>
      </div>
    </div>
  );
}
