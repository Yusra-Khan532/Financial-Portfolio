// Scenario planner on /outlook/:symbol (forecasting v2, part 5): Lower, Middle and Higher cases built from the company's own latest P&L.
// Each case has four drivers (revenue growth, operating margin, finance costs change, tax rate) the reader can move; the charts and the
// year tables follow. The arithmetic is in lib/scenario.ts. Describes "if these assumptions held", never a prediction or advice.
import { useMemo, useState } from "react";
import { useSection, type Financials } from "../lib/api";
import type { Basis } from "../lib/basis";
import { MINUS, nf } from "../lib/format";
import { fmtCr } from "../lib/outlookChart";
import { CASES, clampDriver, edited, limitsFor, presets, projectCase, reconcileText, scenarioStart, type CaseKey, type DriverKey, type Drivers, type Start, type YearOut } from "../lib/scenario";
import { ScenarioChart, type CaseLine } from "../charts/ScenarioChart";
import { Info } from "./Info";

/** Case colours: chart tokens, the same in both charts and in each case's heading. */
export const CASE_COLOR: Record<CaseKey, string> = { lower: "var(--c4)", middle: "var(--c3)", higher: "var(--c5)" };
export const SCENARIO_NOTE = "If these assumptions held. Not a prediction or advice.";
const HISTORY_YEARS = 8;

const pct = (v: number, d = 1) => `${v < 0 ? MINUS : v > 0 ? "+" : ""}${nf(Math.abs(v), d)}%`;
const plain = (v: number, d = 1) => `${v < 0 ? MINUS : ""}${nf(Math.abs(v), d)}%`;
const crNum = (v: number) => `${v < 0 ? MINUS : ""}${nf(Math.abs(v), 0)}`;

const DRIVERS: { k: DriverKey; label: string; unit: string; help: string }[] = [
  { k: "growthPct", label: "Revenue growth", unit: "% a year", help: "Each year's revenue is the year before × (1 + this rate). It starts at the company's 3-year compound growth (or its 1-year change when 3 years are not stored), kept within −50% to +50%." },
  { k: "marginPct", label: "Operating margin", unit: "% of revenue", help: "Operating profit (before interest, depreciation and other income, the EBITDA) as a share of revenue. It starts at the latest reported year's margin." },
  { k: "financeChangePct", label: "Finance costs", unit: "change % a year", help: "Interest the company pays, in ₹ crore, changed by this percent each year from the latest reported amount. The Middle case holds it at that amount (0%)." },
  { k: "taxPct", label: "Tax rate", unit: "% of profit before tax", help: "Tax as a share of profit before tax. It starts at the latest year's rate, kept within 0% to 35% (25% when that year had a loss before tax). A year with a loss before tax is shown with no tax." },
];

function companyLine(k: DriverKey, s: Start): string {
  switch (k) {
    case "growthPct": return s.growth.span ? `Company: ${pct(s.drivers.growthPct)} a year (${s.growth.span === 3 ? "3-year compound" : "1-year"}, ${s.growth.from} to ${s.growth.to})${s.growth.capped ? `, limited from ${pct(s.growth.rawPct as number)}` : ""}` : "Company: not worked out; starts at 0%";
    case "marginPct": return `Company: ${plain(s.drivers.marginPct)} in ${s.latest}`;
    case "financeChangePct": return `Company: ${fmtCr(s.base.financeCosts)} in ${s.latest}${s.financeChangeLastPct != null ? `, ${pct(s.financeChangeLastPct)} on the year before` : ""}`;
    case "taxPct": return s.base.pbt > 0 && s.base.tax != null ? `Company: ${plain(s.drivers.taxPct)} in ${s.latest}` : `Company: no rate measurable in ${s.latest}; ${plain(s.drivers.taxPct, 0)} used`;
  }
}

/** A number box that lets the reader type freely and settles on leaving it. */
function NumBox({ id, value, min, max, step, label, onChange }: { id: string; value: number; min: number; max: number; step: number; label: string; onChange: (v: number) => void }) {
  const shown = value.toFixed(1);
  const [text, setText] = useState(shown);
  const [focus, setFocus] = useState(false);   // while typing, the box shows what was typed; otherwise the settled value
  const parse = (t: string) => { const c = t.replace(MINUS, "-").replace(/[%\s,]/g, ""); return /^[+-]?(\d+\.?\d*|\.\d+)$/.test(c) ? Number(c) : null; };
  return (
    <span className="ol-sc-num">
      <input id={id} type="text" inputMode="decimal" autoComplete="off" value={focus ? text : shown} aria-label={label} data-min={min} data-max={max} data-step={step}
        onChange={(e) => { setText(e.target.value); const v = parse(e.target.value); if (v != null) onChange(Math.min(max, Math.max(min, v))); }}
        onFocus={() => { setText(shown); setFocus(true); }} onBlur={() => setFocus(false)} onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
      <span aria-hidden="true">%</span>
    </span>
  );
}

function CaseTable({ s, rows, label }: { s: Start; rows: YearOut[]; label: string }) {
  return (
    <div className="ol-ctable ol-sc-yy"><table>
      <caption className="sr-only">{label}: revenue and net profit by financial year, ₹ crore</caption>
      <thead><tr><th scope="col">Year</th><th scope="col" className="num">Revenue</th><th scope="col" className="num">Net profit</th></tr></thead>
      <tbody>
        <tr className="is-rep"><th scope="row">{s.latest}<small>Reported</small></th><td className="num mono">{crNum(s.base.revenue)}</td><td className="num mono">{crNum(s.base.netProfit)}</td></tr>
        {rows.map((y) => <tr key={y.period} className="is-est"><th scope="row">{y.period}</th><td className="num mono">{crNum(y.revenue)}</td><td className="num mono">{crNum(y.netProfit)}</td></tr>)}
      </tbody>
    </table></div>
  );
}

function EveryLine({ s, rows, label }: { s: Start; rows: YearOut[]; label: string }) {
  const b = s.base, scaled = s.reconcile != null;
  const lines: [string, number, (y: YearOut) => number][] = [
    ["Revenue", b.revenue, (y) => y.revenue], ["Operating profit", b.operatingProfit, (y) => y.operatingProfit], ["Other income", b.otherIncome, (y) => y.otherIncome],
    ["Finance costs", b.financeCosts, (y) => y.financeCosts], ["Depreciation", b.depreciation, (y) => y.depreciation], ["Profit before tax", b.pbt, (y) => y.pbt],
    ["Tax", b.tax ?? NaN, (y) => y.tax], [scaled ? "Net profit (scaled)" : "Net profit", b.netProfit, (y) => y.netProfit],
  ];
  return (
    <details className="ol-sc-every"><summary>Every line of the {label.toLowerCase()}</summary>
      <div className="ol-ctable ol-sc-wide"><table>
        <caption className="sr-only">{label}: every line of the profit and loss, ₹ crore</caption>
        <thead><tr><th scope="col">₹ crore</th><th scope="col" className="num">{s.latest}</th>{rows.map((y) => <th key={y.period} scope="col" className="num">{y.period}</th>)}</tr></thead>
        <tbody>{lines.map(([name, base, f]) => <tr key={name}><th scope="row">{name}</th><td className="num mono">{Number.isFinite(base) ? crNum(base) : "—"}</td>{rows.map((y) => <td key={y.period} className="num mono">{crNum(f(y))}</td>)}</tr>)}</tbody>
      </table></div>
      <p className="faint ol-sc-small">{s.latest} is as reported{b.exceptional ? `, including exceptional items of ${fmtCr(b.exceptional)}` : ""}. Later years carry no exceptional items.</p>
    </details>
  );
}

/** The planner for one company's starting point. Pure view: the data comes in, nothing is fetched here (so it can be tested on its own). */
export function ScenarioView({ s }: { s: Start }) {
  const start = useMemo(() => presets(s.drivers), [s]);
  const [cases, setCases] = useState<Record<CaseKey, Drivers>>(start);   // the parent keys this view by company and year, so a new company starts afresh
  const out = useMemo(() => Object.fromEntries(CASES.map((c) => [c.key, projectCase(s, cases[c.key])])) as Record<CaseKey, YearOut[]>, [s, cases]);
  const moved = CASES.some((c) => edited(cases[c.key], start[c.key]));
  const set = (c: CaseKey, k: DriverKey, v: number) => setCases((all) => ({ ...all, [c]: { ...all[c], [k]: clampDriver(k, v, s.drivers) } }));
  const hist = s.history.slice(-HISTORY_YEARS);
  const lines = (f: (y: YearOut) => number): CaseLine[] => CASES.map((c) => ({ key: c.key, label: c.label, color: CASE_COLOR[c.key], values: out[c.key].map(f) }));

  return (
    <>
      <p className="ol-note ol-sc-if" role="note">{SCENARIO_NOTE}</p>
      {s.reconcile && <p className="ol-sc-msg" role="note">{reconcileText(s.reconcile)}</p>}

      <div className="ol-sc-charts">
        <ScenarioChart id="ol-sc-rev" title="Revenue" color="var(--c1)" history={hist.map((h) => ({ period: h.period, value: h.revenue }))} future={s.future} cases={lines((y) => y.revenue)} />
        <ScenarioChart id="ol-sc-np" title="Net profit" color="var(--c2)" history={hist.map((h) => ({ period: h.period, value: h.netProfit }))} future={s.future} cases={lines((y) => y.netProfit)} />
      </div>

      <div className="ol-sc-cases">
        {CASES.map((c) => {
          const d = cases[c.key], isEdited = edited(d, start[c.key]);
          return (
            <section key={c.key} className={"ol-sc-case ol-sc-" + c.key} aria-labelledby={`ol-sc-${c.key}-h`}>
              <h3 id={`ol-sc-${c.key}-h`} className="ol-sc-caseh"><i className="ol-sc-sw" style={{ borderTopColor: CASE_COLOR[c.key] }} aria-hidden="true" />{c.label}{isEdited && <span className="ol-badge is-usp">Edited</span>}</h3>
              <p className="faint ol-sc-small">{c.key === "middle" ? `The company's own ${s.latest} figures` : c.text}</p>
              <fieldset className="ol-sc-drivers"><legend className="sr-only">{c.label} drivers</legend>
                {DRIVERS.map((r) => {
                  const id = `ol-sc-${c.key}-${r.k}`, l = limitsFor(r.k, s.drivers);
                  return (
                    <div className="ol-sc-drv" key={r.k}>
                      <span className="ol-sc-drv-l"><label htmlFor={id}>{r.label}</label><span className="faint">{r.unit}</span><Info g={{ key: `${id}-i`, label: r.label, what: r.help }} /></span>
                      <span className="ol-sc-drv-in">
                        <input type="range" min={l.min} max={l.max} step={l.step} value={d[r.k]} aria-label={`${c.label}: ${r.label}, ${r.unit}`} aria-valuetext={`${plain(d[r.k])}`} onChange={(e) => set(c.key, r.k, Number(e.target.value))} />
                        <NumBox id={id} value={d[r.k]} min={l.min} max={l.max} step={l.step} label={`${c.label}: ${r.label}, ${r.unit}`} onChange={(v) => set(c.key, r.k, v)} />
                      </span>
                      <small className="faint ol-sc-co">{companyLine(r.k, s)}</small>
                    </div>);
                })}
              </fieldset>
              <CaseTable s={s} rows={out[c.key]} label={c.label} />
              <EveryLine s={s} rows={out[c.key]} label={c.label} />
            </section>);
        })}
      </div>

      <div className="ol-sc-foot">
        <button type="button" className="btn ghost ol-reset" onClick={() => setCases(start)} disabled={!moved}>Reset to the company's figures</button>
        <ul className="ol-sc-held" aria-label="Held at the company's figures in every case">
          <li>Other income: {plain(s.otherIncomePct)} of revenue, as in {s.latest}.</li>
          <li>Depreciation: {plain(s.depreciationPct)} of revenue, as in {s.latest}.</li>
          <li>Minority shareholders: {plain(s.minorityPct)} of profit after tax, as in {s.latest}.</li>
          <li>No exceptional items are assumed in future years{s.base.exceptional ? ` (${s.latest} had ${fmtCr(s.base.exceptional)})` : ""}.</li>
          <li>Starting growth: {s.growth.text}{s.growth.span ? "." : ""}</li>
          {s.taxNote && <li>{s.taxNote}</li>}
          {s.notes.map((n) => <li key={n}>{n}</li>)}
        </ul>
      </div>
      <p className="ol-disc ol-sc-disc">{SCENARIO_NOTE} The cases are arithmetic on the company's reported figures and the drivers set here. Information only, not investment advice.</p>
    </>
  );
}

const HOW = "Revenue grows by a yearly rate; operating profit is a share of revenue; other income and depreciation keep their latest share of revenue; finance costs change by a set percent a year; tax is a share of profit before tax; net profit is what is left for the company's shareholders. Middle starts at the company's own figures; Lower takes 5 points off growth, 2 points off the margin and adds 10% a year to finance costs; Higher adds 5 points to growth and 1 point to the margin and takes 5% a year off finance costs.";

/** The card: fetches the company's yearly P&L (the same basis as the estimate above it) and shows the planner or the reason it cannot. */
export function ScenarioPlanner({ sym, isLender, name, statement }: { sym: string; isLender: boolean; name: string | null; statement: string }) {
  const basis: Basis = statement === "standalone" ? "standalone" : "consolidated";
  const q = useSection<Financials>(sym, "financials", true, basis);
  const pl = q.data?.meta?.symbol?.toUpperCase() === sym.toUpperCase() ? q.data.yearly?.pl : undefined;
  const s = useMemo(() => (pl ? scenarioStart(pl, { lender: isLender, name }) : isLender ? scenarioStart(undefined, { lender: true }) : null), [pl, isLender, name]);
  return (
    <section className="card ol-sc" aria-labelledby="ol-sc-h">
      <h2 id="ol-sc-h">Scenario planner <span className="ol-badge">Lower · Middle · Higher</span> <Info g={{ key: "ol-sc-how", label: "Scenario planner", what: HOW }} /></h2>
      <p className="muted ol-sc-intro">Three cases built from {name ?? sym}'s own {s?.available ? s.latest : "latest"} profit and loss. Move any driver in any case and the charts and tables follow.</p>
      {s ? (s.available ? <ScenarioView key={`${sym}-${basis}-${s.latest}`} s={s} /> : <p className="ol-empty" role="note"><b>No scenarios for this company.</b> {s.reason}</p>)
        : q.error ? <p className="ol-empty" role="note"><b>No scenarios shown.</b> {q.error.status === 404 ? "This company's yearly results are not stored yet." : "The yearly results could not be loaded just now; reload the page to try again."}</p>
        : <div className="ol-skel" aria-busy="true" aria-label="Loading the scenario planner"><div className="sk-lines"><i /><i /><i /></div></div>}
    </section>
  );
}
