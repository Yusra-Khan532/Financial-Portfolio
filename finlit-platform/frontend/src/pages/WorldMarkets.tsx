// World markets (/world/markets; Global Desk Part 7, task #588, docs/WORLD.md D57-D60): one cross-asset screen. At the top, India before the open:
// GIFT Nifty with its contract, last trade and the gap to the Nifty 50's last close, and, when its last trade is more than 15 minutes old or NSE IX
// is shut, the overnight India proxies beside it (the India funds and ADRs in New York and FinLit's overnight India signal). Below, the tabs: world
// indices, US index futures, funds and ADRs (with each ADR beside its NSE close in rupees), currencies, rates, commodities, crypto, volatility,
// FinLit's computed gauges (compact tiles, "Computed by FinLit") and India beside sixteen emerging economies. Every tile names its source, delay
// and as-of time and carries FinLit's one line on how it reaches India; a blank one says why. Public, for every plan (D60). Linked from Markets
// today's World markets section ("All world markets"). Above the tiles, the Live strip (Part 25's one wrapper, components/world/LiveWidget.tsx:
// TradingView's real-time currencies, crypto and index CFDs, loaded only when seen or tapped, FinLit's own figures when it cannot load); in the side
// column, the dashboard's globe (components/dashboard/GlobalMarkets.tsx: each market where it is, coloured by its last day's move, open or closed
// now). Data: lib/worldMarkets.ts. Tile: components/world/MarketTile.tsx. Styles:
// styles/world-markets.css (wmk-) beside styles/world.css (wd-, the desk's shared layout and the gauge tiles).
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { Globe, useGlobalMarkets } from "../components/dashboard/GlobalMarkets";
import { GaugeTile } from "../components/world/GaugeTile";
import { Info } from "../components/Info";
import { MarketsFallback } from "../components/world/LiveFallback";
import { LiveWidget } from "../components/world/LiveWidget";
import { MarketTile, asOfLine } from "../components/world/MarketTile";
import { COMPANY } from "../content/site";
import { MINUS, nf } from "../lib/format";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import { asOfText, emValue, groupsOf, moveText, moveTone, stateText, tileValue, useWorldMarkets, type AdrBlock, type EmBlock, type GiftBlock, type WorldMarkets } from "../lib/worldMarkets";
import { withFixed } from "../lib/pageDisclaimer";
import "../styles/world.css";
import "../styles/world-markets.css";

export const MARKETS_LINE = "World indices, US futures, GIFT Nifty, currencies, rates, commodities, crypto and the US VIX on one screen. Each figure names its source, its delay and the time it is for, with a line on how that market reaches India.";
export const MARKETS_HEAD = "World indices, US futures, currencies, rates, commodities and crypto, sourced.";   // task #631: the header's line, two lines on a phone; the full sentence above stays the page's search description
const EXTRA_TABS = [{ id: "gauges", label: "FinLit gauges", line: "Gauges FinLit works out itself from the prices on this screen and other public sources" },
  { id: "em", label: "Emerging markets", line: "India beside sixteen other emerging economies: their main index and the World Bank's yearly figures" }];
const WORD = { up: "Up", down: "Down", flat: "Flat" } as const;
/** Task #660 part R (24-i1, 24-i3): the site's one i, with the pack's texts. Describes, never advises: the pack's "early hint of how the Nifty may open" is a forecast, so the GIFT text says what the figure is instead (test_world_wording). */
const TIP = {
  gift: { key: "wmk-gift", label: "GIFT Nifty", what: "Nifty 50 futures traded in GIFT City, also in the hours when Indian markets are closed. It shows where those futures trade; FinLit does not say how the market opens." },
  volatility: { key: "wmk-vol", label: "the Volatility tab", what: "How much each market has been swinging." },
};
const dayOf = (iso: string | null | undefined) => asOfText({ asOf: iso ? iso.slice(0, 10) : null, asOfKind: "day" });

export function WorldMarketsPage() {
  useDocTitle("World markets", MARKETS_LINE);
  const q = useWorldMarkets();
  const gm = useGlobalMarkets();
  const st = useWorldStatus();
  const drivers = !!st.data?.desk;            // the driver pages open with the desk (Part 6); until then the line stands without its link
  const [params, setParams] = useSearchParams();
  const tabs = [...(q.data?.tabs ?? []), ...EXTRA_TABS];
  const tab = tabs.some((t) => t.id === params.get("tab")) ? params.get("tab")! : "indices";
  const pick = (id: string) => setParams(id === "indices" ? {} : { tab: id }, { replace: true });
  const d = q.data;
  return (
    <div className="wrap wd wmk">
      <PageHeader plan="free" title="World markets" art="macro" description={MARKETS_HEAD} links={["/markets", "/world/gauges", "/world/sources"]} learn={false} />
      {q.isLoading ? <div className="skeleton" style={{ height: 420 }} />
        : q.isError || !d ? <div className="formerr" role="alert">The world markets could not be loaded. Please try again shortly.</div>
        : (
          <div className="wd-grid">
            <div className="wd-main">
              <p className="wmk-now">
                <span><b className="num">{d.summary.shown}</b> of {d.summary.tiles} markets have a figure; <b className="num">{d.summary.open}</b> are trading now.</span>
                <span>Read at {d.asOfIst} IST; the screen refreshes every 5 minutes.</span>
              </p>
              <Gift g={d.gift} drivers={drivers} />
              <div className="wmk-live"><LiveWidget slot="strip" height={46} fallback={(why, keys) => <MarketsFallback why={why} keys={keys} row />} /></div>
              <div className="wmk-tabs" role="tablist" aria-label="World markets">
                {tabs.map((t) => (
                  <button key={t.id} type="button" role="tab" id={`wmk-${t.id}-tab`} aria-selected={tab === t.id} aria-controls="wmk-panel" tabIndex={tab === t.id ? 0 : -1}
                    onClick={() => pick(t.id)}
                    onKeyDown={(e) => {
                      const i = tabs.findIndex((x) => x.id === tab), s = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
                      if (!s) return;
                      e.preventDefault();
                      const n = tabs[(i + s + tabs.length) % tabs.length].id;
                      pick(n);
                      document.getElementById(`wmk-${n}-tab`)?.focus();
                    }}>{t.label}</button>))}
              </div>
              <section id="wmk-panel" role="tabpanel" aria-labelledby={`wmk-${tab}-tab`} className="wmk-panel">
                <p className="wmk-tabline">{tabs.find((t) => t.id === tab)?.line}{tab === "volatility" && <Info g={TIP.volatility} />}</p>
                {tab === "gauges" ? <Gauges d={d} />
                  : tab === "em" ? <Em em={d.em} />
                  : <>
                    {groupsOf(d.tiles, tab).map(([group, tiles]) => (
                      <div key={group} className="wmk-group">
                        <h3>{group}</h3>
                        <div className="wmk-list">{tiles.map((t) => <MarketTile key={t.key} t={t} drivers={drivers} />)}</div>
                      </div>))}
                    {tab === "funds" && <Adrs a={d.adrs} />}
                  </>}
              </section>
            </div>
            <aside className="wd-side">
              <section className="card wd-box" aria-labelledby="wmk-how-h">
                <h2 id="wmk-how-h">How to read a tile</h2>
                <p>The large figure is the latest one, with its change from the close before ("24 h" for crypto, "1 month" for a monthly price). A yield moves in percentage points (pt).</p>
                <p>Under it: the source, how late the figure is by design, and the time (India time) or day it is for. Trading means the market was open when it was read.</p>
                <p>A dash means the figure is missing or too old; the reason is shown, and nothing is filled in. When FinLit still holds an older figure, it is shown greyed with its day and age, never as current.</p>
                <p>The Live strip above the tiles is TradingView's, in real time; the tiles are FinLit's own figures, each with its source.</p>
              </section>
              {gm.data && (
                <section className="card wd-box wmk-globe" aria-labelledby="wmk-globe-h">
                  <h2 id="wmk-globe-h">Where the markets are</h2>
                  <Globe d={gm.data} size={240} />
                  <p>Each market where it is, coloured by its last day's move, open or closed now; India marked. As of {gm.data.asOfIst} IST, from <Link to="/markets">Markets today</Link>'s tracker.</p>
                </section>)}
              <section className="card wd-box" aria-labelledby="wmk-src-h">
                <h2 id="wmk-src-h">Where the figures come from</h2>
                <ul className="wmk-credits">{d.credits.map((c) => <li key={c}>{c}</li>)}</ul>
                <Link className="wd-mail" to="/world/sources">Global Desk sources</Link>
              </section>
              <section className="card wd-box" aria-labelledby="wmk-rp-h">
                <h2 id="wmk-rp-h">Report a problem</h2>
                <p>If a figure, a time or a credit line looks wrong, write to us with the market and the time. A person reads every message; we usually reply within one working day.</p>
                <a className="wd-mail" href={`mailto:${COMPANY.email}?subject=${encodeURIComponent("World markets: report a problem")}`}>{COMPANY.email}</a>
              </section>
              <p className="wd-disc">{withFixed(d.disclaimer)}</p>
            </aside>
          </div>)}
    </div>
  );
}

/** India before the open: GIFT Nifty, its contract and last trade, the gap to the Nifty 50's close, and the overnight proxies when it is stale. */
function Gift({ g, drivers }: { g: GiftBlock; drivers: boolean }) {
  const has = g.value != null;
  const tone = moveTone(g.d1);
  const contract = typeof g.extra?.contract === "string" ? g.extra.contract : "";
  const state = stateText(g.state);
  return (
    <section className="card wmk-gift" aria-labelledby="wmk-gift-h">
      <div className="wmk-gift-head">
        <div>
          <h2 id="wmk-gift-h" className="wmk-hi">GIFT Nifty<Info g={TIP.gift} /></h2>
          <p className="wmk-sub">India before the open: Nifty 50 futures traded in GIFT City, {g.sessions}</p>
        </div>
        {state && <span className={"wmk-state wmk-state-" + g.state}><i aria-hidden="true" />{state}</span>}
      </div>
      <div className="wmk-fig">
        <span className="wmk-val wmk-val-l num" aria-label={has ? undefined : "No figure"}>{tileValue(g)}</span>
        {has && <span className={`wmk-d1 num wmk-${tone}`}><span className="wmk-sr">{WORD[tone]}: </span>{moveText(g.d1, g.unit)} <small>from the previous close</small></span>}
      </div>
      {has ? <p className="wmk-src">{[g.source, contract, g.delay, asOfLine(g)].filter(Boolean).join(" · ")}{g.ageMin != null && g.asOfKind === "time" ? ` (${g.ageMin} min ago)` : ""}</p>
        : <p className="wmk-why"><b>Why it is blank:</b> {g.why}</p>}
      {g.status && <p className="wmk-inst">NSE IX: {g.status}</p>}
      {g.vsNifty && (
        <p className="wmk-gap"><b className="num">{(g.vsNifty.gap > 0 ? "+" : g.vsNifty.gap < 0 ? MINUS : "") + nf(g.vsNifty.gap, 2)} points ({moveText(g.vsNifty.gapPct, "pts")})</b> against the
          Nifty 50's close of <span className="num">{nf(g.vsNifty.niftyClose, 2)}</span> on {dayOf(g.vsNifty.niftyDate)}. {g.vsNifty.note}</p>)}
      {!g.vsNifty && g.vsNiftyWhy && <p className="wmk-why"><b>No gap to the Nifty 50:</b> {g.vsNiftyWhy}</p>}
      <p className="wmk-india"><b>India:</b> {g.india}{drivers && g.driverUrl && <> <Link to={g.driverUrl} aria-label="The driver behind GIFT Nifty">The driver</Link></>}</p>
      {g.proxy && (
        <div className="wmk-proxy">
          <h3>{g.proxy.label}</h3>
          <p>{g.proxy.line}</p>
          <div className="wmk-proxy-grid">
            {g.proxy.gauge && <GaugeTile g={g.proxy.gauge} compact level={4} />}
            <table className="wmk-t">
              <caption className="wmk-sr">The India funds and ADRs in New York, their last price and move</caption>
              <thead><tr><th scope="col" className="fp-l">In New York</th><th scope="col">Last</th><th scope="col">Move</th></tr></thead>
              <tbody>{g.proxy.rows.map((r) => (
                <tr key={r.key}><th scope="row" className="fp-l">{r.label}</th><td className="num">{tileValue(r)}</td>
                  <td className={`num wmk-${moveTone(r.d1)}`}>{r.value == null ? <span title={r.why ?? undefined}>—</span> : moveText(r.d1, r.unit)}</td></tr>))}</tbody>
            </table>
          </div>
        </div>)}
    </section>
  );
}

/** Each Indian ADR beside its NSE close, in rupees per Indian share (from FinLit's ADR premium gauge, Part 26). */
function Adrs({ a }: { a: AdrBlock }) {
  return (
    <div className="wmk-group">
      <h3>Each ADR beside its NSE close</h3>
      {a.why ? <p className="wmk-why">{a.why}</p> : (
        <>
          <div className="wmk-scroll">
            <table className="wmk-t">
              <caption className="wmk-sr">Indian ADRs in New York against their NSE close, in rupees</caption>
              <thead><tr><th scope="col" className="fp-l">Company</th><th scope="col">ADR (US$)</th><th scope="col">Shares per ADR</th><th scope="col">In rupees a share</th><th scope="col">NSE close</th><th scope="col">Premium</th></tr></thead>
              <tbody>{a.rows.map((r) => (
                <tr key={r.nse}><th scope="row" className="fp-l">{r.label || r.nse} <small>({r.adr})</small></th><td className="num">{r.adrClose == null ? "—" : "$" + nf(r.adrClose, 2)}</td>
                  <td className="num">{r.ratio}</td><td className="num">{r.rupees == null ? "—" : "₹" + nf(r.rupees, 2)}</td>
                  <td className="num">{r.nseClose == null ? "—" : "₹" + nf(r.nseClose, 2)}</td>
                  <td className={`num wmk-${moveTone(r.premium)}`}>{moveText(r.premium, "pts")}</td></tr>))}</tbody>
            </table>
          </div>
          <p className="wmk-inst">{a.note} US session of {dayOf(a.date)}, at ₹{a.rupee == null ? "—" : nf(a.rupee, 2)} a dollar. {a.credit}.</p>
        </>)}
    </div>
  );
}

function Gauges({ d }: { d: WorldMarkets }) {
  return (
    <>
      <div className="wmk-gauges">{d.gauges.map((g) => <GaugeTile key={g.id} g={g} compact level={3} />)}</div>
      <p className="wmk-inst">Each gauge is worked out by FinLit, not published by the sources it names. <Link to="/world/gauges">Every gauge with its inputs and method</Link></p>
    </>
  );
}

const EM_COLS = ["growth", "inflation", "currentAccount", "reserves"] as const;

function Em({ em }: { em: EmBlock }) {
  return (
    <div className="wmk-group">
      <p className="wmk-india"><b>India:</b> {em.line}</p>
      {em.why && <p className="wmk-why">{em.why}</p>}
      <div className="wmk-scroll">
        <table className="wmk-t wmk-em">
          <caption className="wmk-sr">India beside sixteen emerging economies</caption>
          <thead><tr><th scope="col" className="fp-l">Economy</th><th scope="col">Main index</th><th scope="col">1 day</th>
            {EM_COLS.map((c) => <th key={c} scope="col">{em.indicators[c]?.label ?? c}</th>)}</tr></thead>
          <tbody>{em.rows.map((r) => (
            <tr key={r.iso3} className={r.iso3 === "IND" ? "wmk-em-in" : undefined}>
              <th scope="row" className="fp-l">{r.name}</th>
              <td><span className="num">{r.index ? tileValue(r.index) : "—"}</span> <small>{r.indexName}</small>
                {!r.index && r.indexWhy && <small className="wmk-em-why"> {r.indexWhy}</small>}
                {r.index && r.index.value == null && r.index.why && <small className="wmk-em-why"> {r.index.why}</small>}</td>
              <td className={`num wmk-${moveTone(r.index?.d1)}`}>{r.index ? moveText(r.index.d1, "pts") : "—"}</td>
              {EM_COLS.map((c) => <td key={c} className="num">{emValue(r[c], em.indicators[c]?.unit ?? "%")}{r[c] && <small> {r[c]!.year}</small>}</td>)}
            </tr>))}</tbody>
        </table>
      </div>
      <p className="wmk-inst">Index levels from Yahoo Finance, delayed 15 min; yearly figures {em.at ? `read ${dayOf(em.at)}` : "read weekly"}. {em.credit}</p>
    </div>
  );
}
