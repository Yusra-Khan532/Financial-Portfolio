// Sharpe ratio and Sortino ratio calculators (task #474, free): two pages, one per ratio, in the Valuation & SIP calculators menu group. Both follow
// the team's method note (28 Nov 2026): periodic returns, or prices and NAVs turned into returns; a frequency (12, 52 or 252 periods a year); an annual
// risk-free rate or MAR turned into a per-period rate; the annualised ratio with its conventions stated beside it. All arithmetic is in
// lib/riskRatios.ts (pure, tested against the note's figures). The two pages share their inputs in the address, so the page tabs carry the same returns
// across. Describes the returns entered; information only, not investment advice.
//
// Task #487 (the team's redesign brief for the Sortino page, "do the same for sharpe calculator too"): a compact header with the four related pages as
// navigation buttons; an "Understanding the ... ratio" guide (what it is, how to use it in six numbered steps), open the first time and remembered; a
// sticky section bar (Calculator, Results, Period-wise breakdown, Methodology, FAQ); inputs in labelled groups beside a results panel that leads with
// the ratio, then what it means, then the key risk figure, then the supporting figures; (i) explanations on the technical terms; the period table as its
// own section with the periods below the MAR marked; the methodology as cards that open; the page's questions under its disclaimer. The maths is
// unchanged: every figure still comes from lib/riskRatios.ts.
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { PageFaqs } from "../components/PageFaqs";
import { SectionNav, type SectionItem } from "../components/SectionNav";
import { Info } from "../components/Info";
import { Button, Tab, Tabs, buttonClass } from "../components/ui";
import { useOpenPref } from "../components/DcfIntro";
import { useAuthMaybe } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { useUI } from "../lib/ui";
import { Icon } from "../lib/icons";
import { csvText, nf, num } from "../lib/format";
import type { Glossary } from "../lib/api";
import { band, BAND_WORD, freqOf, FREQS, NOISY_BELOW, NOTE_EXAMPLE, parseSeries, returnsFromPrices, sharpeRatio, sortinoRatio, type Freq, type RatioOk, type RatioResult } from "../lib/riskRatios";
import "../styles/sip.css";          // the disclaimer drop-down is the SIP calculator's (task #424), the same pattern on every calculator
import "../styles/risk-ratios.css";
import { capFirst } from "../lib/dots";
import { CalcTour, TOURS } from "../components/CalcTour";

export type Kind = "sharpe" | "sortino";
type Input = "r" | "p";
export type State = { input: Input; text: string; m: Freq; rate: string; ddof: 0 | 1; denom: "all" | "below" };

const RATE_MIN = -20, RATE_MAX = 100;
const URL_MAX_VALUES = 400;   // a link stays short enough to share; a longer series is left out of the address (the toast says so)

// ------------------------------------------------------------------------------------------------------------- state <-> address
const exampleText = () => NOTE_EXAMPLE.returnsPct.join(", ");
const RETURNS_HELP = "One return per period, oldest first, in per cent: 1.5 means 1.5%. Separate them with commas, spaces or new lines, or paste a column from a spreadsheet; a date column beside them is skipped.";
const PRICES_HELP = "Prices or NAVs, oldest first: one per line, or paste two columns (date and price) from a spreadsheet. They are turned into simple returns: each price ÷ the one before − 1.";
/** Task #732 (QA Q35): the Sharpe page's risk-free rate starts at 6% a year, the rate FinLit's fund pages use, so a fund's Sharpe ratio here and on its page
 *  agree; the Sortino page's MAR keeps the method note's 5%. "Use the worked example" still loads the note's example at 5% (Sharpe 0.4755). */
export const SHARPE_RF = 6;
// Task #751 C1 (Chinmay Jain, 16 Dec 2026): the Returns box opens empty, with the comma hint as its placeholder; no sample returns are typed in for you
// ("Use the example" still fills them). Frequency, the rate and the methods keep their defaults.
export const RETURNS_HINT = "Enter returns (%) separated by commas, e.g. 1.5, -2, 3 (+ and - allowed)";
export const defaults = (kind: Kind = "sortino"): State => ({ input: "r", text: "", m: NOTE_EXAMPLE.m, rate: String(kind === "sharpe" ? SHARPE_RF : NOTE_EXAMPLE.ratePct), ddof: 1, denom: "all" });
export function fromQuery(q: URLSearchParams, kind: Kind = "sortino"): State {
  const d = defaults(kind);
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

/** Task #487: the reason sits under the box it is about. A problem with the series itself (not the rate, and not a fact of the data such as "no return
 *  is below the MAR") is shown under the returns box as well as in the results panel. Nothing is said under an empty box: the panel says what to enter. */
export function seriesProblem(s: State, w: Worked, kind: Kind): string | null {
  if (!w.problem || !s.text.trim() || w.problem === readRate(s.rate, kind).problem) return null;
  if (w.result && !w.result.ok && w.result.code !== "few") return null;
  return w.problem;
}

// ------------------------------------------------------------------------------------------------------------- formatting
const pc = (x: number, d = 4) => (x < 0 ? "−" : "") + nf(x * 100, d) + "%";
const ratioText = (x: number) => (x < 0 ? "−" : "") + nf(x, 4);
const plural = (period: string) => period + "s";
const COPY: Record<Kind, { title: string; heading: string; name: string; Name: string; rateName: string; rateShort: string; risk: string; riskLower: string; other: Kind; path: string }> = {
  sharpe: { title: "Sharpe ratio calculator", heading: "Sharpe ratio calculator", name: "Sharpe ratio", Name: "Sharpe ratio", rateName: "Risk-free rate", rateShort: "risk-free rate", risk: "Standard deviation", riskLower: "standard deviation", other: "sortino", path: "/sharpe-ratio-calculator" },
  sortino: { title: "Sortino ratio calculator", heading: "Sortino ratio calculator", name: "Sortino ratio", Name: "Sortino ratio", rateName: "Minimum acceptable return (MAR)", rateShort: "MAR", risk: "Downside deviation", riskLower: "downside deviation", other: "sharpe", path: "/sortino-ratio-calculator" },
};
/** The conventions the note asks to state beside every result: the frequency, the rate, and the standard deviation (or downside) convention. */
export function conventions(kind: Kind, r: RatioOk, s: State, rateAnnual: number): string {
  const f = freqOf(r.m);
  const rate = `${COPY[kind].rateShort} ${num(rateAnnual * 100, 2)}% a year (${pc(r.rate)} a ${f.period})`;
  const conv = kind === "sharpe" ? (s.ddof === 1 ? "sample standard deviation (n − 1)" : "population standard deviation (n)") : (s.denom === "all" ? "downside deviation over all n periods" : "downside deviation over the periods below the MAR only");
  return `${r.n} ${f.label.toLowerCase()} returns (m = ${r.m}) · ${capFirst(rate)} · ${capFirst(conv)} · Simple returns`;
}

/** Task #487 ("Add a short dynamic explanation that tells users what the calculated result means"): the result in words, from the figures already worked
 *  out (the mean excess return, the ratio and the count below the rate); no new calculation and no new threshold. Describes, never advises. */
export function meaning(kind: Kind, r: RatioOk): string {
  const c = COPY[kind], f = freqOf(r.m);
  const share = `${r.below} of ${r.n} ${plural(f.period)} fell below the ${c.rateShort}${kind === "sortino" ? "; only those add to the downside deviation" : ""}.`;
  if (r.mean < 0) return `The mean return is below the ${c.rateShort}, so the ratio is negative: over this period the returns did not cover the ${c.rateShort}. On average they fell short of it by ${pc(-r.mean)} a ${f.period}. ${share}`;
  return `On average the returns beat the ${c.rateShort} by ${pc(r.mean)} a ${f.period}. Annualised, that is about ${nf(r.ratio, 2)} of excess return for every 1.00 of ${c.riskLower}. ${share}`;
}

// ------------------------------------------------------------------------------------------------------------- the (i) explanations
/** Task #487 section 8: the brief's own words for each term, shown by the site's (i) popover (hover on a computer, tap on a phone, focus by keyboard). */
const tip = (key: string, label: string, what: string, note?: string): Glossary => ({ key: "rrc-" + key, label, what, note });
export const TIPS = {
  sortino: tip("sortino", "Sortino ratio", "Measures excess return relative to downside deviation.", "Annualised: the mean excess return over the downside deviation for one period, × √m."),
  sharpe: tip("sharpe", "Sharpe ratio", "Measures excess return relative to the standard deviation of all returns, upward swings included.", "Annualised: the mean excess return over the standard deviation for one period, × √m."),
  minAcc: tip("minacc", "Minimum acceptable return", "The minimum return considered acceptable for the investment."),
  mar: tip("mar", "MAR", "Minimum Acceptable Return. The benchmark below which returns are treated as downside.", "Entered as a yearly figure; the page turns it into the rate for one period before using it."),
  rf: tip("rf", "Risk-free rate", "The return of a short-term government bill for the same period. Returns are measured above it.", "Entered as a yearly figure; the page turns it into the rate for one period before using it."),
  dd: tip("dd", "Downside deviation", "Measures the variability of returns falling below the selected MAR."),
  sd: tip("sd", "Standard deviation", "Measures how far the returns spread around their average, in both directions."),
  mean: tip("mean", "Mean return", "The arithmetic average of the periodic returns."),
  excess: tip("excess", "Excess return", "The return earned above the selected minimum acceptable return."),
  excessRf: tip("excessrf", "Excess return", "The return earned above the selected risk-free rate."),
  freq: tip("freq", "Return frequency", "Defines whether each observation represents a monthly, weekly or daily return."),
  perPeriod: tip("perperiod", "Ratio per period", "The ratio before it is made yearly: the mean excess return over the risk figure for one period. Multiplied by √m it gives the yearly ratio."),
  belowMar: tip("belowmar", "Periods below the MAR", "How many periods returned less than the MAR for one period. Only these add to the downside deviation."),
  belowRf: tip("belowrf", "Periods below the rate", "How many periods returned less than the risk-free rate for one period."),
  all: tip("all", "All periods", "Divides the sum of squared shortfalls by every period (n). Periods at or above the MAR count as zero but stay in the count. The standard method."),
  belowOnly: tip("belowonly", "Dividing by the periods below the MAR",   // task #660 T (19-if2): the method, not the count of periods (belowMar)
    "Divides the sum of squared shortfalls only by the number of periods that fell below the MAR. This gives a larger downside deviation, which pulls the ratio towards zero: lower when the ratio is above zero, higher (less negative) when it is below."),
  sample: tip("sample", "Sample (n − 1)", "Divides the sum of squared distances by n − 1: the standard for a set of past returns."),
  population: tip("population", "Population (n)", "Divides by n, every period: a slightly smaller standard deviation, which moves the ratio slightly away from zero: higher when the ratio is above zero, lower when it is below."),
} satisfies Record<string, Glossary>;

/** A label with its (i) beside it. */
const Term = ({ children, g }: { children: ReactNode; g: Glossary }) => <span className="rrc-term">{children}<Info g={g} /></span>;

/** Scroll to an element under the site header and the section bar, opening it when it is a closed drop-down. */
function goTo(id: string) {
  const el = document.getElementById(id);
  if (!el) return;
  if (el instanceof HTMLDetailsElement) el.open = true;
  const nav = document.querySelector<HTMLElement>(".rrc-wrap > nav");   // the section bar, stuck under the site header (lower on a phone, under the hub chips)
  const top = nav ? Number.parseFloat(getComputedStyle(nav).top) : NaN;
  const under = (Number.isFinite(top) && top > 0 ? top : 64) + (nav?.offsetHeight || 52) + 12;
  const reduce = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  try { window.scrollTo({ top: Math.max(0, el.getBoundingClientRect().top + window.scrollY - under), behavior: reduce ? "auto" : "smooth" }); } catch { /* a test page has no scrolling */ }
}

// ------------------------------------------------------------------------------------------------------------- the guide (task #487 section 2)
function Guide({ kind }: { kind: Kind }) {
  const c = COPY[kind], sortino = kind === "sortino";
  const member = useAuthMaybe()?.user?.id ?? null;
  const { open, set } = useOpenPref("finlit.ratios.guide", member, false);   // task #732: closed the first time now the guided tour exists, then as the member left it
  const body = useId();
  const what: [string, string, ReactNode][] = sortino ? [
    ["gauge", "What it measures.", <>How much return an investment earned above a minimum acceptable return, for each unit of downside risk.</>],   /* task #660 T (19-if2): plain here; Downside deviation has its (i) on the result */
    ["decline", "Why downside risk matters.", "Losses are what most investors mind. A big up-month is not a risk, so only the periods that fall below the minimum count."],
    ["compare", "How it differs from the Sharpe ratio.", <>The <Term g={TIPS.sharpe}>Sharpe ratio</Term> divides by all volatility, up and down. The Sortino ratio divides only by the downside part.</>],
    ["percent", "What the MAR means.", <>The <Term g={TIPS.mar}>Minimum Acceptable Return</Term> is the least return you would accept, for example 5% a year. Any period that earns less counts as downside.</>],
    ["growth", "Reading the result.", "Higher means more excess return for each unit of downside; near zero or negative means little or none. Compare like with like: the same frequency, period and MAR."],
  ] : [
    ["gauge", "What it measures.", <>How much return an investment earned above the <Term g={TIPS.rf}>risk-free rate</Term>, for each unit of volatility.</>],
    ["activity", "Why total volatility.", <>Every swing around the average counts as risk, upward ones too: the standard deviation of all returns.</>],   /* task #660 T (19-if2): plain here; Standard deviation has its (i) on the result */
    ["compare", "How it differs from the Sortino ratio.", <>The <Term g={TIPS.sortino}>Sortino ratio</Term> counts only the falls below a minimum acceptable return. The Sharpe ratio counts every swing.</>],
    ["percent", "What the risk-free rate means.", "The return of a short-term government bill for the same period, such as India's 91-day Treasury bill. Only the return above it counts."],
    ["growth", "Reading the result.", "Higher means more excess return for each unit of volatility; near zero or negative means little or none. Compare like with like: the same frequency, period and rate."],
  ];
  const steps: [string, string][] = [
    ["Enter your investment returns", " or paste a series of returns (or prices and NAVs)."],
    ["Select the return frequency:", " Monthly, Weekly or Daily."],
    sortino ? ["Enter your Minimum Acceptable Return (MAR),", " as a yearly figure."] : ["Enter the risk-free rate,", " as a yearly figure."],
    sortino ? ["Choose the downside deviation calculation method:", " all periods, or only the periods below the MAR (under Advanced options)."] : ["Choose the standard deviation method:", " sample (n − 1) or population (n) (under Advanced options)."],
    [`Review the ${c.Name}`, " and the supporting metrics beside it."],
    ["Inspect individual periods", sortino ? " to understand which returns contribute to downside risk." : " to understand which returns add most to the spread."],
  ];
  return (
    <section className={"card rrc-guide" + (open ? " open" : "")} aria-labelledby={body + "t"}>
      <div className="rrc-guide-h">
        <span className="rrc-guide-ic" aria-hidden="true"><Icon name="book" /></span>
        <div className="rrc-guide-tt">
          <h2 className="rrc-guide-title" id={body + "t"}>Understanding the {c.Name}</h2>
          <p>What it is and how to use this calculator, in two minutes.</p>
        </div>
        <Button size="sm" variant="quiet" className="rrc-guide-tg" aria-expanded={open} aria-controls={body} onClick={() => set(!open)}>
          {open ? "Hide guide" : "Show guide"}<span className={"rrc-chev" + (open ? " up" : "")} aria-hidden="true" />
        </Button>
      </div>
      {open && (
        <div id={body} className="rrc-guide-b">
          <div className="rrc-guide-c">
            <h3 className="rrc-guide-h3"><Icon name="info" />What it is</h3>
            <ul className="rrc-what">{what.map(([ic, t, d]) => <li key={t}><span className="rrc-what-ic" aria-hidden="true"><Icon name={ic} /></span><p><b>{t}</b> {d}</p></li>)}</ul>
          </div>
          <div className="rrc-guide-c">
            <h3 className="rrc-guide-h3"><Icon name="list" />How to use it</h3>
            <ol className="rrc-steps">{steps.map(([b, t], i) => <li key={i}><span className="rrc-step-n" aria-hidden="true">{i + 1}</span><p><b>{b}</b>{t}</p></li>)}</ol>
          </div>
          <div className="rrc-guide-f">
            <span>Education only. It describes how a past series behaved, not how it will behave.</span>
            <a href="#rrc-m-formula" className="rrc-learn" onClick={(e) => { e.preventDefault(); goTo("rrc-m-formula"); }}><Icon name="spark" />Learn the formula</a>
          </div>
        </div>
      )}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------------------- inputs
/** Task #486 (the team's picture): "Risk-free rate (annual)" with a % mark and its own field; the explanation is behind the (i), and the quick 0% / 6%
 *  values sit under Advanced options. A wrong value still says why, under the field. */
const RATE_HELP: Record<Kind, string> = {
  sharpe: "A short-term government bill yield for the same period, such as India's 91-day Treasury bill. FinLit's fund pages use 6% a year. It is turned into a rate for each period before it is taken off.",
  sortino: "The return each period has to beat to count as a gain: 0, the risk-free rate, or a return you require. Only periods below it count as risk.",
};
/** Task #487: the (i) of the rate says what the brief asks it to (the MAR in its words), with task #486's explanation below. */
function RateField({ kind, value, onChange, m, rate }: { kind: Kind; value: string; onChange: (v: string) => void; m: Freq; rate: number | null }) {
  const id = useId();
  const { problem } = readRate(value, kind);
  const name = `${COPY[kind].rateName} (annual)`;
  const f = freqOf(m);
  const per = rate != null ? (1 + rate) ** (1 / m) - 1 : null;   // shown only: the same conversion lib/riskRatios.ts makes (perPeriodRate)
  return (
    <div className="rrc-f">
      <span className="rrc-lh"><Icon name="percent" /><label htmlFor={id}>{name}</label><Info g={{ key: `rrc-rate-${kind}`, label: name, what: (kind === "sharpe" ? TIPS.rf : TIPS.mar).what, note: RATE_HELP[kind] }} /></span>
      <span className={"rrc-box" + (problem ? " bad" : "")}>
        <input id={id} inputMode="decimal" value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={problem ? true : undefined} aria-describedby={id + "h"} />
        <i aria-hidden="true">%</i>
      </span>
      <span className="sr-only" id={id + "h"}>{RATE_HELP[kind]}</span>
      <div className="rrc-f-msg">
        {problem && <p className="rrc-err" role="alert">{problem}</p>}
        {/* task #732 (QA Q35): an unusual risk-free rate is allowed but named, as the DCF names unusual inputs */}
        {!problem && kind === "sharpe" && rate != null && (rate < 0 || rate > 0.15) && <p className="rrc-err rrc-warn">Worth a second look: a risk-free rate of {num(rate * 100, 2)}% a year is {rate < 0 ? "below zero" : "far above the 6% FinLit's fund pages use"}; it is allowed, but check it.</p>}
        <p className="rrc-hint rrc-conv-line">{per != null
          ? <>An annual figure. Used as <b>{pc(per)} a {f.period}</b>, as <span className="rrc-nw">(1 + {COPY[kind].rateShort})<sup>1/{m}</sup> − 1</span>.</>
          : "An annual figure, turned into the rate for one period before it is used."}</p>
      </div>
    </div>
  );
}

/** The owner's decision of 3 Dec 2026 (follow-up to task #487): the return frequency is buttons, a segmented control reading Monthly | Weekly | Daily,
 *  as the #487 brief asks ("Use a visually distinct segmented control"), in place of task #486's select. Same values (12, 52, 252), same default, same
 *  address parameter. A radio group that behaves as native radio buttons do: one tab stop (the chosen option); the arrow keys and Home / End move the choice. */
const FREQ_KEYS: Record<string, (i: number, n: number) => number> = {
  ArrowRight: (i, n) => (i + 1) % n, ArrowDown: (i, n) => (i + 1) % n, ArrowLeft: (i, n) => (i - 1 + n) % n, ArrowUp: (i, n) => (i - 1 + n) % n, Home: () => 0, End: (_, n) => n - 1,
};
function FreqSwitch({ value, onChange, labelledBy, describedBy }: { value: Freq; onChange: (m: Freq) => void; labelledBy: string; describedBy: string }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const move = FREQ_KEYS[e.key];
    if (!move) return;
    e.preventDefault();
    const to = move(Math.max(0, FREQS.findIndex((f) => f.m === value)), FREQS.length);
    onChange(FREQS[to].m);
    refs.current[to]?.focus();
  };
  return (
    <div className="rrc-seg" role="radiogroup" aria-labelledby={labelledBy} aria-describedby={describedBy} onKeyDown={onKey}>
      {FREQS.map((f, i) => (
        <button key={f.m} ref={(el) => { refs.current[i] = el; }} type="button" role="radio" aria-checked={f.m === value} tabIndex={f.m === value ? 0 : -1} onClick={() => onChange(f.m)}>{f.label}</button>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- the result card

/** `g`: the measure's (i). Task #660 T (19-if2): left out where the same term already has one on screen (the rate's is on its input). */
function Metric({ label, g, value, sub, tone = "", wide = false }: { label: string; g?: Glossary; value: string; sub?: string; tone?: string; wide?: boolean }) {
  return (
    <div className={"rrc-m-card" + (wide ? " key" : "")}>
      <dt>{g ? <Term g={g}>{label}</Term> : label}</dt>
      <dd className={tone}>{value}</dd>
      {sub && <dd className="rrc-m-sub">{sub}</dd>}
    </div>
  );
}

/** Task #515 (the team: "give this a drop box and make heading bolder in colour"): "What this means" is a drop-down under the bands. Closed the first
 *  time, so the result panel stays short; open or closed is then remembered per member, like the guide and the disclaimer. The heading is bold, in the
 *  page's accent colour (the guide's "What it is" colour). The words are unchanged and stay in the page while closed. */
function Means({ kind, r }: { kind: Kind; r: RatioOk }) {
  const member = useAuthMaybe()?.user?.id ?? null;
  const { open, set } = useOpenPref("finlit.ratios.means", member);
  return (
    <details className="rrc-means" open={open} onToggle={(e) => { const v = (e.currentTarget as HTMLDetailsElement).open; if (v !== open) set(v); }}>
      <summary>
        <span className="rrc-means-ic" aria-hidden="true"><Icon name="info" /></span>
        <h3>What this means</h3>
        <span className="rrc-means-tg" aria-hidden="true">{open ? "Hide" : "Show"}<span className={"rrc-chev" + (open ? " up" : "")} /></span>
      </summary>
      <div className="rrc-means-b">
        <p>{meaning(kind, r)}</p>
        <p className="rrc-note">A common rule of thumb calls a ratio below 1 weak, 1 to 2 decent and above 2 strong. These are conventions, not standards: they depend on the asset class and the period measured.</p>
      </div>
    </details>
  );
}

function ResultCard({ kind, s, w, query }: { kind: Kind; s: State; w: Worked; query: string }) {
  const c = COPY[kind];
  const r = w.result?.ok ? w.result : null;
  const other = useMemo(() => (r && w.rateAnnual != null ? (kind === "sharpe" ? sortinoRatio(w.returns, w.rateAnnual, s.m) : sharpeRatio(w.returns, w.rateAnnual, s.m)) : null), [r, w.returns, w.rateAnnual, s.m, kind]);
  const f = freqOf(s.m);
  const b = r ? band(r.ratio) : null;
  const sign = (x: number) => (x < 0 ? "neg" : x > 0 ? "pos" : "");
  return (
    <section className="rrc-res" aria-label="Result" data-snav="results" id="rrc-result">
      <div className="rrc-kv main" aria-live="polite">
        <div className="rrc-res-top">
          <span className="rrc-res-n"><Term g={kind === "sharpe" ? TIPS.sharpe : TIPS.sortino}>{c.name}</Term></span>
        </div>
        <span key={r ? ratioText(r.ratio) : "none"} className={"rrc-val" + (r ? (r.ratio < 0 ? " neg" : " pos") : " none")}>{r ? ratioText(r.ratio) : "—"}</span>
        <small>{r ? `a year, from ${r.n} ${f.label.toLowerCase()} returns` : "No ratio to show yet"}</small>
      </div>
      {w.problem && <p className="rrc-why" role="status"><b>No {c.name} to show.</b> {w.problem}</p>}
      {r && b && (
        <div className="rrc-band" aria-label="How the number is usually read">
          {(["below 1", "1 to 2", "above 2"] as const).map((k) => <span key={k} className={"rrc-band-s" + (k === b ? " on" : "")} aria-current={k === b ? "true" : undefined}><b>{k}</b><small>{BAND_WORD[k]}</small></span>)}
        </div>
      )}
      {r && <Means kind={kind} r={r} />}
      {r && r.n < NOISY_BELOW && <p className="rrc-caution"><Icon name="alert" /><span>Based on {r.n} returns. A ratio from fewer than about {NOISY_BELOW} returns is very noisy, so small differences between two funds say little.</span></p>}
      <dl className="rrc-sum">
        <Metric wide label={`${c.risk} a ${f.period}`} g={kind === "sharpe" ? TIPS.sd : TIPS.dd} value={r ? pc(r.risk) : "—"}
          sub={r ? (kind === "sharpe" ? `The key risk figure · ${s.ddof === 1 ? "Sample, n − 1" : "Population, n"}` : `The key risk figure · Over ${s.denom === "all" ? `all ${r.n} periods` : `the ${r.below} periods below the MAR`}`) : "The key risk figure"} />
        <Metric label={`Mean return a ${f.period}`} g={TIPS.mean} value={r ? pc(r.meanReturn) : "—"} tone={r ? sign(r.meanReturn) : ""} />
        <Metric label={`${kind === "sharpe" ? "Risk-free rate" : "MAR"} a ${f.period}`} value={r ? pc(r.rate) : "—"} sub={r && w.rateAnnual != null ? `${num(w.rateAnnual * 100, 2)}% a year` : undefined} />
        <Metric label="Mean excess" g={kind === "sharpe" ? TIPS.excessRf : TIPS.excess} value={r ? pc(r.mean) : "—"} tone={r ? sign(r.mean) : ""} sub={r ? `a ${f.period}` : undefined} />
        <Metric label={`Ratio a ${f.period}`} g={TIPS.perPeriod} value={r ? ratioText(r.perPeriod) : "—"} sub={`before × √${s.m}`} />
        <Metric label={kind === "sharpe" ? "Below the rate" : "Below the MAR"} g={kind === "sharpe" ? TIPS.belowRf : TIPS.belowMar} value={r ? `${r.below} of ${r.n}` : "—"} tone={r && r.below > 0 ? "warn" : ""} sub={r ? `${nf((r.below / r.n) * 100, 0)}% of the periods` : undefined} />
      </dl>
      {r && w.rateAnnual != null && <p className="rrc-conv"><b>Worked out with:</b> {conventions(kind, r, s, w.rateAnnual)}</p>}
      {r && other && (
        <p className="rrc-other">
          {other.ok ? <>{COPY[c.other].name} on the same returns{c.other === "sortino" ? ", with the same rate as the MAR" : ", with the MAR as the risk-free rate"}: <b>{ratioText(other.ratio)}</b>. </>
            : <>{COPY[c.other].name} on the same returns: none. {other.message} </>}
          <Link to={COPY[c.other].path + query}>Open the {COPY[c.other].title} <span aria-hidden="true">→</span></Link>
        </p>
      )}
      <p className="rrc-foot">Annualised by × √{s.m}, the industry convention. It assumes each period's return is independent of the last, so it overstates the ratio when returns trend.</p>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------------------- the period table
function PeriodTable({ kind, w, s }: { kind: Kind; w: Worked; s: State }) {
  const r = w.result?.ok ? w.result : null;
  const c = COPY[kind];
  if (!r) return <p className="rrc-note rrc-empty">{w.problem ?? "Enter the returns."} The table of each period shows once there is a ratio.</p>;
  const f = freqOf(r.m);
  const sq = r.excess.map((x) => (kind === "sharpe" ? (x - r.mean) ** 2 : Math.min(0, x) ** 2));
  const total = sq.reduce((a, x) => a + x, 0);
  const shown = 600;
  const sign = (x: number) => (x < 0 ? "neg" : x > 0 ? "pos" : "");
  return (
    <>
      <p className="rrc-note">{kind === "sharpe"
        ? `Each return less the risk-free rate of ${pc(r.rate)} a ${f.period}, and its squared distance from the mean excess return of ${pc(r.mean)}. The sum divided by ${r.divisor} (${s.ddof === 1 ? "n − 1" : "n"}), square-rooted, is the standard deviation: ${pc(r.risk)}.`
        : `Each return less the MAR of ${pc(r.rate)} a ${f.period}. Only shortfalls count: each is squared, the rest count as zero. The sum divided by ${r.divisor} (${s.denom === "all" ? "all n periods" : "the periods below the MAR"}), square-rooted, is the downside deviation: ${pc(r.risk)}.`}</p>
      <ul className="rrc-legend" aria-label="Legend">
        <li><span className="rrc-sw below" aria-hidden="true" />Below the {c.rateShort}{kind === "sortino" ? " (adds to the downside)" : ""}</li>
        <li><span className="rrc-sw pos" aria-hidden="true" />Positive value</li>
        <li><span className="rrc-sw neg" aria-hidden="true" />Negative value</li>
        <li><span aria-hidden="true">▼</span> marks a period below the {c.rateShort}</li>
      </ul>
      <div className="rrc-tw" tabIndex={0} role="region" aria-label="Each period">
        <table data-pin-head className="rrc-t">
          <thead><tr><th scope="col">Period</th><th scope="col">Return</th><th scope="col">Excess return</th><th scope="col">{kind === "sharpe" ? "(Excess − mean)²" : "Shortfall²"}</th></tr></thead>
          <tbody>{r.excess.slice(0, shown).map((x, i) => (
            <tr key={i} className={x < 0 ? "below" : undefined}>
              <td>{i + 1}{x < 0 && <span className="rrc-mark" aria-label={`below the ${c.rateShort}`}> ▼</span>}</td>
              <td className={sign(x + r.rate)}>{pc(x + r.rate, 2)}</td><td className={sign(x)}>{pc(x, 4)}</td><td>{nf(sq[i] * 1e4, 4)}</td>
            </tr>
          ))}</tbody>
          <tfoot><tr><th scope="row" colSpan={3}>Sum (in %², as the column)</th><td>{nf(total * 1e4, 4)}</td></tr></tfoot>
        </table>
      </div>
      <p className="rrc-hint">{r.excess.length > shown ? `The first ${shown} of ${r.excess.length} periods are listed; the sum and the ratio use all of them. ` : ""}Squares are in per cent squared: 1.0000 is one per cent squared (0.0001 as a decimal).</p>
    </>
  );
}

// ------------------------------------------------------------------------------------------------------------- methodology (the earlier "How it works" tab)
function MCard({ id, icon, title, lead, open = false, onToggle, children }: { id: string; icon: string; title: string; lead: string; open?: boolean; onToggle?: () => void; children: ReactNode }) {
  return (
    <details className="rrc-mc" id={id} open={open} onToggle={onToggle}>
      <summary><span className="rrc-mc-ic" aria-hidden="true"><Icon name={icon} /></span><span className="rrc-mc-t"><b>{title}</b><small>{lead}</small></span><span className="rrc-chev" aria-hidden="true" /></summary>
      <div className="rrc-mc-b">{children}</div>
    </details>
  );
}

/** Task #516 (the team: "you can see how whitespace takes over when we click on any box ... see how can everything can be aligned properly"): the cards
 *  were two to a row, so opening one stretched its row and left an empty block beside it, under the closed card next to it (up to 325px on a computer).
 *  They are now one full-width list, as on a phone and as the questions below, so a card that opens only pushes the cards under it down: every card has
 *  the same edges and nothing leaves a hole. Open all / Close all reads them in one go. */
function Methodology({ kind, onExample }: { kind: Kind; onExample: () => void }) {
  const sharpe = kind === "sharpe";
  const list = useRef<HTMLDivElement>(null);
  const [allOpen, setAllOpen] = useState(false);
  const cards = () => [...(list.current?.querySelectorAll<HTMLDetailsElement>("details.rrc-mc") ?? [])];
  const onToggle = () => { const c = cards(); setAllOpen(c.length > 0 && c.every((d) => d.open)); };   // a card opened or closed by hand, or by "Learn the formula"
  const setAll = (open: boolean) => { for (const d of cards()) d.open = open; setAllOpen(open); };
  return (
    <>
    <div className="rrc-sec-h rrc-mhead">
      <h2 className="rrc-h2" id="rrc-method-h">Methodology</h2>
      <p>The exact calculation this page uses. Open any card for the maths.</p>
      <Button size="sm" className="rrc-mall" aria-controls="rrc-mlist" aria-expanded={allOpen} onClick={() => setAll(!allOpen)}>
        {allOpen ? "Close all" : "Open all"}<span className={"rrc-chev" + (allOpen ? " up" : "")} aria-hidden="true" />
      </Button>
    </div>
    <div className="rrc-method" id="rrc-mlist" ref={list}>
      <MCard onToggle={onToggle} id="rrc-m-formula" icon="spark" title={sharpe ? "Sharpe ratio formula" : "Sortino ratio formula"} lead={sharpe ? "Mean excess return divided by the standard deviation, made yearly." : "Mean excess return divided by the downside deviation, made yearly."}>
        {sharpe
          ? <p>The Sharpe ratio is the return earned above the risk-free rate for each unit of risk, where risk is the standard deviation of all returns. Every swing around the average counts, upward ones too. Higher means more return for the same swing; it is a plain number with no unit.</p>
          : <p>The Sortino ratio is the return earned above a minimum acceptable return (MAR) for each unit of downside. Only returns below the MAR count as risk, so a fund that jumps upward is not penalised. Higher means more return for the same shortfalls; it is a plain number with no unit.</p>}
        {sharpe ? <>
          <p className="rrc-formula">r<sub>f</sub> = (1 + R<sub>f</sub>)<sup>1/m</sup> − 1, &nbsp; x<sub>t</sub> = r<sub>t</sub> − r<sub>f</sub></p>
          <p className="rrc-formula">Sharpe = (x̄ ÷ s) × √m, &nbsp; s = √( Σ (x<sub>t</sub> − x̄)² ÷ (n − 1) )</p>
          <p>R<sub>f</sub> is the yearly risk-free rate and r<sub>f</sub> the same rate for one period; r<sub>t</sub> is each period's return, x̄ the mean excess return and n the number of returns; m is the periods in a year: 12 for monthly returns, 52 for weekly, 252 for daily.</p>
        </> : <>
          <p className="rrc-formula">mar = (1 + MAR)<sup>1/m</sup> − 1, &nbsp; x<sub>t</sub> = r<sub>t</sub> − mar</p>
          <p className="rrc-formula">Sortino = (x̄ ÷ DD) × √m, &nbsp; DD = √( Σ min(0, x<sub>t</sub>)² ÷ n )</p>
          <p>MAR is the yearly minimum acceptable return and mar the same rate for one period; r<sub>t</sub> is each period's return, x̄ the mean excess return and n the number of returns; m is the periods in a year: 12 for monthly returns, 52 for weekly, 252 for daily. The sum is divided by all n periods, not only the ones below the MAR.</p>
        </>}
      </MCard>
      <MCard onToggle={onToggle} id="rrc-m-excess" icon="decline" title="Excess return" lead={sharpe ? "How far each period landed above or below the risk-free rate." : "How far each period landed above or below the MAR."}>
        <p className="rrc-formula">x<sub>t</sub> = r<sub>t</sub> − {sharpe ? <>r<sub>f</sub></> : "mar"}</p>
        <p>The mean excess return x̄ is the mean return less the {sharpe ? "risk-free rate" : "MAR"} for one period. A negative value means the series averaged less than the {sharpe ? "risk-free rate" : "MAR"}, and the ratio is then negative.</p>
      </MCard>
      <MCard onToggle={onToggle} id="rrc-m-risk" icon="activity" title={sharpe ? "Standard deviation" : "Downside deviation"} lead={sharpe ? "Every swing around the mean counts, up and down." : "Only shortfalls below the MAR count; each is squared."}>
        {sharpe ? <>
          <p className="rrc-formula">s = √( Σ (x<sub>t</sub> − x̄)² ÷ N )</p>
          <ul>
            <li><b>Sample:</b> N = n − 1, the standard for a set of past returns.</li>
            <li><b>Population:</b> N = n. For the example's first five returns with no risk-free rate, the Sharpe ratio is 1.084 with n − 1 and 1.212 with n.</li>
          </ul>
        </> : <>
          <p className="rrc-formula">DD = √( Σ min(0, x<sub>t</sub>)² ÷ N )</p>
          <ul>
            <li><b>All periods:</b> N = n, every period. Periods at or above the MAR add zero but stay in the count. This is the standard.</li>
            <li><b>Periods below the MAR:</b> N = the number of periods below it. Counting only those gives a larger downside deviation, which pulls the ratio towards zero: lower when the ratio is above zero, higher (less negative) when it is below.</li>
          </ul>
          <p>If no period falls below the MAR, the downside deviation is zero and the ratio is undefined, not infinite; the calculator then says so instead of showing a number.</p>
        </>}
      </MCard>
      <MCard onToggle={onToggle} id="rrc-m-annual" icon="calendar" title={sharpe ? "Risk-free rate, annualisation and periodic returns" : "MAR, annualisation and periodic returns"} lead="The yearly rate is turned into the rate for your frequency.">
        <p className="rrc-formula">{sharpe ? <>r<sub>f</sub> = (1 + R<sub>f</sub>)</> : "mar = (1 + MAR)"}<sup>1/m</sup> − 1</p>
        <ul>
          <li>Periods in a year: m = 12 (monthly), 52 (weekly) or 252 (daily, trading days).</li>
          <li>Annualising by √m is the convention. {sharpe ? "It holds when returns are independent from one period to the next, and overstates the ratio when returns trend." : "Even for returns independent from one period to the next it is only an approximation, because a year's downside deviation is not √m times one period's; it also overstates the ratio when returns trend."}</li>
          <li>Return type: simple returns, p<sub>t</sub> ÷ p<sub>t−1</sub> − 1, the usual convention for these ratios. Prices or NAVs are turned into simple returns, so n prices give n − 1 returns.</li>
          {sharpe ? <li>Risk-free rate: a short-term government bill yield in your market, matched to the return period. A higher rate lowers the ratio.</li>
            : <li>MAR: 0, the risk-free rate, or a return you require. A higher MAR raises the downside deviation and lowers the ratio. A Sortino ratio means little unless its MAR is stated.</li>}
        </ul>
      </MCard>
      <MCard onToggle={onToggle} id="rrc-m-example" icon="table" title="A worked example" lead="The method note's twelve monthly returns, with their two ratios.">
        <p>Twelve monthly returns of 1%, −2%, 3%, 1.5%, −0.5%, 2%, −1%, 0.5%, 1.2%, −1.5%, 2.5% and 0.8%, with a 5% annual risk-free rate and MAR, give a Sharpe ratio of 0.4755 and a Sortino ratio of 0.7464. Sortino is higher, as it always is when the average return is above the rate and every period counts: its downside deviation leaves out the returns above the MAR, so it is never larger than the standard deviation.</p>
        <Button size="sm" className="rrc-ex" onClick={onExample}>Try this example</Button>
      </MCard>
      <MCard onToggle={onToggle} id="rrc-m-know" icon="alert" title="Things to know" lead="Frequency, sample size and what the ratio cannot tell.">
        <ul>
          <li>Frequency: daily, weekly and monthly returns of the same holding give different annualised ratios, so compare ratios worked out at the same frequency and over the same period.</li>
          <li>Under about 30 returns the ratio is very noisy: 12 monthly returns give a wide error band.</li>
          {sharpe ? <li>Sharpe does not handle skewed or fat-tailed returns well: a strategy that sells options can show a high Sharpe until a rare large loss. The <Link to="/sortino-ratio-calculator">Sortino ratio</Link> partly addresses that.</li>
            : <li>Sortino counts only the shortfalls below the MAR; the <Link to="/sharpe-ratio-calculator">Sharpe ratio</Link> counts every swing around the average. When the average is above the rate and every period counts, Sortino is never the lower of the two, so the gap between them does not by itself show how much of the swing is upward.</li>}
          <li>If every return is the same{sharpe ? "" : ", or none is below the MAR"}, the risk measure is zero and the ratio is undefined, not infinite; the calculator then says so instead of showing a number.</li>
          <li>The ratio describes the returns entered. It is not a forecast. {sharpe ? <Link to="/glossary/sharpe-ratio">Sharpe ratio in the glossary</Link> : <Link to="/glossary/downside-deviation">Downside deviation in the glossary</Link>}</li>
        </ul>
      </MCard>
    </div>
    </>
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
    <details className="sip-dsc" data-own-disc="" open={open} onToggle={(e) => { const v = (e.currentTarget as HTMLDetailsElement).open; if (v !== open) set(v); }}>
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
/** Task #487 section 7: the sticky section bar. Results sits beside the inputs on a wide screen (`beside`), so scrolling marks Calculator there. */
export const SECTIONS = (_kind?: Kind): SectionItem[] => [   // the same five on both pages since task #660 T (the kind only changed the (i) texts)
  // task #660 T (19-if1): no (i) on the section names (they named the section and nothing more); the (i) stay on the measures
  { id: "calc", label: "Calculator", icon: "pencil" },
  { id: "results", label: "Results", icon: "gauge", beside: "calc" },
  { id: "periods", label: "Period-wise breakdown", icon: "table" },
  { id: "method", label: "Methodology", icon: "spark" },
  { id: "faq", label: "FAQ", icon: "chat" },
];

/** Task #487 section 3: the four related pages as navigation buttons; the page you are on is marked. The two ratio pages carry the inputs across. */
function RelatedNav({ kind, query }: { kind: Kind; query: string }) {
  const items: [string, string, string, boolean][] = [
    ["/sharpe-ratio-calculator", "Sharpe ratio calculator", "activity", true],
    ["/sortino-ratio-calculator", "Sortino ratio calculator", "decline", true],
    ["/funds", "Mutual funds", "pie", false],
    ["/sip-calculator", "SIP calculator", "coins", false],
  ];
  return (
    <nav className="rrc-rel" aria-label="Risk-adjusted return calculators and related pages">
      {items.map(([to, label, ic, keep]) => {
        const here = to === COPY[kind].path;
        return <Link key={to} to={keep ? to + query : to} className={buttonClass("secondary", "sm", "rrc-rel-b" + (here ? " here" : ""))} aria-current={here ? "page" : undefined}><Icon name={ic} />{label}</Link>;
      })}
    </nav>
  );
}

function RatioPage({ kind }: { kind: Kind }) {
  const c = COPY[kind];
  useDocTitle(c.title, kind === "sharpe"
    ? "Sharpe ratio calculator: the annualised return above the risk-free rate for each unit of volatility, from monthly, weekly or daily returns or prices, with every step shown."
    : "Sortino ratio calculator: the annualised return above a minimum acceptable return for each unit of downside deviation, from monthly, weekly or daily returns or prices, with every step shown.");
  const [sp, setSp] = useSearchParams();
  const [s, setS] = useState<State>(() => fromQuery(sp, kind));
  // task #732 (QA Q34): each way in keeps its own box: switching to prices no longer reads the returns list as prices (and back)
  const stash = useRef<Record<Input, string>>({ r: "", p: "" });
  const setMode = (m: Input) => setS((x) => { if (x.input === m) return x; stash.current[x.input] = x.text; return { ...x, input: m, text: stash.current[m] }; });
  const [said, setSaid] = useState("");   // task #732 (QA Q36): the result is announced once, in a live region, not as a toast over the page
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
  const r = w.result?.ok ? w.result : null;
  const parsed = useMemo(() => parseSeries(s.text, s.input === "p"), [s.text, s.input]);
  const noun = s.input === "p" ? "price" : "return";
  const readLine = parsed.values.length && !parsed.bad.length
    ? `${nf(parsed.values.length, 0)} ${parsed.values.length === 1 ? noun : noun + "s"} read${s.input === "p" && parsed.values.length > 1 ? `, giving ${nf(parsed.values.length - 1, 0)} returns` : ""}.`
    : null;
  /** Typed as returns but every value is above 20 (% a period): most likely prices or NAVs. Said, not blocked, since such returns can be real. */
  const looksLikePrices = s.input === "r" && parsed.values.length >= 2 && parsed.values.every((v) => v > 20);
  const inputProblem = seriesProblem(s, w, kind);
  const rateValue = readRate(s.rate, kind).value;

  const example = () => { setS((x) => ({ ...x, input: "r", text: exampleText(), m: NOTE_EXAMPLE.m, rate: String(NOTE_EXAMPLE.ratePct), ddof: 1, denom: "all" })); goTo("rrc-calc"); };
  /** The ratio works out as you type; Calculate brings the result into view (on a phone it is below the inputs) and says it, or goes to the box when it cannot be worked out. */
  // task #732 (QA Q34, Q36): no toast: a problem is already said under the box (the toast covered the Calculate button), and the result is announced once
  // through a live region (the toast covered the period-wise breakdown)
  const calculate = () => {
    if (!w.result?.ok) { textRef.current?.focus(); setSaid(`No ${c.name} yet: ${w.problem ?? "enter at least two returns."}`); return; }
    goTo("rrc-result");   // task #487: under the sticky section bar, not behind it
    setSaid(`${c.name}: ${ratioText(w.result.ratio)} a year.`);
  };
  const copyLink = async () => {
    try { await navigator.clipboard.writeText(location.origin + location.pathname + query); toast(cut ? `Link copied with the settings. The series is over ${URL_MAX_VALUES} values, so it is not in the link: paste it again after opening.` : "Link copied: it opens the calculator with these returns."); }
    catch { toast("Copy the address from the browser bar."); }
  };
  const paste = async () => {
    try {
      const t = await navigator.clipboard.readText();
      if (!t.trim()) { toast("The clipboard is empty. Copy a column of " + noun + "s first."); return; }
      set("text", t);
      const n = parseSeries(t, s.input === "p").values.length;
      toast(`Pasted from the clipboard: ${nf(n, 0)} ${n === 1 ? noun : noun + "s"} read.`);
    } catch { toast("The browser did not allow reading the clipboard. Click in the box and paste with Ctrl+V (on a phone, press and hold, then Paste)."); textRef.current?.focus(); }
  };
  const csv = () => {
    const rows: (string | number)[][] = [[`FinLit ${c.name.toLowerCase()} calculator`, new Date().toISOString().slice(0, 10)], [],
      ["Period", "Return (decimal)", "Excess return (decimal)"], ...(r ? r.excess.map((x, i) => [i + 1, x + r.rate, x]) : w.returns.map((x, i) => [i + 1, x, ""])), [],
      [c.name + " (a year)", r ? r.ratio.toFixed(6) : `none: ${w.problem ?? ""}`], ["Worked out with", r && w.rateAnnual != null ? conventions(kind, r, s, w.rateAnnual) : ""]];
    const blob = new Blob([rows.map((x) => x.map((v) => `"${csvText(String(v)).replace(/"/g, '""')}"`).join(",")).join("\n")], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `finlit-${kind}-ratio.csv`; a.click(); URL.revokeObjectURL(a.href);
  };
  const methodLabel = kind === "sharpe" ? "Standard deviation" : "Downside deviation divides by";

  return (
    <div className="rrc-page">
      <PageHeader wrap plan="free" title={c.heading} art="calculator" learn={false} titleAside={<CalcTour id={kind} name={c.title} steps={TOURS.ratio} />}
        description={kind === "sharpe" ? "Measure the return above the risk-free rate for each unit of volatility."
          : "Measure how much return an investment generates for each unit of downside risk."}>
        <RelatedNav kind={kind} query={query} />
      </PageHeader>

      <div className="wrap rrc-wrap">
        <SectionNav scope=".rrc-page" items={SECTIONS(kind)} label={`Sections of the ${c.title}`} />
        <Guide kind={kind} />

        <section className="rrc-sec" data-snav="calc" id="rrc-calc" aria-label="Calculator">
          <div className="rrc-main">
            <div className="card rrc-in">
              {/* task #486 (the team's picture): a titled input card, the two ways in as one wide switch, compact fields with their (i), Advanced options folded, then Calculate and Clear.
                  Task #487 adds: the brief's words in the (i), the periods read, the reason under the box, the MAR as the rate a period, an (i) on each method, the ratio beside Calculate. */}
              <h2 className="rrc-h">Calculate {c.name}</h2>
              <Tabs label="What you have" className="rrc-modes">
                <Tab className="rrc-mode" selected={s.input === "r"} onClick={() => setMode("r")}><Icon name="line" />Enter returns (%)</Tab>
                <Tab className="rrc-mode" selected={s.input === "p"} onClick={() => setMode("p")}><Icon name="stack" />Enter prices / NAVs</Tab>
              </Tabs>
              <div className="rrc-f" role="tabpanel" aria-label={s.input === "r" ? "Enter returns (%)" : "Enter prices / NAVs"}>
                <span className="rrc-lh"><label htmlFor={textId}>{s.input === "r" ? <>Returns<span className="sr-only">, one per period, oldest first, in per cent</span></> : <>Prices / NAVs<span className="sr-only">, oldest first</span></>}</label>
                  <Info g={{ key: `rrc-in-${s.input}`, label: s.input === "r" ? "Returns" : "Prices / NAVs", what: s.input === "r" ? RETURNS_HELP : PRICES_HELP }} /></span>
                <span className="rrc-tbox">
                  <textarea id={textId} ref={textRef} className={"rrc-text" + (inputProblem ? " bad" : "")} rows={1} spellCheck={false} value={s.text} onChange={(e) => set("text", e.target.value)}
                    aria-invalid={inputProblem ? true : undefined} aria-describedby={textId + "h" + (inputProblem ? " " + textId + "e" : "")}
                    placeholder={s.input === "r" ? RETURNS_HINT : "e.g. 100, 101, 99, 102, 104 ..."} />
                  <button type="button" className="rrc-paste" onClick={paste} aria-label={`Paste ${s.input === "r" ? "returns" : "prices"} from the clipboard`} title="Paste from the clipboard"><Icon name="clipboard" /></button>
                </span>
                <span className="sr-only" id={textId + "h"}>{s.input === "r" ? RETURNS_HELP : PRICES_HELP}</span>
                {readLine && !inputProblem && <p className="rrc-ok" role="status"><Icon name="check" />{readLine}</p>}
                {inputProblem && <p className="rrc-err" id={textId + "e"}>{inputProblem}</p>}
                {looksLikePrices && <p className="rrc-err rrc-warn">Every value is above 20%, so these may be prices or NAVs. They are read as returns in per cent; for prices, choose "Enter prices / NAVs" above.</p>}
              </div>
              <div className="rrc-grid">
                <div className="rrc-f">
                  <span className="rrc-lh"><Icon name="calendar" /><span id={freqId}>Frequency</span><Info g={{ key: "rrc-freq", label: "Frequency", what: TIPS.freq.what, note: `How often the returns are: ${FREQS.map((f) => `${f.label.toLowerCase()} (${f.m} a year)`).join(", ")}. Only compare ratios worked out at the same frequency.` }} /></span>
                  <FreqSwitch value={s.m} onChange={(m) => set("m", m)} labelledBy={freqId} describedBy={freqId + "h"} />
                  <div className="rrc-f-msg"><p className="rrc-hint" id={freqId + "h"}>{s.m} periods a year: each value is {s.input === "p" ? (freqOf(s.m).period === "trading day" ? "a day's closing price" : `a ${freqOf(s.m).period}-end price`) : `one ${freqOf(s.m).period}'s return`}.</p></div>
                </div>
                <RateField kind={kind} value={s.rate} onChange={(v) => set("rate", v)} m={s.m} rate={rateValue} />
              </div>
              <details className="rrc-adv" open={adv} onToggle={(e) => setAdv((e.currentTarget as HTMLDetailsElement).open)}>
                <summary><Icon name="gear" /><span>Advanced options</span><i className="rrc-chev" aria-hidden="true" /></summary>
                <div className="rrc-adv-b">
                  <div className="rrc-f">
                    <span className="rrc-lbl"><span>{methodLabel}</span></span>
                    <Tabs kind="toggle" label={methodLabel} className="rrc-freq rrc-optrow">
                      {kind === "sharpe" ? <>
                        <span className="rrc-opt"><Tab kind="toggle" selected={s.ddof === 1} onClick={() => set("ddof", 1)}>Sample (n − 1)</Tab><Info g={TIPS.sample} /></span>
                        <span className="rrc-opt"><Tab kind="toggle" selected={s.ddof === 0} onClick={() => set("ddof", 0)}>Population (n)</Tab><Info g={TIPS.population} /></span>
                      </> : <>
                        <span className="rrc-opt"><Tab kind="toggle" selected={s.denom === "all"} onClick={() => set("denom", "all")}>All periods</Tab><Info g={TIPS.all} /></span>
                        <span className="rrc-opt"><Tab kind="toggle" selected={s.denom === "below"} onClick={() => set("denom", "below")}>Periods below the MAR</Tab><Info g={TIPS.belowOnly} /></span>
                      </>}
                    </Tabs>
                    <p className="rrc-hint">{kind === "sharpe" ? "Sample (n − 1) is the standard for a set of past returns; population (n) moves the ratio slightly away from zero (higher above zero, lower below)." : "All n periods is the standard; dividing by only the periods below the MAR gives a larger downside deviation, which pulls the ratio towards zero (lower above zero, higher below)."}</p>
                  </div>
                  <div className="rrc-f">
                    <span className="rrc-lbl">Quick {c.rateShort} values</span>
                    <Tabs kind="toggle" label={`Quick ${c.rateShort} values`} className="rrc-freq rrc-quick">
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
              <p className="sr-only" role="status" aria-live="polite">{said}</p>
              <div className="rrc-go">
                <Button variant="primary" className="rrc-calc" onClick={calculate}><Icon name="calculator" />Calculate {c.name}</Button>
                <Button className="rrc-clear" onClick={() => { set("text", ""); textRef.current?.focus(); }} disabled={!s.text}><Icon name="refresh" />Clear</Button>
              </div>
            </div>
            <ResultCard kind={kind} s={s} w={w} query={query} />
          </div>
        </section>

        <section className="rrc-sec" data-snav="periods" id="rrc-periods" aria-labelledby="rrc-periods-h">
          <div className="rrc-sec-h">
            <h2 className="rrc-h2" id="rrc-periods-h">Period-wise breakdown</h2>
            <p>{kind === "sharpe" ? "See how far each return sits from the average. Periods below the risk-free rate are marked." : <>See which individual returns pull the ratio down. Periods that fall short of the MAR are marked; only those add to the downside deviation.</>}</p>
          </div>
          <div className="card rrc-tpane"><PeriodTable kind={kind} w={w} s={s} /></div>
        </section>

        <section className="rrc-sec" data-snav="method" id="rrc-method" aria-labelledby="rrc-method-h">
          <Methodology kind={kind} onExample={example} />
          <p className="rrc-more">Two funds' Sharpe ratios side by side, from their NAVs at an assumed 6% risk-free rate, are in <Link to="/funds/compare">Compare mutual funds</Link>; every scheme's returns and risk are in the <Link to="/funds">mutual funds list</Link>. To see what a monthly amount could grow to, use the <Link to="/sip-calculator">SIP calculator</Link>.</p>
        </section>

        <Disclaimer />
        <div className="rrc-faq" data-snav="faq"><PageFaqs inline /></div>
      </div>
    </div>
  );
}

export function SharpeRatioCalculator() { return <RatioPage kind="sharpe" />; }
export function SortinoRatioCalculator() { return <RatioPage kind="sortino" />; }
export default SharpeRatioCalculator;
