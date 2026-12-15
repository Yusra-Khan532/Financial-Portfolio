// P/E, EPS & PEG calculator (free; named so in task #156, was "EPS & P/E calculator"): earnings per share and P/E from four inputs, PEG and 5-year growth
// scenarios, then a future-EPS and price scenario with Bear/Base/Bull cases, a sensitivity grid and year-by-year charts. All arithmetic lives in lib/epsCalc.ts (pure, tested).
// Task #184: the page is five tabs (Inputs, Scenarios & valuation, Sensitivity, Charts, Export; renamed in task #630) under a sticky bar, with a key-results strip under it and a
// "How to use" dropdown beside the title. Every panel stays mounted (only hidden), so typed values and results are the same in every tab.
// A company can be loaded from our stored annual figures (net profit attributable to owners, diluted weighted shares, price); every field stays editable.
import { PageHeader } from "../components/PageHeader";
import { FilterNote, SearchFilters, useIndexFilter } from "../components/SearchFilters";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useAddressSync } from "../lib/useAddressSync";
import { useSection, useSummary, type Financials, type Glossary } from "../lib/api";
import { Icon } from "../lib/icons";
import { useUI } from "../lib/ui";
import { useDocTitle } from "../lib/title";
import { csvText, dateIN, nf } from "../lib/format";
import { TERMS } from "../lib/glossary";
import { Info } from "../components/Info";
import {
  LIMITS, aroundFit, checkCase, checkInputs, eps as epsOf, fix2, isGrowthValid, parseNum, path, pctText, pe as peOf, peg as pegOf, project, sensitivity, futureEps, priceReturn, type Case,
} from "../lib/epsCalc";
import { moneyNum, multText, numText, rateText, ratioText, rupees, supText } from "../lib/epsFormat";
import "../styles/dcf.css";
import "../styles/eps.css";
import { ChartZoom } from "../components/ChartZoom";
import { growthTells, type Tells } from "../lib/epsGrowthTells";
import { codeText } from "../lib/companyLabel";
import { capFirst } from "../lib/dots";
import { axisTicks, countC, labelPx } from "../lib/calcFormat";
import { CalcTour, TOURS } from "../components/CalcTour";

// ------------------------------------------------------------------------------------------------------------- form state
type Form = { np: string; pd: string; sh: string; ds: string; px: string; m: "b" | "d"; g: string; pe: string; n: string; bg: string; bp: string; ug: string; up: string; sym: string };
const DEFAULT: Form = { np: "100", pd: "0", sh: "10", ds: "", px: "300", m: "b", g: "12", pe: "20", n: "5", bg: "6", bp: "15", ug: "18", up: "25", sym: "" };
/** The fields a company fills (and Deselect puts back), task #156. */
const COMPANY_DEFAULTS: Partial<Form> = { np: DEFAULT.np, pd: DEFAULT.pd, sh: DEFAULT.sh, ds: DEFAULT.ds, px: DEFAULT.px, m: DEFAULT.m, sym: "" };
const PARAM: Record<string, keyof Form> = { np: "np", pd: "pd", sh: "sh", ds: "ds", px: "px", m: "m", g: "g", pe: "pe", n: "n", bg: "bg", bp: "bp", ug: "ug", up: "up", sym: "sym" };

function fromParams(sp: URLSearchParams): Form {
  const f = { ...DEFAULT };
  for (const [k, field] of Object.entries(PARAM)) { const v = sp.get(k); if (v != null) (f as Record<string, string>)[field] = v.slice(0, 30); }
  if (f.m !== "d") f.m = "b";
  f.sym = f.sym.toUpperCase().replace(/[^A-Z0-9&_-]/g, "");
  return f;
}
function toParams(f: Form): URLSearchParams {
  const sp = new URLSearchParams();
  for (const [k, field] of Object.entries(PARAM)) { const v = String(f[field]); if (v !== "" && v !== String(DEFAULT[field])) sp.set(k, v); }
  return sp;
}

// quick picks for 5-year EPS growth and the P/E multiples in the scenario table (task #155)
const PICKS = [5, 10, 15, 20, 25];
const PE_ROWS = [15, 20, 25, 30, 35];

type FieldKey = "np" | "pd" | "sh" | "px";
type Fix = { k: FieldKey; name: string; text: string };

// ------------------------------------------------------------------------------------------------------------- formatting
// task #630: one formatter for every figure (lib/epsFormat): en-IN grouping, 4 significant digits under ₹1, compact when huge, "<0.01" for a tiny ratio
const rs = rupees, mult = multText;

// ------------------------------------------------------------------------------------------------------------- help (glossary mechanism)
const term = (id: string, label?: string): Glossary | undefined => {
  const t = TERMS.find((x) => x.id === id);
  return t ? ({ key: t.id, label: label ?? t.term, what: t.meaning, read: t.how, formula: t.formula ? supText(t.formula) : undefined, note: t.finlit || undefined } as Glossary) : undefined;
};
// Task #630 (point 1): every field's (i) explains its own term: net profit, the share price, diluted shares, annual growth and the implied 5Y EPS had none of
// their own (net profit's (i) opened EPS).
const HELP = {
  eps: term("earnings-per-share-eps"), basic: term("basic-eps"), diluted: term("diluted-eps"), shares: term("weighted-average-shares"), pe: term("price-to-earnings-ratio-p-e"),
  target: term("target-pe"), implied: term("implied-future-price"), peg: term("peg-ratio"),
  cagr: { key: "cagr", label: "Expected EPS growth (CAGR)", what: "The rate a year at which you assume earnings per share will grow, compounded over the next 5 years. It is your assumption, not a forecast; the scenario tables in the Scenarios & valuation tab show how the results change at other rates.", formula: "EPS in 5 years = EPS today × (1 + growth)⁵" } as Glossary,
  np: { key: "net-profit", label: "Net profit (attributable to owners)", what: "The company's profit for the year after all expenses, interest and tax, counting only the part that belongs to the owners of the company, not the share of subsidiaries that others own. Enter it in ₹ crore, and a loss as a negative number.", formula: "EPS = (Net profit − Preference dividends) ÷ Weighted average shares" } as Glossary,
  dshares: { key: "diluted-shares", label: "Diluted weighted average shares", what: "The weighted average number of shares plus the shares that options, warrants and convertible securities could add. It is the share count for diluted EPS, in crore.", formula: "Diluted EPS = (Net profit − Preference dividends) ÷ Diluted weighted average shares" } as Glossary,
  px: { key: "share-price", label: "Current share price", what: "The price of one share today, in ₹. With EPS it gives the P/E ratio, and the scenario tables compare each implied price with it.", formula: "P/E = Share price ÷ EPS" } as Glossary,
  growth: { key: "annual-growth", label: "Annual EPS growth", what: "The rate a year at which you assume EPS grows over the projection period. It is the same figure as the expected growth in the Inputs tab, so changing one changes the other. A scenario assumption, from −50% to 100%.", formula: "Projected EPS = EPS today × (1 + growth)ⁿ" } as Glossary,
  eps5: { key: "eps5", label: "Implied 5Y EPS", what: "Today's EPS grown at your expected growth rate for 5 years. It shows what your growth assumption implies, not a forecast.", formula: "Implied 5Y EPS = EPS today × (1 + growth)⁵" } as Glossary,
  pref: { key: "pref", label: "Preference dividends", what: "Dividends owed to preference shareholders. They are paid before ordinary shareholders, so they come off profit when working out EPS. Enter 0 if the company has no preference shares.", formula: "Profit for ordinary shareholders = Net profit − Preference dividends" } as Glossary,
};

// ------------------------------------------------------------------------------------------------------------- company data
type Loaded = { symbol: string; name: string; statement: string; period: string | null; periodEnd: string | null; priceAsOf: string | null; reportedEps: number | null; notes: string[] };

function lastIndex(rows: (number | null)[] | undefined): number {
  if (!rows) return -1;
  for (let k = rows.length - 1; k >= 0; k--) if (rows[k] != null && Number.isFinite(rows[k])) return k;
  return -1;
}
const round6 = (x: number) => String(Math.round(x * 1e6) / 1e6);

function CompanyLoader({ initial, loaded, onLoad, onClear }: { initial: string | null; loaded: Loaded | null; onLoad: (patch: Partial<Form>, info: Loaded) => void; onClear: () => void }) {
  const [q, setQ] = useState("");
  const [sym, setSym] = useState<string | null>(initial);
  const searchBox = useRef<HTMLInputElement>(null);
  const sf = useIndexFilter(true), index = sf.idx;   // the same index query the palette makes: no extra request
  const hits = useMemo(() => sf.search(q, 8), [sf.search, q]);   // name, symbol, BSE/NSE code or ISIN that pass the filter

  const summary = useSummary(sym ?? "", !!sym), fin = useSection<Financials>(sym ?? "", "financials", !!sym);
  const busy = !!sym && (summary.isFetching || fin.isFetching) && !(summary.data && fin.data);
  const failed = !!sym && (summary.isError || fin.isError);
  const doneFor = useRef<string | null>(null);
  useEffect(() => {
    const s = summary.data, f = fin.data;
    if (!sym || !s || !f || s.meta.symbol !== sym.toUpperCase() || f.meta.symbol !== sym.toUpperCase() || doneFor.current === sym + s.meta.statement) return;
    doneFor.current = sym + s.meta.statement;
    const pl = f.yearly.pl, k = lastIndex(pl.rows.net_profit);
    const notes: string[] = [];
    const patch: Partial<Form> = { sym: s.meta.symbol, m: "d", pd: "", sh: "" };
    let reported: number | null = null;
    if (k >= 0) {
      patch.np = round6(pl.rows.net_profit[k] as number);
      const sh = pl.rows.diluted_shares_cr?.[k];
      if (sh != null && sh > 0) patch.ds = round6(sh); else { patch.ds = ""; notes.push("The diluted weighted average share count is not available for this period; enter it from the annual report."); }
      reported = pl.rows.eps?.[k] ?? null;
    } else { patch.np = ""; patch.ds = ""; notes.push("No annual net profit is stored for this company yet; enter the figures by hand."); }
    notes.push("Basic weighted average shares and preference dividends are not stored; preference dividends are treated as 0 until you enter them. Take the basic share count from the annual report to use the basic measure.");
    if (s.quote.price != null && s.quote.price > 0) patch.px = String(s.quote.price); else { patch.px = ""; notes.push("No current share price is available; enter one."); }
    onLoad(patch, { symbol: s.meta.symbol, name: s.profile.name, statement: s.meta.statement, period: k >= 0 ? pl.periods[k] : null, periodEnd: k >= 0 ? pl.periodEnds?.[k] ?? null : null, priceAsOf: s.quote.asOf, reportedEps: reported, notes });
  }, [summary.data, fin.data, sym]);   // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <section className="card dcf-co" aria-labelledby="eps-co-h">
      <div className="dcf-co-h"><h2 id="eps-co-h">Start from a company</h2>
        <p className="muted">Fills net profit (attributable to owners), diluted weighted average shares and the latest price from FinLit's stored figures. Every field stays editable, and anything we do not hold is left empty.</p></div>
      <div className="dcf-co-row">
        <label className="dcf-search"><Icon name="search" /><span className="sr-only">Search a company</span>
          <input ref={searchBox} type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Company name or NSE symbol" autoComplete="off" spellCheck={false} maxLength={60}
            onKeyDown={(e) => { if (e.key === "Enter" && hits[0]) { e.preventDefault(); doneFor.current = null; setSym(hits[0][0]); setQ(""); } }} /></label>
        <SearchFilters variant="panel" facets={sf.facets} value={sf.filter} onChange={sf.setFilter} count={sf.count} />
      </div>
      {sym && (   /* task #156: a chosen company can be deselected, right below the search bar */
        <p className="eps-chosen">
          <span>Company: <b>{loaded?.name ?? sym}</b> <span className="mono faint">{loaded?.symbol ?? sym}</span></span>
          <button type="button" className="btn ghost eps-desel" aria-label={`Deselect ${loaded?.name ?? sym}`} title="Deselect this company and go back to your own figures"
            onClick={() => { doneFor.current = null; setSym(null); setQ(""); onClear(); searchBox.current?.focus(); }}><span aria-hidden="true">×</span>Deselect</button>
        </p>)}
      {(q.trim() || sf.on) && hits.length > 0 && <ul className="dcf-hits" aria-label="Matching companies">{hits.map((h) => <li key={h[0]}><button type="button" onClick={() => { doneFor.current = null; setSym(h[0]); setQ(""); }}><b>{h[1]}</b><span className="mono faint">{h[0]}</span></button></li>)}</ul>}
      {index.data && hits.length === 0 && (sf.on ? <FilterNote filter={sf.filter} q={q.trim()} onChange={sf.setFilter} hidden={sf.hidden(q)} /> : q.trim() && <p className="faint">No listed company matches “{q.trim()}”.</p>)}
      {busy && <p className="muted" aria-live="polite">Loading {sym}…</p>}
      {failed && !busy && <p className="formerr" role="alert">Could not load this company's figures. Enter them by hand.</p>}
      {loaded && !busy && (
        <div className="dcf-src">
          <p><b>{loaded.name}</b> <span className="mono faint">{codeText(loaded.symbol)}</span> · {capFirst(loaded.statement)} statements</p>
          <ul>
            <li>Net profit and shares: {loaded.period ? `annual report for ${loaded.period}${loaded.periodEnd ? ` (year ended ${dateIN(loaded.periodEnd.slice(0, 10))})` : ""}` : "not available"}. Source: FinLit stored financial statements; net profit is profit attributable to the owners of the company, as EPS is.</li>
            <li>Price: latest stored quote{loaded.priceAsOf ? ` (${dateIN(loaded.priceAsOf.slice(0, 10))})` : ""}.</li>
            {loaded.reportedEps != null && <li>EPS as reported for {loaded.period}: {rs(loaded.reportedEps)}. The calculation below may differ slightly if you change a figure.</li>}
          </ul>
          {loaded.notes.map((n) => <p key={n} className="dcf-note" role="note"><Icon name="info" />{n}</p>)}
        </div>)}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------------------- inputs
/** Task #630 (points 9, 12 and 20): the (i) sits outside the <label>, straight after the label text and its * (a word joiner keeps it on the last word's line); required inputs say so (aria-required); an
 *  invalid input has a red border and aria-invalid, and its message line is always reserved, so an error never pushes the fields below it down. The
 *  field (.eps-f) is what the explanation keeps clear of (lib/floating ownField). */
function Field({ id, label, help, value, onChange, unit, error, hint, required = true }: {
  id: string; label: string; help?: Glossary; value: string; onChange: (v: string) => void; unit?: string; error?: string; hint?: string; required?: boolean;
}) {
  const msgId = error ? `eps-${id}-err` : hint ? `eps-${id}-hint` : undefined;
  return (
    <div className={"dcf-f eps-f" + (error ? " has-err" : "")}>
      <div className="eps-lab"><label htmlFor={"eps-" + id}>{label}{required && <span className="req" aria-hidden="true">*</span>}</label>{help && <>{"\u2060"}<Info g={help} /></>}</div>
      <div className="dcf-in">
        <input id={"eps-" + id} inputMode="decimal" value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={!!error} aria-required={required || undefined} aria-describedby={msgId}
          autoComplete="off" spellCheck={false} maxLength={24} />
        {unit && <span className="unit">{unit}</span>}
      </div>
      <div className="eps-msg">{error ? <p className="dcf-err" id={msgId} role="alert">{error}</p> : hint ? <p className="dcf-hint faint" id={msgId}>{hint}</p> : null}</div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- charts
/** Task #732 (QA Q04, Q09, Q12): round ticks in one unit and one precision (0, 5, 10, 15, 20; ₹100, ₹200; ₹5 lakh Cr, ₹10 lakh Cr), the left margin
 *  sized to the widest tick label so nothing is cut at the card edge or drawn over the next chart, the "Year" title on its own row under the year numbers,
 *  and the expand button in the caption row above the plot (CSS), so it never sits on the highest point. The SVG clips to its own box. */
function Chart({ title, unitLabel, kind, pts, sel, setSel, years, money }: { title: string; unitLabel: string; kind: "bar" | "line"; pts: number[]; sel: number; setSel: (t: number) => void; years: number; money?: boolean }) {
  const top = Math.max(...pts, 0);
  const ax = axisLabels(axisTicks(0, top || 1, 5, String).ticks, money);
  const W = 600, H = 246, L = labelPx(ax.width, 12), R = 12, T = 10, B = 46, iw = W - L - R, ih = H - T - B;
  const max = ax.ticks[ax.ticks.length - 1] || 1;
  const x = (t: number) => (kind === "bar" ? L + (iw * (t + 0.5)) / pts.length : L + (iw * t) / Math.max(1, pts.length - 1)), y = (v: number) => T + ih - (v / max) * ih;
  const step = Math.max(1, Math.ceil(pts.length / 12));
  const bw = Math.min(40, (iw / pts.length) * 0.7);
  const onKey = (e: React.KeyboardEvent) => {
    const k = e.key; if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(k)) return;
    e.preventDefault(); setSel(k === "Home" ? 0 : k === "End" ? years : Math.min(years, Math.max(0, sel + (k === "ArrowRight" ? 1 : -1))));
  };
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W;
    const t = kind === "bar" ? Math.floor(((px - L) / iw) * pts.length) : Math.round(((px - L) / iw) * (pts.length - 1));
    setSel(Math.min(years, Math.max(0, t)));
  };
  return (
    <ChartZoom label={title}>
    <figure className="eps-chart">
      <figcaption><b>{title}</b> <span className="faint">{unitLabel}</span></figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} overflow="hidden" role="group" aria-label={`${title}. Use the left and right arrow keys to read each year.`} tabIndex={0} onKeyDown={onKey} onPointerMove={onMove} onPointerDown={onMove}>
        {ax.ticks.map((v, k) => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="gl" /><text x={L - 6} y={y(v) + 4} textAnchor="end" className="ax">{ax.labels[k]}</text></g>)}
        {kind === "bar"
          ? pts.map((v, t) => <rect key={t} x={x(t) - bw / 2} y={y(v)} width={bw} height={Math.max(0, T + ih - y(v))} className={t === sel ? "bar on" : "bar"} />)
          : <><polyline points={pts.map((v, t) => `${x(t)},${y(v)}`).join(" ")} className="ln" fill="none" />{pts.map((v, t) => (pts.length <= 16 || t === sel) && <circle key={t} cx={x(t)} cy={y(v)} r={t === sel ? 5 : 3} className={t === sel ? "dot on" : "dot"} />)}</>}
        <line x1={x(sel)} x2={x(sel)} y1={T} y2={T + ih} className="cur" />
        {pts.map((_, t) => t % step === 0 && <text key={t} x={x(t)} y={T + ih + 17} textAnchor="middle" className="ax">{t}</text>)}
        <text x={L + iw / 2} y={H - 5} textAnchor="middle" className="ax ax-t">Year</text>
      </svg>
    </figure>
    </ChartZoom>
  );
}
/** Tick labels in one unit and one precision, chosen from the axis top: "0, 5, 10, 15, 20"; "₹0, ₹100, ₹200"; "₹0, ₹5 lakh Cr, ₹10 lakh Cr". */
export function axisLabels(ticks: number[], money = false): { ticks: number[]; labels: string[]; width: number } {
  const top = Math.max(...ticks, 0);
  const [div, unit] = top >= 1e12 ? [1e12, " lakh Cr"] : top >= 1e7 ? [1e7, " Cr"] : top >= 1e5 ? [1e5, " L"] : [1, ""];
  const d = [0, 1, 2].find((k) => ticks.every((t) => Math.abs(Math.round((t / div) * 10 ** k) - (t / div) * 10 ** k) < 1e-6)) ?? 2;
  const labels = ticks.map((t) => (t === 0 ? (money ? "₹0" : "0") : (money ? "₹" : "") + nf(t / div, d) + unit));
  return { ticks, labels, width: Math.max(...labels.map((l) => l.length)) };
}

// ------------------------------------------------------------------------------------------------------------- CSV
function exportCsv(f: Form, rows: (string | number)[][]) {
  const lines: (string | number)[][] = [["FinLit P/E, EPS & PEG calculator", f.sym || "custom inputs", new Date().toISOString().slice(0, 10)], [], ...rows];
  const csv = lines.map((r) => r.map((c) => { const s = csvText(String(c)); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; }).join(",")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
  a.download = `finlit-eps-${f.sym || "custom"}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

// ------------------------------------------------------------------------------------------------------------- tabs and how to use (task #184)
const TABS = [
  // task #630 (point 3): tab 1 holds no scenario tables, so it is "Inputs"; the two Scenario analysis tables are in tab 2, now "Scenarios & valuation"
  { id: "inputs", label: "Inputs", about: "Enter the company's net profit, preference dividends, share count and price, plus your expected EPS growth. Calculates EPS, P/E, PEG and the implied 5-year EPS." },
  { id: "valuation", label: "Scenarios & valuation", about: "The two scenario tables (PEG at other EPS growth rates, and the indicative price at other P/E multiples), then the projected EPS and implied price at your target P/E." },
  { id: "sensitivity", label: "Sensitivity", about: "Shows how the implied price and return move when growth or the target P/E changes, so you can see which input matters most." },
  { id: "charts", label: "Charts", about: "Turns the same numbers into charts of EPS and the implied price year by year, and sets the Bear, Base and Bull cases side by side." },
  { id: "export", label: "Export", about: "Copy a link that opens these inputs, download the results as a CSV for Excel, or print them or save them as a PDF." },
] as const;
type TabId = (typeof TABS)[number]["id"];
const tabFrom = (v: string | null): TabId => (TABS.find((t) => t.id === v)?.id ?? "inputs");
const HOW_TO = [
  ["Enter company details", "Add net profit, preference dividends, share count and current share price. Choose Basic or Diluted EPS."],
  ["Set your growth assumption", "Enter expected annual EPS growth or select a quick percentage to explore scenarios."],
  ["Explore valuation and sensitivity", "Review EPS, P/E and PEG, compare valuation multiples and test different growth assumptions."],
  ["Visualise and export", "Explore charts, compare Bear, Base and Bull scenarios, and download or share your results."],
] as const;

/** "How to use": collapsed by default; opens a short numbered panel under the title and closes on a second click. */
export function HowToUse({ onTour }: { onTour?: () => void } = {}) {
  const [open, setOpen] = useState(false);
  return (<>
    <button type="button" className={"eps-howto" + (open ? " on" : "")} aria-expanded={open} aria-controls="eps-howto-p" onClick={() => setOpen((o) => !o)}>
      <Icon name="info" />How to use<span className="eps-caret" aria-hidden="true">▾</span></button>
    <ol id="eps-howto-p" className="eps-howp" hidden={!open} aria-label="How to use the calculator">
      {HOW_TO.map(([h, t], i) => <li key={h}><span className="eps-hn" aria-hidden="true">{i + 1}</span><span><b>{h}</b><span>{t}</span></span></li>)}
      {/* task #732: the guided tour stays here to replay it */}
      {onTour && <li className="eps-howtour"><span className="eps-hn" aria-hidden="true">▶</span><span><b>Tour</b><span><button type="button" className="eps-fixl" onClick={() => { setOpen(false); onTour(); }}>Take the 30-second tour</button></span></span></li>}
    </ol>
  </>);
}

/** "What your growth assumption tells you" (task #205): collapsed by default, directly under the results tiles. One row per result: whether growth moves it,
 *  which way from the previous rate, the change, and why in one line. Updates as the inputs change. */
const ARROW = { up: "▲ Increases", down: "▼ Decreases", same: "= Unchanged", na: "" } as const;
export function GrowthTells({ t }: { t: Tells }) {   // task #630: the count comes from the rows shown, and `basis` says what they are compared with
  const [open, setOpen] = useState(false);
  return (
    <div className={"eps-gt" + (open ? " on" : "")}>
      <button type="button" className="eps-gtb" aria-expanded={open} aria-controls="eps-gt-p" onClick={() => setOpen((o) => !o)}>
        <Icon name="info" /><span>What your growth assumption tells you</span><span className="eps-caret" aria-hidden="true">▾</span></button>
      <div id="eps-gt-p" className="eps-gtp" hidden={!open} aria-live="polite">
        <p className="eps-gth">{t.headline}</p>
        {t.basis && <p className="eps-gtbase">{t.basis}</p>}
        <ul className="eps-gtl">
          {t.rows.map((r) => (
            <li key={r.key} className={"eps-gtr " + (r.affected ? "aff" : "fix")} data-dir={r.dir}>
              <div className="eps-gtm"><b>{r.metric}</b><span className={"eps-gtt " + (r.affected ? "aff" : "fix")}>{r.affected ? "Moves with growth" : "Not affected by growth"}</span></div>
              <div className="eps-gtv">
                {r.dir !== "na" && <span className={"eps-gtd " + r.dir}>{ARROW[r.dir]}</span>}
                <span className="eps-gtn">{r.before != null && <><span className="faint">{r.before}</span> → </>}<b>{r.now}</b></span>
                <span className="eps-gtc">{r.change}</span>
              </div>
              <p className="eps-gtw">{r.why}</p>
            </li>))}
        </ul>
        <p className="faint eps-gtf">The comparison keeps today's company inputs fixed, so it shows only what the growth rate itself changes. A scenario, not a forecast.</p>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- page
export function EpsCalculatorPage() {
  useDocTitle("P/E, EPS & PEG calculator", "Earnings per share, P/E and a future-price scenario: basic or diluted EPS, PEG, 5-year growth and P/E scenarios, Bear/Base/Bull cases and a sensitivity grid.");
  const { toast } = useUI();
  const [sp, setSp] = useSearchParams();
  const [form, setForm] = useState<Form>(() => fromParams(sp));
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [sel, setSel] = useState(0);
  const [gridMode, setGridMode] = useState<"price" | "return">("price");
  const [tab, setTab] = useState<TabId>(() => tabFrom(sp.get("tab")));
  const top = useRef<HTMLDivElement>(null), tabBtns = useRef<(HTMLButtonElement | null)[]>([]);
  const tourRef = useRef<(() => void) | null>(null);
  const address = useMemo(() => { const p = toParams(form); if (tab !== "inputs") p.set("tab", tab); return p.toString(); }, [form, tab]);
  useAddressSync(address, setSp, 300);   // task #683: only once the visitor changes something
  // switching tabs keeps every value; when the bar is stuck to the top, the new tab opens at its start instead of mid-page
  const go = (id: TabId, focus = false) => {
    setTab(id);
    if (focus) tabBtns.current[TABS.findIndex((t) => t.id === id)]?.focus();
    const el = top.current;
    if (el && el.getBoundingClientRect().top < 0) el.scrollIntoView?.({ block: "start", behavior: typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  // on a phone the bar scrolls sideways: keep the open tab in view, and fade an edge that has more tabs past it
  const bar = useRef<HTMLDivElement>(null);
  const [edge, setEdge] = useState({ l: false, r: false });
  const edges = () => { const el = bar.current; if (el) setEdge({ l: el.scrollLeft > 2, r: el.scrollLeft + el.clientWidth < el.scrollWidth - 2 }); };
  useEffect(() => {
    const el = bar.current, t = tabBtns.current[TABS.findIndex((x) => x.id === tab)]?.parentElement;
    if (el && t && el.scrollWidth > el.clientWidth) { const l = t.offsetLeft - el.offsetLeft; if (l < el.scrollLeft || l + t.offsetWidth > el.scrollLeft + el.clientWidth) el.scrollLeft = Math.max(0, l - 24); }
    edges();
  }, [tab]);
  useEffect(() => { window.addEventListener("resize", edges); return () => window.removeEventListener("resize", edges); }, []);
  const onTabKey = (e: React.KeyboardEvent) => {
    const i = TABS.findIndex((t) => t.id === tab), k = e.key;
    const j = k === "ArrowRight" ? (i + 1) % TABS.length : k === "ArrowLeft" ? (i + TABS.length - 1) % TABS.length : k === "Home" ? 0 : k === "End" ? TABS.length - 1 : -1;
    if (j < 0) return;
    e.preventDefault(); go(TABS[j].id, true);
  };
  const set = <K extends keyof Form>(k: K) => (v: Form[K]) => setForm((f) => ({ ...f, [k]: v }));
  const diluted = form.m === "d";

  // ---- section 1
  const a = useMemo(() => {
    const np = parseNum(form.np), pd = form.pd.trim() === "" ? 0 : parseNum(form.pd), sh = parseNum(diluted ? form.ds : form.sh), px = parseNum(form.px);
    const errs = checkInputs(np, pd, sh, px, diluted);   // task #630: caps per field (point 7), one message per rule (point 12)
    const e = errs.np || errs.pd || errs.sh ? null : epsOf(np, pd, sh);
    return { np, pd, sh, px, errs, e, pe: errs.px ? { value: null, reason: errs.px } : peOf(px, e) };
  }, [form.np, form.pd, form.sh, form.ds, form.px, diluted]);

  // ---- section 2
  const n = parseNum(form.n);
  const base: Case = { growth: parseNum(form.g), targetPe: parseNum(form.pe) };
  const bear: Case = { growth: parseNum(form.bg), targetPe: parseNum(form.bp) }, bull: Case = { growth: parseNum(form.ug), targetPe: parseNum(form.up) };
  const chk = checkCase(base, n);
  const proj = project(a.e, a.px, base, n);
  const cases = [{ k: "bear", label: "Bear", c: bear, gk: "bg", pk: "bp" }, { k: "base", label: "Base", c: base, gk: "g", pk: "pe" }, { k: "bull", label: "Bull", c: bull, gk: "ug", pk: "up" }] as const;
  const whyNone = a.e == null ? "Complete the four company inputs in the Inputs tab first." : a.e <= 0 ? "Not meaningful: EPS is zero or negative, so growing it by a percentage does not describe a business." : !(a.px > 0) ? "Enter a share price above zero." : !chk.ok ? "Fix the assumptions to see the scenario." : "";
  const pts = useMemo(() => (proj && a.e ? path(a.e, base, n) : null), [proj, a.e, base.growth, base.targetPe, n]);   // eslint-disable-line react-hooks/exhaustive-deps
  const selYear = Math.min(sel, Number.isInteger(n) ? n : 0);
  // task #732 (QA Q03 and "One standard": the DCF's "Worth a second look" on every calculator): extreme but allowed assumptions are named, never blocked
  const unusual: string[] = [];
  if (chk.ok && base.growth > 30) unusual.push(`${nf(base.growth, base.growth % 1 ? 2 : 0)}% a year for ${n} ${n === 1 ? "year" : "years"} multiplies EPS by ${countC(Math.pow(1 + base.growth / 100, n))} times; few companies sustain that.`);
  if (chk.ok && base.targetPe > 100) unusual.push(`A target P/E of ${nf(base.targetPe, base.targetPe % 1 ? 1 : 0)}x is above what almost every listed company trades at.`);
  const gOk = isGrowthValid(base.growth);   // task #630 (point 2): the one growth check, for PEG, the 5Y EPS, the tables, the cases and the explainer
  const peg = pegOf(a.pe.value, base.growth);
  const eps5 = a.e != null && a.e > 0 && gOk ? futureEps(a.e, base.growth, 5) : null;
  // task #205: the previous growth rate is the last one that stayed put for half a second, so typing "15" is not read as a change to "1" first
  const gNow = gOk ? base.growth : null;
  const [gSet, setGSet] = useState<{ cur: number | null; prev: number | null }>(() => ({ cur: gNow, prev: null }));
  useEffect(() => { if (gNow == null || gNow === gSet.cur) return; const h = window.setTimeout(() => setGSet((s) => ({ cur: gNow, prev: s.cur })), 500); return () => window.clearTimeout(h); }, [gNow, gSet.cur]);
  // task #630 (point 5): before any change the comparison is against 0% growth, and the panel says so
  const tells = growthTells(a.e, a.pe.value, gNow, (gNow != null && gNow !== gSet.cur ? gSet.cur : gSet.prev) ?? 0);
  // scenario tables (task #155): growth rows are the quick picks plus the user's own rate; P/E rows are fixed multiples plus today's P/E
  const scenOk = a.e != null && a.e > 0 && a.px > 0 && !a.errs.px;
  const scenWhy = a.e == null || a.errs.px ? "Complete the company inputs to see the scenarios." : "Not meaningful: EPS is zero or negative, so growth rates and P/E multiples do not describe a price.";
  const gScen = [...new Set([...PICKS, ...(gOk ? [base.growth] : [])])].sort((x, y) => x - y);
  // task #630 (point 4): today's P/E is marked on its grid step when it rounds to one (30.00x) instead of a second 30.00x row
  const peNow = a.pe.value, peStep = peNow == null ? undefined : PE_ROWS.find((m) => Math.abs(m - peNow) < 0.005);
  const peScen = [...PE_ROWS.map((m) => (m === peStep ? { m: peNow as number, cur: true } : { m, cur: false })), ...(peNow != null && peStep == null ? [{ m: peNow, cur: true }] : [])]
    .sort((x, y) => x.m - y.m || Number(x.cur) - Number(y.cur));
  const gCols = aroundFit(base.targetPe, base.targetPe >= 20 ? 5 : 2.5, 5, 0.5, LIMITS.peMax), gRows = aroundFit(base.growth, 3, 5, LIMITS.growthMin, LIMITS.growthMax);   // task #732 (Q08): always 5 × 5
  const grid = useMemo(() => (proj ? sensitivity(a.e, a.px, gRows, gCols, n) : null), [proj, a.e, a.px, n, base.growth, base.targetPe]);   // eslint-disable-line react-hooks/exhaustive-deps

  const onLoad = (patch: Partial<Form>, info: Loaded) => { setForm((f) => ({ ...f, ...patch })); setLoaded(info); };
  const copyLink = async () => { try { await navigator.clipboard.writeText(location.href); toast("Link copied: it opens the calculator with these inputs."); } catch { toast("Copy the address from the browser bar."); } };
  const reset = () => { setForm(DEFAULT); setLoaded(null); setSel(0); };
  // Deselect (task #156): the figures that came from the company go back to the starting example; the scenario typed below (growth, P/E, years, cases) stays.
  const clearCompany = () => { setForm((f) => ({ ...f, ...COMPANY_DEFAULTS })); setLoaded(null); setSel(0); if (sp.get("load")) { const n = new URLSearchParams(sp); n.delete("load"); setSp(n, { replace: true }); } };
  const csv = () => exportCsv(form, [["Input", "Value"], ["Net profit (Rs Cr)", a.np], ["Preference dividends (Rs Cr)", a.pd], [diluted ? "Diluted weighted average shares (crore)" : "Weighted average shares (crore)", a.sh],
    ["Current share price (Rs)", a.px], ["EPS measure", diluted ? "diluted" : "basic"], ["EPS growth %", base.growth], ["Target P/E (x)", base.targetPe], ["Years", n], [],
    ["Result", "Value"], ["EPS (Rs)", a.e == null ? "" : fix2(a.e)], ["Current P/E (x)", a.pe.value == null ? "not meaningful" : fix2(a.pe.value)],
    ["Projected EPS (Rs)", proj ? fix2(proj.eps) : ""], ["Implied future price (Rs)", proj ? fix2(proj.price) : ""], ["Potential price return %", proj ? fix2(proj.returnPct) : ""], [],
    ["Case", "Growth %", "Target P/E", "Projected EPS", "Implied price", "Return %"],
    ...cases.map(({ label, c }) => { const p = project(a.e, a.px, c, n); return [label, c.growth, c.targetPe, p ? fix2(p.eps) : "", p ? fix2(p.price) : "", p ? fix2(p.returnPct) : ""]; }),
    [], ["Year", "EPS (Rs)", "Implied price (Rs)"], ...(pts ?? []).map((p) => [p.year, fix2(p.eps), fix2(p.price)]), [],
    ["Price return excludes dividends, taxes and transaction costs. Scenario calculation, not a price forecast. Information only, not investment advice."]]);
  const slider = Number.isInteger(n) ? Math.min(LIMITS.yearsMax, Math.max(LIMITS.yearsMin, n)) : 5;
  const Pc = (v: number, k: string) => <span className={k}>{pctText(v)}</span>;

  // Task #630 (points 2, 6, 7, 12, 13, 15): the four results as data. Each is a figure, or "—" with one short reason (the field's own message when a field is
  // wrong); the working uses the precision the figure shows. The cards, the key-results strip and the explainer's count all read this.
  const epsErr = a.errs.np || a.errs.pd || a.errs.sh;
  // Task #732 (QA Q05): a card whose input is filled but out of range names the field to fix ("Fix net profit"), and pressing it opens the Inputs tab on
  // that field; "Complete the inputs" is said only when the field is really empty ("Enter net profit").
  const NAME: Record<FieldKey, string> = { np: "net profit", pd: "preference dividends", sh: diluted ? "diluted shares" : "shares", px: "share price" };
  const fixOf = (keys: FieldKey[]): Fix | null => {
    const k = keys.find((x) => a.errs[x]); if (!k) return null;
    const raw = k === "sh" ? (diluted ? form.ds : form.sh) : form[k];
    return { k, name: NAME[k], text: `${raw.trim() === "" ? "Enter" : "Fix"} ${NAME[k]}` };
  };
  const focusField = (k: FieldKey) => {
    go("inputs");
    requestAnimationFrame(() => { const el = document.getElementById("eps-" + (k === "sh" && diluted ? "ds" : k)); el?.scrollIntoView?.({ block: "center" }); el?.focus(); });
  };
  const fixE = fixOf(["np", "pd", "sh"]), fixP = fixOf(["np", "pd", "sh", "px"]);
  const results = [
    { k: "eps", strip: "EPS", value: a.e == null ? null : rs(a.e), neg: a.e != null && a.e < 0, short: fixE?.text ?? "Complete the inputs", fix: fixE,
      reason: epsErr ?? "Complete the inputs", working: a.e == null ? null : `(${numText(a.np)} − ${numText(a.pd)}) ÷ ${numText(a.sh)} · ${diluted ? "Diluted" : "Basic"}${a.e < 0 ? ", a loss per share" : ""}` },
    { k: "pe", strip: "P/E", value: a.pe.value == null ? null : mult(a.pe.value), neg: false, short: fixP?.text ?? (a.e == null ? "Complete the inputs" : "Not meaningful"), fix: fixP,
      reason: epsErr ?? a.errs.px ?? (a.e != null && a.e < 0 ? "Not meaningful: EPS is negative (a loss per share)." : a.e === 0 ? "Not meaningful: EPS is zero." : a.pe.reason ?? ""),
      working: a.pe.value == null ? null : `Price ÷ EPS (${numText(a.px)} ÷ ${moneyNum(a.e)})` },
    { k: "peg", strip: "PEG", value: peg.value == null ? null : ratioText(peg.value), neg: false, fix: fixP,
      short: fixP?.text ?? (a.e == null ? "Complete the inputs" : a.pe.value != null && !gOk ? "Check the growth" : "Not meaningful"),
      reason: epsErr ?? a.errs.px ?? peg.reason ?? "", working: peg.value == null ? null : `P/E ÷ growth (${ratioText(a.pe.value)} ÷ ${rateText(base.growth)})` },
    { k: "eps5", strip: "5Y EPS", value: eps5 == null ? null : rs(eps5), neg: false, fix: fixE, short: fixE?.text ?? (a.e == null ? "Complete the inputs" : a.e <= 0 ? "Not meaningful" : "Check the growth"),
      reason: epsErr ?? (a.e != null && a.e <= 0 ? "Not meaningful: EPS is zero or negative." : chk.growth ?? ""), working: eps5 == null ? null : <>{moneyNum(a.e)} × (1 + {rateText(base.growth)}%)<sup>5</sup></> },
  ] as const;
  const card = (k: (typeof results)[number]["k"]) => results.find((r) => r.k === k)!;
  const out = (k: (typeof results)[number]["k"]) => {
    const r = card(k);
    return r.value == null ? <><b className="na">—</b><small className="eps-why">{r.reason}</small>{r.fix && <button type="button" className="eps-fixl" onClick={() => focusField(r.fix!.k)}>Go to {r.fix.name}</button>}</>
      : <><b className={r.neg ? "down" : ""}>{r.value}</b><small>{r.working}</small></>;
  };
  return (
    <>
      <PageHeader wrap plan="free" title="P/E, EPS & PEG calculator" art="calculator" links={["/dcf-calculator", "/sip-calculator", "/research"]}
        titleAside={<><CalcTour id="eps" name="P/E, EPS & PEG calculator" steps={TOURS.eps} openRef={tourRef} /><HowToUse onTour={() => tourRef.current?.()} /></>}
        description="EPS, P/E and PEG from four numbers, and the price a future EPS and target P/E would imply." />
      <div className="wrap dcf eps">
        <div ref={top} className="eps-anchor" aria-hidden="true" />
        {/* task #630 (point 11): the tab bar sticks only inside the calculator (tabs, strip and panels); it lets go before the disclaimer and the FAQ */}
        <div className="eps-calc">
        <div ref={bar} className={"eps-tabs" + (edge.l ? " fl" : "") + (edge.r ? " fr" : "")} role="tablist" aria-label="Calculator sections" onKeyDown={onTabKey} onScroll={edges}>
          {TABS.map((t, i) => (
            <div key={t.id} className={"eps-tab" + (tab === t.id ? " on" : "")} role="presentation">
              <button type="button" role="tab" id={"eps-t-" + t.id} aria-selected={tab === t.id} aria-controls={"eps-p-" + t.id} tabIndex={tab === t.id ? 0 : -1}
                ref={(el) => { tabBtns.current[i] = el; }} onClick={() => go(t.id)}><span className="eps-tn" aria-hidden="true">{i + 1}</span>{t.label}</button>
              <Info g={{ key: "tab-" + t.id, label: `the ${t.label} tab`, what: t.about } as Glossary} />
            </div>))}
        </div>
        <ul className="eps-kpis" aria-label="Key results">
          {results.map((x) => <li key={x.k}><span>{x.strip}</span>{x.value != null ? <b className={x.neg ? "down" : ""}>{x.value}</b>
            : x.fix ? <button type="button" className="eps-fix na" onClick={() => focusField(x.fix!.k)} aria-label={`${x.strip}: ${x.short}. Go to the field`}>—<small>{x.short}</small></button>
            : <b className="na">—<small>{x.short}</small></b>}</li>)}
        </ul>

        <div role="tabpanel" id="eps-p-inputs" aria-labelledby="eps-t-inputs" className="eps-panel" hidden={tab !== "inputs"}>
          <CompanyLoader initial={sp.get("load") === "1" && form.sym ? form.sym : null} loaded={loaded} onLoad={onLoad} onClear={clearCompany} />

          <div className="eps-top">
            <section className="card eps-box" aria-labelledby="eps-1-h">
              <div className="eps-boxh">
                <h2 id="eps-1-h"><span className="eps-no" aria-hidden="true">1</span>Company inputs</h2>
                <div className="eps-measure" role="group" aria-label="EPS measure">
                  <span>EPS measure:</span>
                  <span className="eps-seg">
                    <button type="button" className={!diluted ? "on" : ""} aria-pressed={!diluted} onClick={() => set("m")("b")}>Basic</button>
                    <button type="button" className={diluted ? "on" : ""} aria-pressed={diluted} onClick={() => setForm((f) => ({ ...f, m: "d", ds: f.ds.trim() === "" ? f.sh : f.ds }))}>Diluted</button>
                  </span>
                  <Info g={diluted ? HELP.diluted : HELP.basic} />
                </div>
              </div>
              <div className="dcf-grid eps-ingrid">
                <Field id="np" label="Net profit (₹ crore)" help={HELP.np} value={form.np} onChange={set("np")} error={a.errs.np} />
                <Field id="pd" label="Preference dividends (₹ crore)" help={HELP.pref} value={form.pd} onChange={set("pd")} error={a.errs.pd} required={false}
                  hint={!a.errs.np && !a.errs.pd && a.pd > 0 && a.pd > a.np ? "Preference dividends are above net profit, so earnings for ordinary shareholders are negative." : undefined} />
                {diluted
                  ? <Field id="ds" label="Diluted weighted average shares (crore)" help={HELP.dshares} value={form.ds} onChange={set("ds")} error={a.errs.sh} />
                  : <Field id="sh" label="Weighted average shares (crore)" help={HELP.shares} value={form.sh} onChange={set("sh")} error={a.errs.sh} />}
                <Field id="px" label="Current share price (₹)" help={HELP.px} value={form.px} onChange={set("px")} error={a.errs.px} />
              </div>
              <p className="faint eps-inote">Net profit is profit attributable to the owners of the company (negative for a loss). Leave preference dividends at 0 if there are none. {diluted ? "Diluted shares include shares that options and convertibles could create." : "Shares are ordinary shares, each counted for the part of the year it existed."}</p>
            </section>

            <section className="card eps-box" aria-labelledby="eps-g-h">
              <div className="eps-boxh"><h2 id="eps-g-h"><span className="eps-no" aria-hidden="true">2</span>EPS growth assumption</h2></div>
              <div className="eps-grow">
                <Field id="g5" label="Expected EPS growth (CAGR) for the next 5 years" help={HELP.cagr} value={form.g} onChange={set("g")} unit="%" error={chk.growth} />
                <div className="eps-picks" role="group" aria-label="Quick pick growth">
                  <span className="faint">Quick pick:</span>
                  {PICKS.map((v) => <button key={v} type="button" className={base.growth === v ? "on" : ""} aria-pressed={base.growth === v} onClick={() => set("g")(String(v))}>{v}%</button>)}
                </div>
              </div>
              <p className="faint eps-inote">A scenario assumption, not a forecast. It is also the Base growth in the Scenarios & valuation tab, so changing one changes the other.</p>
            </section>
          </div>

          <section className="card" aria-labelledby="eps-r-h">
            <h2 id="eps-r-h"><span className="eps-ico" aria-hidden="true"><Icon name="bars" /></span>Calculated results</h2>
            <div className="eps-res" aria-live="polite">
              <div className="eps-tile"><span className="eps-ti" aria-hidden="true"><Icon name="coins" /></span><div><span>EPS (₹) <Info g={HELP.eps} /></span>{out("eps")}</div></div>
              <div className="eps-tile"><span className="eps-ti" aria-hidden="true"><Icon name="bars" /></span><div><span>P/E ratio <Info g={HELP.pe} /></span>{out("pe")}</div></div>
              <div className="eps-tile"><span className="eps-ti" aria-hidden="true"><Icon name="growth" /></span><div><span>PEG ratio <Info g={HELP.peg} /></span>{out("peg")}</div></div>
              {/* task #630 (point 14): a calendar, not the spinner-like spark; its own (i); the same background as the other three */}
              <div className="eps-tile"><span className="eps-ti" aria-hidden="true"><Icon name="calendar" /></span><div><span>Implied 5Y EPS (₹) <Info g={HELP.eps5} /></span>{out("eps5")}</div></div>
            </div>
            <GrowthTells t={tells} />
            {a.e != null && a.pd > 0 && a.np - a.pd < 0 && a.np >= 0 && <p className="dcf-note" role="note"><Icon name="info" />Preference dividends are larger than net profit, so nothing is left for ordinary shareholders and EPS is negative.</p>}
            <p className="faint eps-formula">EPS = (Net profit − Preference dividends) ÷ weighted average basic or diluted shares, as selected. PEG uses the growth rate you assume, not a history, and says nothing where growth is zero or negative or the P/E is not meaningful. FinLit's PEG on company pages uses 5-year profit growth instead.</p>
          </section>
        </div>

        <div role="tabpanel" id="eps-p-valuation" aria-labelledby="eps-t-valuation" className="eps-panel" hidden={tab !== "valuation"}>
          <div className="eps-scen">
            <section className="card" aria-labelledby="eps-s1-h">
              <h2 id="eps-s1-h"><span className="eps-ico" aria-hidden="true"><Icon name="line" /></span><span>Scenario analysis: EPS growth and PEG<small className="faint">How PEG changes with different EPS growth rates{a.pe.value != null ? ` (P/E held at ${mult(a.pe.value)})` : ""}</small></span></h2>
              {scenOk ? <div className="eps-tw"><table className="eps-st"><caption className="sr-only">Implied EPS in year 5 and PEG for each EPS growth rate</caption>
                <thead><tr><th scope="col">EPS growth (CAGR, 5Y)</th><th scope="col" className="num">Implied EPS (₹, year 5)</th><th scope="col" className="num">PEG ratio</th></tr></thead>
                <tbody>{gScen.map((r) => { const pg = pegOf(a.pe.value, r), on = r === base.growth; return (
                  <tr key={r} className={on ? "cur" : ""}><th scope="row">{nf(r, r % 1 ? 1 : 0)}%{on && " (Base)"}</th><td className="num">{moneyNum(futureEps(a.e as number, r, 5))}</td>
                    <td className="num"><span className="eps-pill">{pg.value == null ? "—" : ratioText(pg.value)}</span></td></tr>); })}</tbody></table></div>
                : <p className="dcf-note" role="note"><Icon name="info" />{scenWhy}</p>}
            </section>
            <section className="card" aria-labelledby="eps-s2-h">
              <h2 id="eps-s2-h"><span className="eps-ico" aria-hidden="true"><Icon name="layers" /></span><span>Scenario analysis: P/E and implied price<small className="faint">Indicative share price at different P/E multiples{a.e != null && a.e > 0 ? ` (EPS = ${rs(a.e)})` : ""}</small></span></h2>
              {scenOk ? <div className="eps-tw"><table className="eps-st"><caption className="sr-only">Implied share price at each P/E multiple and its difference from today's price</caption>
                <thead><tr><th scope="col">P/E multiple</th><th scope="col" className="num">Implied price (₹)</th><th scope="col" className="num">vs current {rs(a.px)}</th></tr></thead>
                <tbody>{peScen.map(({ m, cur }) => { const price = m * (a.e as number), d = priceReturn(price, a.px); return (
                  <tr key={m + (cur ? "c" : "")} className={cur ? "cur" : ""}><th scope="row">{mult(m)}{cur && " (Current)"}</th><td className="num">{moneyNum(price)}</td>
                    <td className="num">{cur ? "—" : <span className={"eps-pill " + (d > 0 ? "up" : d < 0 ? "down" : "")}>{pctText(d)}</span>}</td></tr>); })}</tbody></table></div>
                : <p className="dcf-note" role="note"><Icon name="info" />{scenWhy}</p>}
            </section>
          </div>
          <p className="faint eps-scnote">Both tables apply simple arithmetic to your inputs: they describe what each assumption implies, not what will happen. Prices exclude dividends, taxes and costs.</p>

          <section className="card" aria-labelledby="eps-2-h">
            {/* task #630 (point 18): no "3." here; the tab numbers are the only numbering, and this heading matches the two above it */}
            <h2 id="eps-2-h"><span className="eps-ico" aria-hidden="true"><Icon name="calendar" /></span>Future EPS & valuation</h2>
            <div className="dcf-grid">
              <Field id="g" label="Annual EPS growth (%)" help={HELP.growth} value={form.g} onChange={set("g")} unit="%" error={chk.growth} hint={`A scenario assumption, from ${LIMITS.growthMin}% to ${LIMITS.growthMax}%.`} />
              <Field id="pe" label="Target P/E multiple (x)" help={HELP.target} value={form.pe} onChange={set("pe")} unit="x" error={chk.targetPe} hint="The multiple assumed at the end of the period." />
              <div className={"dcf-f eps-f" + (chk.years ? " has-err" : "")}>
                <div className="eps-lab"><label htmlFor="eps-n">Projection period (years)<span className="req" aria-hidden="true">*</span></label></div>
                <div className="eps-years">
                  <input type="range" min={LIMITS.yearsMin} max={LIMITS.yearsMax} step={1} value={slider} aria-label="Projection period in years, slider" onChange={(e) => set("n")(e.target.value)} />
                  <div className="dcf-in"><input id="eps-n" inputMode="numeric" value={form.n} onChange={(e) => set("n")(e.target.value)} aria-invalid={!!chk.years} aria-required="true" aria-describedby={chk.years ? "eps-n-err" : undefined} maxLength={3} /><span className="unit">yrs</span></div>
                </div>
                <div className="eps-msg">{chk.years && <p className="dcf-err" id="eps-n-err" role="alert">{chk.years}</p>}</div>
              </div>
            </div>
            {whyNone && <p className="dcf-note" role="note"><Icon name="info" />{whyNone}</p>}
            {proj && unusual.length > 0 && <div className="dcf-note eps-warn" role="note"><Icon name="info" /><span><b>Worth a second look: allowed, but unusual.</b> {unusual.join(" ")}</span></div>}
            <div className="dcf-sum eps-sum eps-sum3" aria-live="polite">
              <div className="dcf-k"><span>Projected EPS after {chk.years ? "— years" : `${n} ${n === 1 ? "year" : "years"}`}</span><b>{proj ? rs(proj.eps) : "—"}</b><small>current EPS × (1 + g)<sup>n</sup></small></div>
              <div className="dcf-k"><span>Implied future share price <Info g={HELP.implied} /></span><b>{proj ? rs(proj.price) : "—"}</b><small>projected EPS × target P/E</small></div>
              <div className="dcf-k"><span>Potential price return</span><b className={proj ? (proj.returnPct >= 0 ? "up" : "down") : ""}>{proj ? pctText(proj.returnPct) : "—"}</b><small>over the whole period</small></div>
            </div>
            <p className="faint">Price return excludes dividends, taxes and transaction costs. This is a scenario calculation, not a price forecast.</p>
            <div className="dcf-opts"><button className="btn sm ghost" type="button" onClick={reset}>Reset</button></div>
          </section>
        </div>

        <div role="tabpanel" id="eps-p-sensitivity" aria-labelledby="eps-t-sensitivity" className="eps-panel" hidden={tab !== "sensitivity"}>
          {proj && pts ? (<>
            <section className="card" aria-labelledby="eps-sens-h">
              <h2 id="eps-sens-h">Sensitivity</h2>
              <div className="dcf-opts eps-gridopts"><label className="dcf-tog">Show: <select value={gridMode} onChange={(e) => setGridMode(e.target.value as "price" | "return")}><option value="price">Implied future price (₹)</option><option value="return">Potential price return (%)</option></select></label></div>
              {grid && <div className="dcf-sens"><div className="eps-tw"><table><caption className="sr-only">{gridMode === "price" ? "Implied future price" : "Potential price return"} for each EPS growth rate (rows) and target P/E (columns) after {n} years</caption>
                <thead><tr><th scope="col">Growth ↓ · Target P/E →</th>{gCols.map((c) => <th key={c} scope="col" className={"num" + (c === base.targetPe ? " cur" : "")}>{nf(c, c % 1 ? 1 : 0)}x</th>)}</tr></thead>
                <tbody>{gRows.map((rv, i) => <tr key={rv}><th scope="row" className={rv === base.growth ? "cur" : ""}>{nf(rv, rv % 1 ? 1 : 0)}%</th>
                  {grid[i].map((cell, j) => <td key={j} className={"num " + (cell ? (cell.returnPct > 0 ? "s-gain" : cell.returnPct < 0 ? "s-loss" : "") : "") + (rv === base.growth && gCols[j] === base.targetPe ? " base" : "")}
                    title={cell ? `${rs(cell.price)}, ${pctText(cell.returnPct)}` : undefined}>{cell ? (gridMode === "price" ? rs(cell.price) : pctText(cell.returnPct)) : "—"}</td>)}</tr>)}</tbody></table></div>
                <p className="faint">Outlined cell: your case. Green with a plus sign: a price above today's; red with a minus sign: below. Rows are EPS growth a year, columns the target P/E, after {n} years.</p></div>}
            </section>

          </>) : (
            <p className="dcf-note" role="note"><Icon name="info" />{whyNone}</p>)}
        </div>

        <div role="tabpanel" id="eps-p-charts" aria-labelledby="eps-t-charts" className="eps-panel" hidden={tab !== "charts"}>
          {proj && pts ? (<>
            <section className="card" aria-labelledby="eps-ch-h">
              <h2 id="eps-ch-h">Year by year</h2>
              <div className="eps-charts">
                <Chart title="Projected EPS" unitLabel="₹ per share" kind="bar" pts={pts.map((p) => p.eps)} sel={selYear} setSel={setSel} years={n} />
                <Chart title="Implied price path" unitLabel={`₹, at a ${nf(base.targetPe, 1)}x P/E each year`} kind="line" pts={pts.map((p) => p.price)} sel={selYear} setSel={setSel} years={n} />
              </div>
              <p className="eps-read" aria-live="polite">Year {selYear}{selYear === 0 ? " (today)" : ""}: EPS <b>{rs(pts[selYear].eps)}</b> · Implied price <b>{rs(pts[selYear].price)}</b>{selYear > 0 && <> · {capFirst(pctText(((pts[selYear].price / a.px) - 1) * 100))} on today's price</>}</p>
              <p className="faint">Hover, touch or use the arrow keys on a chart to read a year. The price path applies the same target P/E to every year's EPS, so it is not a forecast of where the price will be along the way.</p>
            </section>

            <section className="card" aria-labelledby="eps-sc-h">
              <h2 id="eps-sc-h">Bear, Base and Bull</h2>
              <div className="eps-cases">
                {cases.map(({ k, label, c, gk, pk }) => {
                  const cc = checkCase(c, n), p = project(a.e, a.px, c, n), pg = pegOf(a.pe.value, c.growth);
                  return (
                    <div key={k} className={"eps-case " + k} role="group" aria-label={`${label} case`}>
                      <h3>{label}{k === "base" && <span className="faint"> (your Scenarios & valuation inputs)</span>}</h3>
                      <label>Growth (%)<input inputMode="decimal" value={form[gk]} onChange={(e) => set(gk)(e.target.value)} aria-invalid={!!cc.growth} /></label>
                      <label>Target P/E (x)<input inputMode="decimal" value={form[pk]} onChange={(e) => set(pk)(e.target.value)} aria-invalid={!!cc.targetPe} /></label>
                      {(cc.growth || cc.targetPe) && <p className="dcf-err" role="alert">{cc.growth || cc.targetPe}</p>}
                      <dl><dt>Projected EPS</dt><dd>{p ? rs(p.eps) : "—"}</dd><dt>Implied price</dt><dd>{p ? rs(p.price) : "—"}</dd>
                        <dt>Price return</dt><dd>{p ? Pc(p.returnPct, p.returnPct >= 0 ? "up" : "down") : "—"}</dd><dt>PEG <Info g={HELP.peg} /></dt><dd>{pg.value == null ? "—" : ratioText(pg.value)}</dd></dl>
                    </div>);
                })}
              </div>
              <p className="faint">The Base case is the growth and target P/E in the Scenarios & valuation tab (Future EPS & valuation); edit it here or there. Bear and Bull are yours to set.</p>
            </section>

          </>) : (
            <p className="dcf-note" role="note"><Icon name="info" />{whyNone}</p>)}
        </div>

        <div role="tabpanel" id="eps-p-export" aria-labelledby="eps-t-export" className="eps-panel" hidden={tab !== "export"}>
          <section className="card" aria-labelledby="eps-sh-h">
            <h2 id="eps-sh-h">Save, share and export</h2>
            <div className="dcf-acts"><button className="btn" type="button" onClick={copyLink}><Icon name="arrow" /> Copy share link</button>
              <button className="btn" type="button" onClick={csv}>Download CSV (Excel)</button>
              <button className="btn" type="button" onClick={() => window.print()}>Print / PDF</button></div>
            <p className="faint">The link carries your inputs in the address and nothing else.</p>
          </section>
        </div>

        </div>
        <p className="faint dcf-disc">Information only, not investment advice. Results are scenarios from the numbers you enter, not forecasts. <Link to="/glossary#earnings-per-share-eps">What is EPS?</Link></p>
      </div>
    </>
  );
}
