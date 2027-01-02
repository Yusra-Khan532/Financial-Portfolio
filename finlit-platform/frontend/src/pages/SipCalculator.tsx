// SIP calculator (free): the FinLit formula sheet, worked out month by month, with the extras an investor actually asks about: a yearly
// step-up, a one-time amount, start- or end-of-month instalments, inflation, a goal planner, what waiting costs, a range of outcomes,
// an equity capital-gains estimate, a fund's real past return as the assumption, and a link that reopens the same plan.
// All arithmetic lives in lib/sip.ts (pure and tested); this page only collects inputs and draws. Information only, not advice.
import { PageHeader } from "../components/PageHeader";
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useAddressSync } from "../lib/useAddressSync";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useDocTitle } from "../lib/title";
import { useUI } from "../lib/ui";
import { csvText, dateIN, nf } from "../lib/format";
import { niceTicks } from "../lib/etf";
import { mfGet, type FundList, type FundRow } from "../lib/mf";
import {
  EQUITY_TAX_2024, LIMITS, delayCost, duration, equityTax, fromQuery, gainsOvertake, milestones, monthsToTarget, project, realValue,
  requiredMonthly, rupees, short, money, times, toInput, toQuery, TAX_LIMITS, type SipState, type TaxRules,
} from "../lib/sip";
import "../styles/sip.css";
import "../styles/sip660ab.css";
import { ChartZoom, useZoomHeight } from "../components/ChartZoom";
import { useOpenPref } from "../components/DcfIntro";
import { useAuthMaybe } from "../lib/auth";
import { capFirst } from "../lib/dots";
import { RUPEE_CEILING, labelPx, rupeeTicks } from "../lib/calcFormat";
import { CalcTour, TOURS } from "../components/CalcTour";
import { Info } from "../components/Info";
import { touchWords } from "../lib/touchWords";

/** Task #660 T (19-4, 19-i1): one line on each input and result, as the other calculators have, through the site's shared (i). */
export const SIP_HELP = {
  monthly: "The amount you put in every month.",
  monthlyStep: "The amount you put in every month in the first year. The step-up raises it once a year after that.",
  step: "Step-up: how much you raise the SIP every year, as a percentage of the monthly amount or a fixed rupee amount.",
  years: "How many years you keep putting money in. The value is worked out at the end of the last month.",
  ret: "The yearly return you assume. The calculator uses the same rate every month; real returns go up and down, so it is not a promise.",
  lump: "Money you invest once, on day one, beside the monthly amount. It grows at the same return.",
  invested: "Everything you put in: the monthly amounts over the whole period, plus any one-time amount.",
  gain: "What the money grew by: the expected amount minus what you put in.",
  value: "What the plan could be worth at the end, at the return you assumed. A projection, not a forecast.",
  real: "Inflation: how much prices rise each year. In today's money is the expected amount brought back by that rise, so it shows what it would buy now.",
} as const;
const help = (key: keyof typeof SIP_HELP, label: string) => <Info g={{ key: "sip-" + key, label, what: SIP_HELP[key] }} />;

const reduced = () => typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** A number that glides to its new value (instant when the visitor prefers less motion). Task #732 (QA Q32): 250 ms (it was 450), easing out with no
 *  overshoot; the in-between figures are hidden from screen readers, which hear only the final value (an sr-only line beside each figure). */
function useGlide(target: number, ms = 250): number {
  const [v, setV] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    if (reduced() || !Number.isFinite(target)) { setV(target); from.current = target; return; }
    const a = from.current, t0 = performance.now();
    let raf = 0;
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
      const x = a + (target - a) * e;
      setV(x); from.current = x;
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}

// ------------------------------------------------------------------------------------------------------------- inputs
type BadKey = "monthly" | "stepValue" | "years" | "annualReturn" | "lumpSum";
/** task #631 SIP1: a box holds a number outside its range, so the results still use the last valid value; this line names it (null: every box is valid).
 *  A box that is not on screen (the step-up when Normal SIP is chosen, the one-time amount with fewer options) does not count. */
export function staleText(s: SipState, bad: Partial<Record<BadKey, true>>, step: boolean, more: boolean): string | null {
  const using: string[] = [];
  if (bad.monthly) using.push(`${rupees(s.monthly)} a month`);
  if (bad.stepValue && step) using.push(s.stepKind === "amount" ? `a ${rupees(s.stepValue)} step-up` : `a ${s.stepValue}% step-up`);
  if (bad.years) using.push(`${s.years} ${s.years === 1 ? "year" : "years"}`);
  if (bad.annualReturn) using.push(`${s.annualReturn.toLocaleString("en-IN", { maximumFractionDigits: 2 })}% a year`);
  if (bad.lumpSum && more) using.push(`${rupees(s.lumpSum)} at the start`);
  if (!using.length) return null;
  const list = using.length === 1 ? using[0] : `${using.slice(0, -1).join(", ")} and ${using[using.length - 1]}`;
  return `These results still use ${list}: ${using.length === 1 ? "a box above holds a number" : "boxes above hold numbers"} outside the range. They update when the box${using.length === 1 ? " holds a number" : "es hold numbers"} in range.`;
}

/** task #399: a typed input with its label and unit; no slider, so any amount inside the wide limits can be entered. A value outside them is not
 *  changed silently: the box keeps what was typed, says the range, and the calculation keeps the last valid value. */
function Field({ label, value, onChange, min, max, prefix, suffix, hint, digits = 0, onBad, info }: {
  label: string; value: number; onChange: (v: number) => void; min: number; max: number; prefix?: string; suffix?: string; hint?: string; digits?: number;
  /** task #660 T (19-i1): the field's one-line meaning, behind the shared (i) beside its label */
  info?: keyof typeof SIP_HELP;
  /** task #631 SIP1: told when the box holds a number the calculation cannot use, so the results it feeds can say they still use the last valid value */
  onBad?: (bad: boolean) => void;
}) {
  const id = useId();
  const [text, setText] = useState(nf(value, digits));
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [seen, setSeen] = useState(value);   // task #631 SIP1: a value set from outside (an example, a fund, a preset) replaces a bad entry in the box
  if (seen !== value) { setSeen(value); if (err) { setErr(null); setText(value.toLocaleString("en-IN", { maximumFractionDigits: digits })); } }
  useEffect(() => { if (!editing && !err) setText(value.toLocaleString("en-IN", { maximumFractionDigits: digits })); }, [value, editing, digits, err]);
  const show = (x: number) => `${prefix === "₹" ? "₹" : ""}${x.toLocaleString("en-IN")}${suffix ? (suffix === "%" ? "%" : " " + (x === 1 && suffix === "years" ? "year" : suffix)) : ""}`;
  const commit = (raw: string) => {
    setEditing(false);
    const t = raw.replace(/[,\s₹%]/g, "").replace(/^[−–]/, "-");
    const v = /^[-+]?(\d+\.?\d*|\.\d+)$/.test(t) ? Number(t) : NaN;   // task #732 (Q11): "1e3" is not read as 1,000
    if (!t || !Number.isFinite(v)) { setErr(`Enter a number from ${show(min)} to ${show(max)}.`); onBad?.(true); return; }
    if (v < min || v > max) { setErr(`Enter a number from ${show(min)} to ${show(max)}; ${show(value)} is used until then.`); onBad?.(true); return; }
    setErr(null); onBad?.(false);
    onChange(Math.round(v * 10 ** digits) / 10 ** digits);
  };
  const describedBy = [hint ? id + "h" : "", err ? id + "e" : ""].filter(Boolean).join(" ") || undefined;
  return (
    <div className="sip-f">
      <div className="sip-f-h">
        <span className="sip-fl"><label htmlFor={id}>{label}</label>{info && help(info, label)}</span>
        <span className={"sip-box" + (err ? " bad" : "")}>
          {prefix && <i>{prefix}</i>}
          <input id={id} inputMode="decimal" value={text} aria-describedby={describedBy} aria-invalid={err ? true : undefined}
            onFocus={(e) => { setEditing(true); e.currentTarget.select(); }} onChange={(e) => setText(e.target.value)} onBlur={(e) => commit(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") commit((e.target as HTMLInputElement).value); }} />
          {suffix && <i>{suffix}</i>}
        </span>
      </div>
      <p className="sip-range-note">{show(min)} to {show(max)}</p>
      {err && <p className="sip-err" id={id + "e"} role="alert">{err}</p>}
      {hint && <p className="sip-hint" id={id + "h"}>{hint}</p>}
    </div>
  );
}

function Seg<T extends string>({ value, options, onChange, label }: { value: T; options: [T, string][]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="sip-seg" role="radiogroup" aria-label={label}>
      {options.map(([k, l]) => <button key={k} type="button" role="radio" aria-checked={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>{l}</button>)}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- donut
/** task #399: the ring's figure steps down in size as it gets longer, so "₹1,08,737.43 L Cr" still sits inside the ring. */
const ringSize = (t: string) => (t.length > 13 ? "xs" : t.length > 9 ? "s" : undefined);
function Donut({ invested, gain, value }: { invested: number; gain: number; value: number }) {
  const r = 70, c = 2 * Math.PI * r, total = Math.max(1, invested + Math.max(0, gain));
  const inv = (invested / total) * c;
  const shown = useGlide(value);
  const [dref, zh] = useZoomHeight<HTMLDivElement>(0);   // task #167: in the enlarged dialog the ring grows to the room there is, centred, its figures scaled with it
  const [size, setSize] = useState(240);   // the ring's drawn width: the room's height, or less on a narrow screen
  useLayoutEffect(() => { const w = dref.current?.clientWidth; if (w && Math.abs(w - size) > 1) setSize(w); });
  return (
    <ChartZoom label={"Invested amount and wealth gained"}>
    <div className={"sip-donut" + (zh > 240 ? " fit" : "")} ref={dref} style={zh > 240 ? { width: `min(${zh}px, 100%)`, transform: `translateY(${Math.max(0, Math.floor((zh - size) / 2))}px)`,   /* centred in a tall dialog; a transform, so the room it is measured from does not change */ ["--sd" as string]: size / 240 } : undefined}>
      <svg viewBox="0 0 180 180" role="img" aria-label={`Invested ${rupees(invested)}, gained ${rupees(gain)}`}>
        <defs><linearGradient id="sipGain" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="var(--gold-2)" /><stop offset="1" stopColor="var(--gold-deep)" /></linearGradient></defs>
        <circle cx="90" cy="90" r={r} className="sip-d-bg" />
        <circle cx="90" cy="90" r={r} className="sip-d-gain" strokeDasharray={`${c} ${c}`} />
        <circle cx="90" cy="90" r={r} className="sip-d-inv" strokeDasharray={`${inv} ${c}`} />
      </svg>
      {/* task #732 (Q28): above 1,000× the "times what you put in" line is dropped (it crammed four lines into the ring); the figure never breaks */}
      <div className="sip-d-c" title={`Expected amount ${rupees(value)}`}><span>Expected amount</span><b className={ringSize(short(value))} aria-hidden="true">{short(shown)}</b><span className="sr-only">{short(value)}</span>
        {invested > 0 && value / invested < 1000 && <small>{times(value / invested)} what you put in</small>}</div>
    </div>
    </ChartZoom>
  );
}

// ------------------------------------------------------------------------------------------------------------- growth chart
type Band = { lo: number[]; hi: number[]; loRate: number; hiRate: number } | null;
function GrowthChart({ s, band }: { s: SipState; band: Band }) {
  const r = useMemo(() => project(toInput(s)), [s]);
  const [hover, setHover] = useState<number | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(880);
  useEffect(() => {
    const el = box.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(300, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  // drawn at the size it is shown, so labels stay readable on a phone instead of shrinking with the picture
  const [, H] = useZoomHeight<SVGSVGElement>(width < 600 ? 250 : 320, svg);   // task #167: in full screen it fills the height too
  const n = r.n || 1;
  const top = Math.max(r.value, band ? band.hi[band.hi.length - 1] : 0, 1);
  const ticks = niceTicks(0, top, 5);
  // task #732 (QA Q29): the ticks share one unit and one precision, and the left margin is as wide as the widest label, so none is cut at the card edge
  const tickText = rupeeTicks(ticks);
  const W = width, L = Math.max(width < 600 ? 50 : 64, labelPx(Math.max(...tickText.map((t) => t.length)), 12)), R = 14, T = 24, B = 30;
  const ymax = Math.max(top, ticks[ticks.length - 1] || top);
  const X = (m: number) => L + (m / n) * (W - L - R), Y = (v: number) => T + (1 - v / ymax) * (H - T - B);
  const pts = r.monthly;
  const path = (get: (k: number) => number) => pts.map((p, k) => `${k ? "L" : "M"}${X(p.m).toFixed(1)} ${Y(get(k)).toFixed(1)}`).join("");
  const valueLine = path((k) => pts[k].value), invLine = path((k) => pts[k].invested);
  const area = (line: string) => `${line}L${X(n)} ${Y(0)}L${X(0)} ${Y(0)}Z`;
  const yearsTotal = n / 12, slots = Math.max(4, Math.floor(W / 70));
  const everyY = [1, 2, 5, 10, 25].find((k) => yearsTotal / k <= slots) ?? 25;
  const xt: number[] = []; for (let y = 0; y <= yearsTotal; y += everyY) xt.push(y * 12);
  // task #732 (QA Q29): a round amount reached in the first few months is not labelled: its label sat on the "Now" dot and the ₹0 tick
  const ms = milestones(r).filter((x) => x.m < n && x.m >= n * 0.06 && T + (1 - pts[x.m].value / ymax) * (H - T - B) < H - B - 22).slice(-4);
  const over = gainsOvertake(r);
  const hv = hover == null ? null : pts[Math.round(hover)];
  const move = (e: React.PointerEvent) => {
    const box = svg.current!.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * W;
    setHover(Math.max(0, Math.min(n, ((x - L) / (W - L - R)) * n)));
  };
  const key = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); setHover((h) => Math.max(0, Math.min(n, Math.round((h ?? n) + (e.key === "ArrowRight" ? 12 : -12))))); }
    if (e.key === "Escape") setHover(null);
  };
  return (
    <ChartZoom label={"SIP growth over time"}>
    <div className="sip-chart" ref={box}>
      <svg ref={svg} viewBox={`0 0 ${W} ${H}`} role="img" tabIndex={0} aria-label={`Value grows to ${rupees(r.value)} over ${duration(n)} against ${rupees(r.invested)} put in. Use the left and right arrow keys to read each year.`}
        onPointerMove={move} onPointerLeave={() => setHover(null)} onKeyDown={key}>
        <defs>
          <linearGradient id="sipV" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--gold)" stopOpacity=".42" /><stop offset="1" stopColor="var(--gold)" stopOpacity=".02" /></linearGradient>
          <linearGradient id="sipI" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--k1)" stopOpacity=".38" /><stop offset="1" stopColor="var(--k1)" stopOpacity=".06" /></linearGradient>
        </defs>
        {ticks.map((t, k) => <g key={t} className="sip-grid"><line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} /><text x={L - 10} y={Y(t) + 4} textAnchor="end">{tickText[k]}</text></g>)}
        {xt.map((m) => <text key={m} className="sip-xt" x={X(m)} y={H - 10} textAnchor="middle">{m === 0 ? "Now" : `${m / 12}y`}</text>)}
        {band && <path className="sip-band" d={band.hi.map((v, k) => `${k ? "L" : "M"}${X(k).toFixed(1)} ${Y(v).toFixed(1)}`).join("") + band.lo.map((_, k) => `L${X(band.lo.length - 1 - k).toFixed(1)} ${Y(band.lo[band.lo.length - 1 - k]).toFixed(1)}`).join("") + "Z"} />}
        <path d={area(valueLine)} fill="url(#sipV)" className="sip-a" />
        <path d={area(invLine)} fill="url(#sipI)" />
        <path d={invLine} className="sip-l-inv" />
        <path d={valueLine} className="sip-l-val" />
        {over != null && over < n && W >= 520 && <g className="sip-over"><line x1={X(over)} x2={X(over)} y1={T} y2={H - B} /><text x={X(over) + (over > n * 0.6 ? -6 : 6)} y={T + 12} textAnchor={over > n * 0.6 ? "end" : "start"}>Gains pass what you put in · {capFirst(duration(over))}</text></g>}
        {ms.map((x) => <g key={x.amount} className="sip-ms"><circle cx={X(x.m)} cy={Y(pts[x.m].value)} r="4.5" /><text x={X(x.m)} y={Y(pts[x.m].value) - 10} textAnchor="middle">{rupeeTicks([x.amount])[0]}</text></g>)}
        {hv && (
          <g className="sip-hover">
            <line x1={X(hv.m)} x2={X(hv.m)} y1={T} y2={H - B} />
            <circle cx={X(hv.m)} cy={Y(hv.value)} r="5.5" className="v" /><circle cx={X(hv.m)} cy={Y(hv.invested)} r="4.5" className="i" />
          </g>
        )}
      </svg>
      {hv && (
        <div className="sip-tip" style={{ left: `${(X(hv.m) / W) * 100}%` }} role="status">
          <b>{hv.m === 0 ? "Start" : duration(hv.m)}</b>
          <span><i className="v" />Value <em>{rupees(hv.value)}</em></span>
          <span><i className="i" />Put in <em>{rupees(hv.invested)}</em></span>
          <span><i className="g" />Gained <em>{rupees(hv.value - hv.invested)}</em></span>
        </div>
      )}
    </div>
    </ChartZoom>
  );
}

// ------------------------------------------------------------------------------------------------------------- page
const TABS = [["table", "Year by year"], ["goal", "Goal planner"], ["wait", "Cost of waiting"], ["tax", "After tax"]] as const;  // task #413: the "How it is worked out" tab was removed
type TabKey = (typeof TABS)[number][0];

// Task #424: the disclaimer under the calculator is a drop-down, built like the DCF page's Methodology card (task #412).
// The closed row still reads as a disclaimer: the "Disclaimer" title and its first sentence stay visible; the rest opens below it.
// The wording is unchanged, word for word: lead + " " + rest is the whole disclaimer. Open or closed is remembered per member.
export const SIP_DISCLAIMER_LEAD = "Information only, not investment advice.";
export const SIP_DISCLAIMER_REST = "A SIP calculator assumes the same return every month; real funds go up and down, and past returns do not guarantee future returns. Mutual fund investments are subject to market risks; read all scheme-related documents carefully.";

function Disclaimer() {
  const member = useAuthMaybe()?.user?.id ?? null;
  const { open, set } = useOpenPref("finlit.sip.disc", member);
  return (
    <details className="sip-dsc" data-own-disc="" open={open} onToggle={(e) => { const v = (e.currentTarget as HTMLDetailsElement).open; if (v !== open) set(v); }}>
      <summary>
        <h2 className="sip-dsc-t">Disclaimer</h2>
        <span className="sip-dsc-l">{SIP_DISCLAIMER_LEAD}</span>
        <span className="sip-dsc-tg" aria-hidden="true">{open ? "Hide" : "Show"}<span className={"sip-dsc-chev" + (open ? " up" : "")} /></span>
      </summary>
      <p className="sip-dsc-b">{SIP_DISCLAIMER_REST}</p>
    </details>
  );
}

// ------------------------------------------------------------------------------------------------------------- Normal SIP and Step-up SIP
// Task #475: one calculator, two kinds of SIP, and a box that says what each one does. The figures in the box are worked out by the same
// project() the calculator uses, from the team's note "Step-up SIP Calculator: How It Works and How to Implement It" (28 Nov 2026);
// sip475.test.ts holds them to the note's numbers.
export const SIP_EXAMPLE = { monthly: 10_000, years: 10, months: 0, annualReturn: 12, stepKind: "pct", stepValue: 10 } as const satisfies Partial<SipState>;

function ModeSwitch({ step, onChange, onRead }: { step: boolean; onChange: (step: boolean) => void; onRead: () => void }) {
  const opts: [boolean, string, string][] = [[false, "Normal SIP", "The same amount every month"], [true, "Step-up SIP", "The amount rises once a year"]];
  return (
    <div className="sip-mode-w">
      <div className="sip-mode" role="radiogroup" aria-label="Calculator">
        {opts.map(([v, t, d]) => (
          <button key={t} type="button" role="radio" aria-checked={step === v} className={step === v ? "on" : ""} onClick={() => onChange(v)}><b>{t}</b><small>{d}</small></button>
        ))}
      </div>
      <button type="button" className="sip-link" aria-controls="sipAbout" onClick={onRead}>What each calculator does</button>
    </div>
  );
}

/** Step-up SIP only: how far the monthly amount rises, and the same start without a step-up beside it. */
function StepCompare({ s, r }: { s: SipState; r: ReturnType<typeof project> }) {
  const flat = useMemo(() => project({ ...toInput(s), stepUp: { kind: "none", value: 0 } }), [s]);
  const last = r.years[r.years.length - 1];
  if (!last) return null;
  return (
    <div className="sip-cmp">
      {/* task #732 (QA Q32): at a 0 step-up it stays put; it said "rises from ₹2,500 to ₹2,500" */}
      {last.sip > s.monthly + 0.5 ? <p>The SIP rises from <b>{rupees(s.monthly)}</b> to <b>{rupees(last.sip)}</b> a month by year {Math.ceil(last.year)}.</p>
        : <p>The SIP stays at <b>{rupees(s.monthly)}</b> a month: the step-up is 0.</p>}
      <p>A Normal SIP of {rupees(s.monthly)} a month comes to <b title={rupees(flat.value)}>{money(flat.value)}</b>. The step-up adds <b className="up">{money(r.value - flat.value)}</b> to the value, on {money(r.invested - flat.invested)} more put in.</p>
    </div>
  );
}

function About({ open, set, onExample }: { open: boolean; set: (v: boolean) => void; onExample: () => void }) {
  const ex = { monthly: SIP_EXAMPLE.monthly, years: SIP_EXAMPLE.years, annualReturn: SIP_EXAMPLE.annualReturn };
  const rows = ([["monthly", "end"], ["monthly", "start"], ["effective", "end"], ["effective", "start"]] as const).map(([c, t]) => ({
    c, t, step: project({ ...ex, compounding: c, timing: t, stepUp: { kind: "pct", value: SIP_EXAMPLE.stepValue } }), flat: project({ ...ex, compounding: c, timing: t }),
  }));
  const yrs = rows[0].step.years;
  return (
    <details className="sip-about" id="sipAbout" open={open} onToggle={(e) => { const v = (e.currentTarget as HTMLDetailsElement).open; if (v !== open) set(v); }}>
      <summary>
        <h2 className="sip-about-t">Normal SIP and Step-up SIP: what each calculator does</h2>
        <span className="sip-about-l">A Normal SIP puts in the same amount every month; a Step-up SIP raises the monthly amount once a year.</span>
        <span className="sip-about-tg" aria-hidden="true">{open ? "Hide" : "Read"}<span className={"sip-dsc-chev" + (open ? " up" : "")} /></span>
      </summary>
      <div className="sip-about-b">
        <div className="sip-about-g">
          <section>
            <h3>Normal SIP</h3>
            <p>Puts the same amount in every month for the whole period and shows what it could grow to at the return you enter: the expected amount, the total put in, the gain and a year-by-year table.</p>
            <p className="sip-about-f">Value = P × ((1 + i)<sup>n</sup> − 1) ÷ i</p>
            <p>P is the monthly amount, i the monthly rate and n the number of months. Paid at the start of each month, every instalment earns one month more, so the value is multiplied by (1 + i).</p>
          </section>
          <section>
            <h3>Step-up SIP</h3>
            <p>Raises the monthly amount once a year by a fixed percentage (or a fixed rupee amount), so the contributions grow over the years. The raise applies from the first month of each new year. It takes the starting monthly amount, the annual step-up, the expected annual return and the period.</p>
            <p className="sip-about-f">Monthly amount in year y = starting amount × (1 + step-up)<sup>y − 1</sup></p>
            <p>Each month the instalment is added and the whole balance grows by one month's return; the result is the final value, the total put in, the gain and a year-by-year table. A Normal SIP is the same calculation with a 0% step-up.</p>
          </section>
        </div>
        <h3>Example: ₹10,000 a month, 10% step-up, 12% a year, 10 years</h3>
        <p>The monthly amount rises from {rupees(yrs[0].sip)} in year 1 to {rupees(yrs[yrs.length - 1].sip)} in year 10, and {rupees(rows[0].step.invested)} is put in ({rupees(rows[0].flat.invested)} without the step-up).
          Two settings change the final value, so the calculator states both next to its result:</p>
        <div className="sip-about-tw">
          <table className="sip-about-tb">
            <thead><tr><th>Monthly rate, instalment paid</th><th>Step-up SIP</th><th>Normal SIP</th></tr></thead>
            <tbody>{rows.map((x) => (
              <tr key={x.c + x.t}><td>{x.c === "monthly" ? "Annual ÷ 12" : "Effective annual"}, {x.t === "end" ? "end of month" : "start of month"}</td><td>{rupees(x.step.value)}</td><td>{rupees(x.flat.value)}</td></tr>
            ))}</tbody>
          </table>
        </div>
        <button type="button" className="sip-link" onClick={onExample}>Load this example into the calculator</button>
        <ul className="sip-about-n">
          <li>Annual ÷ 12: 12% a year is 1% a month. Effective annual: the monthly rate that compounds to exactly 12% over a year (about 0.9489% a month). The calculator starts with annual ÷ 12 and the end of the month, as in the formula sheet; both can be changed under More options.</li>
          <li>When comparing with another calculator, match its monthly rate and instalment timing; that alone explains most differences.</li>
          <li>The return is an assumption held the same every month, not a forecast; real fund returns go up and down. Expense ratios, exit loads and taxes are not in the value (the After tax tab estimates equity capital-gains tax); a return net of the fund's expense ratio gives a closer figure.</li>
        </ul>
      </div>
    </details>
  );
}

export function SipCalculator() {
  useDocTitle("SIP calculator", "SIP calculator: the future value of a monthly investment, with step-up, lump sum, inflation, a goal planner, the cost of waiting and an after-tax estimate. Every step shown.");
  const [sp, setSp] = useSearchParams();
  const [s, setS] = useState<SipState>(() => fromQuery(sp));
  const [more, setMore] = useState(() => s.lumpSum > 0 || s.timing !== "end" || s.compounding !== "monthly");
  // task #475: Normal SIP or Step-up SIP. The step-up kind is the switch (none = Normal), so a shared link reopens the same calculator;
  // the last kind chosen (% or ₹) and its value are kept when switching back and forth.
  const step = s.stepKind !== "none";
  const lastKind = useRef<"pct" | "amount">(s.stepKind === "amount" ? "amount" : "pct");
  const setMode = (v: boolean) => set("stepKind", v ? lastKind.current : "none");
  const member = useAuthMaybe()?.user?.id ?? null;
  const about = useOpenPref("finlit.sip.about", member);
  const [tab, setTab] = useState<TabKey>("table");
  const [showBand, setShowBand] = useState(true);
  const { toast } = useUI();
  // task #631 SIP1: the boxes that hold a number outside their range; the results then say which value they still use and are dimmed
  const [bad, setBad] = useState<Partial<Record<BadKey, true>>>({});
  const flag = (k: BadKey) => (b: boolean) => setBad((x) => { if (!!x[k] === b) return x; const y = { ...x }; if (b) y[k] = true; else delete y[k]; return y; });
  const set = <K extends keyof SipState>(k: K, v: SipState[K]) => { setS((x) => ({ ...x, [k]: v })); setBad((x) => { if (!(k in x)) return x; const y = { ...x }; delete y[k as BadKey]; return y; }); };
  const stale = staleText(s, bad, step, more);

  // keep the address in step (so the link shares this exact plan), without adding history entries; only once the visitor changes something (task #683)
  useAddressSync(new URLSearchParams(toQuery(s)).toString(), setSp, 250);

  const inp = useMemo(() => toInput(s), [s]);
  const r = useMemo(() => project(inp), [inp]);
  const band = useMemo<Band>(() => {
    if (!showBand) return null;
    const loRate = Math.max(0, s.annualReturn - 3), hiRate = Math.min(LIMITS.returnMax, s.annualReturn + 3);
    return { lo: project({ ...inp, annualReturn: loRate }).monthly.map((x) => x.value), hi: project({ ...inp, annualReturn: hiRate }).monthly.map((x) => x.value), loRate, hiRate };
  }, [inp, s.annualReturn, showBand]);
  const real = realValue(r.value, s.inflation, r.n);
  const value = useGlide(r.value), invested = useGlide(r.invested), gain = useGlide(r.gain);

  const copyLink = async () => { try { await navigator.clipboard.writeText(location.href); toast("Link copied: it opens the calculator with this exact plan."); } catch { toast("Copy the address from the browser bar."); } };
  const csv = () => {
    const rows = [["FinLit SIP calculator", new Date().toISOString().slice(0, 10)], [], ["Calculator", step ? "Step-up SIP" : "Normal SIP"], ["Monthly SIP", s.monthly], ["Years", s.years + s.months / 12], ["Expected annual return %", s.annualReturn],
      ["Instalments", s.timing === "end" ? "end of each month" : "start of each month"], ["Compounding", s.compounding === "monthly" ? "monthly rate = annual / 12" : "effective annual"],
      ["Step-up", s.stepKind === "none" ? "none" : s.stepKind === "pct" ? `${s.stepValue}% a year` : `Rs ${s.stepValue} a year`], ["One-time amount", s.lumpSum], [],
      ["Year", "Monthly SIP that year", "Put in that year", "Total put in", "Value at year end", "Gained"],
      ...r.years.map((y) => [y.year, Math.round(y.sip), Math.round(y.investedInYear), Math.round(y.invested), Math.round(y.value), Math.round(y.gain)])];
    const blob = new Blob([rows.map((x) => x.map((c) => `"${csvText(String(c)).replace(/"/g, '""')}"`).join(",")).join("\n")], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "finlit-sip-plan.csv"; a.click(); URL.revokeObjectURL(a.href);
  };

  return (
    <div className="sip-page">
      <PageHeader wrap plan="free" title="SIP calculator" art="calculator" links={["/mf-portfolio", "/funds", "/eps-calculator"]} titleAside={<CalcTour id="sip" name="SIP calculator" steps={TOURS.sip} />}
        description="What a monthly investment could grow to, year by year, with goals, delay and tax.">
        {/* task #484: no page tabs here any more (task #439 had SIP | XIRR); the XIRR calculator is off the menus */}
      </PageHeader>

      <div className="wrap sip-wrap">
        <About open={about.open} set={about.set} onExample={() => { lastKind.current = "pct"; setS((x) => ({ ...x, ...SIP_EXAMPLE })); setBad({}); }} />
        <section className="sip-card sip-main" aria-label="Calculator">
          <div className="sip-in">
            <ModeSwitch step={step} onChange={setMode} onRead={() => { about.set(true); document.getElementById("sipAbout")?.scrollIntoView?.({ block: "nearest" }); }} />
            <Field label={step ? "Starting monthly investment" : "Monthly investment"} value={s.monthly} onChange={(v) => set("monthly", v)} onBad={flag("monthly")} min={LIMITS.monthlyMin} max={LIMITS.monthlyMax} prefix="₹" info={step ? "monthlyStep" : "monthly"}
              hint={step ? "The amount in the first year; it rises by the step-up at the start of every new year." : undefined} />
            {step && (
              <div className="sip-opt sip-step">
                <Field label={s.stepKind === "pct" ? "Annual step-up" : "Annual step-up amount"} value={s.stepValue} onChange={(v) => set("stepValue", v)} onBad={flag("stepValue")} min={0} max={s.stepKind === "pct" ? LIMITS.stepPctMax : LIMITS.stepAmountMax} info="step"
                  prefix={s.stepKind === "amount" ? "₹" : undefined} suffix={s.stepKind === "pct" ? "%" : undefined} />
                <Seg label="Step-up by" value={s.stepKind as "pct" | "amount"} onChange={(v) => { lastKind.current = v; set("stepKind", v); }} options={[["pct", "By %"], ["amount", "By ₹"]]} />
              </div>
            )}
            <Field label="Investment period" value={s.years} onChange={(v) => set("years", Math.round(v))} onBad={flag("years")} min={1} max={LIMITS.yearsMax} suffix="years" info="years" />
            <Field label="Expected annual return" value={s.annualReturn} onChange={(v) => set("annualReturn", v)} onBad={flag("annualReturn")} min={LIMITS.returnMin} max={LIMITS.returnMax} suffix="%" digits={2} info="ret"
              hint="Not a promise: markets do not grow by the same amount every year." />
            <FundPicker onPick={(rate, label) => { set("annualReturn", Math.round(rate * 100) / 100); toast(`Using ${label}`); }} />
            <button type="button" className="sip-more" aria-expanded={more} onClick={() => setMore((v) => !v)}>{more ? "Fewer options" : "More options: one-time amount, timing"} <span aria-hidden="true">{more ? "−" : "+"}</span></button>
            {more && (
              <div className="sip-opts" id="sipOpts">
                <Field label="One-time amount at the start" value={s.lumpSum} onChange={(v) => set("lumpSum", v)} onBad={flag("lumpSum")} min={0} max={LIMITS.lumpMax} prefix="₹" info="lump" hint="Optional: money you already have to invest on day one." />
                <div className="sip-opt"><span className="sip-ol">Each instalment is paid</span>
                  <Seg label="Instalment timing" value={s.timing} onChange={(v) => set("timing", v)} options={[["end", "End of month"], ["start", "Start of month"]]} />
                  <p className="sip-hint">The formula sheet uses the end of the month. Paying at the start gives every instalment one more month of growth; many apps use it, which is why their figures run a little higher.</p></div>
                <div className="sip-opt"><span className="sip-ol">Monthly rate</span>
                  <Seg label="Compounding" value={s.compounding} onChange={(v) => set("compounding", v)} options={[["monthly", "Annual ÷ 12"], ["effective", "Effective annual"]]} />
                  <p className="sip-hint">{s.compounding === "monthly" ? `Annual ÷ 12 (the formula sheet): ${s.annualReturn}% a year compounds to ${nf((Math.pow(1 + s.annualReturn / 1200, 12) - 1) * 100, 2)}% over a year.` : `Effective: the monthly rate that compounds to exactly ${s.annualReturn}% over a year (${nf(r.i * 100, 4)}% a month).`}</p></div>
              </div>
            )}
          </div>

          <div className={"sip-mid" + (stale ? " sip-stale" : "")}><Donut invested={r.invested} gain={r.gain} value={r.value} />
            <ul className="sip-legend"><li><i className="inv" />Invested</li><li><i className="gain" />Wealth gained</li></ul></div>

          <div className={"sip-out" + (stale ? " sip-stale" : "")}>
            {stale && <p className="sip-stale-note" role="status" data-testid="sip-stale">{stale}</p>}
            <div className="sip-kv"><span>Invested amount{help("invested", "Invested amount")}</span><b title={rupees(r.invested)} aria-hidden="true">{money(invested)}</b><span className="sr-only">{money(r.invested)}</span></div>
            <div className="sip-kv gain"><span>Wealth gained{help("gain", "Wealth gained")}</span><b title={rupees(r.gain)} aria-hidden="true">{money(gain)}</b><span className="sr-only">{money(r.gain)}</span></div>
            <div className="sip-big"><span>Expected amount{help("value", "Expected amount")}</span><b title={rupees(r.value)} aria-hidden="true">{money(value)}</b><span className="sr-only">{money(r.value)}</span>
              <small>after {duration(r.n)}{s.lumpSum ? `, including ${money(r.lumpValue)} from the one-time amount` : ""}{r.value >= RUPEE_CEILING ? ". More than ₹1,00,000 lakh crore; the year-by-year table has the exact figures" : ""}</small></div>
            <p className="sr-only" role="status" aria-live="polite">Expected amount {money(r.value)} after {duration(r.n)}; invested {money(r.invested)}; wealth gained {money(r.gain)}.</p>
            {s.annualReturn > 30 && <div className="sip-warn" role="note"><b>Worth a second look: allowed, but unusual.</b> {s.annualReturn.toLocaleString("en-IN", { maximumFractionDigits: 2 })}% a year, every year for {duration(r.n)}, is far above what any stock market index has returned over long periods (most have returned about 10% to 15% a year).</div>}
            {step && <StepCompare s={s} r={r} />}
            <p className="sip-basis">A projection at a constant {s.annualReturn.toLocaleString("en-IN", { maximumFractionDigits: 2 })}% a year, not a forecast: {s.compounding === "monthly" ? "annual return ÷ 12 as the monthly rate" : "the effective monthly rate"}, each instalment paid at the {s.timing === "end" ? "end" : "start"} of the month.{" "}
              <button type="button" className="sip-link" aria-controls={more ? "sipOpts" : undefined} aria-expanded={more} onClick={() => setMore(true)}>Change</button></p>
            <div className="sip-real">
              <div><span>In today's money{help("real", "In today's money")}</span><b title={rupees(real)}>{money(real)}</b></div>
              <InflationBox value={s.inflation} onChange={(v) => set("inflation", v)} />
            </div>
            <div className="sip-acts">
              <Link className="btn primary" to="/funds">Find funds to compare</Link>
              <button type="button" className="btn" onClick={copyLink}>Copy link</button>
              <button type="button" className="btn" onClick={csv}>Download CSV</button>
            </div>
          </div>
        </section>

        <section className={"sip-card" + (stale ? " sip-stale" : "")} aria-labelledby="sipGrowth">
          <div className="sip-ch">
            <div><h2 id="sipGrowth">How it grows</h2><p>{touchWords("Hover or use the arrow keys to read any year.")} Dots mark round amounts.</p></div>
            <label className="sip-tog"><input type="checkbox" checked={showBand} onChange={(e) => setShowBand(e.target.checked)} /><span />Range if returns are 3 points lower or higher</label>
          </div>
          <GrowthChart s={s} band={band} />
          <ul className="sip-keys">
            <li><i className="v" />Value</li><li><i className="i" />Money put in</li>
            {/* task #732 (QA Q29): a band cut at the 0% or 50% limit says so */}
            {band && <li><i className="b" />{band.loRate}%{s.annualReturn - 3 < LIMITS.returnMin ? " (the minimum)" : ""} to {band.hiRate}%{s.annualReturn + 3 > LIMITS.returnMax ? " (the maximum)" : ""} a year: {band.lo[band.lo.length - 1] >= RUPEE_CEILING ? "both ends above ₹1,00,000 L Cr" : `${short(band.lo[band.lo.length - 1])} to ${short(band.hi[band.hi.length - 1])}`}</li>}
          </ul>
        </section>

        <section className={"sip-card" + (stale ? " sip-stale" : "")}>
          <div className="sip-tabs" role="tablist" aria-label="More about this plan">
            {TABS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}
          </div>
          <div role="tabpanel" className="sip-pane">
            {tab === "table" && <YearTable s={s} />}
            {tab === "goal" && <GoalPlanner s={s} />}
            {tab === "wait" && <Waiting s={s} />}
            {tab === "tax" && <TaxPane s={s} />}
          </div>
        </section>

        <Disclaimer />
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- tabs
function YearTable({ s }: { s: SipState }) {
  const r = useMemo(() => project(toInput(s)), [s]);
  const step = s.stepKind !== "none";
  return (
    <div className="sip-tw" role="region" aria-label="Year-by-year table" tabIndex={0}>{/* task #671: a keyboard can scroll it (narrow screens) */}
      <table className="sip-t">
        <thead><tr><th>Year</th>{step && <th>Monthly SIP</th>}<th>Put in that year</th><th>Total put in</th><th>Value at year end</th><th>Gained</th><th className="bar">Gained share</th></tr></thead>
        <tbody>{r.years.map((y) => {
          const share = y.value > 0 ? (y.gain / y.value) * 100 : 0;
          return (
            <tr key={y.year}>
              <td>{Number.isInteger(y.year) ? y.year : duration(Math.round(y.year * 12))}</td>{step && <td>{rupees(y.sip)}</td>}<td>{rupees(y.investedInYear)}</td><td>{rupees(y.invested)}</td>
              <td><b>{rupees(y.value)}</b></td><td className="g">{rupees(y.gain)}</td>
              <td className="bar"><span><i style={{ width: `${Math.max(0, share)}%` }} /></span><em>{nf(share, 0)}%</em></td>
            </tr>
          );
        })}</tbody>
      </table>
    </div>
  );
}

function GoalPlanner({ s }: { s: SipState }) {
  const [goal, setGoal] = useState(10_000_000);
  const [badGoal, setBadGoal] = useState(false);   // task #631 SIP1: the goal box holds a number outside its range
  const [today, setToday] = useState(true);
  const months = s.years * 12 + s.months;
  const target = today ? goal * Math.pow(1 + s.inflation / 100, months / 12) : goal;
  const base = { years: s.years, months: s.months, annualReturn: s.annualReturn, timing: s.timing, compounding: s.compounding, lumpSum: s.lumpSum, stepUp: { kind: s.stepKind, value: s.stepValue } };
  const need = requiredMonthly(target, base);
  const when = monthsToTarget(target, { monthly: s.monthly, annualReturn: s.annualReturn, timing: s.timing, compounding: s.compounding, lumpSum: s.lumpSum, stepUp: { kind: s.stepKind, value: s.stepValue } });
  const presets = [2_500_000, 5_000_000, 10_000_000, 50_000_000];
  return (
    <div className="sip-goal">
      <div className="sip-goal-in">
        <Field label="Your goal" value={goal} onChange={setGoal} onBad={setBadGoal} min={LIMITS.goalMin} max={LIMITS.goalMax} prefix="₹" />
        <div className="sip-chips">{presets.map((p) => <button key={p} type="button" className={goal === p ? "on" : ""} onClick={() => { setGoal(p); setBadGoal(false); }}>{rupeeTicks([p])[0]}</button>)}</div>
        <label className="sip-tog"><input type="checkbox" checked={today} onChange={(e) => setToday(e.target.checked)} /><span />The goal is in today's money (grow it by {s.inflation}% inflation a year)</label>
      </div>
      <div className={"sip-goal-out" + (badGoal ? " sip-stale" : "")}>
        {badGoal && <p className="sip-stale-note" role="status">Still worked out for a goal of {rupees(goal)}: the box holds a number outside its range.</p>}
        <div className="sip-gc"><span>To reach {short(target)}{today ? ` (${short(goal)} today)` : ""} in {duration(months)}</span>
          <b>{need == null ? "—" : `${rupees(need)} a month`}</b>
          <small>{need === 0 ? "The one-time amount alone gets there." : s.stepKind !== "none" ? `in the first year, then raised ${s.stepKind === "pct" ? `${s.stepValue}%` : rupees(s.stepValue)} every year` : `at ${s.annualReturn}% a year`}</small></div>
        <div className="sip-gc"><span>With your {rupees(s.monthly)} a month</span>
          <b>{when == null ? "Not within 50 years" : duration(when)}</b>
          <small>{when == null ? "Raise the SIP, the return or add a step-up." : `to reach ${short(target)}${months && when > months ? `, ${duration(when - months)} longer than your plan` : ""}`}</small></div>
      </div>
    </div>
  );
}

function Waiting({ s }: { s: SipState }) {
  const inp = toInput(s);
  const full = project(inp);
  const rows = [1, 3, 5, 10].filter((d) => d * 12 < full.n).map((d) => ({ d, ...delayCost(inp, d) }));
  if (!rows.length) return <p className="sip-note">Make the plan longer than a year to see what starting later costs.</p>;
  const max = full.value;
  return (
    <div className="sip-wait">
      <p className="sip-note">The same SIP, started later but stopping on the same date. Waiting costs far more than the instalments skipped, because the earliest money compounds the longest.</p>
      <div className="sip-wbars">
        <div className="sip-wrow now"><span>Start now</span><i><em style={{ width: "100%" }} /></i><b>{rupees(full.value)}</b></div>
        {rows.map((x) => (
          <div key={x.d} className="sip-wrow"><span>Wait {x.d} year{x.d === 1 ? "" : "s"}</span><i><em style={{ width: `${(x.value / max) * 100}%` }} /></i>
            <b>{rupees(x.value)}<small>{rupees(x.lost)} less, though only {rupees(x.investedLess)} less was put in</small></b></div>
        ))}
      </div>
    </div>
  );
}

/** Task #732 (QA Q31): the four tax boxes are labelled (LTCG rate %, LTCG exemption ₹ a year, STCG rate %, Cess %), limited to 0–50% and ₹0–₹10 lakh,
 *  and a value outside the limits is said under the box while the last valid one is used, the main fields' pattern. */
function TaxBox({ k, value, onChange }: { k: keyof TaxRules; value: number; onChange: (v: number) => void }) {
  const id = useId(), lim = TAX_LIMITS[k];
  const [text, setText] = useState(String(value));
  const [seen, setSeen] = useState(value);
  if (seen !== value) { setSeen(value); setText(String(value)); }
  const fmt = (x: number) => (lim.unit === "₹" ? rupees(x) : `${x}%`);
  const v = Number(text.replace(/[,\s₹%]/g, ""));
  const bad = text.trim() === "" || !/^\d*\.?\d*$/.test(text.replace(/[,\s₹%]/g, "")) || !Number.isFinite(v) || v < lim.min || v > lim.max;
  return (
    <div className={"sip-rule-f" + (bad ? " bad" : "")}>
      <label htmlFor={id}>{lim.label} ({lim.unit === "₹" ? "₹ a year" : "%"})</label>
      <input id={id} inputMode="decimal" value={text} aria-invalid={bad || undefined} aria-describedby={bad ? id + "e" : undefined}
        onChange={(e) => { const t = e.target.value; setText(t); const x = Number(t.replace(/[,\s₹%]/g, "")); if (t.trim() !== "" && /^\d*\.?\d*$/.test(t.replace(/[,\s₹%]/g, "")) && x >= lim.min && x <= lim.max) { setSeen(x); onChange(x); } }} />
      {bad && <p className="sip-err" id={id + "e"} role="alert">Enter {fmt(lim.min)} to {fmt(lim.max)}; {fmt(value)} is used until then.</p>}
    </div>
  );
}

function TaxPane({ s }: { s: SipState }) {
  const [rules, setRules] = useState<TaxRules>(EQUITY_TAX_2024);
  const t = equityTax(toInput(s), rules);
  const r = project(toInput(s));
  const setR = (k: keyof TaxRules) => (v: number) => setRules((x) => ({ ...x, [k]: v }));
  return (
    <div className="sip-tax">
      <div className="sip-tax-out">
        <div className="sip-gc"><span>Value before tax</span><b>{rupees(r.value)}</b></div>
        <div className="sip-gc"><span>Estimated tax if all of it is sold at the end</span><b className="neg">{rupees(t.tax)}</b><small>long-term gain {rupees(t.longGain)}, short-term gain {rupees(t.shortGain)}</small></div>
        <div className="sip-gc hi"><span>After tax</span><b>{rupees(t.afterTax)}</b><small>{nf(r.value ? (t.tax / r.value) * 100 : 0, 1)}% of the value goes in tax</small></div>
      </div>
      <details className="sip-rules">
        <summary>Tax rules used (equity funds, from 23 July 2024; still current for FY 2026-27) · Change them</summary>
        <div className="sip-rule-in">
          {(["ltcgPct", "exemption", "stcgPct", "cessPct"] as const).map((k) => <TaxBox key={k} k={k} value={rules[k]} onChange={setR(k)} />)}
          <button type="button" className="btn" onClick={() => setRules({ ...EQUITY_TAX_2024 })}>Reset</button>
        </div>
        <p className="sip-hint">Long-term 12.5% on gains above ₹1.25 lakh a year and short-term 20%, plus 4% cess: the rules since 23 July 2024, unchanged in Budget 2026 and still current for FY 2026-27. Each instalment is its own purchase: held more than 12 months it is long-term, otherwise short-term. Assumes everything is sold in one financial year, no other gains that year, and no surcharge. Debt funds are taxed at your slab rate and are not modelled. Tax rules change; check the current rules or ask a tax adviser.</p>
      </details>
    </div>
  );
}

/** Task #732 (QA Q30): the "in today's money" inflation box follows the main fields' pattern: a value outside 0% to 30%, empty or not a number is said
 *  under the box with a red border, and the last valid rate is used (and named) until then; nothing is clamped or kept silently. */
function InflationBox({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  const id = useId();
  const [text, setText] = useState(String(value));
  const [seen, setSeen] = useState(value);
  if (seen !== value) { setSeen(value); setText(String(value)); }
  const t = text.replace(/[\s%]/g, "").replace(/^[−–]/, "-"), v = /^-?\d*\.?\d+$|^-?\d+\.?$/.test(t) ? Number(t) : NaN;
  const bad = !(v >= 0 && v <= LIMITS.inflationMax);
  return (
    <div className={"sip-inf" + (bad ? " bad" : "")}>
      <label htmlFor={id}>at <input id={id} inputMode="decimal" value={text} aria-invalid={bad || undefined} aria-describedby={bad ? id + "e" : undefined}
        aria-label={`Inflation a year in per cent, 0 to ${LIMITS.inflationMax}`}
        onChange={(e) => { const x = e.target.value; setText(x); const y = x.replace(/[\s%]/g, ""); const n = /^\d*\.?\d+$|^\d+\.?$/.test(y) ? Number(y) : NaN; if (n >= 0 && n <= LIMITS.inflationMax) { setSeen(n); onChange(n); } }} />% inflation a year</label>
      {bad && <p className="sip-err" id={id + "e"} role="alert">Enter 0% to {LIMITS.inflationMax}%; {value.toLocaleString("en-IN", { maximumFractionDigits: 2 })}% is used until then.</p>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- a real fund's return
function FundPicker({ onPick }: { onPick: (rate: number, label: string) => void }) {
  const [q, setQ] = useState(""), [open, setOpen] = useState(false);
  const [dq, setDq] = useState("");
  useEffect(() => { const t = window.setTimeout(() => setDq(q.trim()), 220); return () => window.clearTimeout(t); }, [q]);
  const res = useQuery<FundList>({ queryKey: ["sip", "mf", dq], queryFn: () => mfGet(`/api/mf?q=${encodeURIComponent(dq)}&size=8&plan=Direct`), enabled: dq.length >= 3, staleTime: 300_000, placeholderData: keepPreviousData, retry: 0 });
  const items = (res.data?.items || []).filter((f: FundRow) => f.r5y != null || f.r1y != null).slice(0, 6);
  if (!open) return <button type="button" className="sip-link" onClick={() => setOpen(true)}>Use a real fund's past return instead</button>;
  return (
    <div className="sip-fund">
      <input className="sip-fund-q" placeholder="Fund name, e.g. flexi cap, Nifty 50 index" value={q} autoFocus onChange={(e) => setQ(e.target.value)} aria-label="Search for a fund" />
      {dq.length >= 3 && (
        <ul>
          {res.isFetching && !items.length && <li className="muted">Searching…</li>}
          {!res.isFetching && !items.length && <li className="muted">No fund with a 1- or 5-year return matches.</li>}
          {items.map((f) => {
            const rate = f.r5y ?? f.r1y!, basis = f.r5y != null ? "5 years, per year" : "1 year";
            return (
              <li key={f.code}><button type="button" onClick={() => { onPick(Math.max(0, Math.min(LIMITS.returnMax, rate)), `${f.name.replace(/\s*-\s*Direct.*$/i, "")}: ${nf(rate, 2)}% over ${basis}`); setOpen(false); setQ(""); }}>
                <span>{f.name.replace(/\s*-\s*Direct.*$/i, "")}<small>{f.amc.replace(/ Mutual Fund$/i, "")}{f.retDate ? ` · To ${dateIN(f.retDate, { day: "numeric", month: "short", year: "numeric" })}` : ""}</small></span>
                <b>{nf(rate, 2)}%<small>{basis}</small></b>
              </button></li>
            );
          })}
        </ul>
      )}
      <p className="sip-hint">Direct plan returns from AMFI's NAV history. A past return is a reference point, not a forecast.{" "}<button type="button" className="sip-link" onClick={() => setOpen(false)}>Close</button></p>
    </div>
  );
}
