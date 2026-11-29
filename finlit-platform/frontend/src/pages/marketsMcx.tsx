// Task #460 ("bringing all commodities data into platform"): every MCX commodity Dhan serves, in the Commodities tab of Market events & index, above the
// monthly wholesale indices. Grouped as the server sends them (precious metals, energy, base metals, agri): name, the near-month contract, the latest
// price in its unit, the day change and the price's state, each labelled "MCX futures price (via Dhan)". "Live" appears only when the server says so
// (it does once the MCX display permission is cleared, backend/finlit/commodities.py DECISIONS PENDING 2); otherwise the server's own words
// ("Updating", "Closed", "Delayed" ...) are shown. Every blank carries the server's reason. "Daily chart" opens the stored daily closes
// (GET /api/commodity-prices/history) on the stock page's price chart (close line or candles). Words describe, never advise.
import { useState } from "react";
import { PriceChart } from "../charts/PriceChart";
import { LogoLoader } from "../components/LogoLoader";
import { MkSeg } from "../components/MkDd";
import { MINUS } from "../lib/format";
import type { PriceRange } from "../lib/api";
import { HISTORY_RANGES, direction, grouped, inr, istStamp, signedPct, useCommodities, useCommodityHistory, type CommodityCandle, type CommodityItem, type HistoryRange } from "../lib/commodities";
import "../styles/mcx-commodities.css";

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-11-27" -> "27 Nov 26" (the chart's axis and read-out). */
export const dayLabel = (iso: string) => `${+iso.slice(8, 10)} ${MON[+iso.slice(5, 7) - 1]} ${iso.slice(2, 4)}`;
const num = (v: string | null) => (v == null ? null : Number(v));
/** The stored candles in the shape of the stock page's price chart (the site's own daily chart: close line or candles, dated axis, hover read-out).
 *  Only what that chart reads is filled: the range, daily grain and the series; no averages (an average across a contract roll would mix contracts). */
export const asPriceRange = (c: CommodityCandle[], range: HistoryRange): PriceRange => ({
  range, grain: "daily", series: { t: c.map((x) => x.day), o: c.map((x) => num(x.open)), h: c.map((x) => num(x.high)), l: c.map((x) => num(x.low)),
    c: c.map((x) => Number(x.close)), v: c.map((x) => x.volume), ema50: [], ema200: [] },
} as unknown as PriceRange);
const RANGE_LABEL: Record<HistoryRange, string> = { "1M": "1 month", "6M": "6 months", "1Y": "1 year", "3Y": "3 years" };

function Row({ i, on, show }: { i: CommodityItem; on: boolean; show: (code: string) => void }) {
  const m = i.mcx!;
  const d = direction(m.change?.pct);
  const why = m.note ?? (m.price ? null : "No MCX price yet.");
  return (
    <tr className={on ? "mk-on" : undefined}>
      <td data-l="Commodity"><b>{i.name}</b><small className="faint mk-u">{m.contract ?? "Contract not known yet"}</small></td>
      <td className="n" data-l="Price">{m.price ? <><b className="num">{inr(m.price.value)}</b><small className="faint mk-u">{m.price.unit.replace(/^₹\s*/, "")}</small></> : MINUS}</td>
      <td className="n" data-l="Day change">{m.change ? <span className={"num mcx-" + d}>{signedPct(m.change.pct)}</span> : <span className="faint">{MINUS}</span>}</td>
      <td className="wrapc" data-l="Status"><span className={"mcx-st mcx-st-" + m.state}>{m.label}</span>{m.asOf ? <small className="faint mk-u">{m.state === "closed" ? "Last trade " : "Trade at "}{istStamp(m.asOf)} IST</small> : null}
        {why ? <small className="faint mk-u">{why}</small> : null}</td>
      <td data-l="Chart"><button className="alx-link" type="button" aria-pressed={on} onClick={() => show(i.code)}>{on ? "Shown" : "Daily chart"}</button></td>
    </tr>
  );
}

/** Task #460 re-check (29 Nov 2026): the card reads the chosen contract (the nearer one, or the next when it trades more or the nearer one has no
 *  trade: backend commodities.choose), the chart Dhan's continuous near-month series; when the two latest closes differ the chart says why. */
export function cardVsChart(card: { contract: string | null; price: { value: string } | null } | undefined, last: CommodityCandle | undefined): string | null {
  if (!card?.price || !last || Number(card.price.value) === Number(last.close)) return null;
  return `The price in the table is ${card.contract ?? "the chosen contract"} (${inr(card.price.value)}); this chart follows the near-month series, so its latest close differs.`;
}

function History({ code, name, card }: { code: string; name: string; card?: CommodityItem["mcx"] }) {
  const [range, setRange] = useState<HistoryRange>("1Y");
  const [style, setStyle] = useState<"line" | "candles">("line");
  const h = useCommodityHistory(code, range);
  const c = h.data?.candles ?? [];
  return (
    <div className="mcx-hist" aria-live="polite">
      <div className="pm-bar mk-bar"><MkSeg k="Range" label="Chart range" value={range} onChange={setRange} options={HISTORY_RANGES.map((v) => ({ v, label: RANGE_LABEL[v] }))} />
        <MkSeg k="Chart" label="Chart type" value={style} onChange={setStyle} options={[{ v: "line", label: "Line" }, { v: "candles", label: "Candles" }]} /></div>
      {h.isError ? <div className="pm-empty">The daily history of {name} is not available right now. Please try again in a moment.</div>
        : h.isLoading ? <div aria-busy="true" className="mcx-load"><LogoLoader size="lg" label="Loading" /></div>
        : c.length > 1 ? <>
          <div className="pm-chart card"><div className="pm-chart-h"><div><small>Daily close, {h.data!.unit}</small><b>{name}, {RANGE_LABEL[range]}</b></div>
            <span className="faint">{dayLabel(h.data!.from!)} to {dayLabel(h.data!.to!)}</span></div>
            <PriceChart data={asPriceRange(c, range)} showEma50={false} showEma200={false} showVol={false} candles={style === "candles"} /></div>
          <p className="pm-meta">{h.data!.source}, {h.data!.series}; exchange quote unit {h.data!.quoteUnit}. Latest close {inr(c[c.length - 1].close)} on {dayLabel(c[c.length - 1].day)}
            {c[c.length - 1].contract ? ` (${c[c.length - 1].contract})` : ""}.</p>
          {cardVsChart(card ?? undefined, c[c.length - 1]) && <p className="pm-meta">{cardVsChart(card ?? undefined, c[c.length - 1])}</p>}
          {h.data!.notes.map((n) => <p key={n} className="pm-meta">{n}</p>)}
          {h.data!.rolls.length > 0 && <p className="pm-meta">Contract changes: {h.data!.rolls.map((r) => `${dayLabel(r.day)} to ${r.to}`).join("; ")}.</p>}
        </>
        : <div className="pm-empty">No daily history of {name} is stored for {RANGE_LABEL[range]} yet. The nightly commodity job fills it from Dhan's daily candles.</div>}
    </div>
  );
}

/** The MCX block. Public data (GET /api/commodity-prices); shown here inside the Gold page it belongs to. */
export function McxCommodities() {
  const q = useCommodities();
  const [code, setCode] = useState<string | null>(null);
  const d = q.data;
  const groups = grouped(d).map((g) => ({ ...g, items: g.items.filter((i) => i.mcx) })).filter((g) => g.items.length);
  const open = groups.flatMap((g) => g.items).find((i) => i.code === code);
  const mk = d?.market.mcx;
  return (
    <section className="mcx" aria-label="MCX commodity futures">
      <h3 className="mk-h">MCX commodity futures</h3>
      {q.isError ? <p className="pm-meta">MCX prices are not available right now. Please try again in a moment.</p>
        : !d ? <div aria-busy="true" className="mcx-load"><LogoLoader size="lg" label="Loading" /></div>
        : <>
          {/* task #460 re-check (founder's check, 29 Nov): .pm-meta is a flex row, so the label and the line are two items with a gap between them;
              a "·" between them started the second line with a stray "· " when it wrapped */}
          <p className="pm-meta"><b>{d.sources.mcx.label}</b><span>nearest contract, or the next one when it trades more · {mk?.open ? `MCX open until ${mk.closes} IST` : `MCX closed${mk?.why === "weekend" ? " for the weekend" : mk?.why === "holiday" ? " for a holiday" : ""}, opens ${mk?.opens} IST`}
            {!mk?.hoursConfirmed ? " (hours not yet confirmed by an MCX circular)" : ""} · as of {istStamp(d.asOf)} IST</span></p>
          {!d.sources.mcx.connected ? <div className="pm-empty">MCX prices are not connected yet.</div>
            : !groups.length ? <div className="pm-empty">Waiting for the first MCX prices.</div>
            : groups.map((g) => (
              <div key={g.key} className="mcx-grp">
                <h4 className="mcx-gh">{g.label}</h4>
                <div className="mk-tw"><table className="pm-t mk-stack mcx-t">
                  <thead><tr><th scope="col">Commodity</th><th scope="col" className="n">Price</th><th scope="col" className="n">Day change</th><th scope="col">Status</th><th scope="col"><span className="sr-only">Chart</span></th></tr></thead>
                  <tbody>{g.items.map((i) => <Row key={i.code} i={i} on={code === i.code} show={(c) => setCode(c === code ? null : c)} />)}</tbody>
                </table></div>
                {open && open.group === g.key && <History key={open.code} code={open.code} name={open.name} card={open.mcx} />}
              </div>))}
          <p className="pm-meta">Futures prices as traded on MCX: the contract nearest to expiry, or the next one when it trades more or the nearest has no trade (the table names each contract); a futures price is not the spot or retail price. Gold and silver are shown per gram (the exchange quotes per 10 g and per kg); every other commodity in the exchange's own quote unit. Information only, not investment advice.</p>
        </>}
    </section>
  );
}
