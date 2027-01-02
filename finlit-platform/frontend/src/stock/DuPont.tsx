import { NoteDot } from "../components/DotNote";
import { useMemo, useState } from "react";
import { HScroll } from "../components/HScroll";
import { Icon } from "../lib/icons";
import { useSection, type Financials } from "../lib/api";
import { dupont, dupontSummary, shareText, shareTitle, roeMoveText } from "../lib/dupont";
import { MINUS, nf, num } from "../lib/format";
import { DecodeRoe } from "./DecodeRoe";
import "../styles/dupont.css";
import { DropChev } from "../components/DropChev";
import { capFirst } from "../lib/dots";
import { PeriodCut } from "./PeriodCut";   // task #660 (13-ph3)

const fy = (p: string) => p;   // 25 Dec 2026: "FY26", as every other section of the report writes the year
const arrow = (v: "up" | "down" | "flat") => (v === "up" ? "▲" : v === "down" ? "▼" : "▬");

const NAME = { netMargin: "Net profit margin", turnover: "Asset turnover", multiplier: "Equity multiplier" } as const;
const WHY: Record<string, string> = { m: "Needs net profit and revenue", t: "Needs revenue and total assets", e: "Needs total assets and positive equity", roe: "Needs net profit and positive equity" };
/** A missing figure: an en dash with the reason on hover, keyboard focus and for screen readers. Nothing is estimated. */
function Dash({ why }: { why: string }) { return <span className="dp-dash" tabIndex={0} role="note" title={why} aria-label={`Not available: ${why}`}>–</span>; }

/** DuPont analysis (what drives return on equity) and the margin story with changes in basis points, from the company's own statements. */
const TIP: Record<string, string> = {
  roe: "Return on equity: the profit left for shareholders each year, as a percentage of their equity in the business.",
  m: "Net profit margin: how many rupees of profit are kept from every ₹100 of sales.",
  t: "Asset turnover: how many rupees of sales the company makes from each ₹1 of assets. Higher means the assets work harder.",
  e: "Equity multiplier: total assets divided by shareholders' equity. Higher means more of the assets are funded by liabilities rather than equity.",
};
export function DuPont({ symbol, lender, head }: { symbol: string; lender: boolean; head?: React.ReactNode }) {
  const f = useSection<Financials>(symbol, "financials", !!symbol);
  const [five, setFive] = useState(false);
  const d = useMemo(() => dupont(f.data?.yearly.pl, f.data?.yearly.bs, lender), [f.data, lender]);
  const years = d.years, flagged = years.filter((y) => y.flag);
  const hasUnderlying = years.some((y) => y.underlyingMargin != null);
  const canFive = !lender && years.some((y) => y.taxBurden != null && y.interestBurden != null && y.ebitMargin != null);
  const now = [...years].reverse().find((y) => y.roe != null) ?? null;
  const summary = dupontSummary(d);
  const cur = (i: number) => (i === years.length - 1 ? "cur" : "");
  const has = years.length >= 1 && years.some((y) => y.roe != null);
  const body = (
    <div className="dp">
      {has && (
        <div className="card dp-card dp-main" id="dupont-card">
          {/* developer file 48 (founder, 27 Nov 2026: "too much white space"): one line; the side box ("What drives the return on equity?") was four lines
              tall beside a one-line formula, so the row was as tall as the box */}
          <div className="dp-top">
            <div className="dp-title">
              <p className="faint dp-formula"><Icon name="info" /><span>ROE shows how efficiently a company turns equity into profit: <b>Net profit margin × Asset turnover × Equity multiplier</b><NoteDot>Worked out from the company's own statements, using each year-end balance sheet. Net profit is the part that belongs to the company's shareholders.{d.words.slice(2).map((t) => ` ${t}`).join("")}</NoteDot></span></p>
            </div>
          </div>
          {/* task #502 (dev-44 R19: "Dense for most members" → "Open with the one-line read and the formula cards; tables on demand"): the read comes
              first, then the four formula cards; the year-by-year table and the factor tiles open on a click */}
          {summary && <p className="dp-sum1 dp-lead"><span className="dp-bulb"><Icon name="spark" /></span><span>{summary}</span></p>}
          {now && (
            <div className="dp-strip" role="group" aria-label={`ROE equals ${lender ? "net profit over total income" : "net profit over revenue"} times asset turnover times equity multiplier, ${fy(now.period)}`}>
              {[
                { k: "roe", icon: "gauge", t: "ROE", s: "Return on equity", v: now.roe, f: (v: number) => num(v, 2) + "%" },
                { k: "m", icon: "percent", t: "Net profit margin", s: lender ? "Net profit / Total income" : "Net profit / Revenue", v: now.netMargin, f: (v: number) => num(v, 2) + "%" },
                { k: "t", icon: "refresh", t: "Asset turnover", s: lender ? "Total income / Assets" : "Revenue / Assets", v: now.turnover, f: (v: number) => num(v, 2) + "×" },
                { k: "e", icon: "balance", t: "Equity multiplier", s: "Assets / Equity", v: now.multiplier, f: (v: number) => num(v, 2) + "×" },
              ].flatMap((c, i) => [
                i > 0 && <span className="dp-op" aria-hidden="true" key={"o" + i}>{i === 1 ? "=" : "×"}</span>,
                <div className={"dp-sc" + (c.k === "roe" ? " roe" : "")} key={c.k} title={TIP[c.k]}>
                  <span className="dp-sci"><Icon name={c.icon as never} /></span>
                  <span className="t">{c.t}</span><small>{c.s}</small>
                  <b>{c.v == null ? <Dash why={WHY[c.k]} /> : c.f(c.v)}</b><small>({fy(now.period)})</small>
                </div>,
              ])}
            </div>
          )}
          <div className="dp-folds">
          <details className="dp-fold dp-years xdd"><summary><b>The figures by year</b><small>{years.length} years of each factor and the calculated ROE</small><DropChev /></summary>
          <PeriodCut periods={years.length}><HScroll className="dp-scroll" label="DuPont analysis">
            <table className="dp-t dp-main-t"><caption className="sr-only">DuPont components by year; the latest year is highlighted</caption>
              <thead><tr><th scope="col" className="fp-l">Component</th>{years.map((y, i) => <th scope="col" key={y.period} className={i === years.length - 1 ? "cur" : ""}>{fy(y.period)}</th>)}</tr></thead>
              <tbody>
                <tr><th scope="row" className="fp-l">Net profit margin<small>{lender ? "Net profit / Total income" : "Net profit / Revenue"}</small></th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.netMargin == null ? <Dash why={WHY.m} /> : num(y.netMargin, 2) + "%"}{y.flag && <sup className="dp-flag" title={y.flag}>⚑</sup>}</td>)}</tr>
                {hasUnderlying && <tr className="sub"><th scope="row" className="fp-l">… without discontinued operations</th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.underlyingMargin == null ? MINUS : nf(y.underlyingMargin, 2) + "%"}</td>)}</tr>}
                {five && canFive && <>
                  <tr className="sub"><th scope="row" className="fp-l">… tax burden (profit after tax / before tax)</th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.taxBurden == null ? MINUS : nf(y.taxBurden, 2)}</td>)}</tr>
                  <tr className="sub"><th scope="row" className="fp-l">… interest burden (pre-tax profit / EBIT)</th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.interestBurden == null ? MINUS : nf(y.interestBurden, 2)}</td>)}</tr>
                  <tr className="sub"><th scope="row" className="fp-l">… EBIT margin</th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.ebitMargin == null ? MINUS : nf(y.ebitMargin, 2) + "%"}</td>)}</tr></>}
                <tr><th scope="row" className="fp-l">Asset turnover<small>{lender ? "Total income / Total assets" : "Revenue / Total assets"}</small></th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.turnover == null ? <Dash why={WHY.t} /> : num(y.turnover, 2) + "×"}</td>)}</tr>
                <tr><th scope="row" className="fp-l">Equity multiplier<small>Total assets / Total equity</small></th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.multiplier == null ? <Dash why={WHY.e} /> : num(y.multiplier, 2) + "×"}</td>)}</tr>
                <tr className="tot"><th scope="row" className="fp-l">Calculated ROE</th>{years.map((y, i) => <td key={y.period} className={cur(i)}>{y.roe == null ? <Dash why={WHY.roe} /> : num(y.roe, 2) + "%"}</td>)}</tr>
              </tbody></table>
          </HScroll></PeriodCut>
          {canFive && <button type="button" className="alx-link dp-more" aria-pressed={five} onClick={() => setFive(!five)}>{five ? "Show the simple three-factor view" : "Split net margin further (tax, interest, operating)"}</button>}
          </details>
          {d.factors.length > 0 && (
            <details className="dp-fold xdd"><summary><b>Each factor explained</b><small>{d.factors.length} factors, with the last five years of each</small><DropChev /></summary>
            <div className="dp-tiles" role="list">{d.factors.map((x) => {
              const sh = shareText(x), spark = years.filter((y) => y[x.key] != null).slice(-5), top = Math.max(...spark.map((y) => Math.abs(y[x.key] as number)), 0);
              const dig = x.key === "netMargin" ? 1 : 2, unit = x.key === "netMargin" ? "%" : "×";
              return (
                <div className={"dp-tile " + x.verdict} role="listitem" key={x.key}>
                  <span className="k">{NAME[x.key]}</span><small>{lender && x.key !== "multiplier" ? x.label.replace("revenue", "total income").replace("Revenue", "Total income") : x.label}</small>
                  <b>{num(x.first ?? 0, dig)}{unit} → {num(x.last ?? 0, dig)}{unit}</b>
                  <span className={"dp-pill " + x.verdict} tabIndex={0} title={shareTitle(x, d.roeFirst, d.roeLast)} aria-label={`${NAME[x.key]} ${x.verdict === "flat" ? "about the same" : x.verdict === "up" ? "rose" : "fell"}${x.changePct == null ? "" : " " + nf(Math.abs(x.changePct), 1) + " per cent"}. ${sh || roeMoveText(d.roeFirst, d.roeLast)}. ${shareTitle(x, d.roeFirst, d.roeLast)}`}>{arrow(x.verdict)} {x.changePct == null ? "" : nf(Math.abs(x.changePct), 1) + "%"}{(sh || roeMoveText(d.roeFirst, d.roeLast)) ? ` · ${capFirst(sh || roeMoveText(d.roeFirst, d.roeLast))}` : ""}</span>
                  <div className="dp-bars" aria-label={`${NAME[x.key]} by year: ${spark.map((y) => `${fy(y.period)} ${num(y[x.key] as number, 2)}${unit}`).join(", ")}`} role="img">
                    {spark.map((y, i) => { const v = y[x.key] as number; return (
                      <span className={"dp-bar1" + (i === spark.length - 1 ? " last" : "")} key={y.period}><i style={{ height: top ? `${Math.max(4, (Math.abs(v) / top) * 100)}%` : "4%" }} /><em>{num(v, dig)}</em><u>{y.period}</u></span>); })}
                  </div>
                </div>);
            })}</div>
            </details>
          )}
          </div>
          {/* 25 Dec 2026: three unusual years were three half-empty bars under each other; they are one line */}
          {flagged.length > 0 && <p className="dp-find"><Icon name="alert" /><span><b>Unusual {flagged.length > 1 ? "years" : "year"}:</b> {flagged.map((y, i) => <span key={y.period}>{i > 0 ? "; " : ""}{fy(y.period)}, {String(y.flag).replace(/\.$/, "").replace(/^[A-Z](?=[a-z])/, (c) => c.toLowerCase())}</span>)}.</span></p>}
          {/* founder, 26 Nov 2026: "too much blank space" beside the summary. The summary runs the card's width, and its notes sit side by side under it */}
          <DecodeRoe pl={f.data?.yearly.pl} bs={f.data?.yearly.bs} lender={lender} said={d.words} />
          {/* Task #725 (change 29): the long notes are behind the grey dot after the formula line; the disclaimer stays in view, at the card's foot */}
          <p className="faint dp-note">Information only, not investment advice.</p>
        </div>
      )}
    </div>
  );
  // as its own section: the header comes only when there is a DuPont analysis to show
  return head ? (has ? <section className="block">{head}{body}</section> : null) : body;
}
