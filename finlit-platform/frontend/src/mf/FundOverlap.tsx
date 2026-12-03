// Task #491: Portfolio Overlap & Diversification, on the mutual fund compare page right under the NAV chart and before "The numbers".
// Every figure comes from lib/fundOverlap.ts (tested there) over each scheme's latest disclosed portfolio, the same answer its own page shows
// (GET /api/mf/{code}/portfolio, free like the holdings on the scheme page). Describes; never advises.
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { dateIN, nf } from "../lib/format";
import { useFundPortfolios } from "../lib/mf";
import { BAND_HIGH_ABOVE, BAND_LOW_BELOW, SORT_LABELS, computeOverlap, insights, overlapBand, sortStocks, type Band, type Overlap, type SortBy } from "../lib/fundOverlap";
import { InfoTip } from "../stock/PrismCardView";
import { SERIES_STYLE } from "./FundChart";
import "../styles/task491.css";

export type OverlapFund = { code: number; name: string };

/** The weights and the score as the (i) explains them: the reading of the brief recorded in the PR. */
export const SCORE_TIP = "Overlap of two funds = for every stock both hold, the smaller of its two weights, added up. Each weight is the share of the fund's whole NAV the fund discloses for that stock; cash, debt and other non-equity lines are left out and the share weights are not scaled up, so they cannot inflate the overlap. Score = 100 − the average overlap of every pair of funds: 100 means no stock in common, 0 means the same stocks in the same weights.";
const BAND_TIP = `Descriptive bands used on this page, not regulatory classes: below ${BAND_LOW_BELOW}% low overlap, ${BAND_LOW_BELOW}% to ${BAND_HIGH_ABOVE}% moderate, above ${BAND_HIGH_ABOVE}% high.`;
const CONTRIB_TIP = "The stock's part of the average overlap: the smaller of its two weights for every pair of funds, averaged over all the pairs. The column adds up to the average portfolio overlap.";
const SHOW_FIRST = 10, NAMES_FIRST = 6;

const pct = (v: number, d = 1) => nf(v, d) + "%";
const bandClass = (b: Band) => "mfo-b-" + b.toLowerCase();
const short = (n: string, max = 28) => (n.length > max ? n.slice(0, max - 1).trimEnd() + "…" : n);

function Sw({ i }: { i: number }) {
  return <i className="mf-sw" style={{ borderColor: SERIES_STYLE[i % SERIES_STYLE.length].color, borderTopStyle: i === 0 ? "solid" : i === 1 ? "dashed" : "dotted" }} aria-hidden="true" />;
}

function BandChip({ band }: { band: Band }) {
  return <span className={"mfo-chip " + bandClass(band)}><i aria-hidden="true" />{band} overlap</span>;
}

/** The low / moderate / high strip with a marker at the average overlap. */
function Meter({ avg }: { avg: number }) {
  const band = overlapBand(avg);
  return (
    <div className="mfo-meter" role="img" aria-label={`Average overlap ${nf(avg, 1)} percent: ${band.toLowerCase()} overlap (${BAND_TIP})`}>
      <div className="mfo-meter-bar" aria-hidden="true">
        <span className="mfo-z mfo-b-low" style={{ width: `${BAND_LOW_BELOW}%` }} />
        <span className="mfo-z mfo-b-moderate" style={{ width: `${BAND_HIGH_ABOVE - BAND_LOW_BELOW}%` }} />
        <span className="mfo-z mfo-b-high" style={{ width: `${100 - BAND_HIGH_ABOVE}%` }} />
        <b className="mfo-mark" style={{ left: `${Math.min(100, Math.max(0, avg))}%` }} />
      </div>
      <div className="mfo-meter-k" aria-hidden="true"><span>Low<small>0–{BAND_LOW_BELOW}%</small></span><span>Moderate<small>{BAND_LOW_BELOW}–{BAND_HIGH_ABOVE}%</small></span><span>High<small>above {BAND_HIGH_ABOVE}%</small></span></div>
    </div>
  );
}

function Overview({ o, names }: { o: Overlap; names: string[] }) {
  const total = o.stocks.length;
  const knownNames = o.known.map((i) => names[i]);
  const missing = o.funds.filter((f) => f.state !== "ok").map((f) => names[f.index]);
  return (
    <>
      <div className="mfo-tiles">
        <div className="mfo-tile mfo-score">
          <span className="mfo-k">Diversification Score <InfoTip text={SCORE_TIP} /></span>
          {o.complete ? <b className="mfo-v">{nf(o.score!, 0)}<small>/100</small></b>
            : <><b className="mfo-v mfo-na" aria-label="No complete score">—</b>
              <span className="mfo-s mfo-part">Not complete: {missing.length ? `${listNames(missing)}: holdings not available` : "some share lines are listed with no weight"} (see the note below).</span>
              {o.score != null && <span className="mfo-s">Partial, among {listNames(knownNames)} only: <b>{nf(o.score, 0)}/100</b></span>}</>}
          {o.complete && <span className="mfo-s">0 = the same stocks in the same weights · 100 = no stock in common</span>}
        </div>
        <div className="mfo-tile">
          <span className="mfo-k">Average Portfolio Overlap <InfoTip text={BAND_TIP} /></span>
          <b className="mfo-v">{pct(o.avg!)}</b>
          <span className="mfo-s">{o.pairs.length === 1 ? "the one pair" : `average of ${o.pairs.length} pairs`}{o.complete ? "" : " (partial)"}</span>
          <BandChip band={o.band!} />
        </div>
        <div className="mfo-tile">
          <span className="mfo-k">Common Stocks</span>
          <b className="mfo-v">{o.common.length}</b>
          <span className="mfo-s">held by two or more of the funds</span>
        </div>
        <div className="mfo-tile">
          <span className="mfo-k">Unique Stocks</span>
          <b className="mfo-v">{o.unique.length}</b>
          <span className="mfo-s">held by only one fund, of {total} stocks in all</span>
        </div>
      </div>
      <Meter avg={o.avg!} />
    </>
  );
}
const listNames = (xs: string[]) => (xs.length <= 1 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

function Dates({ o, names }: { o: Overlap; names: string[] }) {
  return (
    <div className="mfo-dates">
      <span className="mfo-dl">Holdings as disclosed</span>
      <ul>{o.funds.map((f) => (
        <li key={f.code}><Sw i={f.index} /><span className="mfo-dn" title={f.name}>{short(names[f.index], 34)}</span>
          {f.state === "ok" ? <span className="mfo-dd">{f.asOf ? dateIN(f.asOf) : "date not stated"}{f.sourceUrl ? <> · <a href={f.sourceUrl} target="_blank" rel="noopener noreferrer">{f.source || "source"}</a></> : f.source ? <> · {f.source}</> : null}</span>
            : <span className="mfo-dd mfo-miss">not available</span>}</li>))}</ul>
      {o.dates.differ && <p className="mf-note warn" role="note"><Icon name="alert" /><span>The disclosure dates differ ({o.dates.distinct.map((d) => dateIN(d)).join(", ")}{o.known.some((i) => !o.funds[i].asOf) ? ", and one not stated" : ""}). Each fund is compared as it last published its holdings, so part of the overlap, or the lack of it, may come from changes made in the months between.</span></p>}
    </div>
  );
}

function Matrix({ o, names }: { o: Overlap; names: string[] }) {
  const cell = (i: number, j: number) => {
    const fi = o.funds[i], fj = o.funds[j];
    if (fi.state !== "ok" || fj.state !== "ok") {
      const who = fi.state !== "ok" ? fi : fj;
      return <td key={j} className="mfo-cell mfo-nd" title={`${who.name}: holdings not available. Not counted as zero overlap.`}><span aria-label="Not available">—</span></td>;
    }
    if (i === j) return <td key={j} className="mfo-cell mfo-self" title="A fund overlaps fully with itself"><span>100%</span></td>;
    const p = o.pairs.find((x) => (x.a === i && x.b === j) || (x.a === j && x.b === i))!;
    const b = overlapBand(p.pct);
    return <td key={j} className={"mfo-cell " + bandClass(b)} title={`${names[i]} and ${names[j]}: ${pct(p.pct)} overlap, ${p.common} stocks in common (${b.toLowerCase()})`}>
      <span>{pct(p.pct)}</span><small>{b}</small></td>;
  };
  return (
    <div className="mfo-block">
      <h4 className="mfo-h">Stock overlap matrix <InfoTip text="Each box is the overlap of the fund in its row with the fund in its column: for every stock both hold, the smaller of the two weights, added up. Colours follow the low, moderate and high bands." /></h4>
      <div className="tw mfo-scroll" tabIndex={0} role="region" aria-label="Stock overlap matrix, scrolls sideways on a small screen">
        <table className="mfo-matrix">
          <caption className="sr-only">Pairwise portfolio overlap of the chosen schemes, in percent</caption>
          <thead><tr><th scope="col"><span className="sr-only">Fund</span></th>{o.funds.map((f) => <th scope="col" key={f.code} title={f.name}><Sw i={f.index} />{short(names[f.index], 24)}</th>)}</tr></thead>
          <tbody>{o.funds.map((f) => <tr key={f.code}><th scope="row" title={f.name}><Sw i={f.index} />{short(names[f.index], 24)}</th>{o.funds.map((g) => cell(f.index, g.index))}</tr>)}</tbody>
        </table>
      </div>
      <p className="mfo-legend" aria-hidden="true"><span className="mfo-chip mfo-b-low"><i />Low below {BAND_LOW_BELOW}%</span><span className="mfo-chip mfo-b-moderate"><i />Moderate {BAND_LOW_BELOW}–{BAND_HIGH_ABOVE}%</span><span className="mfo-chip mfo-b-high"><i />High above {BAND_HIGH_ABOVE}%</span></p>
    </div>
  );
}

function StockName({ s }: { s: { name: string; symbol: string | null; isin: string | null } }) {
  return s.symbol ? <Link to={`/stocks/${encodeURIComponent(s.symbol)}`} title={s.isin ? `ISIN ${s.isin}` : undefined}>{s.name}</Link> : <span title={s.isin ? `ISIN ${s.isin}` : "No ISIN in the fund's file"}>{s.name}</span>;
}

function Common({ o, names }: { o: Overlap; names: string[] }) {
  const [by, setBy] = useState<SortBy>("overlap");
  const [all, setAll] = useState(false);
  const rows = useMemo(() => sortStocks(o.common, by), [o.common, by]);
  const shown = all ? rows : rows.slice(0, SHOW_FIRST);
  const K = o.known.length;
  if (!rows.length) return (
    <div className="mfo-block"><h4 className="mfo-h">Common stocks</h4><p className="muted">None of the selected funds holds a stock that another selected fund holds{K < o.funds.length ? " (among the funds whose holdings are known)" : ""}.</p></div>);
  return (
    <div className="mfo-block">
      <div className="mfo-hrow">
        <h4 className="mfo-h">Common stocks <span className="mfo-n">{rows.length}</span></h4>
        <div className="seg mfo-sort" role="group" aria-label="Sort the common stocks by">{(Object.keys(SORT_LABELS) as SortBy[]).map((k) => <button key={k} type="button" aria-pressed={by === k} onClick={() => setBy(k)}>{SORT_LABELS[k]}</button>)}</div>
      </div>
      <div className="tw mfo-scroll" tabIndex={0} role="region" aria-label="Common stocks, scrolls sideways on a small screen">
        <table className="mfo-common">
          <caption className="sr-only">Stocks held by two or more of the chosen schemes, with each scheme's weight</caption>
          <thead><tr><th scope="col">Stock</th>{o.funds.map((f) => <th scope="col" className="num" key={f.code} title={f.name}><Sw i={f.index} />{short(names[f.index], 20)} weight</th>)}
            <th scope="col" className="num">Held by</th><th scope="col" className="num">Overlap <InfoTip text={CONTRIB_TIP} end /></th></tr></thead>
          <tbody>{shown.map((s) => (
            <tr key={s.key}><th scope="row"><StockName s={s} /></th>
              {s.weights.map((w, i) => <td key={i} className={"num" + (w === 0 ? " mfo-zero" : "")}>{w == null ? <span title={`${o.funds[i].name}: holdings not available`} aria-label="Not available">—</span> : pct(w, 2)}</td>)}
              <td className="num">{s.holders} of {K}</td><td className="num"><b>{pct(s.contribution, 2)}</b></td></tr>))}</tbody>
        </table>
      </div>
      {rows.length > SHOW_FIRST && <button type="button" className="btn mfo-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? `Show the first ${SHOW_FIRST}` : `Show all ${rows.length} common stocks`}</button>}
      <p className="faint mfo-fine">Weights are each fund's own, as a percent of its NAV; 0% means the fund's holdings are known and it does not hold the stock. The overlap column adds up to the average portfolio overlap ({pct(o.avg!, 2)}).</p>
    </div>
  );
}

function Unique({ o, names }: { o: Overlap; names: string[] }) {
  const [open, setOpen] = useState<Record<number, boolean>>({});
  return (
    <div className="mfo-block">
      <h4 className="mfo-h">Unique holdings <InfoTip text="Stocks held by only one of the selected funds: what each fund adds that the others do not already hold." /></h4>
      <ul className="mfo-uniq">{o.funds.map((f) => {
        const u = o.perFund.find((x) => x.index === f.index);
        if (!u) return <li key={f.code} className="mfo-ucard"><p className="mfo-uh"><Sw i={f.index} /><b title={f.name}>{short(names[f.index], 40)}</b></p><p className="muted">Holdings not available: {f.why}</p></li>;
        const list = open[f.index] ? u.stocks : u.stocks.slice(0, NAMES_FIRST);
        return (
          <li key={f.code} className="mfo-ucard">
            <p className="mfo-uh"><Sw i={f.index} /><b title={f.name}>{short(names[f.index], 40)}</b></p>
            <p className="mfo-ufig"><b>{u.count}</b> stock{u.count === 1 ? "" : "s"} of its own · <b>{pct(u.pct, 2)}</b> of the fund</p>
            <p className="faint mfo-ushared">{pct(u.sharedPct, 2)} in stocks another selected fund also holds{f.excludedPct >= 0.005 ? ` · ${pct(f.excludedPct, 2)} in cash, debt and other non-equity` : ""}</p>
            {u.count > 0 ? <ol className="mfo-ulist">{list.map((s) => <li key={s.key}><StockName s={s} /><span>{pct(s.w, 2)}</span></li>)}</ol>
              : <p className="muted mfo-unone">{f.equityLines ? "Every stock it holds is also in another selected fund." : "It holds no shares in its latest disclosure."}</p>}
            {u.count > NAMES_FIRST && <button type="button" className="mfo-link" aria-expanded={!!open[f.index]} onClick={() => setOpen({ ...open, [f.index]: !open[f.index] })}>{open[f.index] ? "Show fewer" : `Show all ${u.count}`}</button>}
          </li>);
      })}</ul>
    </div>
  );
}

function Advanced({ o, names }: { o: Overlap; names: string[] }) {
  const pairs = [...o.pairs].sort((a, b) => b.pct - a.pct);
  return (
    <details className="mfo-adv">
      <summary><Icon name="info" />Advanced details: how this is worked out, and the data behind it</summary>
      <div className="mfo-advb">
        <h5>Method</h5>
        <ul className="mfo-rules">
          <li>Overlap of funds A and B = Σ min(weight in A, weight in B) over every stock; a stock a fund does not hold weighs 0 in it. Average overlap = the mean over every pair of funds (C(K, 2) pairs for K funds). Diversification Score = 100 − average overlap.</li>
          <li>Weights are the latest disclosed monthly portfolio of each scheme, each stock as the percent of the fund's whole NAV that the fund house publishes. They are not scaled up to 100% of the share part, so a fund's cash, debt and other non-equity money cannot inflate its overlap.</li>
          <li>Cash, debt, money market, REITs and InvITs, units of other funds, derivatives and company bonds filed among shares are left out of the stock-to-stock sums.</li>
          <li>Stocks are matched by ISIN, not by name. A company's fully paid and partly paid shares count as one stock (the same issuer in the ISIN); two lines of one security in one fund are added together. A share line with no ISIN is never matched by its name: it stays that fund's own.</li>
          <li>A fund whose holdings are not available is left out of every figure, never counted as zero overlap; the score is then marked partial and not shown as complete.</li>
          <li>Bands: below {BAND_LOW_BELOW}% low, {BAND_LOW_BELOW}% to {BAND_HIGH_ABOVE}% moderate, above {BAND_HIGH_ABOVE}% high. These describe holdings; they are not regulatory classes.</li>
        </ul>
        <h5>The data used, fund by fund</h5>
        <div className="tw mfo-scroll" tabIndex={0} role="region" aria-label="Data used for each fund">
          <table className="mfo-data">
            <thead><tr><th scope="col">Fund</th><th scope="col">Disclosed</th><th scope="col" className="num">Stocks counted</th><th scope="col" className="num">Shares, % of NAV</th><th scope="col" className="num">Left out (non-equity)</th><th scope="col">Notes</th>{o.known.length >= 3 && <th scope="col" className="num">Score of the others without it</th>}</tr></thead>
            <tbody>{o.funds.map((f) => (
              <tr key={f.code}><th scope="row" title={f.name}><Sw i={f.index} />{short(names[f.index], 30)}</th>
                {f.state === "ok" ? <>
                  <td>{f.asOf ? dateIN(f.asOf) : "not stated"}</td><td className="num">{f.w.size}</td><td className="num">{pct(f.equityPct, 2)}</td>
                  <td className="num">{f.excludedLines} line{f.excludedLines === 1 ? "" : "s"}, {pct(f.excludedPct, 2)}</td>
                  <td>{[f.combined.length ? `${f.combined.map((c) => `${c.name} (${c.lines} lines)`).join(", ")} combined as one stock` : "",
                    f.noIsinLines ? `${f.noIsinLines} share line${f.noIsinLines === 1 ? "" : "s"} with no ISIN (${pct(f.noIsinPct, 2)}) kept as its own` : "",
                    f.noWeightLines ? `${f.noWeightLines} share line${f.noWeightLines === 1 ? "" : "s"} with no weight` : ""].filter(Boolean).join("; ") || "—"}</td>
                  {o.known.length >= 3 && <td className="num">{o.without[f.index] == null ? "—" : `${nf(o.without[f.index]!, 0)}/100`}</td>}
                </> : <td colSpan={o.known.length >= 3 ? 6 : 5} className="muted">Holdings not available: {f.why}</td>}
              </tr>))}</tbody>
          </table>
        </div>
        <h5>Every pair, most alike first</h5>
        <ol className="mfo-pairs">{pairs.map((p) => (
          <li key={`${p.a}-${p.b}`}><span><Sw i={p.a} />{short(names[p.a], 30)} <span className="faint">and</span> <Sw i={p.b} />{short(names[p.b], 30)}</span>
            <b className={bandClass(overlapBand(p.pct))}>{pct(p.pct)}</b>
            <small className="faint">{p.common} stock{p.common === 1 ? "" : "s"} in common{p.drivers.length ? `; largest shared: ${p.drivers.slice(0, 3).map((d) => `${o.info.get(d.key)?.short ?? d.key} ${pct(d.w, 2)}`).join(", ")}` : ""}</small></li>))}</ol>
      </div>
    </details>
  );
}

/** A scheme's name for sentences and headings: AMFI's name without its bracketed former name ("... Fund (erstwhile Bluechip Fund)" -> "... Fund"). */
export const plainName = (n: string) => n.replace(/\s*\((?:erstwhile|formerly)[^)]*\)/gi, "").replace(/\s+/g, " ").trim() || n;

/** The section. `funds` in the order of the page (the chart's colours and lines follow it). */
export function FundOverlap({ funds }: { funds: OverlapFund[] }) {
  const names = useMemo(() => funds.map((f) => plainName(f.name)), [funds]);
  const qs = useFundPortfolios(funds.map((f) => f.code));
  const stamp = qs.map((q) => `${q.status}:${q.dataUpdatedAt}`).join("|");
  const o = useMemo(() => computeOverlap(funds.map((f, i) => ({ code: f.code, name: f.name, portfolio: qs[i]?.data,
    error: qs[i]?.isError && !qs[i]?.data ? "the holdings could not be loaded just now; reload the page to try again" : null }))),
  [funds.map((f) => f.code).join(","), stamp]);   // eslint-disable-line react-hooks/exhaustive-deps
  const lines = useMemo(() => (o.settled ? insights(o, (i) => names[i]) : []), [o, names]);
  return (
    <section className="card mf-card mfo" aria-labelledby="mfo-title" aria-busy={!o.settled}>
      <div className="card-h"><h3 id="mfo-title"><span className="ci"><Icon name="grid" /></span>Portfolio Overlap &amp; Diversification</h3></div>
      <p className="mfo-lead">How much of the chosen schemes' money sits in the same companies, from each fund's latest disclosed holdings: shares only, matched by ISIN.</p>
      {!o.settled ? (
        <div className="mfo-wait"><div className="skeleton" style={{ height: 150 }} /><p className="faint">Reading the latest disclosed holdings of each scheme…</p></div>
      ) : o.known.length < 2 ? (
        <div className="pm-empty mfo-empty"><b>The overlap needs the holdings of at least two of the chosen schemes.</b>
          <ul>{o.gaps.map((g) => <li key={g}>{g}</li>)}</ul>
          <Dates o={o} names={names} /></div>
      ) : (
        <>
          <Overview o={o} names={names} />
          {!o.complete && <div className="mf-note warn mfo-gaps" role="note"><Icon name="alert" /><div><b>Partial figures, not a complete score.</b><ul>{o.gaps.map((g) => <li key={g}>{g}</li>)}</ul></div></div>}
          <Dates o={o} names={names} />
          <Matrix o={o} names={names} />
          <Common o={o} names={names} />
          <Unique o={o} names={names} />
          {lines.length > 0 && <div className="mfo-block">
            <h4 className="mfo-h">What the holdings show</h4>
            <ul className="mfo-ins">{lines.map((l) => <li key={l}>{l}</li>)}</ul>
          </div>}
          <Advanced o={o} names={names} />
        </>
      )}
      <p className="faint mf-fine mfo-disc">A holdings-based figure: it describes how much of the funds' share holdings are the same companies. It is not a measure of total portfolio risk or of risk reduction. Information only, not investment advice.</p>
    </section>
  );
}
