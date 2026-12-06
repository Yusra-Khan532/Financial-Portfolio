// Task #492: the sections of the redesigned /funds/compare?ids= page (FundMultiCompare in pages/Funds.tsx): hero, how-to box, scheme cards with the search,
// overview tiles, the ₹100 chart card and the methodology / questions blocks. All styles are in styles/fundcompare492.css under .fcx (this page only).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../../lib/icons";
import { PageHeader } from "../../components/PageHeader";
import { ChartZoom } from "../../components/ChartZoom";
import { dateIN, nf } from "../../lib/format";
import { EMPTY_QUERY, TRAY_MAX, categoryShort, rememberName, trayName, useFundList, type CompareFund, type FundCompare, type RangeKey } from "../../lib/mf";
import { pctSigned, rebasedEnd, type Insight } from "../../lib/fundCompare492";
import { PlanChip } from "../Bits";
import { CompareChart, Swatch } from "./CompareChart";
import { TIPS, Tip, type TipText } from "./tips";

const shortAmc = (a: string) => a.replace(/\s*mutual fund\s*$/i, "");

// ------------------------------------------------------------------------------------------------ 1 hero

export function Hero() {
  return (
    <PageHeader wrap className="fcx-hero ph-compact" plan="free" eyebrow="Mutual funds · side by side" title="Compare mutual funds beyond returns."
      description="Understand performance, risk, consistency and fund quality in one place." learn={false}
      links={[{ to: "/fund-score-screener", primary: true }, "/funds/compare", "/etfs", "/sip-calculator"]}
      actions={<Link className="btn" to="/mf-portfolio?tab=import">Import my mutual funds <span aria-hidden="true">→</span></Link>} />
  );
}

// ------------------------------------------------------------------------------------------------ 2 what is this & how to use

const HOWTO_KEY = "fcx-howto-closed";
export const STEPS: { icon: string; title: string; text: string }[] = [
  { icon: "search", title: "Choose funds", text: "Select up to four mutual funds or ETFs." },
  { icon: "line", title: "See performance", text: "Compare their historical performance." },
  { icon: "shield", title: "Check the risk", text: "Understand their risk and volatility." },
  { icon: "quality", title: "Read the scores", text: "Explore their Mutual Fund Scores." },
  { icon: "table", title: "Dig into details", text: "Examine detailed financial metrics." },
];
export function HowTo() {
  const [open, setOpen] = useState(() => { try { return localStorage.getItem(HOWTO_KEY) !== "1"; } catch { return true; } });
  return (
    <details className="fcx-howto" open={open} onToggle={(e) => { const o = (e.currentTarget as HTMLDetailsElement).open; setOpen(o); try { localStorage.setItem(HOWTO_KEY, o ? "0" : "1"); } catch { /* private mode */ } }}>
      <summary><span className="fcx-ic" aria-hidden="true"><Icon name="info" /></span><span className="fcx-hw-t">What is this &amp; how to use</span><span className="faint fcx-hw-n">5 quick steps</span><i className="fcx-chev" aria-hidden="true" /></summary>
      <p className="fcx-lead">Put up to four schemes next to each other and see how they differ: how much they grew, how bumpy the ride was, and how they score on quality. It is for information only, not advice.</p>
      <ol className="fcx-steps">{STEPS.map((s, i) => (
        <li key={s.title}><span className="fcx-st-top"><b className="fcx-st-num">{i + 1}</b><Icon name={s.icon} className="fcx-st-ico" /></span><b className="fcx-st-t">{s.title}</b><span className="fcx-st-x">{s.text}</span></li>))}</ol>
    </details>
  );
}

// ------------------------------------------------------------------------------------------------ 3 scheme selection

function Picker({ ids, onAdd, inputRef }: { ids: number[]; onAdd: (code: number, name: string) => void; inputRef: React.RefObject<HTMLInputElement | null> }) {
  const [text, setText] = useState("");
  const [debounced, setDebounced] = useState("");
  useEffect(() => { const t = window.setTimeout(() => setDebounced(text.trim()), 300); return () => window.clearTimeout(t); }, [text]);
  const full = ids.length >= TRAY_MAX;
  const res = useFundList({ ...EMPTY_QUERY, q: debounced.length >= 2 ? debounced : "", size: 25, option: "Growth", status: "active" });   // the compare picker: Growth options still publishing, as before
  const show = debounced.length >= 2 && !full ? (res.data?.items || []) : [];
  return (
    <div className="fcx-picker">
      <label className="fcx-search"><Icon name="search" /><span className="sr-only">Find a scheme to add</span>
        <input ref={inputRef} type="search" value={text} onChange={(e) => setText(e.target.value)} placeholder={full ? `Maximum of ${TRAY_MAX} schemes reached` : "Add a scheme: type its name, e.g. axis large cap direct"} autoComplete="off" disabled={full} /></label>
      {full && <p className="fcx-limit" role="status">You are comparing the most schemes this page can show ({TRAY_MAX}). Remove one to add another.</p>}
      {show.length > 0 && (
        <ul className="fcx-results" aria-label="Matching schemes">{show.map((r) => (
          <li key={r.code}><span><b>{r.name}</b><small>{shortAmc(r.amc)} · {categoryShort(r.category)} · <PlanChip plan={r.plan} option={r.option} category={r.category} /></small></span>
            <button type="button" className="btn primary sm" disabled={ids.includes(r.code)} onClick={() => { rememberName(r.code, r.name); onAdd(r.code, r.name); setText(""); }}>{ids.includes(r.code) ? "Added" : "Add"}</button></li>))}</ul>)}
      {debounced.length >= 2 && !full && !res.isFetching && !show.length && <p className="muted">No Growth-option scheme matches “{debounced}”. Returns are compared for Growth options.</p>}
    </div>
  );
}

export function Schemes({ ids, funds, onAdd, onRemove, onCopy, tray, onUseTray }: {
  ids: number[]; funds: CompareFund[] | undefined; onAdd: (code: number, name: string) => void; onRemove: (code: number, name: string) => void; onCopy: () => void;
  tray: number[]; onUseTray: () => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const free = Math.max(0, TRAY_MAX - ids.length);
  return (
    <section className="fcx-sec" aria-labelledby="fcx-schemes-h" id="fcx-schemes">
      <div className="fcx-sh"><h2 id="fcx-schemes-h">Schemes to compare</h2>
        <div className="fcx-sha">
          <span className="fcx-meter" aria-label={`${ids.length} of ${TRAY_MAX} schemes selected`}>{Array.from({ length: TRAY_MAX }, (_, i) => <i key={i} className={i < ids.length ? "fcx-on" : ""} aria-hidden="true" />)}<b>{ids.length} of {TRAY_MAX}</b> selected</span>
          {ids.length >= 2 && <button type="button" className="fcx-btn" onClick={onCopy}><Icon name="spark" />Copy link</button>}
        </div></div>
      <div className="fcx-card fcx-pick">
        <ul className="fcx-slots" aria-label="Chosen schemes">
          {ids.map((c, i) => { const f = funds?.find((x) => x.code === c); const name = f?.name ?? trayName(c) ?? `Scheme ${c}`; return (
            <li key={c} className="fcx-slot">
              <span className="fcx-slot-k"><Swatch i={i} w={18} />Scheme {i + 1}</span>
              <button type="button" className="fcx-x" aria-label={`Remove ${name}`} title="Remove" onClick={() => onRemove(c, name)}><span aria-hidden="true">×</span></button>
              <Link className="fcx-slot-nm" to={`/funds/${c}`}>{name}</Link>
              <span className="fcx-slot-meta">{f ? <>{shortAmc(f.amc)} <span aria-hidden="true">·</span> {categoryShort(f.category)} <span aria-hidden="true">·</span> <PlanChip plan={f.plan} option={f.option} category={f.category} /></> : <span className="faint">Loading its details…</span>}</span>
            </li>); })}
          {Array.from({ length: free }, (_, k) => (
            <li key={"free" + k} className="fcx-slot fcx-free">
              <button type="button" className="fcx-add" onClick={() => inputRef.current?.focus()}><span className="fcx-plus" aria-hidden="true">+</span><b>Add a scheme</b><small>Slot {ids.length + k + 1} of {TRAY_MAX}</small></button>
            </li>))}
        </ul>
        <Picker ids={ids} onAdd={onAdd} inputRef={inputRef} />
        {ids.length < 2 && (
          <div className="fcx-empty">
            <b>Choose at least two schemes.</b>
            <p>Search above, or tick “compare” boxes on the <Link to="/funds">scheme list</Link> and press Compare.</p>
            {tray.length >= 2 && <button type="button" className="btn primary" onClick={onUseTray}>Compare the {tray.length} you chose in the list</button>}
            <p><Link to="/funds/compare">Or compare two funds of one category head to head</Link>: returns, risk, consistency and costs, against the category average.</p>
          </div>)}
      </div>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ 4 comparison overview

const INSIGHT_TIP: Record<Insight["key"], TipText> = { ret1y: TIPS.y1, vol3y: TIPS.vol3y, fall: TIPS.fall, score: TIPS.score };
const INSIGHT_ORDER: Record<Insight["key"], string> = { ret1y: "highest first", vol3y: "lowest first", fall: "smallest fall first", score: "highest first" };
/** Task #518: the other compared schemes under the named one, in the tile's order, so every tile shows where each scheme stands and the tiles (one height,
 *  the tallest's) have no empty middle. Locked: each scheme with a lock, as its score is in the plan. */
function Others({ it }: { it: Insight }) {
  if (!it.others.length) return null;
  return (
    <ul className="fcx-kr" aria-label={it.locked ? "Compared schemes, each scored in the Gold plan" : `The other compared schemes, ${INSIGHT_ORDER[it.key]}`}>
      {it.others.map((o) => <li key={o.code}><Swatch i={o.idx} w={18} /><span>{o.name}</span>
        {o.text == null ? <b className="fcx-kr-lock"><Icon name="lock" /><span className="sr-only">Score in the Gold plan</span></b> : <b>{o.text}</b>}</li>)}
    </ul>
  );
}
export function Overview({ items }: { items: Insight[] }) {
  return (
    <section className="fcx-sec" aria-labelledby="fcx-ov-h" id="fcx-overview">
      <div className="fcx-sh"><h2 id="fcx-ov-h">Comparison overview</h2></div>
      <p className="fcx-lead">What stands out in the figures below. These are highlights of past data, not recommendations.</p>
      <ul className="fcx-kpis">{items.map((it) => (
        <li key={it.key} className="fcx-kpi" data-k={it.key}>
          <span className="fcx-kt">{it.title} <Tip t={INSIGHT_TIP[it.key]} /></span>
          {it.locked ? <><b className="fcx-kv faint"><Icon name="lock" /> Gold plan</b><Others it={it} /><span className="fcx-kn">{it.note} <Link to="/plans">See plans</Link></span></>
            : it.value == null ? <><b className="fcx-kv faint">—</b><span className="fcx-kn">No compared scheme has this figure.</span></>
            : <><b className={"fcx-kv" + (it.key === "ret1y" || it.key === "fall" ? (it.value < 0 ? " fcx-neg" : it.value > 0 ? " fcx-pos" : "") : "")}>{it.text}</b>
              <span className="fcx-kf">{it.funds.map((f) => <span key={f.code}><Swatch i={f.idx} w={18} />{f.name}</span>)}</span>
              <Others it={it} />
              <span className="fcx-kn">{it.funds.length > 1 ? "Level to 2 decimals. " : ""}{it.note}</span></>}
          {!it.locked && it.missing.length > 0 && it.value != null && (it.key === "score"
            ? <span className="fcx-km">No score: {it.missing.map((m) => m.name).join(", ")}. The reasons are in the score cards below.</span>
            : <span className="fcx-km">Not counted: {it.missing.map((m) => `${m.name} (${m.why.replace(/\.$/, "")})`).join("; ")}.</span>)}
          {!it.locked && it.value == null && it.missing.length > 0 && <span className="fcx-km">{it.missing.map((m) => `${m.name}: ${m.why}`).join(" ")}</span>}
        </li>))}</ul>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ 6 growth of ₹100

export const RANGE_BUTTONS: RangeKey[] = ["1M", "6M", "1Y", "3Y", "5Y", "10Y", "MAX"];
export function ChartCard({ data, funds, names, range, onRange, busy }: { data: FundCompare; funds: CompareFund[]; names: string[]; range: RangeKey; onRange: (r: RangeKey) => void; busy: boolean }) {
  const [focus, setFocus] = useState<string | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  const on = hover ?? focus;
  const at = (code: number) => funds.findIndex((f) => f.code === code);   // the line's place = the scheme's place, so its colour and dash match its card
  const series = data.chart ? data.chart.series.filter((s) => at(s.code) >= 0).sort((a, b) => at(a.code) - at(b.code)).map((s) => ({ key: String(s.code), label: names[at(s.code)], t: s.t, v: s.v })) : [];
  return (
    <section className="fcx-sec" aria-labelledby="fcx-chart-h" id="fcx-chart">
      <div className="fcx-sh"><h2 id="fcx-chart-h">Growth of ₹100 <Tip t={TIPS.start} /></h2>
        <div className="fcx-seg" role="group" aria-label="Chart range">{RANGE_BUTTONS.map((k) => <button type="button" key={k} aria-pressed={k === range} onClick={() => onRange(k)}>{k === "MAX" ? "Max" : k}</button>)}</div></div>
      <ChartZoom label="Growth of ₹100, every scheme starting at ₹100"><div className="fcx fcx-zin">{/* .fcx again: the enlarged view is moved out of the page, and keeps this page's look */}
      <div className="fcx-card fcx-chartbox" aria-busy={busy}>
        {data.chart ? (<>
          <ul className="fcx-legend" aria-label="Lines: press one to highlight it">{series.map((s, i) => { const e = rebasedEnd(s.v); return (
            <li key={s.key}><button type="button" aria-pressed={focus === s.key} onClick={() => setFocus((f) => (f === s.key ? null : s.key))} onMouseEnter={() => setHover(s.key)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(s.key)} onBlur={() => setHover(null)}>
              <Swatch i={i} /><b>{s.label}</b>{e && <span className={e.pct < 0 ? "fcx-neg" : e.pct > 0 ? "fcx-pos" : ""}>₹100 → ₹{nf(e.end, 1)} ({pctSigned(e.pct)})</span>}</button></li>); })}</ul>
          <CompareChart series={series} focus={on} label={`Growth of ₹100 in each scheme from ${dateIN(data.chart.from)}`} />
          <p className="fcx-explain">Each scheme starts at ₹100 on the selected starting date. The chart shows how its value would have changed over the same period.</p>
          <p className="fcx-fine">Starting date: {dateIN(data.chart.from)} (the latest start date among the schemes for this range); each line follows that scheme's NAV. It is a picture of past NAVs, not a forecast.</p>
        </>) : <p className="muted fcx-pad">{data.chartNote}</p>}
      </div>
      </div></ChartZoom>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ 8 methodology and questions

function Fold({ title, children }: { title: string; children: ReactNode }) {
  return <details className="fcx-fold"><summary><span>{title}</span><i className="fcx-chev" aria-hidden="true" /></summary><div className="fcx-fb">{children}</div></details>;
}
export const FAQ: { q: string; a: ReactNode }[] = [
  { q: "What is volatility?", a: <p>How much a scheme's NAV moves up and down from day to day, shown as a yearly figure. A scheme with 10% volatility had a calmer ride than one with 15%. It says nothing about which way the NAV will move next.</p> },
  { q: "What does “largest fall” mean?", a: <p>The deepest drop of the NAV from a high point to a later low, over the history the page has. −31% means ₹100 at the peak fell to ₹69 before it recovered. The overview names the dates.</p> },
  { q: "Why does a scheme show “No score”?", a: <p>The Mutual Fund Score is not given for exchange-traded funds, and a scheme with too little history or too few similar funds is not scored. “No score” means there is no score; it is never the same as a score of 0.</p> },
  { q: "Why are NAV dates different across schemes?", a: <p>Each fund house publishes its NAV after the market closes, and a few publish a day later. Each scheme shows its own latest NAV date; the chart starts all schemes on the same date so the lines line up.</p> },
  { q: "Can I compare ETFs with mutual funds?", a: <p>Yes. An ETF is a fund too and has a NAV. Its price on the exchange can differ slightly from its NAV, and ETFs have no Direct or Regular plan. Compare schemes of the same category for a like-for-like reading.</p> },
];
export function Method({ facts, mirror }: { facts: FundCompare | null; mirror: boolean }) {
  return (
    <>
      <section className="fcx-sec" aria-labelledby="fcx-method-h" id="fcx-method">
        <div className="fcx-sh"><h2 id="fcx-method-h">Methodology &amp; education</h2></div>
        <p className="fcx-lead">How the numbers are built, where they come from and what they cannot tell you.</p>
        <div className="fcx-folds">
          <Fold title="Scoring methodology"><p>The Mutual Fund Score (0 to 100) reads a fund's past NAVs, costs and holdings in four parts: Performance, Risk, Cost and Quality. Each part is measured against funds of the same category and plan, so a large-cap Direct plan is compared with other large-cap Direct plans. It is a description of the past, not a rating of the future. <Link to="/methodology/mf-score">The full method</Link>.</p></Fold>
          <Fold title="Data sources"><p>NAVs and history: {facts?.source || "AMFI (Association of Mutual Funds in India), official NAV files"}{facts?.dataDate ? `, data date ${dateIN(facts.dataDate)}` : ""}. Expense ratios: AMFI's TER file or the fund house's own TER page. Fund size: AMFI's quarterly average AUM. Portfolios: each fund house's monthly portfolio disclosure. Scores: FinLit's weekly score run.</p>
            {mirror && <p>Some NAV history here comes from a third-party mirror of AMFI data (api.mfapi.in), after its newest NAV was checked against AMFI's.</p>}</Fold>
          <Fold title="How the ₹100 chart is calculated"><p>For the chosen range, the page takes the latest start date among the schemes so every line starts on the same day. Each scheme's NAV on each day is divided by its NAV on that start date and multiplied by 100. A line at ₹103 means ₹100 put in on the start date would have been worth ₹103, before any tax or exit load.</p>
            <p>1 year is the total change in NAV over the year; 5 year is a yearly rate (CAGR), not the five-year total. Only Growth options have returns, because payouts change the NAV of IDCW options.</p></Fold>
          <Fold title="Disclaimers"><p>Information only, not investment advice. Past returns do not guarantee future returns. Mutual fund investments are subject to market risks; read all scheme-related documents carefully. The highlights on this page describe past data and do not name a scheme to choose.</p></Fold>
        </div>
      </section>
      <section className="fcx-sec fcx-faq" aria-labelledby="fcx-faq-h" id="fcx-faq">
        <div className="fcx-sh"><h2 id="fcx-faq-h">Frequently asked questions</h2></div>
        <div className="fcx-folds">{FAQ.map((f) => <Fold key={f.q} title={f.q}>{f.a}</Fold>)}</div>
      </section>
    </>
  );
}
