// /etfs/:symbol: one ETF. Price and day change, price returns, a chart, risk in plain words, the NAV check, and what our data does not have.
import { useEffect, type ReactNode } from "react";
import { ApiError } from "../lib/api";
import { Link, useParams, useSearchParams } from "react-router";
import { visits } from "../lib/recentVisits";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import {
  CATEGORY_TERM, COL_BY, RANGES, RANGE_LABEL, day, fallReading, move, pct, premiumReading, rangePosition, rangeReading, rupee, summaryOfSeries, traded, useEtf, useTray, volReading,
  MAX_COMPARE, type EtfDetail, type RangeKey,
} from "../lib/etf";
import { MINUS, fmtDate, nf } from "../lib/format";
import { Blank, DataNote, ErrorState, GlossInfo, Skeleton, Tone } from "./common";
import { EtfChart } from "./EtfChart";
import { EtfHoldings } from "./Holdings";
import { ReturnsBlock } from "./Returns";
import { ChartZoom } from "../components/ChartZoom";
import { Glance, TrackingSection } from "./Tracking";
import { PARTS, PartStrip, type PartId } from "./Parts";
import { useEtfTracking } from "../lib/etf";
import { displayName } from "../lib/displayName";   // task #542 (item 12): names from data in capitals, for display
import { AumWatchPanel, useAumWatch } from "../mf/AumWatch";      // task #497 rework: the AUM watch on the ETF report too, found by the ETF's ISIN
import { capFirst } from "../lib/dots";
import { AddAlertButton, useAlertsV2 } from "../alerts2/AddAlert";   // task #958
import { GlobalLinksSlot } from "../components/world/GlobalLinksSlot";
import "../styles/etf656.css";   // task #656: numbered parts, the section strip, the header with its chart
import { PageTour } from "../components/PageTour";
import { useKeptText } from "../components/KeptText";
import { ETF_TOUR, etfTourInset } from "./tour";   // task #656: the ETF page tour

const isRange = (v: string | null): v is RangeKey => !!v && (RANGES as readonly string[]).includes(v);

export function EtfDetailPage() {
  const { symbol = "" } = useParams();
  const sym = symbol.toUpperCase();
  const [sp, setSp] = useSearchParams();
  const rangeParam = sp.get("range")?.toUpperCase() ?? null;
  const range: RangeKey = isRange(rangeParam) ? rangeParam : "1Y";
  const eq = useEtf(sym, range), { data, isLoading, isError, error, refetch } = eq;
  const kept = useKeptText(eq, "this ETF");   // task #922: the server's own text until the data is in
  useDocTitle(data ? `${displayName(data.name)} (${data.symbol})` : kept.title ?? `${sym} ETF`, data ? `${displayName(data.name)}: price, returns and risk. Information only, not investment advice.` : undefined);
  const tray = useTray(), v2 = useAlertsV2();
  const tq = useEtfTracking(sym);   // task #134: the index it follows, tracking and the others on that index
  const aq = useAumWatch(data?.isin ?? "", !!data?.isin);   // task #656: whether the AUM watch part shows (the same query as the panel)
  const aumShown = aq.isError ? !(aq.error instanceof ApiError && aq.error.status === 404)
    : !!aq.data && ((aq.data.status === "flag" && !!aq.data.flag) || aq.data.status === "clear" || aq.data.status === "pending");
  useEffect(() => { if (data?.symbol) visits.add({ k: "etf", id: data.symbol, name: data.name, sub: data.fundHouse || undefined }); }, [data?.symbol]); // eslint-disable-line react-hooks/exhaustive-deps

  if (isError && (error as { status?: number }).status === 404) {
    return <div className="wrap etf-page"><div className="etf-state"><h2>We do not have an ETF with the symbol {sym}</h2><p>Check the spelling, or search the full list.</p><Link className="btn primary" to="/etfs">All ETFs</Link></div></div>;
  }
  if (kept.view) return kept.view;
  if (isError && !data) return <div className="wrap etf-page"><ErrorState what="This ETF" onRetry={() => refetch()} /></div>;
  // task #918: the wait has the page's own first line and fills the screen, so nothing jumps when the ETF arrives (the page moved by 0.89 on a computer)
  if (isLoading || !data) return <div className="wrap etf-page etf-detail etf-wait"><nav className="etf-crumb" aria-label="Breadcrumb"><Link to="/etfs">← All ETFs</Link></nav><Skeleton rows={6} /></div>;
  const d = data;
  const termKey = d.category ? CATEGORY_TERM[d.category] : undefined;

  // Task #656 (the team, 12 Dec 2026): "The ETF page should follow the fund page's order and look, with numbered section headings (1, 2, 3) and a
  // section strip like SIP Pulse's". The new order: 1 Overview (the header with the price and the price chart side by side), 2 Key numbers, 3 AUM watch
  // (with Hide), 4 Returns, 5 Tracking, 6 Risk, 7 NAV and premium, 8 What it invests in, 9 Key facts and data. A part with nothing to show (no AUM
  // history for the ETF's ISIN) is left out and the numbers close up.
  const parts = PARTS.filter((p) => (p.id !== "etf-p-aum" || aumShown) && (p.id !== "etf-p-tracking" || tq.isLoading || !!tq.data));
  const n = (id: PartId) => parts.findIndex((p) => p.id === id) + 1;
  const head = (id: PartId, extra?: ReactNode) => (
    <h2 className="etf-ph" id={id + "-h"}><span className="etf-pn" aria-hidden="true">{n(id)}</span>{PARTS.find((p) => p.id === id)!.title}{extra}</h2>);
  const otherRet = d.returns.filter((r) => ["1m", "6m", "3y"].includes(r.key));

  return (
    <div className="wrap etf-page etf-detail">
      <nav className="etf-crumb" aria-label="Breadcrumb"><Link to="/etfs">← All ETFs</Link></nav>

      <section className="etf-part" id="etf-p-overview" aria-labelledby="etf-name">
        <div className="card etf-hero">
          <header className="etf-hid">
            <p className="etf-ph etf-ph-in"><span className="etf-pn" aria-hidden="true">{n("etf-p-overview")}</span>Overview</p>
            <h1 className="ui-title" id="etf-name">{displayName(d.name)}</h1>
            <div className="etf-ids">
              <span className="chip ghost mono">{d.symbol}</span><span className="chip ghost mono" title="ISIN">{d.isin}</span>
              {d.categoryLabel ? <span className="chip gold">{d.categoryLabel}{termKey && <GlossInfo name={termKey} fallback={d.categoryLabel} />}</span> : <span className="chip ghost" title="The fund's name does not say clearly what it follows">Category not clear from the name</span>}
              {d.fundHouse && <span className="chip ghost">{d.fundHouse}</span>}
            </div>
            <div className="etf-quote">
              <div className="etf-price">{rupee(d.price)}</div>
              <div className={"etf-chg"}><Tone v={d.changePct}>{move(d.changePct)}</Tone><span className="faint"> vs previous close {rupee(d.previousClose)}</span></div>
              <div className="faint etf-asof">Close on {day(d.priceDate)}{d.priceNote ? ` · ${capFirst(d.priceNote)}` : ""}</div>
              <button className={"btn" + (tray.has(d.symbol) ? " on" : "")} aria-pressed={tray.has(d.symbol)} disabled={!tray.has(d.symbol) && tray.full} onClick={() => tray.toggle(d.symbol)}>
                <Icon name="compare" />{tray.has(d.symbol) ? "In your comparison" : tray.full ? `Compare is full (${MAX_COMPARE})` : "Add to compare"}</button>
              {v2 && <AddAlertButton kind="etf" code={d.symbol} name={displayName(d.name)} className="btn" />}{/* task #958 */}
              {tray.tray.length >= 2 && tray.has(d.symbol) && <Link className="etf-link" to={`/etfs/compare?symbols=${tray.tray.join(",")}`}>Compare {tray.tray.length} ETFs →</Link>}
            </div>
          </header>
          <figure className="etf-hchart" aria-labelledby="h-chart">
            <ChartZoom label={"Price chart"} className="cz-r">
            <div className="card-h"><h3 id="h-chart" aria-level={2}><span className="ci"><Icon name="line" /></span>Price chart</h3>
              <div className="etf-ranges-btns" role="group" aria-label="Chart range">{RANGES.map((r) => {
                const a = d.ranges[r];
                return <button key={r} className={"chip-b" + (r === range ? " on" : "")} aria-pressed={r === range} disabled={a && !a.available && r !== range} title={a && !a.available ? a.why ?? undefined : undefined}
                  onClick={() => setSp((p) => { const q = new URLSearchParams(p); q.set("range", r); return q; }, { replace: true })}>{RANGE_LABEL[r]}</button>;
              })}</div></div>
            {d.series.available ? (
              <>
                <EtfChart mode="price" series={[{ key: d.symbol, label: d.symbol, points: d.series.points, color: "var(--k1)" }]} summary={summaryOfSeries(d.name, d.series)} caption={`${d.name} closing price, ${RANGE_LABEL[range]}`} />
                <p className="faint etf-cap">Closing prices{d.series.grain === "weekly" ? ", last close of each week" : ", one point a day"}, {day(d.series.from)} to {day(d.series.to)}. Price only: dividends are not included.</p>
              </>) : <div className="etf-state small"><p><b>No chart for {RANGE_LABEL[range]}.</b> {d.series.why}</p></div>}
            {d.breakNote && <p className="etf-warn" role="note"><Icon name="alert" /><span>{d.breakNote}</span></p>}
            </ChartZoom>
          </figure>
        </div>
      </section>

      <PartStrip parts={parts} end={<PageTour steps={ETF_TOUR} inset={etfTourInset} name="ETF page" />} />

      <section className="etf-part" id="etf-p-key" aria-labelledby="etf-p-key-h">
        {head("etf-p-key")}
        <Glance d={d} t={tq.data} failed={tq.isError} />
      </section>

      {aumShown && d.isin && (
        <section className="etf-part" id="etf-p-aum" aria-labelledby="etf-p-aum-h">
          {head("etf-p-aum")}
          <AumWatchPanel code={d.isin} hideAll />
        </section>)}

      <section className="etf-part" id="etf-p-returns" aria-labelledby="etf-p-returns-h">
        {head("etf-p-returns")}
        <ReturnsBlock head={d.headline} asOf={d.priceDate} />
        <div className="card etf-sec" aria-labelledby="h-ret">
          <div className="card-h"><h3 id="h-ret">Other periods <GlossInfo name="Price return" fallback={COL_BY.ret1y.help} /></h3><span className="s">price return to {day(d.priceDate)}</span></div>
          <div className="tw"><table className="etf-ret">
            <caption className="sr-only">Price return over 1 month, 6 months and 3 years</caption>
            <thead><tr><th scope="col">Period</th><th scope="col" className="num">Total price change</th><th scope="col" className="num">A year <GlossInfo name="CAGR (compound annual growth rate)" fallback="The yearly rate that gives the same total change." /></th></tr></thead>
            <tbody>{otherRet.map((r) => (
              <tr key={r.key}>
                <th scope="row">{r.label}</th>
                <td className="num">{r.price == null ? <Blank why={r.why ?? "Not enough price history"} /> : <Tone v={r.price}>{pct(r.price)}</Tone>}</td>
                <td className="num">{r.key === "3y" ? (r.annualised == null ? <Blank why={r.why ?? "Not enough price history"} /> : <Tone v={r.annualised}>{pct(r.annualised)}</Tone>) : <span className="faint" title="Shown for 3 years and longer">·</span>}</td>
              </tr>))}</tbody>
          </table></div>
          {otherRet.some((r) => r.price == null) && <ul className="etf-why">{otherRet.filter((r) => r.price == null).map((r) => <li key={r.key}><b>{r.label}:</b> {r.why ?? "Not enough price history"}</li>)}</ul>}
          {d.category === "liquid" && <p className="etf-info"><Icon name="info" />Some liquid ETFs pay out their income as dividends, so their price return can look close to zero while holders still received that income. Price return does not count payouts.</p>}
        </div>
      </section>

      {(tq.isLoading || tq.data) && (
        <section className="etf-part" id="etf-p-tracking" aria-labelledby="etf-p-tracking-h">
          {head("etf-p-tracking")}
          <TrackingSection d={d} t={tq.data} loading={tq.isLoading} />
        </section>)}

      <section className="etf-part etf-risk" id="etf-p-risk" aria-labelledby="etf-p-risk-h">
        {head("etf-p-risk")}
        <div className="etf-grid3">
          <div className="card etf-sec">
            <div className="card-h"><h3>Volatility <GlossInfo name="Volatility" fallback={"How much the price swings, per year. Higher means a bumpier ride."} /></h3><span className="s">last year</span></div>
            {d.risk.vol1y.value == null ? <p className="etf-big"><Blank why={d.risk.vol1y.why ?? "Not enough price history"} /></p> : <p className="etf-big">{pct(d.risk.vol1y.value, 1)}<small> a year</small></p>}
            <p className="etf-say">{volReading(d.risk.vol1y.value) ?? d.risk.vol1y.why}</p>
            {d.risk.vol1y.days != null && <p className="faint etf-small">From {d.risk.vol1y.days} daily price changes. Higher means a bumpier ride.</p>}
          </div>
          <div className="card etf-sec">
            <div className="card-h"><h3>Largest fall <GlossInfo name="Drawdown" fallback={"Biggest drop from a high to a later low."} /></h3><span className="s">high to later low</span></div>
            <table className="etf-mini"><tbody>{d.risk.drawdowns.map((x) => (
              <tr key={x.key}><th scope="row">{x.label}</th><td className="num">{x.value == null ? <Blank why={x.why ?? "Not enough price history"} /> : <Tone v={x.value}>{pct(x.value, 1)}</Tone>}</td></tr>))}</tbody></table>
            <p className="etf-say">{(() => { const last = [...d.risk.drawdowns].reverse().find((x) => x.value != null); return last ? fallReading(last) : "Not enough price history for a largest-fall figure."; })()}</p>
          </div>
          <div className="card etf-sec">
            <div className="card-h"><h3>52-week range <GlossInfo name="52-week high and low" fallback={"How far the price is below its highest level of the last 52 weeks."} /></h3><span className="s">daily high and low</span></div>
            {d.risk.range52.high == null ? <p className="etf-big"><Blank why="Not enough price history" /></p> : (
              <>
                <div className="etf-bar" role="img" aria-label={`The price is ${nf(rangePosition(d.price, d.risk.range52.high, d.risk.range52.low) ?? 0, 0)} percent of the way from the 52-week low to the high`}>
                  <i style={{ left: `${rangePosition(d.price, d.risk.range52.high, d.risk.range52.low) ?? 0}%` }} /></div>
                <div className="etf-bar-l"><span>{rupee(d.risk.range52.low)}<small>low</small></span><span>{rupee(d.risk.range52.high)}<small>high</small></span></div>
                <p className="etf-say">{rangeReading(d.price, d.risk.range52.high, d.risk.range52.low)}</p>
                {d.risk.range52.why && <p className="faint etf-small">{d.risk.range52.why}</p>}
              </>)}
          </div>
        </div>
      </section>

      <section className="etf-part" id="etf-p-nav" aria-labelledby="etf-p-nav-h">
        {head("etf-p-nav", <GlossInfo name="Premium and discount to NAV" fallback="How far the exchange price is above or below the fund's net asset value on the same day." />)}
        <div className="card etf-sec" id="h-nav"><Nav d={d} /></div>
      </section>

      <section className="etf-part" id="etf-p-holdings" aria-labelledby="etf-p-holdings-h">
        {head("etf-p-holdings")}
        <EtfHoldings symbol={d.symbol} title="Its portfolio" />
        <GlobalLinksSlot kind="etf" id={d.symbol} />{/* task #647: Global Desk Part 18 (D115), hidden while the desk is closed */}
      </section>

      <section className="etf-part" id="etf-p-facts" aria-labelledby="etf-p-facts-h">
        {head("etf-p-facts")}
        <div className="card etf-sec" id="h-facts">
          <dl className="etf-facts">{d.facts.map((f) => (
            <div key={f.label}><dt>{f.label}{f.source && <small> ({f.source})</small>}</dt>
              <dd>{f.unit === "INR" ? <>{traded(Number(f.value))} <GlossInfo name="Traded value (turnover)" fallback={COL_BY.turnover.help} /></> : /^\d{4}-\d\d-\d\d$/.test(String(f.value)) ? fmtDate(String(f.value)) : String(f.value)}{f.note && <small className="faint"> {f.note}</small>}</dd></div>))}</dl>
        </div>
        <DataNote asOf={d.asOf} updatedAt={d.updatedAt} source={d.source} fold />   {/* tasks #593 / #627: the Disclaimer drop-down, as on every page */}
      </section>
    </div>
  );
}

function Nav({ d }: { d: EtfDetail }) {
  if (!d.nav) return <p>No NAV was found for this ETF in AMFI's daily file, so there is no premium or discount to show.</p>;
  const n = d.nav, reading = premiumReading(n);
  return (
    <>
      <div className="etf-navrow"><div><span className="label">NAV</span><b>{rupee(n.value, 4)}</b><small>on {day(n.date)}</small></div>
        <div><span className="label">Premium / discount</span><b>{n.premium == null ? <Blank why={n.premiumWhy ?? "Not available"} /> : <Tone v={n.premium}>{n.premium > 0 ? "+" : n.premium < 0 ? MINUS : ""}{nf(Math.abs(n.premium), 2)}%</Tone>}</b><small>that day's exchange close against NAV</small></div></div>
      {reading ? <p className="etf-say">{reading}</p> : <p className="etf-say">{n.premiumWhy}</p>}
      {n.checked && <p className="etf-info"><Icon name="check" />{n.checked}</p>}
      {d.premiumWide && <p className="etf-info"><Icon name="info" />The exchange price and the NAV are far apart. Check the fund house's notices before relying on either figure. See “Premium and discount to NAV” in the glossary.</p>}
      <p className="faint etf-small">NAV is published by the fund house through AMFI once a day. The premium is only worked out when the ETF traded on the NAV's own day.</p>
    </>
  );
}
