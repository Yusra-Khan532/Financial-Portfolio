// Profit and revenue forecasting (Gold): estimates of revenue and net profit for the next 1, 3 or 5 financial years from the company's own history and its
// sector's, by a weighted growth rate (the team's methodology, docs/outlook/METHOD.md). "Our model", or "Build your own growth model": the user's own growth rate for
// each input (task #146), combined by the model's weights. All arithmetic is on the server; what stays here is the rate-box logic (lib/outlook.ts) and the chart
// series (lib/outlookChart.ts), both tested. Information only, not advice.
import { PageHeader } from "../components/PageHeader";
import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useParams, useSearchParams } from "react-router";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { Icon } from "../lib/icons";
import { useUI } from "../lib/ui";
import { useDocTitle } from "../lib/title";
import { nf } from "../lib/format";
import { DEFAULT_WEIGHTS, HORIZONS, KIND_LABEL, PARAM_LABELS, VALUE_MAX, VALUE_MIN, VALUE_STEP, changedValues, clampValue, companyValues, parseRate, signedPct, useOutlook, WEIGHTS_TESTED, type Horizon, type Kind, type Outlook, type Values } from "../lib/outlook";
import { fmtCr } from "../lib/outlookChart";
import { OutlookChart, buildSeries } from "../charts/OutlookChart";
import { Gate } from "../components/Gate";
import { OutlookPicker } from "../components/OutlookPicker";
import { pushRecent, takeaways } from "../lib/outlookPick";
import { Info } from "../components/Info";
import "../styles/outlook.css";
import "../styles/scenario.css";
import { capFirst } from "../lib/dots";
import { useFeature } from "../lib/features";
import { AssumePanel } from "../p1/assume/AssumePanel";
import { outlookRows } from "../p1/assume/rows";
import { ScenarioPlanner } from "../components/ScenarioPlanner";
import { StatChartCard, StatDetails, STAT_LABEL } from "../components/StatForecast";
import { useForecast, type Freq } from "../lib/forecast2";
import "../styles/forecast2.css";

const TABS: { kind: Kind; label: string }[] = [{ kind: "profit", label: "Profit" }, { kind: "revenue", label: "Revenue" }];
const NOTE = "Estimates from the company's own history and its sector, not a prediction or advice. The weights are the team's starting values; how close they came on past results is under How these estimates are made.";
const GATE_POINTS = ["Revenue and net profit estimates for the next 1, 3 or 5 years, drawn after the reported years", "Every input, its weight and its contribution shown, with the reason for any blank", "Use our model, or set your own expected growth rate for each input", "Statistical models tested on past results, each estimate with a range, yearly or quarterly"];

// ---------------------------------------------------------------------------------------------------------- /outlook (search)
export function OutlookIndexPage() {
  useDocTitle("Profit and revenue forecasting", "Revenue and net profit estimates for a listed company over the next 1, 3 or 5 years, from its own reported history and its sector's.");
  return (
    <>
      <PageHeader wrap plan="gold" title="Profit and revenue forecasting" art="chart" links={["/research", "/compare", "/dcf-calculator"]}
        description="Revenue and profit by year, with a 1-, 3- or 5-year estimate from past growth; not a prediction." />
      <div className="wrap ol"><OutlookPicker intro /></div>
    </>
  );
}

// ---------------------------------------------------------------------------------------------------------- pieces
const MINE = "Your assumptions";

/** One rate box per input (task #166, was a slider capped at +/-50%): the growth rate (percent a year) the user expects for it, typed in, set on its own
 *  (task #146). It starts at the company's own figure, which stays in view, with how much FinLit's weights count the input for the horizon. */
function RateBox({ id, value, set, mine, label, onCommit }: { id: string; value: number; set: boolean; mine: boolean; label: string; onCommit: (v: number) => void }) {
  const shown = set ? value.toFixed(1) : "";
  const [text, setText] = useState(shown);
  const [bad, setBad] = useState(false);
  const typing = useRef(false);   // while the box has focus, what the user types stays as typed (it is tidied to one decimal when they leave)
  useEffect(() => { setText((t) => (typing.current && set && parseRate(t) === value ? t : shown)); setBad(false); }, [shown]);   // a change from outside (Reset) always shows
  const commit = (t: string) => { if (!t.trim()) { setText(shown); setBad(false); return; } const v = parseRate(t); if (v == null) { setBad(true); return; } setBad(false); if (!set || v !== value) onCommit(v); };
  return (
    <span className={"ol-rate" + (mine ? " is-mine" : "") + (bad ? " is-bad" : "")}>
      <input id={id} type="text" inputMode="decimal" autoComplete="off" value={text} placeholder="—" aria-invalid={bad || undefined} aria-describedby={bad ? id + "-err" : undefined}
        onChange={(e) => { setText(e.target.value); const v = parseRate(e.target.value); setBad(e.target.value.trim() !== "" && v == null); if (v != null && (!set || v !== value)) onCommit(v); }}
        onFocus={() => { typing.current = true; }} onBlur={(e) => { typing.current = false; commit(e.target.value); const v = parseRate(e.target.value); if (v != null) setText(v.toFixed(1)); }} onKeyDown={(e) => { if (e.key === "Enter") commit((e.target as HTMLInputElement).value); }} aria-label={`${label}, percent a year`} />
      <span aria-hidden="true">%</span>
      {bad && <small id={id + "-err"} className="ol-rate-err" role="alert">A rate from {VALUE_MIN}% to +{VALUE_MAX}% a year</small>}
    </span>);
}

/** Short (i) text for one assumption: whose figure it is, over what period, and how it feeds the estimate (task #395). */
function inputHelp(kind: Kind, key: string, label: string, weight: number, hzLabel: string) {
  const who = key.startsWith("sec_") ? "the median of the company's sector (its industry when it has enough peers)" : "the company's own reported figures";
  const span = key.endsWith("1y") ? "over the last financial year" : key.endsWith("3y") ? "a year, compounded over the last 3 financial years" : key.endsWith("5y") ? "a year, compounded over the last 5 financial years" : "the yearly change in the net profit margin";
  return { key: `ol-${kind}-${key}`, label, what: `${label}: from ${who}, ${span}. Your rate replaces it; FinLit's ${hzLabel.toLowerCase()} weights count it ${weight}% of the combined yearly rate.` };
}

/** One group of rate boxes (Revenue or Profit) with its combined yearly rate as a calculated, not editable, result. Task #146 / #166 behaviour is kept: each box is that
 *  input's own expected growth rate (percent a year, −99% to +999%), set on its own, starting at the company's figure; only changed rates are sent. */
function AssumptionGroup({ kind, letter, horizon, names, base, mine, rate, rows, loading, onChange, onReset }: { kind: Kind; letter: string; horizon: Horizon; names: Record<string, string>; base: Values; mine: Values;
  rate: number | null; rows: Outlook["rate"]["rows"]; loading: boolean; onChange: (l: string, v: number) => void; onReset: () => void }) {
  const keys = Object.keys(PARAM_LABELS[kind]);
  const moved = Object.keys(changedValues(base, mine)).length;
  const hz = HORIZONS.find((h) => h.key === horizon)!;
  const [ask, setAsk] = useState(false);   // "Ask for confirmation only if resetting would discard significant user-entered work": three or more changed rates
  useEffect(() => { if (!moved) setAsk(false); }, [moved]);
  const reset = () => { if (moved >= 3 && !ask) { setAsk(true); return; } setAsk(false); onReset(); };
  const gid = `ol-as-${kind}`;
  return (
    <div className={"ol-asg ol-asg-" + kind} role="group" aria-labelledby={gid}>
      <h3 id={gid} className="ol-asg-h"><span className="ol-asg-k" aria-hidden="true">{letter}</span>{KIND_LABEL[kind]} assumptions</h3>
      <fieldset className="ol-sliders ol-rates" disabled={loading}><legend className="sr-only">Expected growth rate of each {KIND_LABEL[kind].toLowerCase()} input, in percent a year</legend>
        {keys.map((l) => {
          const has = base[l] != null, set = has || mine[l] != null, v = mine[l] ?? (has ? clampValue(base[l]) : 0), who = l.startsWith("sec_") ? "Sector" : "Company";
          const ref = loading ? "Loading the company's figure" : has ? `${who} figure ${signedPct(base[l], 1)}` : `No ${who.toLowerCase()} figure; ${mine[l] != null ? "your rate is used" : "type a rate to use your own"}`;
          const name = names[l] ?? PARAM_LABELS[kind][l] ?? l;
          const w = DEFAULT_WEIGHTS[kind][horizon][l];
          return (
            <div className="ol-sl" key={l}>
              <span className="ol-sl-l"><label htmlFor={`ol-${kind}-${l}`}>{name}</label><Info g={inputHelp(kind, l, name, w, hz.label)} /><small className="faint ol-sl-ref">{ref} · Counts {w}%</small></span>
              <RateBox id={`ol-${kind}-${l}`} value={v} set={set} label={name} mine={mine[l] != null && (!has || Math.abs(base[l] - v) >= VALUE_STEP / 2)} onCommit={(n) => onChange(l, n)} />
            </div>);
        })}
      </fieldset>
      <div className="ol-calc" aria-live="polite">
        <p className="ol-calc-l">Calculated · Not editable <Info g={{ key: `ol-calc-${kind}`, label: `Combined yearly rate, ${KIND_LABEL[kind].toLowerCase()}`, what: `Each rate above is multiplied by its ${hz.label.toLowerCase()} weight (the “counts” figure) and the results are added. An input with no figure drops out and its weight is shared across the others in proportion. The weights are FinLit's and do not change.` }} /></p>
        <p className="ol-calc-v"><b className="mono">{rate == null ? "—" : signedPct(rate, 2)}</b> <span>a year</span></p>
        <p className="ol-calc-d">Combined yearly rate: each rate is set on its own; FinLit's {hz.label.toLowerCase()} weights (the “counts” figures) combine them into one.</p>
        {rows.some((r) => r.contributionPts != null) && (
          <dl className="ol-calc-rows" aria-label={`What each input adds to the ${KIND_LABEL[kind].toLowerCase()} rate`}>
            {rows.map((r) => <div key={r.key}><dt>{r.label}</dt><dd className="mono">{r.contributionPts == null ? "—" : `${signedPct(r.contributionPts, 2).replace("%", "")} pts`}</dd></div>)}
          </dl>)}
      </div>
      <div className="ol-asg-f">
        {ask ? (<span className="ol-confirm" role="alert">Discard your {moved} changed {KIND_LABEL[kind].toLowerCase()} rates?
          <button type="button" className="btn ghost sm" onClick={reset}>Yes, reset</button><button type="button" className="btn ghost sm" onClick={() => setAsk(false)}>Keep them</button></span>)
          : <button type="button" className="btn ghost ol-reset" onClick={reset} disabled={!moved}>Reset {KIND_LABEL[kind].toLowerCase()} to the company's figures</button>}
      </div>
    </div>
  );
}

function Skeleton() {
  return <div className="ol-skel" aria-busy="true" aria-label="Loading the estimate"><div className="sk-lines"><i /><i /><i /><i /><i /></div></div>;
}

/** One metric's chart card (task #395: the two cards side by side, equal width and height, title with its colour bar and a line saying what is drawn, controls at the top right).
 *  Its estimate is the user's own growth rates when any differs from the company's figure, else the model's; the model's is then drawn as a second, finer dotted line. */
function ChartCard({ sym, kind, horizon, own, gold }: { sym: string; kind: Kind; horizon: Horizon; own: Values | null; gold: boolean }) {
  const mine = useOutlook(sym, kind, horizon, own, gold);
  const model = useOutlook(sym, kind, horizon, null, gold && !!own);
  const last = useRef<Outlook | null>(null);
  if (mine.data) last.current = mine.data;
  const d = mine.data ?? (mine.isFetching ? last.current : null);
  const alt = own && model.data?.forecast.available ? model.data.forecast.years : null;
  const series = useMemo(() => (d ? buildSeries(d.history.points, d.forecast.available ? d.forecast.years : null, alt) : null), [d, alt]);
  const who = own ? MINE : "FinLit model";
  const hid = `ol-ch-${kind}`;
  const title = <>{KIND_LABEL[kind]}: reported and estimate <Info g={{ key: hid, label: `${KIND_LABEL[kind]}: reported and estimate`, what: `The solid line and filled dots are the ${kind === "profit" ? "net profit" : "revenue"} the company reported each financial year; the dotted line and hollow dots after the divider are estimates, from ${own ? "your growth rates" : "the FinLit model"}. Estimates are not results.` }} /></>;
  const sub = <><b>{KIND_LABEL[kind]}</b> · ₹ crore · Reported and estimated</>;
  return (
    <section className={"card ol-chartcard ol-cc-" + kind + (mine.isFetching ? " is-busy" : "")} aria-labelledby={hid} aria-busy={mine.isFetching}>
      {mine.isLoading && !d ? <><h2 id={hid} className="ol-cc-h">{title}</h2><Skeleton /></> : mine.error && !d ? <><h2 id={hid} className="ol-cc-h">{title}</h2><p className="formerr" role="alert">{(mine.error.body?.detail as string) || "Could not load this chart."}</p></> : d && series ? (
        <>
          <OutlookChart kind={kind} symbol={sym} series={series} who={who} horizonLabel={d.horizon.label.toLowerCase()} title={title} sub={sub} titleId={hid} />
          {!d.forecast.available && <p className="ol-empty" role="note"><b>No estimate drawn.</b> {d.forecast.reason}</p>}
          {d.forecast.available && <p className="faint ol-chart-note">Estimate from {who === MINE ? "your growth rates" : "the FinLit model"} · {capFirst(d.horizon.label.toLowerCase())} ({d.horizon.span}){d.adjustedYears.length ? ` · Reported years ${d.adjustedYears.join(", ")} adjusted for one-off items` : ""}</p>}
        </>) : <h2 id={hid} className="ol-cc-h">{title}</h2>}
    </section>
  );
}

/** Task #395: the numbers in a takeaway in semibold (₹ figures, percentages, points), never the digits of a year label such as FY27. */
const NUM = /((?<![A-Za-z\d])[+−-]?₹?\d[\d,]*(?:\.\d+)?(?:%| Cr\b| points\b)?)/g;
export function boldNumbers(line: string): ReactNode[] {
  return line.split(NUM).map((part, i) => (i % 2 ? <b key={i}>{part}</b> : <Fragment key={i}>{part}</Fragment>));
}

export function BuildTable({ d }: { d: Outlook }) {
  const k = d.kind;
  return (
    <section className="card" aria-labelledby={`ol-build-${k}`}>
      <h2 id={`ol-build-${k}`}>How this {KIND_LABEL[k].toLowerCase()} estimate is built <span className="ol-badge">{d.mode === "custom" ? MINE : "FinLit model"}</span></h2>
      <p className="muted">Each input is a yearly growth rate. The weighted growth rate is the sum of weight × value, using the {d.horizon.label.toLowerCase()} column of weights ({d.horizon.span}). Inputs that cannot be worked out drop out and their weight is shared across the others in proportion.{d.mode === "custom" ? " With “Build your own growth model” the values marked “Your assumption” are the growth rates you set; the weights stay FinLit's." : ""}</p>
      <div className="ol-ctable ol-build"><table>
        <caption className="sr-only">Inputs, weights and contributions to the weighted {KIND_LABEL[k].toLowerCase()} growth rate</caption>
        <thead><tr><th scope="col">Input</th><th scope="col" className="num">Value</th><th scope="col" className="num">Weight</th><th scope="col" className="num">Weight used</th><th scope="col" className="num">Adds</th></tr></thead>
        <tbody>
          {d.rate.rows.map((r) => (
            <tr key={r.key} className={r.status === "unavailable" ? "is-na" : ""}>
              <th scope="row">{r.label}<small className="faint">{r.status === "ok" ? r.method + (r.detail && !r.method?.includes("peers") ? ` · ${capFirst(r.detail)}` : "") : r.reason}</small></th>
              <td className="num mono">{r.valuePct == null ? "—" : signedPct(r.valuePct, 2)}{r.capped && r.rawPct != null && <small className="faint">limited from {signedPct(r.rawPct, 1)}</small>}</td>
              <td className="num mono">{nf(r.weightPct, 1)}%</td>
              <td className="num mono">{r.status === "ok" ? `${nf(r.effectiveWeightPct, 1)}%` : "—"}</td>
              <td className="num mono">{r.contributionPts == null ? "—" : signedPct(r.contributionPts, 2)}</td>
            </tr>))}
        </tbody>
        <tfoot><tr><th scope="row">Weighted growth rate, per year</th><td /><td className="num mono">{nf(d.rate.rows.reduce((s, r) => s + r.weightPct, 0), 1)}%</td><td className="num mono">{d.rate.ratePct == null ? "" : "100.0%"}</td><td className="num mono"><b>{d.rate.ratePct == null ? "—" : signedPct(d.rate.ratePct, 2)}</b></td></tr></tfoot>
      </table></div>
      {d.rate.unavailable.length > 0 && <p className="ol-note" role="note"><Icon name="info" />Not available for this company: {d.rate.unavailable.join("; ")}. Their weight was shared across the other inputs in proportion.</p>}
      <p className="faint">Each input is limited to {signedPct(d.inputCapPct, 0).replace("+", "−")} to {signedPct(d.inputCapPct, 0)} a year before it is weighted, and the table says when that applied. Sector figures are the median of the company's industry (or, with fewer than {d.minPeers} peers, its sector). {d.kind === "profit" ? "Net profit is adjusted for one-off items where the report shows them, and the margin trend is the relative change in the net profit margin, not a change in percentage points. " : ""}Banks and lenders use total income as revenue.</p>
    </section>
  );
}

export function YearTable({ d }: { d: Outlook }) {
  const k = d.kind, f = d.forecast;
  return (
    <section className="card" aria-labelledby={`ol-years-${k}`}>
      <h2 id={`ol-years-${k}`}>Year by year, {KIND_LABEL[k].toLowerCase()} <span className="ol-badge">Estimate</span></h2>
      {!f.available ? <p className="ol-empty"><b>No estimate.</b> {f.reason}</p> : (
        <>
          <div className="ol-ctable ol-yy"><table>
            <caption className="sr-only">Reported and estimated {KIND_LABEL[k].toLowerCase()} by financial year, in rupees crore</caption>
            <thead><tr><th scope="col">Year</th><th scope="col">Type</th><th scope="col" className="num">₹ crore</th><th scope="col" className="num">Growth applied</th><th scope="col" className="num">Change</th></tr></thead>
            <tbody>
              <tr className="is-rep"><th scope="row">{f.base?.period}</th><td><span className="ol-type">Reported</span></td><td className="num mono">{nf(f.base?.valueCr ?? 0, 0)}</td><td className="num">—</td><td className="num">—</td></tr>
              {f.years.map((y) => <tr key={y.period} className="is-est"><th scope="row">{y.period}</th><td><span className="ol-type est">Estimate</span></td><td className="num mono">{nf(y.valueCr, 0)}</td><td className="num mono">{signedPct(y.growthPct, 2)}</td><td className="num mono">{y.changeCr < 0 ? "−" : "+"}{nf(Math.abs(y.changeCr), 0)}</td></tr>)}
            </tbody>
          </table></div>
          <p className="faint ol-yy-p">{f.rule} For example, {fmtCr(f.base?.valueCr)} at <b>{signedPct(d.rate.ratePct ?? 0, 2)}</b> a year gives <b>{fmtCr(f.years[0]?.valueCr)}</b> for {f.years[0]?.period}.</p>
        </>)}
    </section>
  );
}

export function Takeaways({ d, model }: { d: Outlook; model: Outlook | null }) {
  const lines = takeaways(d, model);
  if (!lines.length) return null;
  return (
    <section className="card ol-take" aria-labelledby={`ol-take-${d.kind}`}>
      <h2 id={`ol-take-${d.kind}`}>Key takeaways, {KIND_LABEL[d.kind].toLowerCase()} <span className="ol-badge">{d.mode === "custom" ? MINE : "FinLit model"}</span></h2>
      <ul className="ol-take-l">{lines.map((l) => <li key={l}><Icon name="check" /><span>{boldNumbers(l)}</span></li>)}</ul>
    </section>
  );
}

// ---------------------------------------------------------------------------------------------------------- /outlook/:symbol
const MODELS = [
  { m: "model" as const, label: "Our model", text: "FinLit's data-driven weights from the company's own growth and its sector's. Recommended for a quick, reliable estimate.", badge: "Recommended", usp: false, active: "Active model",
    help: "The FinLit model: one weighted yearly growth rate made from the company's own growth (last year, 3 and 5 years) and its sector's median growth, plus the net profit margin trend for profit. The weights are FinLit's starting values for the period you chose." },
  { m: "custom" as const, label: "Build your own growth model", text: "Take control of your growth assumptions. Customise company and sector CAGR inputs, experiment with margin trends, and evaluate how different assumptions impact future profit and revenue.", badge: "FinLit USP", usp: true, active: "Active model — your rates",
    help: "Type the growth rate you expect for each input. Every box starts at the company's own figure; FinLit's weights combine your rates into one yearly rate, and the charts and tables use it." },
  // Forecasting v2, part 4: the third choice, the tested statistical estimate (lib/forecast2.ts, components/StatForecast.tsx)
  { m: "stat" as const, label: STAT_LABEL, text: "Standard time-series methods, tested on the past results of listed companies. The one that came closest is shown, with a range from how far it missed.", badge: "Tested", usp: false, active: "Active model — tested methods",
    help: "Several standard time-series methods were tested on the past results of listed companies. The one that came closest in those tests is shown for each measure, with a range from how far such estimates missed. Yearly and quarterly." },
];

export function OutlookPage() {
  const { symbol = "" } = useParams();
  const sym = symbol.toUpperCase();
  useDocTitle(`${sym} profit and revenue forecasting`, "Revenue and net profit estimates for the next 1, 3 or 5 years, from the company's own reported history and its sector's. Not a prediction, not advice.");
  const { has } = useUI();
  const { user } = useAuth();
  const gold = has("gold") && !!user && !DEMO;
  const [kind, setKind] = useState<Kind>("profit");
  const [horizon, setHorizon] = useState<Horizon>("short");
  const [params] = useSearchParams();
  // Forecast v2, part 6: "?model=stat" (the company report's "Tested estimates" link) opens on the third choice; anything else opens on "Our model"
  const [mode, setMode] = useState<"model" | "custom" | "stat">(() => (params.get("model") === "stat" ? "stat" : "model"));
  const stat = mode === "stat";
  const [freq, setFreq] = useState<Record<Kind, Freq>>({ profit: "annual", revenue: "annual" });   // Yearly | Quarterly, per measure (its chart card and its tab share it)
  const setFreqOf = (k: Kind) => (f: Freq) => setFreq((m) => ({ ...m, [k]: f }));
  const fc = useForecast(sym, null, gold && stat);   // the tested estimates, asked for only once the third choice is chosen
  const assumeOn = useFeature("p1_assume");   // task #621, pack 05: "What this number assumes" beside the result (off: the page exactly as before)
  const buildRef = useRef<HTMLDetailsElement>(null);
  const [asOpen, setAsOpen] = useState(true);   // the assumptions card folds away (task #395), the rates stay as typed
  // The user's own growth rates (task #146), per estimate (not per horizon: a growth expectation does not change with the horizon; the weights do). They are kept when
  // "Our model" is chosen and come back with "Build your own growth model" (task #395: switching models never overwrites what was typed).
  const [mine, setMine] = useState<Record<Kind, Values>>({ profit: {}, revenue: {} });
  const [sent, setSent] = useState<Record<Kind, Values>>({ profit: {}, revenue: {} });   // the rates last settled on: the server is asked once the typing stops
  useEffect(() => { const h = window.setTimeout(() => setSent(mine), 400); return () => window.clearTimeout(h); }, [mine]);
  const modelOf = { profit: useOutlook(sym, "profit", horizon, null, gold), revenue: useOutlook(sym, "revenue", horizon, null, gold) };   // the company's own figures
  const own = (k: Kind): Values | null => { if (mode !== "custom") return null; const c = changedValues(companyValues(modelOf[k].data), sent[k]); return Object.keys(c).length ? c : null; };
  const resOf = { profit: useOutlook(sym, "profit", horizon, own("profit"), gold), revenue: useOutlook(sym, "revenue", horizon, own("revenue"), gold) };   // shared with the chart cards (same query)
  const q = resOf[kind];
  const modelQ = modelOf[kind];   // the FinLit model's answer, for "how your growth rates differ"
  useEffect(() => { if (q.data?.name) pushRecent(sym); }, [q.data?.name, sym]);       // "Last searched": only a company that really has an estimate
  const last = useRef<Outlook | null>(null);
  if (q.data) last.current = q.data;
  const d = q.data ?? (q.isFetching ? last.current : null);
  const namesOf = (k: Kind) => Object.fromEntries((resOf[k].data?.rate.rows ?? modelOf[k].data?.rate.rows ?? []).map((r) => [r.key, r.label]));
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const onTabKey = (e: React.KeyboardEvent, i: number) => {
    const n = e.key === "ArrowRight" || e.key === "ArrowLeft" ? (i + 1) % 2 : -1;
    if (n >= 0) { e.preventDefault(); setKind(TABS[n].kind); tabRefs.current[n]?.focus(); }
  };
  const err = q.error;
  const hz = HORIZONS.find((h) => h.key === horizon)!;
  const fy = (modelOf.profit.data ?? modelOf.revenue.data)?.forecast.years ?? [];
  const ahead = fy.length ? (fy.length === 1 ? fy[0].period : `${fy[0].period} to ${fy[fy.length - 1].period}`) : null;
  const custom = mode === "custom", moved = (["revenue", "profit"] as Kind[]).some((k) => own(k));
  const groups: [Kind, string][] = [["revenue", "A"], ["profit", "B"]];

  return (
    <div className="olv">
      <PageHeader wrap plan="gold" className="ph-compact" title="Profit and revenue forecasting" art="chart" links={[{ to: `/stocks/${encodeURIComponent(sym)}`, label: "Company report" }, "/outlook", "/dcf-calculator"]}
        description={<>{d?.name ? <><b>{d.name}</b> <span className="mono faint">{sym}</span> · </> : <><span className="mono">{sym}</span> · </>}Estimates from the company's own history and its sector.</>} />
      <div className="wrap ol">
        <OutlookPicker current={sym} layout="split" />
        <Gate tier="gold" title="Profit and revenue forecasting" points={GATE_POINTS}>
          <div className="ol-ctl card">
            <div className="ol-ctl2">
              <div className="ol-step">
                <p className="ol-step-h" id="ol-hz-l"><span className="ol-step-n" aria-hidden="true">1</span>Forecast period <Info g={{ key: "ol-hz", label: "Forecast period", what: "How many financial years after the latest reported one are estimated: 1 (short-term), 3 (mid-term) or 5 (long-term). The period also chooses which column of FinLit's weights is used." }} /></p>
                <div className="ol-mode ol-seg" role="radiogroup" aria-labelledby="ol-hz-l">
                  {HORIZONS.map((h) => <button key={h.key} type="button" role="radio" aria-checked={horizon === h.key} className={horizon === h.key ? "on" : ""} onClick={() => setHorizon(h.key)}>{h.label}<small>{h.span}</small></button>)}
                </div>
                <p className="ol-step-d">Estimating <b>{hz.years} {hz.years === 1 ? "year" : "years"} ahead</b>{ahead ? <> — {ahead}</> : null}. {stat ? "Quarterly figures are estimated up to four quarters ahead." : "The same yearly rate is applied to each forecast year."}</p>
              </div>
              <div className="ol-step">
                <p className="ol-step-h" id="ol-md-l"><span className="ol-step-n" aria-hidden="true">2</span>Estimation model <Info g={{ key: "ol-md", label: "Estimation model", what: "Our model uses FinLit's weights on the company's own and its sector's growth. Build your own growth model lets you type the growth rate you expect for each input; the same weights combine them. Statistical models (tested) shows the standard method that came closest in past tests, with a range." }} /></p>
                <div className="ol-models ol-st-m3" role="radiogroup" aria-labelledby="ol-md-l">
                  {MODELS.map((c) => (
                    <div key={c.m} className={"ol-mcard" + (c.usp ? " is-usp" : "") + (mode === c.m ? " on" : "")}>
                      <button type="button" role="radio" aria-checked={mode === c.m} onClick={() => setMode(c.m)}>
                        <span className="ol-mdot" aria-hidden="true" /><span className="ol-mt"><b>{c.label}{c.usp && <em className="ol-usp">FinLit USP</em>}</b>{!c.usp && <em className="ol-rec">{c.badge}</em>}<small>{c.text}</small>{mode === c.m && <span className="ol-active">{c.active}</span>}</span></button>
                      <span className="ol-mcard-i"><Info g={{ key: "ol-m-" + c.m, label: c.label, what: c.help }} /></span>
                    </div>))}
                </div>
              </div>
            </div>
            <p className="ol-disc">{NOTE}</p>
            <details className="ol-how"><summary>How these estimates are made ↓</summary>
              <p>Each year's figure is the year before, grown by one weighted yearly growth rate: next year = this year × (1 + rate). The rate adds up the company's own growth (last year, and compound growth over 3 and 5 years), the median growth of its sector, and, for profit, the change in its net profit margin. {hz.label} puts the most weight on {horizon === "short" ? "the latest year" : horizon === "mid" ? "the 3-year growth" : "the 5-year growth"}. The same rate is held for every estimate year, because no year-specific inputs are stored. Profit is estimated from its own growth, not as revenue times margin.</p>
              <p>{WEIGHTS_TESTED}</p>
              {stat && <p>Statistical models (tested): several standard time-series methods (the latest figure held flat, its average drift, a damped trend, Theta and a combination of them) were run on the past results of listed companies, each time using only the figures known then, and checked against the results that came out later. For each measure the method that came closest is shown. Its range is how far such estimates missed in those tests.</p>}</details>
          </div>

          {custom && (
            <section className={"card ol-assume" + (asOpen ? " is-open" : "")} aria-labelledby="ol-as-h">
              <div className="ol-assume-h">
                <h2 id="ol-as-h">Build your own growth model: assumptions</h2>
                <span className={"ol-badge" + (moved ? " is-usp" : "")}>{moved ? "Your rates active" : "Company figures"}</span>
                <button type="button" className="ol-fold" aria-expanded={asOpen} aria-controls="ol-as-body" onClick={() => setAsOpen((v) => !v)}>
                  <span className="sr-only">{asOpen ? "Hide the assumptions" : "Show the assumptions"}</span><Icon name="chevronUp" size={16} /></button>
              </div>
              <div id="ol-as-body" hidden={!asOpen}>
                <p className="faint ol-assume-p">Type the growth rate (CAGR, percent a year) you expect for each input, any figure from −99% to +999%. Each rate is set on its own: it is not a weight and nothing has to add up to 100%. Every box starts at the company's own figure; FinLit's {hz.label.toLowerCase()} weights combine your rates into one yearly rate, and the charts below update as you go.</p>
                <div className="ol-asgs">
                  {groups.map(([k, letter]) => (
                    <AssumptionGroup key={k} kind={k} letter={letter} horizon={horizon} names={namesOf(k)} base={companyValues(modelOf[k].data)} mine={mine[k]} loading={!modelOf[k].data}
                      rate={(own(k) ? resOf[k].data?.rate.ratePct : modelOf[k].data?.rate.ratePct) ?? null} rows={(own(k) ? resOf[k].data : modelOf[k].data)?.rate.rows ?? []}
                      onChange={(l, v) => setMine((m) => ({ ...m, [k]: { ...m[k], [l]: clampValue(v) } }))} onReset={() => setMine((m) => ({ ...m, [k]: {} }))} />))}
                </div>
              </div>
            </section>)}

          {!gold ? null : stat ? (
            <div className="ol-charts">
              <StatChartCard sym={sym} kind="revenue" q={fc} freq={freq.revenue} setFreq={setFreqOf("revenue")} maxH={hz.years} />
              <StatChartCard sym={sym} kind="profit" q={fc} freq={freq.profit} setFreq={setFreqOf("profit")} maxH={hz.years} />
            </div>) : (
            <div className="ol-charts">
              <ChartCard sym={sym} kind="revenue" horizon={horizon} own={own("revenue")} gold={gold} />
              <ChartCard sym={sym} kind="profit" horizon={horizon} own={own("profit")} gold={gold} />
            </div>)}

          <div className="ol-tabs" role="tablist" aria-label="Details of the estimate">
            {TABS.map((t, i) => (
              <button key={t.kind} ref={(el) => { tabRefs.current[i] = el; }} role="tab" id={`ol-tab-${t.kind}`} aria-selected={kind === t.kind} aria-controls="ol-panel" tabIndex={kind === t.kind ? 0 : -1}
                className={kind === t.kind ? "on" : ""} onClick={() => setKind(t.kind)} onKeyDown={(e) => onTabKey(e, i)}>{t.label} estimate</button>))}
            <span className="ol-tabs-hz">{hz.label} · {capFirst(hz.span)}</span>
          </div>
          <div id="ol-panel" role="tabpanel" aria-labelledby={`ol-tab-${kind}`} className="ol-panel">
            {!gold ? null : stat ? (
              <div className="ol-out">
                <StatDetails kind={kind} q={fc} freq={freq[kind]} setFreq={setFreqOf(kind)} maxH={hz.years} />
                {d && <ScenarioPlanner sym={sym} isLender={d.isLender} name={d.name} statement={d.statement} />}
                {fc.data && <p className="faint ol-foot">Latest reported year {fc.data.asOf.yearly ?? "—"} · latest quarter {fc.data.asOf.quarterly ?? "—"} · {capFirst(fc.data.statement)} statements · {STAT_LABEL}.</p>}
              </div>
            ) : q.isLoading && !d ? <Skeleton /> : err && !d ? (
              <p className="formerr" role="alert">{err.status === 404 ? "This company's report is not stored yet. Open its page once, then come back." : (err.body?.detail as string) || "Could not load the estimate."}</p>
            ) : d ? (
              <div className={"ol-out" + (q.isFetching ? " is-busy" : "")} aria-busy={q.isFetching}>
                <div className="ol-pair"><YearTable d={d} /><Takeaways d={d} model={d.mode === "custom" ? modelQ.data ?? null : null} /></div>
                {assumeOn && (() => { const rows = outlookRows(d); return rows && <AssumePanel rows={rows} tool="outlook" target={() => buildRef.current} before={() => { if (buildRef.current) buildRef.current.open = true; }} />; })()}
                <div className="ol-accs">
                  <details className="ol-acc" ref={buildRef}><summary><span>How this estimate is built</span><em>{d.mode === "custom" ? MINE : "FinLit model"}</em><Icon name="chevronDown" size={16} /></summary><BuildTable d={d} /></details>
                  <details className="ol-acc"><summary><span>Why these inputs and weights</span><em>{d.mode === "custom" ? MINE : "FinLit model"}</em><Icon name="chevronDown" size={16} /></summary><p className="ol-disc">Each year's figure is the year before, grown by one weighted yearly growth rate, made from the company's own growth and its sector's. The weights are the team's starting values; how close they came on past results is under How these estimates are made.</p></details>
                  <details className="ol-acc"><summary><span>Important notes</span><Icon name="chevronDown" size={16} /></summary><p className="ol-disc">{d.disclaimer} Information only, not investment advice.</p>{d.isLender && <p className="ol-note" role="note"><Icon name="info" />This is a bank or lender: total income is used as its revenue.</p>}</details>
                </div>
                <ScenarioPlanner sym={sym} isLender={d.isLender} name={d.name} statement={d.statement} />
                <p className="faint ol-foot">Latest reported year {d.asOf.yearly ?? "—"} · {capFirst(d.statement)} statements · {d.mode === "custom" ? "Your growth rates" : "FinLit model"}.</p>
              </div>
            ) : null}
          </div>
        </Gate>
      </div>
    </div>
  );
}
