// Company report, section 12 Ownership, tab "Bulk & block deals": the year's closing prices with a dot per bulk or block deal at its deal price (green
// bought, red sold; a card on hover or focus, as the GMP chart's dots), the totals, the latest deals and the short-selling reports. Each trade once.
// A deal is drawn only when our close on the deal day shows the deal price is in the same terms as the chart (no split or bonus since); the others are
// listed and counted below the chart. Describes what was traded; never advises.
import { useChartWidth } from "../../charts/Atlas";
import { holderName } from "../../lib/changeWords";
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { usePrice } from "../../lib/api";
import { MINUS, nf } from "../../lib/format";
import { crIn, dayIn, dealsHref, useStockDeals, type Deal } from "../../lib/deals";
import { DealFollow } from "../../components/DealFollow";
import { ChartZoom } from "../../components/ChartZoom";
import "../../styles/deals.css";
import { capFirst } from "../../lib/dots";

const FULL = 720, H = 220, PAD = { l: 52, r: 12, t: 12, b: 26 };

/** The deals that can sit on the chart: bulk and block, each trade once, inside the chart's dates, in the same terms as its prices. */
export function drawable(rows: Deal[], first: string, last: string): { on: Deal[]; off: Deal[] } {
  const once = rows.filter((r) => (r.kind === "bulk" || r.kind === "block") && !r.alsoBlock && r.day >= first && r.day <= last && r.price != null);
  const ok = (r: Deal) => r.dayClose != null && r.dayClose / (r.price as number) >= 0.75 && r.dayClose / (r.price as number) <= 1.33;
  return { on: once.filter(ok), off: once.filter((r) => !ok(r)) };
}

export function OwnDeals({ symbol, name = symbol }: { symbol: string; name?: string }) {
  const q = useStockDeals(symbol);
  const px = usePrice(symbol, "1Y");
  const [hi, setHi] = useState<number | null>(null), [box, W] = useChartWidth<HTMLElement>(FULL);
  const series = px.data?.series;
  const chart = useMemo(() => {
    if (!series?.t.length || !q.data) return null;
    // 25 Dec 2026: the deals are held for the last weeks only, so a year of prices left them in one corner; the line starts three months before the first day held
    const day0 = q.data.coverage.first_day ? new Date(new Date(q.data.coverage.first_day).getTime() - 92 * 864e5).toISOString().slice(0, 10) : "";
    const all = series.t.map((d) => d.slice(0, 10)), k0 = Math.max(0, all.findIndex((d) => d >= day0)), t = all.slice(k0), c = series.c.slice(k0);
    if (t.length < 2) return null;
    const { on, off } = drawable(q.data.rows, t[0], t[t.length - 1]);
    const ys = [...c, ...on.map((r) => r.price as number)];
    const lo = Math.min(...ys) * 0.97, top = Math.max(...ys) * 1.03;
    const t0 = new Date(t[0]).getTime(), t1 = new Date(t[t.length - 1]).getTime() || t0 + 1;
    const x = (d: string) => PAD.l + ((new Date(d.slice(0, 10)).getTime() - t0) / Math.max(1, t1 - t0)) * (W - PAD.l - PAD.r);
    const y = (v: number) => PAD.t + (1 - (v - lo) / Math.max(1e-9, top - lo)) * (H - PAD.t - PAD.b);
    const path = t.map((d, i) => `${i ? "L" : "M"}${x(d).toFixed(1)},${y(c[i]).toFixed(1)}`).join("");
    const raw = (top - lo) / 4, p10 = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * p10).find((k) => k >= raw) ?? raw;   // round prices: ₹1,200, ₹1,300
    const ticks: number[] = []; for (let v = Math.ceil(lo / step) * step; v <= top; v += step) ticks.push(v);
    // a buy and a sale at one price on one day (a block deal has both) stand side by side, not one on the other
    const side = (r: Deal) => (on.some((o) => o.day === r.day && o.side !== r.side && Math.abs((o.price as number) - (r.price as number)) < (top - lo) * 0.02) ? (r.side === "buy" ? -12 : 0) : 0);
    return { on, off, x, y, side, path, ticks, first: t[0], last: t[t.length - 1] };
  }, [series, q.data, W]);

  if (q.isLoading) return <div className="skeleton" style={{ height: 240 }} role="status" aria-label="Loading the deals" />;
  if (q.isError || !q.data) return <p className="faint">The bulk and block deals could not be loaded. Please try again shortly.</p>;
  const d = q.data, once = d.rows.filter((r) => r.kind !== "short" && !r.alsoBlock), shorts = d.rows.filter((r) => r.kind === "short");
  const held = d.coverage.first_day ? `Deals held from ${dayIn(d.coverage.first_day)} to ${dayIn(d.coverage.last_day)}.` : "No deals are held yet.";
  const h = chart && hi != null ? chart.on[hi] : null;
  return (
    <div className="bbd bbd-own ow-card">
      <p className="bbd-ol">{once.length
        ? <><b>{nf(once.length, 0)}</b> bulk and block {once.length === 1 ? "trade" : "trades"} in {name}: <span className="up">{crIn(d.buyCr)}</span> bought, <span className="down">{crIn(d.sellCr)}</span> sold, {Math.abs(d.netCr) < 0.005 ? <>the same amount both ways</> : <>net {d.netCr >= 0 ? "+" : MINUS}{crIn(Math.abs(d.netCr))}</>}.</>
        : <>No bulk or block deal in {name}.</>} {held}</p>
      {chart && chart.on.length > 0 && <figure className="bbd-ch" ref={box}>
        <ChartZoom label={`${name}: closing prices and bulk and block deals`}>
        <svg viewBox={`0 0 ${W} ${H}`} role="img" style={W < FULL ? { minWidth: 0 } : undefined} aria-label={`${name} closing prices since ${dayIn(chart.first)}, with ${chart.on.length} bulk and block deals at their deal prices`}>
          {chart.ticks.map((v) => <g key={v}><line x1={PAD.l} x2={W - PAD.r} y1={chart.y(v)} y2={chart.y(v)} className="bbd-gl" /><text x={PAD.l - 6} y={chart.y(v) + 4} textAnchor="end" className="bbd-tx">₹{nf(v, v % 1 ? 1 : 0)}</text></g>)}
          <text x={PAD.l} y={H - 6} className="bbd-tx">{dayIn(chart.first)}</text><text x={W - PAD.r} y={H - 6} textAnchor="end" className="bbd-tx">{dayIn(chart.last)}</text>
          <path d={chart.path} className="bbd-ln2" />
          {chart.on.map((r, i) => <circle key={r.id} cx={Math.min(W - PAD.r - 2, chart.x(r.day) + chart.side(r))} cy={chart.y(r.price as number)} r={hi === i ? 7 : 5} className={"bbd-dot " + (r.side ?? "")} tabIndex={0}
            aria-label={`${dayIn(r.day)}: ${r.client ?? "a client"} ${r.side === "buy" ? "bought" : "sold"} ${nf(r.qty, 0)} shares at ₹${nf(r.price as number, 2)}, ${crIn(r.valueCr)}`}
            onMouseEnter={() => setHi(i)} onMouseLeave={() => setHi(null)} onFocus={() => setHi(i)} onBlur={() => setHi(null)} />)}
        </svg>
        </ChartZoom>
        {h && <div className="bbd-tip" role="status" style={{ left: `${(chart.x(h.day) / W) * 100}%` }}>
          <b>{dayIn(h.day)} · {h.kind === "block" ? "Block" : "Bulk"}</b><span>{holderName(h.client ?? "")}</span>
          <span className={h.side === "buy" ? "up" : "down"}>{h.side === "buy" ? "Bought" : "Sold"} {nf(h.qty, 0)} at ₹{nf(h.price as number, 2)}</span><span>{crIn(h.valueCr)}{h.pctEquity != null ? ` · ${capFirst(nf(h.pctEquity, 2))}% of equity` : ""}</span></div>}
        <figcaption className="faint"><span className="bbd-kk"><span className="bbd-key buy" />Bought</span><span className="bbd-kk"><span className="bbd-key sell" />Sold, at the deal price</span>{chart.off.length ? `${chart.off.length} older ${chart.off.length === 1 ? "deal is" : "deals are"} not drawn: a split or bonus since, or no close held for the day.` : ""}</figcaption>
      </figure>}
      {once.length > 0 && <div className="bbd-cpt"><table className="ia-t"><caption className="sr-only">The latest bulk and block deals in {symbol}</caption>
        <thead><tr><th scope="col">Date</th><th scope="col" className="l">Client</th><th scope="col">Action</th><th scope="col" className="r">Qty</th><th scope="col" className="r">Price</th><th scope="col" className="r">Value</th></tr></thead>
        <tbody>{once.slice(0, 12).map((r) => <tr key={r.id}><td>{dayIn(r.day)}<small>{r.kind === "block" ? "Block" : "Bulk"}{r.alsoBulk ? " · Also in bulk list" : ""}</small></td>
          <td className="bbd-ct">{r.clientKey ? <Link to={dealsHref({ client: r.clientKey })}>{holderName(r.client ?? "")}</Link> : MINUS}</td>
          <td><span className={"bbd-b " + (r.side ?? "")}>{r.side === "buy" ? "Buy" : "Sell"}</span></td><td className="r">{nf(r.qty, 0)}</td>
          <td className="r">{r.price != null ? "₹" + nf(r.price, 2) : MINUS}</td><td className="r">{crIn(r.valueCr)}</td></tr>)}</tbody></table></div>}
      {shorts.length > 0 && <p className="bbd-ol bbd-sh">Short selling reported on {nf(shorts.length, 0)} {shorts.length === 1 ? "day" : "days"}; the latest, {dayIn(shorts[0].day)}: {nf(shorts[0].qty, 0)} shares.</p>}
      <div className="bbd-foot"><p className="faint bbd-ol">Source: NSE's bulk and block deal files and short-selling reports. A block deal NSE also lists as a bulk deal is counted once. <Link to={dealsHref({ q: symbol, period: "1y" })}>Every deal in {name} →</Link></p><DealFollow what="symbol" value={symbol} label={name} /></div>
    </div>
  );
}
