import { NoteDot } from "../components/DotNote";
import { useState } from "react";
import { CompanyAnswer } from "./CompanyAnswer";
import { TabGroup } from "../components/TabGroup";
import { Icon, ExtMark } from "../lib/icons";

import { LineChart } from "../charts/LineChart";
import { cr, dateIN, datesInText, nf, pct, signed } from "../lib/format";
import type { Events, Ratios, Segments, Summary } from "../lib/api";
import { SectionHead } from "./Sections";
import { BuildCard } from "./DiscoverThemes";
import { HistoryTimeline } from "./HistoryTimeline";
import { ChartHelp } from "../components/ChartHelp";
import { SegmentHistory } from "./SegmentMix";
import { OTHERS_COLOR, segmentColors, segmentNames } from "../lib/segmentMix";
import { ChartZoom } from "../components/ChartZoom";
import { CoLogo } from "../components/CoLogo";
import { useClassification } from "../lib/taxonomy";
import { divPlain, divView } from "../lib/dividends17";
import { ActionsTimeline } from "./MoreCharts";
import { sectionNo } from "../lib/sectionNav";
import { capFirst } from "../lib/dots";


/* Ownership (section 11) lives in ./own/OwnershipSection.tsx */
export { OwnershipSection } from "./own/OwnershipSection";

/* ---------------- Company ---------------- */
export function BusinessSection({ s }: { s: Summary }) {
  const cls = useClassification(s.profile.symbol).data;   // NSE's levels, each named (task #192): the provider's `sector` mixed levels
  const p = s.profile, [more, setMore] = useState(false);
  // task #542 (item 58): a description's ISO dates ("went IPO on 2001-07-23") read as every other date on the site ("23 Jul 2001")
  const desc = datesInText((p.description || "Neither of our data sources holds a description of this company yet. The sector, the exchange codes and the announcements below are still shown.").replace(/\s+/g, " "));
  const fromUpstox = !!p.description && s.dataQuality?.secondarySource?.profile === "upstox";
  const nseUrl = p.nse && /^[A-Z0-9&-]{1,20}$/.test(p.nse) ? `https://www.nseindia.com/get-quotes/equity?symbol=${encodeURIComponent(p.nse)}` : null;
  const bseUrl = p.bse && /^\d{6}$/.test(String(p.bse)) ? `https://www.bseindia.com/stock-share-price/x/x/${p.bse}/` : null;
  const long = desc.length > 330;
  return (
    <section className="block">
      <SectionHead id="business" no="Company overview" icon="building" tier="basic" />
      <div className="biz2">
        <div className="card acc acc-key biz-main">
          <svg className="skyline" viewBox="0 0 400 120" aria-hidden="true" preserveAspectRatio="xMaxYMax meet">
            {[[10, 60, 36], [52, 30, 30], [88, 74, 26], [120, 20, 40], [166, 52, 30], [202, 38, 34], [244, 70, 28], [278, 14, 36], [320, 48, 30], [356, 66, 30]].map(([x, y, w], i) => <g key={i}><rect x={x} y={y} width={w} height={120 - y} rx="3" fill="var(--p-growth)" opacity={0.1 + (i % 3) * 0.05} />{Array.from({ length: 4 }, (_, j) => <rect key={j} x={x + 6 + (j % 2) * 12} y={y + 8 + Math.floor(j / 2) * 14} width="5" height="6" rx="1" fill="var(--gold)" opacity=".5" className="win" style={{ animationDelay: `${(i * 4 + j) * 140}ms` }} />)}</g>)}
          </svg>
          <div className="biz-id"><span className="biz-av"><CoLogo symbol={p.symbol} name={p.name} size={58} /></span><div><b>{p.name}</b><div className="biz-tags">{cls?.sector && <span className="chip" title="Sector (NSE)">Sector · {capFirst(cls.sector)}</span>}{cls?.industry && <span className="chip" title="Industry (NSE)">Industry · {capFirst(cls.industry)}</span>}</div></div></div>
          <p className={"biz-desc" + (more ? " open" : "")}>{desc}</p>
          <div className="biz-actions">{long && <button className="btn" onClick={() => setMore(!more)}>{more ? "Show less" : "Read the full description"}</button>}
            {p.website && /^[\w.-]+\.[a-z]{2,}/i.test(p.website) && <a className="chip gold" href={`https://${p.website.replace(/^https?:\/\//, "")}`} target="_blank" rel="noopener noreferrer">{p.website}<ExtMark /></a>}
            {nseUrl && <a className="chip" href={nseUrl} target="_blank" rel="noopener noreferrer" title="This company's page on the National Stock Exchange">NSE: {p.nse}<ExtMark /></a>}
            {bseUrl && <a className="chip" href={bseUrl} target="_blank" rel="noopener noreferrer" title="This company's page on BSE, with its filings and announcements">BSE: {p.bse}<ExtMark /></a>}</div>
          {fromUpstox && <p className="faint biz-src">Description from the company profile at Upstox (our second data source).</p>}
        </div>
        {/* task #532 (dev-44c P6): the Employees box goes (the description already gives the number); the Discover card takes its place beside the
            business card, and a company Discover has not placed gets a short card saying so (task #271, change 20b: what its presentation says it is building) */}
        <BuildCard symbol={p.symbol} name={p.name} />
      </div>
      <CompanyAnswer symbol={p.symbol} />{/* task #663: the answer-first reading, in the words of the company's crawler page */}
      <HistoryTimeline symbol={p.symbol} name={p.name} />{/* task #496: the company history timeline (milestones the team publishes, each with its sources) */}
    </section>
  );
}

/* ---------------- Dividends and announcements ---------------- */
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function DividendsSection({ e, price, r }: { e?: Events; price?: number | null; r?: Ratios }) {
  const [shares, setShares] = useState(100);
  if (!e) return null;
  // Task #222 (19 Nov pack): 17 is "Dividends" with two views; the exchange filings are their own section, 18 News and filings (NewsSection).
  // D1: the year in progress is "so far" (lib/dividends17.ts); the calculator uses the last 12 months, the yield tile's basis. W1: no advice-like line.
  const d = divView(e), divs = e.actions.filter((a) => a.type.endsWith("dividend")), recent = divs.slice(0, 6);
  const payout = r?.latest.dividend_payout?.value ?? null, payHist = r?.history.rows.dividend_payout || [];
  const safe = payout == null ? null : payout < 40 ? ["Comfortable", "good"] : payout < 70 ? ["Moderate", "mid"] : ["Stretched", "warn"];
  const R = 46, C = 2 * Math.PI * R, yld = Math.min(100, ((e.dividendYieldTtm ?? 0) / 5) * 100);
  const paidMonths = new Set(divs.map((x) => new Date(x.date).getMonth()));
  const monthly = (shares * d.ttm) / 12;
  const partLabel = d.partial ? (divs.filter((x) => x.forFY === d.partial!.p).length === 1 && divs.find((x) => x.forFY === d.partial!.p)?.type === "interim_dividend" ? "the interim dividend declared so far" : "the dividends declared so far") : "";
  return (
    <section className="block">
      <SectionHead id="dividends" no="Dividends" icon="coins" tier="basic" sub="Amounts are adjusted for splits and bonuses."
        simple={e.dividendYieldTtm != null ? { tone: d.streak >= 5 && d.rising >= 3 ? "good" : "info", text: divPlain(e.dividendYieldTtm, d, payout, nf) } : null} />
      <div className="dvk">
        {/* developer file 47 (founder, 27 Nov 2026: "section 11, the four boxes are too colourful"): one strip in the report's gold and ink, not four colours */}
        <div className="dk">
          <div className="dk-ring"><svg viewBox="0 0 120 120" aria-hidden="true"><defs><linearGradient id="dvy" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#F3E6BF" /><stop offset=".5" stopColor="var(--gold)" /><stop offset="1" stopColor="var(--gold-deep)" /></linearGradient></defs><circle cx="60" cy="60" r={R} fill="none" stroke="var(--s3)" strokeWidth="10" /><circle className="ring-in" cx="60" cy="60" r={R} fill="none" stroke="var(--gold)" strokeWidth="10" strokeLinecap="round" strokeDasharray={`${(C * yld) / 100} ${C}`} transform="rotate(-90 60 60)" /></svg><b>{pct(e.dividendYieldTtm)}</b></div>
          <div><span className="label">Dividend yield</span><p>Yearly cash per ₹100 invested. Ring: against a 5% scale.</p></div>
        </div>
        <div className="dk">
          <span className="dk-i"><Icon name="percent" /></span>
          <div><span className="label">Share of profit paid out</span><b className="dk-v">{payout == null ? "—" : nf(payout, 0) + "%"}</b>{safe && <span className={"dk-tag " + safe[1]}>{safe[0]}</span>}<p>{payout == null ? "" : payout < 40 ? "Plenty of room to keep paying." : payout < 70 ? "A balanced split between owners and growth." : "Little left over; the dividend could be harder to sustain."}</p></div>
        </div>
        <div className="dk">
          <span className="dk-i"><Icon name="growth" /></span>
          <div><span className="label">Dividend growth</span><b className="dk-v">{d.cagr == null ? "—" : (d.cagr >= 0 ? "+" : "−") + nf(Math.abs(d.cagr), 0) + "% a year"}</b>
            <p>{d.first && d.last ? `From ₹${nf(d.first.v, 2)} (${d.first.p}) to ₹${nf(d.last.v, 2)} (${d.last.p}) per share.` : "No dividend in the years shown."}{d.partial ? ` ${d.partial.p} is not over yet.` : ""}</p></div>
        </div>
        <div className="dk">
          <span className="dk-i"><Icon name="check" /></span>
          <div><span className="label">Years paid in a row</span><b className="dk-v">{d.streak} of {d.total}</b><div className="dk-dots">{d.years.filter((y) => !y.part || y.v > 0).map((y) => <i key={y.p} className={(y.v > 0 ? "on" : "") + (y.part ? " part" : "")} title={y.part ? `${y.p} so far: ₹${nf(y.v, 2)}` : `${y.p}: ₹${nf(y.v, 2)}`} />)}</div></div>
        </div>
      </div>
      {e.actionsNote && <p className="faint div-actions-note" role="note">{e.actionsNote}{(e.unadjustedFalls ?? []).map((f) => ` The price fell ${nf(f.fall, 1)}% on ${f.day} and no split or bonus is on record for it.`).join("")}</p>}
      <TabGroup label="Dividends" views={[
        { key: "history", label: "Dividend history", content: <>
      <div className="div3">
        <div className="card acc acc-key">
          <div className="card-h"><h3><span className="ci"><Icon name="bars" /></span>Dividend per share<ChartHelp id="div-dps" /><NoteDot>{e.dividendsByFY.basis}.{d.partial ? ` *${d.partial.p} is in progress: ${partLabel}. The average line uses ended years.` : ""}</NoteDot></h3><span className="s">₹ per financial year</span></div>
          <ChartZoom label="Dividend per share by year" className="cz-top">
          <div className="dbars" data-chart style={{ "--avg": `${(d.avg / d.max) * 150}px` } as React.CSSProperties}>
            {d.years.map((y, i) => {
              const prv = d.years[i - 1]?.v, g = !y.part && i && prv ? ((y.v - prv) / prv) * 100 : null;
              return <div className={"dcol" + (y.part ? " part" : "")} key={y.p}>{y.part ? <b className="yoy part">so far</b> : g != null && <b className={"yoy " + (g >= 0 ? "up" : "down")}>{g >= 0 ? "▲" : "▼"}{nf(Math.abs(g), 0)}%</b>}<span>₹{nf(y.v, 2)}</span><i style={{ height: Math.max(6, (y.v / d.max) * 150), animationDelay: `${i * 90}ms` }} /><em>{y.p}{y.part ? "*" : ""}</em></div>;
            })}
            <u className="avgline"><b>average</b></u>
          </div>
          </ChartZoom>
          {/* Task #725 (change 29): the basis note is behind the grey dot at the end of the card title */}
        </div>
        <div className="card acc">
          <div className="card-h"><h3><span className="ci"><Icon name="percent" /></span>Payout ratio over time<ChartHelp id="payout" /></h3><span className="s">% of profit paid as dividends</span></div>
          {payHist.filter((x) => x != null).length > 1 ? <LineChart periods={r!.history.periods} series={[{ key: "payout", label: "Payout", color: "var(--c1)", values: payHist }]} fmt={(x) => nf(x, 0) + "%"} area height={300} /> : <p className="muted">Not enough history to chart.</p>}
        </div>
      </div>
        </> },
        { key: "pay", label: "What it would pay you", content: <>
      <div className="div3">
        <div className="card acc dv-calc">
          <div className="card-h"><h3><span className="ci"><Icon name="wallet" /></span>What would it pay you?<ChartHelp id="div-calc" /></h3><span className="s">Drag or type</span></div>
          <label className="dv-in"><span>If you owned</span><input type="number" min={1} max={1000000} value={shares} onChange={(ev) => setShares(Math.max(1, Math.min(1000000, Math.round(Number(ev.target.value) || 1))))} aria-label="Number of shares" /><span>shares</span></label>
          <input className="dv-rng" type="range" min={1} max={1000} value={Math.min(shares, 1000)} onChange={(ev) => setShares(Number(ev.target.value))} aria-label="Shares slider" />
          <div className="dv-out">
            {price != null && <div><span className="label">You would invest</span><b>₹{nf(shares * price, 0)}</b></div>}
            <div className="hl"><span className="label">Dividends in the last 12 months</span><b>₹{nf(shares * d.ttm, 0)}</b><small>≈ ₹{nf(monthly, 0)} a month</small></div>
            {price != null && <div><span className="label">Return on that money</span><b>{pct((d.ttm / price) * 100)}</b></div>}
          </div>
          <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "12px 0 0" }}>Based on the dividends declared in the last 12 months (₹{nf(d.ttm, 2)} a share{d.ttmAdjusted ? (d.ttmSplit ? ", adjusted for the split" : ", adjusted for splits and bonuses") : ""}) and today's price, before tax. Past dividends do not guarantee future ones.</p>
        </div>
        <div className="card acc">
          <div className="card-h"><h3><span className="ci"><Icon name="coins" /></span>When it usually pays<ChartHelp id="div-months" /></h3><span className="s">Months with past payouts</span></div>
          <div className="cal">{MONTHS.map((m, i) => <span key={m} className={paidMonths.has(i) ? "on" : ""}>{m}</span>)}</div>
          <div className="payouts">{recent.map((x, i) => <div className="pay" key={x.date + x.amount} style={{ animationDelay: `${i * 70}ms` }}><div className="pc">₹{nf(x.amount ?? 0, x.amount && x.amount % 1 ? 2 : 0)}</div><div><b>{x.type === "interim_dividend" ? "Interim" : x.type === "special_dividend" ? "Special" : "Final"}</b><span>{dateIN(x.date)}</span></div></div>)}</div>
        </div>
      </div>
        </> },
        // developer file 41: the corporate actions timeline of the old Chart lab (section 08, Events & peers) is a view of this section
        { key: "actions", label: "Bonus and splits", content: <ActionsTimeline e={e} /> },
      ]} />
      <p className="faint nf-x">Board decisions, record dates and other dividend notices are listed in <a href="#news">{sectionNo("news")} News and filings</a>.</p>
    </section>
  );
}

/* ---------------- Revenue segmentation (Section 14 of the report) ---------------- */
export function SegmentCard({ seg }: { seg?: Segments }) {
  const latest = seg?.latest || [];
  const top = latest[0], conc = top?.sharePct ?? 0;
  const colors = segmentColors(segmentNames(seg)).color;  // one colour per segment, shared by the rows, the chart and the table
  const col = (name: string) => colors[name] ?? OTHERS_COLOR;
  return (
    <div className="card acc acc-key">
      <div className="card-h"><h3 className="seg-title"><span className="ci"><Icon name="pie" /></span>Revenue by business segment<ChartHelp id="segments" /></h3><span className="s">{seg?.periods[seg.periods.length - 1] || ""}</span></div>
      {latest.length ? (
        <>
          {/* developer file 42 (founder, 26 Nov 2026: "Revenue by business segment" revamped): one ranked row a segment, with its share drawn as a
              bar out of 100% and its revenue, growth and margin in columns, in place of the coloured strip and the tiles (five tiles in a grid of
              three left a hole, the small segments' labels were squeezed, and each figure sat in a different place in each tile). */}
          <div className="sgr" role="table" aria-label={`Revenue by business segment, ${seg?.periods[seg.periods.length - 1] || "latest year"}`}>
            <div className="sgr-r sgr-hd" role="row"><span role="columnheader">Segment</span><span role="columnheader">Share of all segments' revenue</span><span role="columnheader">Revenue</span><span role="columnheader">vs last year</span><span role="columnheader" title="Segment result (EBIT) as a share of its revenue">Margin</span></div>
            {latest.map((x) => {
              const m = x.ebit != null && x.revenue ? (x.ebit / x.revenue) * 100 : null;
              return (
                <div className="sgr-r" role="row" key={x.name} style={{ "--bc": col(x.name) } as React.CSSProperties}>
                  <span className="sgr-n" role="rowheader"><i aria-hidden="true" /><span><b>{x.name}</b>{x.includes?.length ? <small>Includes {x.includes.join(", ")}</small> : null}</span></span>
                  <span className="sgr-s" role="cell"><span className="sgr-t" aria-hidden="true"><b style={{ width: `${Math.min(100, Math.max(0, x.sharePct || 0))}%` }} /></span><em>{x.sharePct == null ? "—" : pct(x.sharePct, 1)}</em></span>
                  <span className="sgr-v" role="cell">{x.revenue == null ? "—" : `₹${cr(x.revenue)} Cr`}</span>
                  <span className={"sgr-g " + (x.growthPct == null ? "" : x.growthPct >= 0 ? "pos" : "neg")} role="cell">{x.growthPct == null ? "—" : signed(x.growthPct, 1)}<small> vs last year</small></span>
                  <span className="sgr-m" role="cell" title="Segment result (EBIT) as a share of its revenue">{m == null ? "—" : `${nf(m, 1)}%`}<small> margin</small></span>
                </div>
              );
            })}
          </div>
          <div className={"seg-note " + (conc >= 70 ? "warn" : "")}>{conc >= 70 ? `${top.name} brings in ${nf(conc, 0)}% of revenue, so the business depends mostly on one segment.` : "Revenue is spread across several segments, which spreads the risk."}</div>
          <SegmentHistory seg={seg} />
        </>
      ) : (
        // 23 Dec 2026 (for #899): 59 of the top 60 companies' stored segments were empty (the data provider's answer had none), and the card said
        // "This company does not report revenue by segment" of companies that do. It names the source of the gap instead.
        <p className="muted">{seg ? "Our data provider has no revenue-by-segment figures for this company." : "Revenue by segment is not available for this company yet."}</p>
      )}
    </div>
  );
}
