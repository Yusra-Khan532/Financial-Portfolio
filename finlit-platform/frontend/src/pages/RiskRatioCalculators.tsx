// Sharpe ratio and Sortino ratio calculators (task #474, free): two pages, one per ratio, in the Valuation & SIP calculators menu group. Both follow
// the team's method note (28 Nov 2026): periodic returns, or prices and NAVs turned into returns; a frequency (12, 52 or 252 periods a year); an annual
// risk-free rate or MAR turned into a per-period rate; the annualised ratio with its conventions stated beside it. All arithmetic is in
// lib/riskRatios.ts (pure, tested against the note's figures). The two pages share their inputs in the address, so the page tabs carry the same returns
// across. Describes the returns entered; information only, not investment advice.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { PageTabs } from "../components/PageTabs";
import { Button, Card, Tab, Tabs } from "../components/ui";
import { Info } from "../components/Info";
import { Icon } from "../lib/icons";
import { useOpenPref } from "../components/DcfIntro";
import { useAuthMaybe } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { useUI } from "../lib/ui";
import { csvText, nf, num } from "../lib/format";
import { band, BAND_WORD, freqOf, FREQS, NOISY_BELOW, NOTE_EXAMPLE, parseSeries, returnsFromPrices, sharpeRatio, sortinoRatio, type Freq, type RatioOk, type RatioResult } from "../lib/riskRatios";
import "../styles/sip.css";          // the disclaimer drop-down is the SIP calculator's (task #424), the same pattern on every calculator
import "../styles/risk-ratios.css";

export type Kind = "sharpe" | "sortino";
type Input = "r" | "p";
export type State = { input: Input; text: string; m: Freq; rate: string; ddof: 0 | 1; denom: "all" | "below" };

const RATE_MIN = -20, RATE_MAX = 100;
const URL_MAX_VALUES = 400;   // a link stays short enough to share; a longer series is left out of the address (the toast says so)

// ------------------------------------------------------------------------------------------------------------- state <-> address
const exampleText = () => NOTE_EXAMPLE.returnsPct.join(", ");
const RETURNS_HELP = "One return per period, oldest first, in per cent: 1.5 means 1.5%. Separate them with commas, spaces or new lines, or paste a column from a spreadsheet; a date column beside them is skipped.";
const PRICES_HELP = "Prices or NAVs, oldest first: one per line, or paste two columns (date and price) from a spreadsheet. They are turned into simple returns: each price ÷ the one before − 1.";
export const defaults = (): State => ({ input: "r", text: exampleText(), m: NOTE_EXAMPLE.m, rate: String(NOTE_EXAMPLE.ratePct), ddof: 1, denom: "all" });
export function fromQuery(q: URLSearchParams): State {
  const d = defaults();
  const m = Number(q.get("f"));
  const rate = q.get("y");
  return {
    input: q.get("k") === "p" ? "p" : q.get("d") != null || q.get("k") === "r" ? "r" : d.input,
    text: q.get("d") != null ? q.get("d")!.split(",").filter(Boolean).slice(0, 20_000).join(q.get("k") === "p" ? "\n" : ", ") : d.text,
    m: FREQS.some((x) => x.m === m) ? (m as Freq) : d.m,
    rate: rate != null && rate.length <= 12 ? rate : d.rate,
    ddof: q.get("sd") === "n" ? 0 : 1,
    denom: q.get("dn") === "below" ? "below" : "all",
  };
}
export function toQuery(s: State): { q: Record<string, string>; cut: boolean } {
  const vals = parseSeries(s.text, s.input === "p").values;
  const q: Record<string, string> = { k: s.input, f: String(s.m), y: s.rate.trim() };
  const cut = vals.length > URL_MAX_VALUES;
  if (!cut) q.d = vals.join(",");
  if (s.ddof === 0) q.sd = "n";
  if (s.denom === "below") q.dn = "below";
  return { q, cut };
}

// ------------------------------------------------------------------------------------------------------------- what the inputs give
export type Worked = { result: RatioResult | null; problem: string | null; returns: number[]; rateAnnual: number | null; count: number };

/** The rate box: a yearly per cent, or the reason it cannot be used. */
export function readRate(text: string, kind: Kind): { value: number | null; problem: string | null } {
  const name = kind === "sharpe" ? "risk-free rate" : "minimum acceptable return (MAR)";
  const t = text.trim().replace(/%$/, "").replace(/[−–]/g, "-");
  if (!t) return { value: null, problem: `Enter the ${name} a year; 0 is allowed.` };
  const v = Number(t);
  if (!Number.isFinite(v)) return { value: null, problem: `The ${name} "${text.trim()}" is not a number. Enter it in per cent a year, such as 6.` };
  if (v < RATE_MIN || v > RATE_MAX) return { value: null, problem: `Enter a ${name} from −${-RATE_MIN}% to ${RATE_MAX}% a year.` };
  return { value: v / 100, problem: null };
}

export function work(s: State, kind: Kind): Worked {
  const p = parseSeries(s.text, s.input === "p");
  const none: Worked = { result: null, problem: null, returns: [], rateAnnual: null, count: p.values.length };
  const noun = s.input === "p" ? "price" : "return";
  if (p.bad.length) {
    const list = p.bad.slice(0, 3).map((b) => `item ${b.at} ("${b.text.slice(0, 20)}")`).join(", ");
    return { ...none, problem: `${p.bad.length === 1 ? "One entry is" : `${p.bad.length} entries are`} not a number: ${list}${p.bad.length > 3 ? " and more" : ""}. Put one ${noun} on each line, or commas between them.` };
  }
  if (p.tooMany) return { ...none, problem: `That is more than 20,000 ${noun}s; the calculator reads up to 20,000. Use a shorter period or a lower frequency.` };
  if (!p.values.length) return { ...none, problem: s.input === "p" ? "Enter the prices or NAVs, oldest first, one per line." : "Enter the returns, one per period, oldest first. 1.5 means 1.5%." };
  let returns: number[];
  if (s.input === "p") {
    const r = returnsFromPrices(p.values);
    if (!r.ok) return { ...none, problem: r.message };
    returns = r.returns;
  } else {
    const bad = p.values.findIndex((v) => v <= -100);
    if (bad >= 0) return { ...none, problem: `Return ${bad + 1} is ${num(p.values[bad], 2)}%. A return cannot be −100% or lower: a holding cannot lose more than all of its value.` };
    if (p.values.some((v) => Math.abs(v) > 1000)) {
      const at = p.values.findIndex((v) => Math.abs(v) > 1000);
      return { ...none, problem: `Return ${at + 1} reads ${p.values[at]}%. Returns are read in per cent (1.5 means 1.5%); if these are prices or NAVs, choose "Enter prices / NAVs" above.` };
    }
    returns = p.values.map((v) => v / 100);
  }
  const rate = readRate(s.rate, kind);
  if (rate.problem) return { ...none, returns, problem: rate.problem };
  const result = kind === "sharpe" ? sharpeRatio(returns, rate.value!, s.m, s.ddof) : sortinoRatio(returns, rate.value!, s.m, s.denom);
  return { result, problem: result.ok ? null : result.message, returns, rateAnnual: rate.value, count: p.values.length };
}

// ------------------------------------------------------------------------------------------------------------- formatting
const pc = (x: number, d = 4) => (x < 0 ? "−" : "") + nf(x * 100, d) + "%";
const ratioText = (x: number) => (x < 0 ? "−" : "") + nf(x, 4);
const COPY: Record<Kind, { title: string; name: string; rateName: string; rateShort: string; risk: string; other: Kind; path: string }> = {
  sharpe: { title: "Sharpe ratio calculator", name: "Sharpe ratio", rateName: "Risk-free rate", rateShort: "risk-free rate", risk: "Standard deviation", other: "sortino", path: "/sharpe-ratio-calculator" },
  sortino: { title: "Sortino ratio calculator", name: "Sortino ratio", rateName: "Minimum acceptable return (MAR)", rateShort: "MAR", risk: "Downside deviation", other: "sharpe", path: "/sortino-ratio-calculator" },
};
/** The conventions the note asks to state beside every result: the frequency, the rate, and the standard deviation (or downside) convention. */
export function conventions(kind: Kind, r: RatioOk, s: State, rateAnnual: number): string {
  const f = freqOf(r.m);
  const rate = `${COPY[kind].rateShort} ${num(rateAnnual * 100, 2)}% a year (${pc(r.rate)} a ${f.period})`;
  const conv = kind === "sharpe" ? (s.ddof === 1 ? "sample standard deviation (n − 1)" : "population standard deviation (n)") : (s.denom === "all" ? "downside deviation over all n periods" : "downside deviation over the periods below the MAR only");
  return `${r.n} ${f.label.toLowerCase()} returns (m = ${r.m}) · ${rate} · ${conv} · simple returns`;
}

// ------------------------------------------------------------------------------------------------------------- inputs
/** Task #486 (the team's picture): "Risk-free rate (annual)" with a % mark and its own field; the explanation is behind the (i), and the quick 0% / 6%
 *  values sit under Advanced options. A wrong value still says why, under the field. */
const RATE_HELP: Record<Kind, string> = {
  sharpe: "A short-term government bill yield for the same period, such as India's 91-day Treasury bill. FinLit's fund pages use 6% a year. It is turned into a rate for each period before it is taken off.",
  sortino: "The return each period has to beat to count as a gain: 0, the risk-free rate, or a return you require. Only periods below it count as risk.",
};
function RateField({ kind, value, onChange }: { kind: Kind; value: string; onChange: (v: string) => void }) {
  const id = useId();
  const { problem } = readRate(value, kind);
  const name = `${COPY[kind].rateName} (annual)`;
  return (
    <div className="rrc-f">
      <span className="rrc-lh"><Icon name="percent" /><label htmlFor={id}>{name}</label><Info g={{ key: `rrc-rate-${kind}`, label: name, what: RATE_HELP[kind] }} /></span>
      <span className={"rrc-box" + (problem ? " bad" : "")}>
        <input id={id} inputMode="decimal" value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={problem ? true : undefined} aria-describedby={id + "h"} />
        <i aria-hidden="true">%</i>
      </span>
      <span className="sr-only" id={id + "h"}>{RATE_HELP[kind]}</span>
      {problem && <p className="rrc-err" role="alert">{problem}</p>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- the result card
function ResultCard({ kind, s, w, query }: { kind: Kind; s: State; w: Worked; query: string }) {
  const c = COPY[kind];
  const r = w.result?.ok ? w.result : null;
  const other = useMemo(() => (r && w.rateAnnual != null ? (kind === "sharpe" ? sortinoRatio(w.returns, w.rateAnnual, s.m) : sharpeRatio(w.returns, w.rateAnnual, s.m)) : null), [r, w.returns, w.rateAnnual, s.m, kind]);
  const f = freqOf(s.m);
  const b = r ? band(r.ratio) : null;
  return (
    <section className="rrc-res" id="rrc-result" aria-label="Result" aria-live="polite">
      <div className="rrc-kv main">
        <span className="rrc-res-n">{c.name}</span>
        <span className={"rrc-val" + (r ? (r.ratio < 0 ? " neg" : "") : " none")}>{r ? ratioText(r.ratio) : "—"}</span>
        <small>{r ? `a year, from ${r.n} ${f.label.toLowerCase()} returns` : "No ratio to show yet"}</small>
      </div>
      {w.problem && <p className="rrc-why" role="status"><b>No {c.name} to show.</b> {w.problem}</p>}
      {r && w.rateAnnual != null && <p className="rrc-conv"><b>Worked out with:</b> {conventions(kind, r, s, w.rateAnnual)}</p>}
      <dl className="rrc-sum">
        <div><dt>Mean return a {f.period}</dt><dd>{r ? pc(r.meanReturn) : "—"}</dd></div>
        <div><dt>{c.rateName} a {f.period}</dt><dd>{r ? pc(r.rate) : "—"}</dd></div>
        <div><dt>Mean excess return</dt><dd className={r && r.mean < 0 ? "neg" : ""}>{r ? pc(r.mean) : "—"}</dd></div>
        <div><dt>{c.risk} a {f.period}</dt><dd>{r ? pc(r.risk) : "—"}</dd></div>
        <div><dt>Ratio a {f.period}</dt><dd>{r ? ratioText(r.perPeriod) : "—"}</dd></div>
        <div><dt>{kind === "sharpe" ? "Periods below the rate" : "Periods below the MAR"}</dt><dd>{r ? `${r.below} of ${r.n}` : "—"}</dd></div>
      </dl>
      {r && b && (
        <div className="rrc-band" aria-label="How the number is usually read">
          {(["below 1", "1 to 2", "above 2"] as const).map((k) => <span key={k} className={"rrc-band-s" + (k === b ? " on" : "")} aria-current={k === b ? "true" : undefined}><b>{k}</b><small>{BAND_WORD[k]}</small></span>)}
        </div>
      )}
      {r && <p className="rrc-note">A common rule of thumb calls a ratio below 1 weak, 1 to 2 decent and above 2 strong. These are conventions, not standards: they depend on the asset class and the period measured.</p>}
      {r && r.mean < 0 && <p className="rrc-note">The mean return is below the {c.rateShort}, so the ratio is negative: over this period the returns did not cover the {c.rateShort}.</p>}
      {r && r.n < NOISY_BELOW && <p className="rrc-note">Based on {r.n} returns. A ratio from fewer than about {NOISY_BELOW} returns is very noisy, so small differences between two funds say little.</p>}
      {r && other && (
        <p className="rrc-other">
          {other.ok ? <>{COPY[c.other].name} on the same returns{c.other === "sortino" ? ", with the same rate as the MAR" : ", with the MAR as the risk-free rate"}: <b>{ratioText(other.ratio)}</b>. </>
            : <>{COPY[c.other].name} on the same returns: none. {other.message} </>}
          <Link to={COPY[c.other].path + query}>Open the {COPY[c.other].title}</Link>
        </p>
      )}
      <p className="rrc-foot">Annualised by × √{s.m}, the industry convention. It assumes each period's return is independent of the last, so it overstates the ratio when returns trend.</p>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------------------- tabs under the calculator
function PeriodTable({ kind, w, s }: { kind: Kind; w: Worked; s: State }) {
  const r = w.result?.ok ? w.result : null;
  if (!r) return <p className="rrc-note">{w.problem ?? "Enter the returns."} The table of each period shows once there is a ratio.</p>;
  const f = freqOf(r.m);
  const sq = r.excess.map((x) => (kind === "sharpe" ? (x - r.mean) ** 2 : Math.min(0, x) ** 2));
  const total = sq.reduce((a, x) => a + x, 0);
  const shown = 600;
  return (
    <>
      <p className="rrc-note">{kind === "sharpe"
        ? `Each return less the risk-free rate of ${pc(r.rate)} a ${f.period}, and its squared distance from the mean excess return of ${pc(r.mean)}. The sum divided by ${r.divisor} (${s.ddof === 1 ? "n − 1" : "n"}), square-rooted, is the standard deviation: ${pc(r.risk)}.`
        : `Each return less the MAR of ${pc(r.rate)} a ${f.period}. Only shortfalls count: each is squared, the rest count as zero. The sum divided by ${r.divisor} (${s.denom === "all" ? "all n periods" : "the periods below the MAR"}), square-rooted, is the downside deviation: ${pc(r.risk)}.`}</p>
      <div className="rrc-tw">
        <table className="rrc-t">
          <thead><tr><th scope="col">Period</th><th scope="col">Return</th><th scope="col">Excess return</th><th scope="col">{kind === "sharpe" ? "(Excess − mean)²" : "Shortfall²"}</th></tr></thead>
          <tbody>{r.excess.slice(0, shown).map((x, i) => (
            <tr key={i}><td>{i + 1}</td><td>{pc(x + r.rate, 2)}</td><td className={x < 0 ? "neg" : ""}>{pc(x, 4)}</td><td>{nf(sq[i] * 1e4, 4)}</td></tr>
          ))}</tbody>
          <tfoot><tr><th scope="row" colSpan={3}>Sum (in %², as the column)</th><td>{nf(total * 1e4, 4)}</td></tr></tfoot>
        </table>
      </div>
      <p className="rrc-hint">{r.excess.length > shown ? `The first ${shown} of ${r.excess.length} periods are listed; the sum and the ratio use all of them. ` : ""}Squares are in per cent squared: 1.0000 is one per cent squared (0.0001 as a decimal).</p>
    </>
  );
}

function About({ kind, onExample }: { kind: Kind; onExample: () => void }) {
  const sharpe = kind === "sharpe";
  return (
    <div className="rrc-about">
      <div>
        <h3>What it measures</h3>
        {sharpe
          ? <p>The Sharpe ratio is the return earned above the risk-free rate for each unit of risk, where risk is the standard deviation of all returns. Every swing around the average counts, upward ones too. Higher means more return for the same swing; it is a plain number with no unit.</p>
          : <p>The Sortino ratio is the return earned above a minimum acceptable return (MAR) for each unit of downside. Only returns below the MAR count as risk, so a fund that jumps upward is not penalised. Higher means more return for the same shortfalls; it is a plain number with no unit.</p>}
        <h3>The formula</h3>
        {sharpe ? <>
          <p className="rrc-formula">r<sub>f</sub> = (1 + R<sub>f</sub>)<sup>1/m</sup> − 1, &nbsp; x<sub>t</sub> = r<sub>t</sub> − r<sub>f</sub></p>
          <p className="rrc-formula">Sharpe = (x̄ ÷ s) × √m, &nbsp; s = √( Σ (x<sub>t</sub> − x̄)² ÷ (n − 1) )</p>
          <p>R<sub>f</sub> is the yearly risk-free rate and r<sub>f</sub> the same rate for one period; r<sub>t</sub> is each period's return, x̄ the mean excess return and n the number of returns; m is the periods in a year: 12 for monthly returns, 52 for weekly, 252 for daily.</p>
        </> : <>
          <p className="rrc-formula">mar = (1 + MAR)<sup>1/m</sup> − 1, &nbsp; x<sub>t</sub> = r<sub>t</sub> − mar</p>
          <p className="rrc-formula">Sortino = (x̄ ÷ DD) × √m, &nbsp; DD = √( Σ min(0, x<sub>t</sub>)² ÷ n )</p>
          <p>MAR is the yearly minimum acceptable return and mar the same rate for one period; r<sub>t</sub> is each period's return, x̄ the mean excess return and n the number of returns; m is the periods in a year: 12 for monthly returns, 52 for weekly, 252 for daily. The sum is divided by all n periods, not only the ones below the MAR.</p>
        </>}
        <h3>A worked example</h3>
        <p>Twelve monthly returns of 1%, −2%, 3%, 1.5%, −0.5%, 2%, −1%, 0.5%, 1.2%, −1.5%, 2.5% and 0.8%, with a 5% annual risk-free rate and MAR, give a Sharpe ratio of 0.4755 and a Sortino ratio of 0.7464. Sortino is higher because part of this series' swing is upward, which Sortino does not count as risk.</p>
        <Button size="sm" className="rrc-ex" onClick={onExample}>Try this example</Button>
      </div>
      <div>
        <h3>Choices that change the answer</h3>
        <ul>
          {sharpe
            ? <li>Standard deviation: sample (n − 1, the standard) or population (n). For the example's first five returns with no risk-free rate, the Sharpe ratio is 1.084 with n − 1 and 1.212 with n.</li>
            : <li>Downside denominator: all n periods (the standard) or only the periods below the MAR. Counting only those gives a larger downside deviation and a lower ratio.</li>}
          <li>Frequency: daily, weekly and monthly returns of the same holding give different annualised ratios, so compare ratios worked out at the same frequency and over the same period.</li>
          {sharpe ? <li>Risk-free rate: a short-term government bill yield in your market, matched to the return period. A higher rate lowers the ratio.</li>
            : <li>MAR: 0, the risk-free rate, or a return you require. A higher MAR raises the downside deviation and lowers the ratio. A Sortino ratio means little unless its MAR is stated.</li>}
          <li>Return type: simple returns, p<sub>t</sub> ÷ p<sub>t−1</sub> − 1, the usual convention for these ratios. Prices or NAVs are turned into simple returns.</li>
        </ul>
        <h3>Things to know</h3>
        <ul>
          <li>Annualising by √m assumes returns are independent from one period to the next. It is the convention, but it overstates the ratio when returns trend.</li>
          <li>Under about 30 returns the ratio is very noisy: 12 monthly returns give a wide error band.</li>
          {sharpe ? <li>Sharpe does not handle skewed or fat-tailed returns well: a strategy that sells options can show a high Sharpe until a rare large loss. The <Link to="/sortino-ratio-calculator">Sortino ratio</Link> partly addresses that.</li>
            : <li>Sortino ignores upward swings; the <Link to="/sharpe-ratio-calculator">Sharpe ratio</Link> counts every swing. Seeing both shows how much of the swing is upward.</li>}
          <li>If every return is the same{sharpe ? "" : ", or none is below the MAR"}, the risk measure is zero and the ratio is undefined, not infinite; the calculator then says so instead of showing a number.</li>
          <li>The ratio describes the returns entered. It is not a forecast. {sharpe ? <Link to="/glossary/sharpe-ratio">Sharpe ratio in the glossary</Link> : <Link to="/glossary/downside-deviation">Downside deviation in the glossary</Link>}</li>
        </ul>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- what it is and how to use it
// Task #485 (the team, 1 Dec 2026): "for this calculator add a box at start what is it and how to use it". The DCF calculator's two-column card
// (What is it, How to use it) at the top of each ratio page, in this ratio's words. Open the first time; Hide closes it and the choice is remembered per
// member. It describes the calculation and never advises.
export const INTRO: Record<Kind, { what: [string, string][]; how: [string, string][] }> = {
  sharpe: {
    what: [
      ["What it measures", "The return a series earned above the risk-free rate for each unit of volatility. Volatility is the standard deviation of the returns."],
      ["Every swing counts", "Swings up and swings down both count as risk: a large jump upward lowers the ratio just as a fall does."],
      ["Reading the number", "A plain number with no unit: higher means more return above the rate for the same swing. A negative ratio means the series earned less than the rate."],
      ["A yearly figure", "It is worked out for one period (a month, a week or a day) and turned into a yearly figure by multiplying by the square root of the periods in a year."],
      ["Compare like with like", "Two ratios can be compared only when they use the same frequency, the same period and the same risk-free rate."],
    ],
    how: [
      ["Enter the returns", "Choose \"Enter returns (%)\" and type or paste one return per period, oldest first, in per cent (1.5 means 1.5%). Have prices or NAVs instead? Choose \"Enter prices / NAVs\" and paste them; they are turned into returns."],
      ["Pick the frequency", "Frequency: monthly, weekly or daily, how often the returns are, so the ratio is turned into a yearly figure the right way."],
      ["Set the risk-free rate", "Risk-free rate (annual): a yearly per cent, such as a 91-day Treasury bill yield; 6% is the rate FinLit's fund pages use. 0% and 6% are one tap away under Advanced options."],
      ["Advanced options, if needed", "Standard deviation: Sample (n − 1) is the standard for past returns; Population (n) gives a slightly higher ratio. The worked example, Copy link and Download CSV are here too."],
      ["Calculate and read the result", "Press \"Calculate Sharpe ratio\" (the ratio also works out as you type). The ratio a year is shown with the steps that give it; each period's working is in the table below."],
    ],
  },
  sortino: {
    what: [
      ["What it measures", "The return a series earned above a minimum acceptable return (MAR) for each unit of downside deviation."],
      ["Only shortfalls count", "Only returns below the MAR count as risk, so swings upward do not lower the ratio. The Sharpe ratio counts every swing."],
      ["Reading the number", "A plain number with no unit: higher means more return above the MAR for the same shortfalls. A negative ratio means the series earned less than the MAR."],
      ["A yearly figure", "It is worked out for one period (a month, a week or a day) and turned into a yearly figure by multiplying by the square root of the periods in a year."],
      ["Compare like with like", "Two ratios can be compared only when they use the same frequency, the same period and the same MAR; a Sortino ratio means little unless its MAR is stated."],
    ],
    how: [
      ["Enter the returns", "Choose \"Enter returns (%)\" and type or paste one return per period, oldest first, in per cent (1.5 means 1.5%). Have prices or NAVs instead? Choose \"Enter prices / NAVs\" and paste them; they are turned into returns."],
      ["Pick the frequency", "Frequency: monthly, weekly or daily, how often the returns are, so the ratio is turned into a yearly figure the right way."],
      ["Set the MAR", "Minimum acceptable return (annual): the yearly return the series is measured against, such as 0, the risk-free rate or a return you require. 0% and 6% are one tap away under Advanced options."],
      ["Advanced options, if needed", "Downside deviation divides by all periods (the standard) or only the periods below the MAR, which gives a lower ratio. The worked example, Copy link and Download CSV are here too."],
      ["Calculate and read the result", "Press \"Calculate Sortino ratio\" (the ratio also works out as you type). The ratio a year is shown with the steps that give it; each period's working is in the table below."],
    ],
  },
};

function Intro({ kind }: { kind: Kind }) {
  const member = useAuthMaybe()?.user?.id ?? null;
  const { open, set } = useOpenPref("finlit.ratios.intro", member, true);
  const id = useId();
  const c = COPY[kind], t = INTRO[kind];
  return (
    <Card as="section" className="rrc-intro" aria-labelledby={id + "t"}>
      <div className="rrc-intro-top">
        <h2 id={id + "t"}>What it is and how to use it</h2>
        <button type="button" className="rrc-intro-tg" aria-expanded={open} aria-controls={id + "b"} onClick={() => set(!open)}>{open ? "Hide" : "Show"}</button>
      </div>
      <div className="rrc-intro-grid" id={id + "b"} hidden={!open}>
        <div>
          <h3>What is the {c.name}?</h3>
          <ol className="rrc-steps">{t.what.map(([h, d]) => <li key={h}><b>{h}</b><span>{d}</span></li>)}</ol>
        </div>
        <div>
          <h3>How to use it</h3>
          <ol className="rrc-steps">{t.how.map(([h, d]) => <li key={h}><b>{h}</b><span>{d}</span></li>)}</ol>
        </div>
      </div>
    </Card>
  );
}

// ------------------------------------------------------------------------------------------------------------- disclaimer
export const RATIO_DISCLAIMER_LEAD = "Information only, not investment advice.";
export const RATIO_DISCLAIMER_REST = "The ratio describes the returns you enter over the period they cover; it is not a forecast, and past returns do not guarantee future returns. Compare two ratios only when they use the same frequency, period and rate. Mutual fund investments are subject to market risks; read all scheme-related documents carefully.";

/** The same drop-down as the SIP calculator's (task #424): the closed row keeps the "Disclaimer" title and its first sentence; open or closed is remembered per member. */
function Disclaimer() {
  const member = useAuthMaybe()?.user?.id ?? null;
  const { open, set } = useOpenPref("finlit.ratios.disc", member);
  return (
    <details className="sip-dsc" open={open} onToggle={(e) => { const v = (e.currentTarget as HTMLDetailsElement).open; if (v !== open) set(v); }}>
      <summary>
        <h2 className="sip-dsc-t">Disclaimer</h2>
        <span className="sip-dsc-l">{RATIO_DISCLAIMER_LEAD}</span>
        <span className="sip-dsc-tg" aria-hidden="true">{open ? "Hide" : "Show"}<span className={"sip-dsc-chev" + (open ? " up" : "")} /></span>
      </summary>
      <p className="sip-dsc-b">{RATIO_DISCLAIMER_REST}</p>
    </details>
  );
}

// ------------------------------------------------------------------------------------------------------------- page
const TABS = [["periods", "Each period"], ["about", "How it works"]] as const;
type TabKey = (typeof TABS)[number][0];

function RatioPage({ kind }: { kind: Kind }) {
  const c = COPY[kind];
  useDocTitle(c.title, kind === "sharpe"
    ? "Sharpe ratio calculator: the annualised return above the risk-free rate for each unit of volatility, from monthly, weekly or daily returns or prices, with every step shown."
    : "Sortino ratio calculator: the annualised return above a minimum acceptable return for each unit of downside deviation, from monthly, weekly or daily returns or prices, with every step shown.");
  const [sp, setSp] = useSearchParams();
  const [s, setS] = useState<State>(() => fromQuery(sp));
  const [tab, setTab] = useState<TabKey>("periods");
  const { toast } = useUI();
  const set = <K extends keyof State>(k: K, v: State[K]) => setS((x) => ({ ...x, [k]: v }));
  const textId = useId(), freqId = useId();
  const textRef = useRef<HTMLTextAreaElement>(null);
  const [adv, setAdv] = useState(false);
  const first = useRef(true);
  const { q, cut } = useMemo(() => toQuery(s), [s]);
  const query = "?" + new URLSearchParams(q).toString();
  useEffect(() => {
    if (first.current && !sp.toString()) { first.current = false; return; }   // a plain visit keeps a plain address
    first.current = false;
    const t = window.setTimeout(() => setSp(new URLSearchParams(q), { replace: true }), 250);
    return () => window.clearTimeout(t);
  }, [q, setSp]);   // eslint-disable-line react-hooks/exhaustive-deps

  const w = useMemo(() => work(s, kind), [s, kind]);
  const parsed = useMemo(() => parseSeries(s.text, s.input === "p"), [s.text, s.input]);
  const noun = s.input === "p" ? "price" : "return";
  const readLine = parsed.values.length && !parsed.bad.length
    ? `${nf(parsed.values.length, 0)} ${parsed.values.length === 1 ? noun : noun + "s"} read${s.input === "p" && parsed.values.length > 1 ? `, giving ${nf(parsed.values.length - 1, 0)} returns` : ""}.`
    : null;
  /** Typed as returns but every value is above 20 (% a period): most likely prices or NAVs. Said, not blocked, since such returns can be real. */
  const looksLikePrices = s.input === "r" && parsed.values.length >= 2 && parsed.values.every((v) => v > 20);

  const example = () => { setS((x) => ({ ...x, input: "r", text: exampleText(), m: NOTE_EXAMPLE.m, rate: String(NOTE_EXAMPLE.ratePct), ddof: 1, denom: "all" })); try { window.scrollTo({ top: 0, behavior: "smooth" }); } catch { /* a test page has no scrolling */ } };
  /** The ratio works out as you type; Calculate brings the result into view (on a phone it is below the inputs) and says it, or goes to the box when it cannot be worked out. */
  const calculate = () => {
    if (!w.result?.ok) { textRef.current?.focus(); toast(w.problem ?? "Enter at least two returns."); return; }
    document.getElementById("rrc-result")?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
    toast(`${c.name}: ${ratioText(w.result.ratio)} a year.`);
  };
  const paste = async () => {
    try { const t = await navigator.clipboard.readText(); if (t.trim()) set("text", t); else toast("The clipboard is empty."); }
    catch { toast("Your browser did not allow reading the clipboard. Paste into the box with Ctrl + V (or a long press on a phone)."); textRef.current?.focus(); }
  };
  const copyLink = async () => {
    try { await navigator.clipboard.writeText(location.origin + location.pathname + query); toast(cut ? `Link copied with the settings. The series is over ${URL_MAX_VALUES} values, so it is not in the link: paste it again after opening.` : "Link copied: it opens the calculator with these returns."); }
    catch { toast("Copy the address from the browser bar."); }
  };
  const csv = () => {
    const r = w.result?.ok ? w.result : null;
    const rows: (string | number)[][] = [[`FinLit ${c.name.toLowerCase()} calculator`, new Date().toISOString().slice(0, 10)], [],
      ["Period", "Return (decimal)", "Excess return (decimal)"], ...(r ? r.excess.map((x, i) => [i + 1, x + r.rate, x]) : w.returns.map((x, i) => [i + 1, x, ""])), [],
      [c.name + " (a year)", r ? r.ratio.toFixed(6) : `none: ${w.problem ?? ""}`], ["Worked out with", r && w.rateAnnual != null ? conventions(kind, r, s, w.rateAnnual) : ""]];
    const blob = new Blob([rows.map((x) => x.map((v) => `"${csvText(String(v)).replace(/"/g, '""')}"`).join(",")).join("\n")], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `finlit-${kind}-ratio.csv`; a.click(); URL.revokeObjectURL(a.href);
  };

  return (
    <div className="rrc-page">
      <PageHeader wrap plan="free" title={c.title} art="calculator" links={[COPY[c.other].path, "/funds", "/sip-calculator"]}
        description={kind === "sharpe" ? "How much return a series earned above the risk-free rate for each unit of volatility, from its returns or prices."
          : "How much return a series earned above a minimum acceptable return for each unit of downside, counting only the falls below it."}>
        <PageTabs set="riskRatios" keep={query} className="rrc-sibs" />
      </PageHeader>

      <div className="wrap rrc-wrap">
        <Intro kind={kind} />
        <Card as="section" className="rrc-main" aria-label="Calculator">
          <div className="rrc-in">
            {/* task #486 (the team's picture): a titled input card, the two ways in as one wide switch, compact fields with their (i), Advanced options folded, then Calculate and Clear */}
            <h2 className="rrc-h">Calculate {c.name}</h2>
            <Tabs label="What you have" className="rrc-modes">
              <Tab className="rrc-mode" selected={s.input === "r"} onClick={() => set("input", "r")}><Icon name="line" />Enter returns (%)</Tab>
              <Tab className="rrc-mode" selected={s.input === "p"} onClick={() => set("input", "p")}><Icon name="stack" />Enter prices / NAVs</Tab>
            </Tabs>
            <div className="rrc-f" role="tabpanel" aria-label={s.input === "r" ? "Enter returns (%)" : "Enter prices / NAVs"}>
              <span className="rrc-lh"><label htmlFor={textId}>{s.input === "r" ? <>Returns<span className="sr-only">, one per period, oldest first, in per cent</span></> : <>Prices / NAVs<span className="sr-only">, oldest first</span></>}</label>
                <Info g={{ key: `rrc-in-${s.input}`, label: s.input === "r" ? "Returns" : "Prices / NAVs", what: s.input === "r" ? RETURNS_HELP : PRICES_HELP }} /></span>
              <span className="rrc-tbox">
                <textarea id={textId} ref={textRef} className="rrc-text" rows={1} spellCheck={false} value={s.text} onChange={(e) => set("text", e.target.value)} aria-describedby={textId + "h"}
                  placeholder={s.input === "r" ? "e.g. 1, -2, 3, 1.5, -0.5, 2 ..." : "e.g. 100, 101, 99, 102, 104 ..."} />
                <button type="button" className="rrc-paste" onClick={paste} aria-label={`Paste ${s.input === "r" ? "returns" : "prices"} from the clipboard`} title="Paste from the clipboard"><Icon name="clipboard" /></button>
              </span>
              <span className="sr-only" id={textId + "h"}>{s.input === "r" ? RETURNS_HELP : PRICES_HELP}</span>
              {readLine && <p className="rrc-ok" role="status">{readLine}</p>}
              {looksLikePrices && <p className="rrc-err rrc-warn">Every value is above 20%, so these may be prices or NAVs. They are read as returns in per cent; for prices, choose "Enter prices / NAVs" above.</p>}
            </div>
            <div className="rrc-grid">
              <div className="rrc-f">
                <span className="rrc-lh"><Icon name="calendar" /><label htmlFor={freqId}>Frequency</label><Info g={{ key: "rrc-freq", label: "Frequency", what: `How often the returns are: ${FREQS.map((f) => `${f.label.toLowerCase()} (${f.m} a year)`).join(", ")}. Only compare ratios worked out at the same frequency.` }} /></span>
                <span className="rrc-sel"><select id={freqId} value={s.m} onChange={(e) => set("m", Number(e.target.value) as Freq)}>{FREQS.map((f) => <option key={f.m} value={f.m}>{f.label}</option>)}</select></span>
              </div>
              <RateField kind={kind} value={s.rate} onChange={(v) => set("rate", v)} />
            </div>
            <details className="rrc-adv" open={adv} onToggle={(e) => setAdv((e.currentTarget as HTMLDetailsElement).open)}>
              <summary><Icon name="gear" /><span>Advanced options</span><i className="rrc-chev" aria-hidden="true" /></summary>
              <div className="rrc-adv-b">
                <div className="rrc-f">
                  <span className="rrc-lbl">{kind === "sharpe" ? "Standard deviation" : "Downside deviation divides by"}</span>
                  <Tabs kind="toggle" label={kind === "sharpe" ? "Standard deviation" : "Downside deviation divides by"} className="rrc-freq">
                    {kind === "sharpe" ? <>
                      <Tab kind="toggle" selected={s.ddof === 1} onClick={() => set("ddof", 1)}>Sample (n − 1)</Tab>
                      <Tab kind="toggle" selected={s.ddof === 0} onClick={() => set("ddof", 0)}>Population (n)</Tab>
                    </> : <>
                      <Tab kind="toggle" selected={s.denom === "all"} onClick={() => set("denom", "all")}>All periods</Tab>
                      <Tab kind="toggle" selected={s.denom === "below"} onClick={() => set("denom", "below")}>Periods below the MAR</Tab>
                    </>}
                  </Tabs>
                  <p className="rrc-hint">{kind === "sharpe" ? "Sample (n − 1) is the standard for a set of past returns; population (n) gives a slightly higher ratio." : "All n periods is the standard; dividing by only the periods below the MAR gives a larger downside deviation and a lower ratio."}</p>
                </div>
                <div className="rrc-f">
                  <span className="rrc-lbl">Quick {c.rateShort} values</span>
                  <Tabs kind="toggle" label={`Quick ${c.rateShort} values`} className="rrc-freq">
                    {[["0", "0%"], ["6", "6%"]].map(([v, l]) => <Tab kind="toggle" key={v} selected={s.rate.trim() === v} onClick={() => set("rate", v)}>{l}</Tab>)}
                  </Tabs>
                </div>
                <div className="rrc-acts">
                  <Button size="sm" onClick={example}>Use the worked example</Button>
                  <Button size="sm" onClick={copyLink}>Copy link</Button>
                  <Button size="sm" onClick={csv} disabled={!w.returns.length}>Download CSV</Button>
                </div>
              </div>
            </details>
            <div className="rrc-go">
              <Button variant="primary" className="rrc-calc" onClick={calculate}><Icon name="calculator" />Calculate {c.name}</Button>
              <Button className="rrc-clear" onClick={() => { set("text", ""); textRef.current?.focus(); }} disabled={!s.text}><Icon name="refresh" />Clear</Button>
            </div>
          </div>
          <ResultCard kind={kind} s={s} w={w} query={query} />
        </Card>

        <Card as="section" aria-label={`More about this ${c.name}`}>
          <Tabs label={`More about this ${c.name}`} className="rrc-tabs">
            {TABS.map(([k, l]) => <Tab key={k} selected={tab === k} onClick={() => setTab(k)}>{l}</Tab>)}
          </Tabs>
          <div role="tabpanel" className="rrc-tpane">
            {tab === "periods" && <PeriodTable kind={kind} w={w} s={s} />}
            {tab === "about" && <About kind={kind} onExample={example} />}
          </div>
        </Card>

        <p className="rrc-more">Two funds' Sharpe ratios side by side, from their NAVs at an assumed 6% risk-free rate, are in <Link to="/funds/compare">Compare funds</Link>; every scheme's returns and risk are in the <Link to="/funds">mutual funds list</Link>. To see what a monthly amount could grow to, use the <Link to="/sip-calculator">SIP calculator</Link>.</p>
        <Disclaimer />
      </div>
    </div>
  );
}

export function SharpeRatioCalculator() { return <RatioPage kind="sharpe" />; }
export function SortinoRatioCalculator() { return <RatioPage kind="sortino" />; }
export default SharpeRatioCalculator;
