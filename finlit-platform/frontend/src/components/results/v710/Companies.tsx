// Task #710 (pack 01 §4-§9, §13): the Companies view of the Results page. One filter bar (search, Declared, Companies, Sector, Size, Result, More filters, Reset),
// the More filters panel (quick fills, the growth grid, status and price position, Only flagged), the table's title bar (column sets, Sort and its order, At a
// glance, CSV), the table (four column sets, a two-row heading that sticks under the tab box, row details), At a glance and the bottom bar. On a phone: search,
// Filters (a bottom sheet) and a sort button, then cards under day headings. The server pages, sorts and filters (GET /api/results/quarter); the filters live in
// the page address, so a link opens the view already filtered. Every figure is the server's. Describes; never advice.
import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { useAuth } from "../../../lib/auth";
import { useUI } from "../../../lib/ui";
import { ApiError, apiGet } from "../../../lib/api";
import { BAND_EDGES, DEFAULT_GROWTH, DEFAULT_PRICE, NO_SIDE, csvOf, dateProblem, growthOn, priceOn, queryString, todayIST, useQuarterResults, type CellKey, type GrowthOp, type GrowthState, type PriceState, type QResp, type QRow } from "../../../lib/qresults";
import { saveFile } from "../../../stock/derive";
import { pageList } from "../../../lib/scoreScreen";
import { short } from "../../../lib/pulsePack";
import { cellOf, coLines, count, dLong, dShort, initials, marks, money, noneLine, pct, plain, profitGrowth, profitTone, pts, resultOf, rupee, epsText, TINTS, tone, VCLS, whyFlag, type Row } from "./format";
import {
  COLS, COL_SETS, DECL_OPTS, FREE_SORTS, GROUP_NAME, MIN_W, QUICK_FILLS, SIDE, SORTS, anyFilter, applyFill, arrowOf, clearMore, declOf, declSel, dirLabel, fillOn, filtersFrom, filtersTo,
  firstDir, groupRuns, headClick, nFilters, nMore, resetFilters, startsGroup, toQuery, type ColSet, type DeclChoice, type Dir, type Filters, type SortKey,
} from "./model";
import { I, Sheet, useTips } from "./Tip";
import { RetryButton, Waiting } from "../../LoadState";
import { TIPS } from "./tips";

const PAGES = [25, 50, 100] as const;
const read = (k: string) => { try { return localStorage.getItem(k); } catch { return null; } };
const write = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* the choice lasts this visit */ } };
// the colours are the stylesheet's (--r7-sz-*, --r7-sec-*: one value per theme)
const SIZE_COL: [string, string][] = [["Large", "var(--r7-sz-large)"], ["Mid", "var(--r7-sz-mid)"], ["Small", "var(--r7-sz-small)"], ["Micro", "var(--r7-sz-micro)"], ["Not classified", "var(--r7-sz-none)"]];
const SEC_COL: Record<string, string> = { "Consumer Discretionary": "cd", Industrials: "ind", "Financial Services": "fin", Services: "svc", Commodities: "com", "Fast Moving Consumer Goods": "fmcg",
  Healthcare: "hc", "Information Technology": "it", Energy: "en", Utilities: "ut", Telecommunication: "tel", Diversified: "div", Others: "oth" };
const SEC_SPARE = ["cd", "ind", "fin", "svc", "com", "fmcg", "hc"];
const RESULTS = ["Strong", "Good", "In line", "Weak", "Poor", "Loss", "Not judged"] as const;
const OPS: [GrowthOp, string, string][] = [[">=", "at least", "≥"], [">", "more than", ">"], ["<=", "at most", "≤"], ["<", "less than", "<"]];
const GROWTH_ROWS: [string, CellKey, CellKey][] = [["Revenue", "revQoQ", "revYoY"], ["Operating profit", "opQoQ", "opYoY"], ["Net profit", "npQoQ", "npYoY"]];
const P52_OPTS: [string, string][] = [["", "Any"], ...BAND_EDGES.map(([lo, hi], i) => [String(i), hi == null ? `More than ${lo}% below` : `${lo}–${hi}% below`] as [string, string])];
const CO_OPTS: [Filters["co"], string][] = [["", "All"], ["watchlist", "My watchlist"], ["portfolio", "Equity portfolio"], ["NIFTY50", "NIFTY 50"], ["NIFTY100", "NIFTY 100"], ["NIFTY500", "NIFTY 500"]];
const STATUS_OPTS: [string, string][] = [["", "Any status"], ["declared", "Figures in"], ["awaiting", "Figures not out yet"], ["due", "Due"]];
const share = (n: number, of: number) => (of > 0 ? `${Math.round((n / of) * 100)}%` : "–");
const Chevron = ({ size = 14 }: { size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 9.5 6 6 6-6" /></svg>;
const SearchIcon = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>;

/** "Showing 1–25 of 5,549 companies", or "Showing 1 company". */
export function showingText(offset: number, size: number, total: number): string {
  if (total === 1) return "Showing 1 company";
  if (!total) return "Showing 0 companies";
  return `Showing ${count(offset + 1)}–${count(Math.min(total, offset + size))} of ${count(total)} companies`;
}

/** The view's state and actions, shared by the desktop and phone layouts. */
function useCompanies() {
  const { user } = useAuth();
  const { plan, upgrade, toast } = useUI();
  const silver = plan !== "basic";
  const [sp, setSp] = useSearchParams();
  const f = useMemo(() => filtersFrom(sp), [sp]);
  const quarter = sp.get("quarter") || undefined;
  const [per, setPerState] = useState<number>(() => { const v = Number(read("finlit-results-rows")); return (PAGES as readonly number[]).includes(v) ? v : 25; });
  const [offset, setOffset] = useState(0);
  const fkey = filtersTo(new URLSearchParams(), f).toString() + "|" + (quarter ?? "");
  const [openRow, setOpenRow] = useState<string | null>(() => sp.get("open"));
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } setOffset(0); setOpenRow(sp.get("open")); }, [fkey]); // eslint-disable-line react-hooks/exhaustive-deps
  const res = useQuarterResults(toQuery(f, quarter, offset, per));
  const d = res.data;
  const today = d?.today || todayIST();
  const need = (why: string) => upgrade("silver", why);
  /** One address write for the new filters (a new page of results starts at the top). */
  const apply = (next: Filters) => {
    if (!silver) {
      if (growthOn(next.growth) && !growthOn(f.growth) || priceOn(next.price) && !priceOn(f.price)) return need("Filtering by growth and price position is part of every paid plan.");
      if (next.flagged && !f.flagged) return need("The sales-and-profit flag is part of every paid plan.");
      if (next.verdict && next.verdict !== f.verdict) return need("Each company's result against its industry is part of every paid plan.");
      if (next.sort !== f.sort && !FREE_SORTS.includes(next.sort)) return need("Sorting by results figures is part of every paid plan.");
    }
    if ((next.co === "watchlist" || next.co === "portfolio") && next.co !== f.co && !user) return need("Sign in to see only your watchlist or portfolio.");
    setSp(filtersTo(sp, next), { replace: true }); setOffset(0);
  };
  const setSort = (k: SortKey, dir?: Dir) => apply({ ...f, sort: k, dir: dir ?? firstDir(k) });
  const setPer = (n: number) => { setPerState(n); write("finlit-results-rows", String(n)); setOffset(0); };
  const exportCsv = async () => {
    if (!silver) return need("Downloading the quarter's results is part of every paid plan.");
    try {
      const u = queryString({ ...toQuery(f, d?.quarter?.key || quarter, 0, 1), limit: undefined, offset: undefined });
      const out = await apiGet<{ rows: QRow[]; quarter: { label: string; fiscal: string } | null }>(`/api/results/quarter/export?${u}`);
      saveFile(`FinLit-results-${d?.quarter?.key || "quarter"}.csv`, csvOf(out.rows, out.quarter ? `${out.quarter.label} (${out.quarter.fiscal})` : ""), "text/csv;charset=utf-8");
      toast(`Saved ${count(out.rows.length)} companies as a CSV.`);
    } catch (e) { toast(e instanceof ApiError && e.body.detail ? e.body.detail : "We could not prepare the download. Please try again."); }
  };
  const dateErr = res.error instanceof ApiError && res.error.status === 400 ? res.error.message : null;
  const lockedErr = res.error instanceof ApiError && res.error.status === 403 ? res.error.message : null;
  const athOn = (d?.priceStrip?.haveAth ?? 0) > 0;
  return { f, sp, setSp, quarter, per, setPer, offset, setOffset, openRow, setOpenRow, res, d, today, silver, need, apply, setSort, exportCsv, dateErr, lockedErr, athOn, user };
}
type Ctx = ReturnType<typeof useCompanies>;

/** The view itself: the desktop table or the phone's cards. */
export function Companies710({ phone }: { phone: boolean }) {
  const c = useCompanies();
  return <div className="r7-co" data-testid="results-companies">{phone ? <PhoneCompanies c={c} /> : <DesktopCompanies c={c} />}</div>;
}

// ------------------------------------------------------------------ the filter controls (desktop bar and phone sheet share them)
function useDeclared(c: Ctx, f: Filters, onChange: (n: Filters) => void) {
  const [mode, setMode] = useState<"" | "day" | "range">("");
  const [msg, setMsg] = useState("");
  const value = declOf(f.sel, c.today, mode);
  const pick = (v: DeclChoice) => {
    setMsg("");
    if (v === "day" || v === "range") { setMode(v); return; }
    setMode(""); const sel = declSel(v, c.today); if (sel) onChange({ ...f, sel });
  };
  const setSel = (sel: Filters["sel"]) => { const bad = dateProblem(sel, c.today); if (bad) setMsg(bad); else { setMsg(""); onChange({ ...f, sel }); } };
  const boxes = value === "day" ? <label className="r7-fdate"><span className="r7-sr">Day</span><input type="date" max={c.today} value={f.sel.date || ""} aria-label="Declared on"
      onChange={(e) => (e.target.value ? setSel({ date: e.target.value }) : onChange({ ...f, sel: {} }))} /></label>
    : value === "range" ? <span className="r7-fdate"><label><span className="r7-sr">From</span><input type="date" max={c.today} value={f.sel.from || ""} aria-label="Declared from"
      onChange={(e) => (e.target.value ? setSel({ from: e.target.value, to: f.sel.to }) : onChange({ ...f, sel: {} }))} /></label><span className="mut">to</span>
      <label><span className="r7-sr">To</span><input type="date" min={f.sel.from || undefined} max={c.today} value={f.sel.to || ""} aria-label="Declared to"
        onChange={(e) => (f.sel.from ? setSel({ from: f.sel.from, to: e.target.value || undefined }) : setMsg("Choose the from date as well as the to date."))} /></label></span> : null;
  return { value, pick, boxes, msg };
}
const sectorOpts = (d: QResp | undefined) => (d?.facets.sectors ?? []).map((x) => [x.name, `${x.name} (${count(x.n)})`] as [string, string]);
const sizeOpts = (d: QResp | undefined): [string, string][] => [["", "Any size"], ...(["Large", "Mid", "Small", "Micro"] as const).map((k) => {
  const n = d?.facets.caps?.find((x) => x.name === k)?.n; return [k, n == null ? k : `${k} (${count(n)})`] as [string, string]; })];
function resultOpts(d: QResp | undefined): [string, string][] {
  const vc = d?.verdictCounts;
  const all = vc ? Object.values(vc).reduce((a, n) => a + n, 0) : d?.total;
  return [["", all == null ? "All" : `All (${count(all)})`], ...RESULTS.map((v) => [v, vc ? `${v} (${count(vc[v] ?? 0)})` : v] as [string, string])];
}

function GrowthGrid({ g, onChange, phone }: { g: GrowthState; onChange: (g: GrowthState) => void; phone?: boolean }) {
  const cell = (k: CellKey, label: string) => {
    const x = g.cells[k];
    return <div className="r7-gc2">
      <select value={x.op} aria-label={`${label}, condition`} onChange={(e) => onChange({ ...g, cells: { ...g.cells, [k]: { ...x, op: e.target.value as GrowthOp } } })}>
        {OPS.map(([v, l, s]) => <option key={v} value={v}>{phone ? s : l}</option>)}</select>
      <input type="text" inputMode="decimal" placeholder="–" value={x.value} aria-label={`${label}, per cent`} onChange={(e) => onChange({ ...g, cells: { ...g.cells, [k]: { ...x, value: e.target.value } } })} />
      {!phone && <span>%</span>}</div>;
  };
  if (phone) return <div className="r7-pg-grid">{GROWTH_ROWS.map(([l, q, y]) => <div key={l} className="r7-pg-row"><b>{l}</b><div><span>QoQ</span>{cell(q, `${l}, on the quarter before`)}<span>YoY</span>{cell(y, `${l}, on a year ago`)}</div></div>)}</div>;
  return <table className="r7-gt"><thead><tr><th scope="col" className="l">Figure</th><th scope="col">On the quarter before (QoQ)</th><th scope="col">On a year ago (YoY)</th></tr></thead>
    <tbody>{GROWTH_ROWS.map(([l, q, y]) => <tr key={l}><th scope="row" className="l">{l}</th><td>{cell(q, `${l}, on the quarter before`)}</td><td>{cell(y, `${l}, on a year ago`)}</td></tr>)}</tbody></table>;
}
const Segs = ({ value, opts, onPick, label, sm }: { value: string; opts: [string, string][]; onPick: (v: string) => void; label: string; sm?: boolean }) =>
  <div className={"r7-segs" + (sm ? " sm" : "")} role="group" aria-label={label}>{opts.map(([v, l]) => <button key={v} type="button" className={"r7-sg" + (value === v ? " on" : "")} aria-pressed={value === v} onClick={() => onPick(v)}>{l}</button>)}</div>;
const Switch = ({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) =>
  <button type="button" className={"r7-sw" + (on ? " on" : "")} role="switch" aria-checked={on} onClick={onClick}><span className="r7-knob" aria-hidden="true" />{children}</button>;

function PriceFields({ c, f, onChange }: { c: Ctx; f: Filters; onChange: (n: Filters) => void }) {
  const p = f.price;
  const set = (np: PriceState) => onChange({ ...f, price: np });
  return <>
    <label className="r7-mp-r"><span>Below the 52-week high</span><select value={p.w52.band} onChange={(e) => set({ ...p, w52: { band: e.target.value, min: "", max: "" } })}>{P52_OPTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
    <div className="r7-mp-r"><span>Or a range{c.d ? "" : ""}</span><div className="r7-rg">
      <input type="text" inputMode="decimal" placeholder="from" value={p.w52.min} aria-label="Below the 52-week high, from per cent" onChange={(e) => set({ ...p, w52: { band: "", min: e.target.value, max: p.w52.max } })} /><span>to</span>
      <input type="text" inputMode="decimal" placeholder="to" value={p.w52.max} aria-label="Below the 52-week high, to per cent" onChange={(e) => set({ ...p, w52: { band: "", min: p.w52.min, max: e.target.value } })} /><span>%</span></div></div>
    {c.athOn ? <label className="r7-mp-r"><span>Below the all-time high</span><select value={p.ath.band} onChange={(e) => set({ ...p, ath: { band: e.target.value, min: "", max: "" } })}>{P52_OPTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
      : <label className="r7-mp-r off"><span>Below the all-time high</span><select disabled aria-label="Below the all-time high"><option>No data yet</option></select></label>}
  </>;
}
const StatusSel = ({ f, onChange }: { f: Filters; onChange: (n: Filters) => void }) =>
  <select value={f.status} aria-label="Status" onChange={(e) => onChange({ ...f, status: e.target.value })}>{STATUS_OPTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
function QuickFills({ c, f, onChange, ids }: { c: Ctx; f: Filters; onChange: (n: Filters) => void; ids?: string[] }) {
  return <>{QUICK_FILLS.filter((q) => !ids || ids.includes(q.id)).map((q) => {
    const off = !!q.needsAth && !c.athOn, on = fillOn(f, q);
    return <button key={q.id} type="button" className={"r7-chip sm" + (on ? " on" : "")} aria-pressed={on} disabled={off} title={off ? "No all-time-high data yet" : undefined}
      onClick={() => onChange(on ? { ...f, growth: DEFAULT_GROWTH, price: DEFAULT_PRICE } : applyFill(f, q))}>{q.label}</button>;
  })}</>;
}
function NearLine({ d }: { d: QResp | undefined }) {
  const s = d?.priceStrip;
  if (!s) return null;
  return <p className="r7-mp-n">{s.have52 > 0 ? `${count(s.near52)} of ${count(s.have52)} companies are within 5% of their 52-week high.` : "No 52-week high is on file for these companies yet."}</p>;
}

/** Pack 01 §5: the More filters panel. */
function MorePanel({ c }: { c: Ctx }) {
  const { f, apply } = c;
  return <section className="r7-morep" aria-label="Growth and price filters">
    <div className="r7-mp-h"><b>Growth and price filters</b><button className="r7-lnk" type="button" onClick={() => apply(clearMore(f))}>Clear these</button></div>
    <div className="r7-qf"><span className="r7-mfl">Quick fills</span><QuickFills c={c} f={f} onChange={apply} /></div>
    <div className="r7-mp-g">
      <div className="r7-mp-c"><div className="r7-mp-t"><span className="r7-mfl">Growth, in %</span><I id="growth" label="About growth filters" tip={TIPS.growth} sm cls="r7-mpi" />
        <Segs label="Growth logic" sm value={f.growth.join} opts={[["and", "Match all"], ["or", "Match any"]]} onPick={(v) => apply({ ...f, growth: { ...f.growth, join: v as "and" | "or" } })} /></div>
        <GrowthGrid g={f.growth} onChange={(g) => apply({ ...f, growth: g })} /></div>
      <div className="r7-mp-c"><div className="r7-mp-t"><span className="r7-mfl">Status and price position</span></div>
        <label className="r7-mp-r"><span>Status</span><StatusSel f={f} onChange={apply} /></label>
        <PriceFields c={c} f={f} onChange={apply} />
        <div className="r7-mp-r"><span>Sales and profit apart</span><div className="r7-mfr"><Switch on={f.flagged} onClick={() => apply({ ...f, flagged: !f.flagged })}>Only flagged</Switch><I id="flag" label="About Only flagged" tip={TIPS.flag} /></div></div>
        <NearLine d={c.d} />
      </div>
    </div>
  </section>;
}

/** Pack 01 §4: the one-line filter bar and Reset. */
function FilterBar({ c, more, setMore }: { c: Ctx; more: boolean; setMore: (v: boolean) => void }) {
  const { f, apply, d } = c;
  const [q, setQ] = useState(f.q);
  useEffect(() => { setQ(f.q); }, [f.q]);
  useEffect(() => { if (q.trim() === f.q.trim()) return; const t = setTimeout(() => apply({ ...f, q }), 350); return () => clearTimeout(t); }, [q]); // eslint-disable-line react-hooks/exhaustive-deps
  const decl = useDeclared(c, f, apply);
  const nm = nMore(f), any = anyFilter(f);
  const sel = (label: string, value: string, opts: [string, string][], on: (v: string) => void, wide?: boolean) =>
    <label className={"r7-fsel" + (wide ? " wide" : "") + (value ? " set" : "")}><span>{label}</span><select value={value} aria-label={label} onChange={(e) => on(e.target.value)}>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>;
  return <>
    <section className="r7-fw" aria-label="Filters">
      <div className="r7-fbar" role="search">
        <label className="r7-fsrch"><SearchIcon /><input type="search" placeholder="Company or symbol" value={q} maxLength={60} aria-label="Find a company or symbol" onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") apply({ ...f, q }); }} /></label>
        <label className={"r7-fsel" + (decl.value ? " set" : "")}><span>Declared</span><select value={decl.value} aria-label="Declared" onChange={(e) => decl.pick(e.target.value as DeclChoice)}>{DECL_OPTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
        {decl.boxes}
        {sel("Companies", f.co, CO_OPTS, (v) => apply({ ...f, co: v as Filters["co"] }))}
        {sel("Sector", f.sector, [["", "All sectors"], ...sectorOpts(d)], (v) => apply({ ...f, sector: v }), true)}
        {sel("Size", f.cap, sizeOpts(d), (v) => apply({ ...f, cap: v }))}
        {sel("Result", f.verdict, resultOpts(d), (v) => apply({ ...f, verdict: v }))}
        <button className={"r7-fmore" + (more ? " on" : "")} type="button" aria-expanded={more} onClick={() => setMore(!more)}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4" /></svg>More filters{nm > 0 && <b className="r7-cb">{nm}</b>}</button>
      </div>
      <button className={"r7-lnk r7-reset" + (any ? "" : " off")} type="button" disabled={!any} onClick={() => { setQ(""); apply(resetFilters(f)); }}>Reset</button>
    </section>
    {decl.msg && <p className="r7-err" role="alert">{decl.msg}</p>}
    {f.industry && <div className="r7-act"><button className="r7-tagx" type="button" onClick={() => apply({ ...f, industry: "" })} aria-label="Remove the industry filter">Industry: {short(f.industry)} ×</button></div>}
    {more && <MorePanel c={c} />}
  </>;
}

// ------------------------------------------------------------------ At a glance (pack 01 §9)
function Stack({ items, total }: { items: { name: string; n: number; col: string }[]; total: number }) {
  return <><div className="r7-gstack" aria-hidden="true">{items.filter((x) => x.n > 0).map((x) => <i key={x.name} style={{ width: `${(x.n / Math.max(1, total)) * 100}%`, background: x.col }} />)}</div></>;
}
function Legend({ items, total, two }: { items: { name: string; n: number; col: string }[]; total: number; two?: boolean }) {
  return <ul className={"r7-gleg" + (two ? " two" : "")}>{items.map((x) => <li key={x.name}><span className="r7-gdot" style={{ background: x.col }} /><span className="r7-gn2" title={x.name}>{x.name}</span><b>{count(x.n)}</b><small>{share(x.n, total)}</small></li>)}</ul>;
}
function Glance({ c, onHide, onMore }: { c: Ctx; onHide: () => void; onMore: () => void }) {
  const dist = c.d?.distribution, g = c.d?.growth, total = dist?.total ?? c.d?.total ?? 0;
  const sizes = SIZE_COL.map(([name, col]) => ({ name, col, n: dist?.caps.find((x) => x.name === name)?.n ?? 0 })).filter((x) => x.name !== "Not classified" || x.n > 0);
  const secs = (dist?.sectors ?? []).map((x, i) => ({ name: x.name, n: x.n, col: `var(--r7-sec-${SEC_COL[x.name] ?? SEC_SPARE[i % SEC_SPARE.length]})` }));
  const on = growthOn(c.f.growth);
  const met = g ? (g.combined ?? g.matching) : null;
  return <div className="r7-gl">
    <div className="r7-gl-h"><div><b>The list at a glance</b><I id="glance" label="About the list at a glance" tip={TIPS.glance} sm /><span className="mut">{count(total)} {total === 1 ? "company" : "companies"} in this list</span></div>
      <button className="r7-tbtn" type="button" onClick={onHide}>Hide</button></div>
    <div className="r7-gl-g">
      <div className="r7-glb"><div className="r7-glh">By size<I id="g-size" label="About company sizes" tip={TIPS.size} sm /></div><Stack items={sizes} total={total} /><Legend items={sizes} total={total} /></div>
      <div className="r7-glb"><div className="r7-glh">By macro sector<I id="g-macro" label="About macro sectors" tip={TIPS.macro} sm /></div><Stack items={secs} total={total} /><Legend items={secs} total={total} two /></div>
      <div className="r7-glb r7-ggrow"><div className="r7-glh">Meeting your growth conditions</div>
        {on && g && met != null ? <><p className="r7-gbig">{count(met)}</p>
          <p className="mut r7-gsub">of {count(g.withFigures)} companies with figures meet {g.join === "or" ? "at least one of" : ""} your {g.k} growth {g.k === 1 ? "condition" : "conditions"} ({share(met, g.withFigures)})</p></>
          : <><p className="mut r7-gsub">No growth filter is on yet. Start from a quick fill, or set your own in More filters.</p>
            <div className="r7-qf"><QuickFills c={c} f={c.f} onChange={c.apply} ids={["both", "ten", "gnear"]} /></div></>}
        <button className="r7-lnk sm" type="button" onClick={onMore}>Set your own in More filters →</button></div>
    </div>
  </div>;
}

// ------------------------------------------------------------------ the table (pack 01 §7, §8)
const LockBtn = ({ c }: { c: Ctx }) => <button type="button" className="r7-unlock" onClick={() => c.need("Results figures, growth and margin are part of every paid plan.")}>Part of every paid plan</button>;
function ResultCell({ r, set, c }: { r: Row; set: ColSet; c: Ctx }) {
  const k = resultOf(r);
  if (k.kind === "locked") return <div className="r7-vs one"><LockBtn c={c} /></div>;
  if (k.kind === "none") return <div className="r7-vs one"><span className="r7-nofig" title={k.title}>{set === "all" ? k.short : k.text}</span></div>;
  if (k.kind === "nj") return <div className="r7-vs"><span className="r7-pill v-none" title={k.why}>Not judged</span><span className="r7-why" title={k.why}>{k.why}</span><span /></div>;
  return <div className="r7-vs"><span className={"r7-pill " + VCLS[k.label]}>{k.label}</span>
    {set === "all" ? <span /> : <span className="r7-mks">{marks(r.checks).map((m) => <span key={m.t} className={"r7-mk " + m.c} title={m.tt}>{m.t} <b>{m.m}</b></span>)}</span>}
    {k.flag ? <span className="r7-flg" title="Sales and profit moved 15 points or more apart">⚑</span> : <span />}</div>;
}
function Details({ r }: { r: Row }) {
  const lines = coLines(r);
  const tn = (v: number | null | undefined) => tone(v);
  const B = ({ k, t, v, rows }: { k: string; t: string; v: string; rows: [string, ReactNode][] }) => <div className={"r7-db r7-k-" + k}><div className="r7-dk">{t}</div><div className="r7-dv">{v}</div>
    <div className="r7-dl">{rows.map(([a, b]) => <Fragment key={a}><span>{a}</span><b>{b}</b></Fragment>)}</div></div>;
  const P = ({ v }: { v: number | null | undefined }) => <span className={tn(v)}>{pct(v)}</span>;
  return <div className="r7-det">
    <div className="r7-dg">
      <B k="rev" t="Revenue" v={r.revenue == null ? "–" : `₹ ${money(r.revenue)} Cr`} rows={[["On a year ago", <P v={r.revenueYoY} />], ["On last quarter", <P v={r.revenueQoQ} />]]} />
      <B k="op" t="Operating profit" v={r.operatingProfit == null ? "–" : `₹ ${money(r.operatingProfit)} Cr`} rows={[["On a year ago", <P v={r.opYoY} />], ["On last quarter", <P v={r.opQoQ} />], ["Operating margin", plain(r.opm)]]} />
      <B k="np" t="Net profit" v={r.netProfit == null ? "–" : `₹ ${money(r.netProfit)} Cr`} rows={[["On a year ago", <span className={profitTone(r)}>{profitGrowth(r)}</span>], ["On last quarter", <P v={r.profitQoQ} />],
        ["Net margin", <>{plain(r.npm)}{pts(r.npmChange) && Math.abs(r.npm ?? 0) <= 100 ? <small className={tn(r.npmChange)}> {pts(r.npmChange)}</small> : null}</>], ["EPS, ₹", epsText(r.eps)]]} />
      <B k="px" t="Price position" v={r.price == null ? "–" : `₹ ${rupee(r.price)}`} rows={[["52-week high, ₹", rupee(r.high52)], ["Below the high", r.below52 == null ? "–" : r.below52 === 0 ? "At its high" : `${r.below52.toFixed(1)}%`], ["Market value, ₹ Cr", money(r.marketCap)]]} />
    </div>
    <div className="r7-df"><Link className="r7-go" to={`/stocks/${encodeURIComponent(r.symbol)}#quarter`}>Open the report →</Link>
      <span>{r.basis ? `${r.basis === "standalone" ? "Standalone" : "Consolidated"} figures · ` : ""}declared {dLong(r.date)}{r.sector ? ` · ${r.sector}${lines.sub.includes(" · ") && lines.sub.split(" · ").pop() !== r.sector ? ` › ${lines.sub.split(" · ").pop()}` : ""}` : ""}</span>
      {r.flagged && r.hasNumbers && <span className="r7-flgt">⚑ {whyFlag(r)}</span>}</div>
  </div>;
}
function CoCell({ r }: { r: Row }) {
  const l = coLines(r);
  return <div className="r7-coc"><span className="r7-lg" style={{ background: TINTS[(r.symbol.charCodeAt(0) + r.symbol.length) % TINTS.length] }} aria-hidden="true">{initials(r)}</span>
    <div className="r7-co-t"><div className="r7-l1"><Link className="r7-nm" to={`/stocks/${encodeURIComponent(r.symbol)}#quarter`} title={l.full}>{l.title}</Link>{r.cap && <span className="r7-sz">{r.cap}</span>}</div>
      <div className="r7-l2" title={l.sub}>{l.sub}</div></div></div>;
}

function Head({ c, set }: { c: Ctx; set: ColSet }) {
  const { f, setSort } = c;
  const cur = { sort: f.sort, dir: f.dir };
  const sortBtn = (k: SortKey, label: ReactNode, title?: string) => <button className={"r7-thb" + (f.sort === k ? " on" : "")} type="button" title={title} onClick={() => { const n = headClick(cur, k); setSort(n.sort, n.dir); }}
    aria-label={typeof label === "string" ? `${label}: sort${f.sort === k ? ` (${dirLabel(k, f.dir)})` : ""}` : undefined}>{label}<span className="r7-ar" aria-hidden="true">{arrowOf(cur, k)}</span></button>;
  const [co, res, btn] = SIDE[set];
  const GI: Record<string, { id: string; tip: (typeof TIPS)[keyof typeof TIPS] }> = { rev: { id: "c_rev", tip: TIPS.c_rev }, op: { id: "c_op", tip: TIPS.c_op }, np: { id: "c_np", tip: TIPS.c_np }, px: { id: "c_px", tip: TIPS.c_px } };
  const runs = groupRuns(set);
  const KEY: Record<string, SortKey> = { date: "date", mcap: "mcap", rev: "rev", revY: "revY", op: "op", opY: "opY", opm: "opm", np: "np", prY: "prY", npm: "npm", eps: "eps", price: "price", below52: "below52" };
  return <div className="r7-thd-in" style={{ minWidth: MIN_W[set] }}>
    <div className="r7-grp" aria-hidden={false}>
      <span className="c-co" style={{ width: `${co}%` }} />
      {runs.map((x, i) => x.g ? <span key={i} className={"gl1 c-" + x.g} style={{ width: `${x.w}%` }}>{GROUP_NAME[x.g]}<I id={GI[x.g].id} label={`About ${GROUP_NAME[x.g].toLowerCase()}`} tip={GI[x.g].tip} sm /></span>
        : <span key={i} className={"c-0 c-blank" + (i > 0 ? " gfb" : "")} style={{ width: `${x.w}%` }} />)}
      <span className="c-0 c-blank gfb" style={{ width: `${res + btn}%` }} />
    </div>
    <table className={"r7-rt r7-rt-" + set} style={{ minWidth: MIN_W[set] }}><colgroup><col style={{ width: `${co}%` }} />{COLS[set].map(([k, , , w]) => <col key={k} style={{ width: `${w}%` }} />)}<col style={{ width: `${res}%` }} /><col style={{ width: `${btn}%` }} /></colgroup>
      <thead><tr>
        <th scope="col" className="l" aria-sort={f.sort === "name" ? (f.dir === "asc" ? "ascending" : "descending") : undefined}>{sortBtn("name", "Company")}</th>
        {COLS[set].map(([k, g, label], i) => <th key={k} scope="col" className={(g ? "h-" + g : "h-0") + (startsGroup(set, i) || (i === 0 ? false : false) ? " gf" : "")}
          aria-sort={KEY[k] && f.sort === KEY[k] ? (f.dir === "asc" ? "ascending" : "descending") : undefined}>
          {k === "ath" ? (c.athOn ? sortBtn("ath", label) : <span className="r7-thx" title="Price history is not loaded yet">{label}</span>)
            : k === "mcap" ? <span className="r7-th2">{sortBtn("mcap", set === "all" ? "Value" : "Market value", "Market value")}<span className="r7-thu">₹ Cr<I id="c_size" label="About market value" tip={TIPS.c_size} sm /></span></span>
            : k === "eps" ? <span className="r7-th2">{sortBtn("eps", "EPS", "Earnings per share")}<span className="r7-thu">₹<I id="c_eps" label="About earnings per share" tip={TIPS.c_eps} sm /></span></span>
            : sortBtn(KEY[k], label)}</th>)}
        <th scope="col" className="gf" aria-sort={f.sort === "verdict" ? (f.dir === "asc" ? "ascending" : "descending") : undefined}>{sortBtn("verdict", set === "all" ? "Result" : "Against its industry")}<I id="how-h" label="How we judge a result" tip={TIPS.how} sm /></th>
        <th scope="col" className="bc"><span className="r7-sr">Details</span></th>
      </tr></thead></table>
  </div>;
}

function Table({ c, set }: { c: Ctx; set: ColSet }) {
  const rows = (c.d?.rows ?? []) as Row[];
  const head = useRef<HTMLDivElement>(null), body = useRef<HTMLDivElement>(null);
  const [co, res, btn] = SIDE[set];
  const ncol = COLS[set].length + 3;
  const locked = !!c.d?.locked;
  return <>
    <div ref={head} className="r7-thd">{<Head c={c} set={set} />}</div>
    <div ref={body} className="r7-tw" onScroll={(e) => { if (head.current) head.current.scrollLeft = e.currentTarget.scrollLeft; }}>
      <table className={"r7-rt r7-rt-" + set} style={{ minWidth: MIN_W[set] }}>
        <colgroup><col style={{ width: `${co}%` }} />{COLS[set].map(([k, , , w]) => <col key={k} style={{ width: `${w}%` }} />)}<col style={{ width: `${res}%` }} /><col style={{ width: `${btn}%` }} /></colgroup>
        <tbody>{rows.map((r) => {
          const open = c.openRow === r.symbol;
          const lockRow = locked && r.hasNumbers;
          return <Fragment key={r.symbol}>
            <tr className={"r7-row" + (open ? " open" : "")}>
              <td className="l"><CoCell r={r} /></td>
              {COLS[set].map(([k, g], i) => {
                const cl = cellOf(r, k), cls = (g ? "g-" + g : "g-0") + (startsGroup(set, i) ? " gf" : "") + " " + cl.c + (k === "below52" || k === "ath" ? " pp" : "");
                if (lockRow && k !== "date" && k !== "mcap" && k !== "rev") return <td key={k} className={cls}><span className="mut" title="Figures are part of every paid plan">–</span></td>;
                return <td key={k} className={cls} title={cl.t || (cl.band ? `Band: ${cl.band}` : undefined)}><div className="r7-v1">{cl.v}</div>
                  {cl.bar != null && <i className="r7-bar5" aria-hidden="true"><em style={{ left: `${cl.bar}%` }} /></i>}
                  {(cl.sub || cl.s) && <div className="r7-v2">{cl.sub && <>{cl.sub.pre}<span className={cl.sub.c}>{cl.sub.v}</span></>}{cl.s}</div>}</td>;
              })}
              <td className="gf r7-res"><ResultCell r={r} set={set} c={c} /></td>
              <td className="bc"><button className={"r7-rb" + (open ? " on" : "")} type="button" aria-expanded={open} aria-label={`${open ? "Close" : "Open"} the details of ${coLines(r).title}`}
                onClick={() => c.setOpenRow(open ? null : r.symbol)}><Chevron /></button></td>
            </tr>
            {open && <tr className="r7-detr"><td colSpan={ncol}>{lockRow ? <div className="r7-det"><p className="mut">Each company's figures are part of every paid plan. <LockBtn c={c} /></p></div> : <Details r={r} />}</td></tr>}
          </Fragment>;
        })}</tbody>
      </table>
    </div>
  </>;
}

function Empty({ c }: { c: Ctx }) {
  const d = c.d;
  const dates = d?.dates;
  const near = dates && !dates.inQuarter ? dates.nearest : [];
  return <div className="r7-empty" role="status">
    <p>{c.f.co === "watchlist" && !anyFilterBut(c.f, "co") ? "None of the companies in your watchlist has a date in this quarter." : growthOn(c.f.growth) || priceOn(c.f.price) ? "No company meets the growth and price-position conditions you set. Try a wider band or a lower figure, or switch from Match all to Match any." : "No company matches these filters."}</p>
    {near.length > 0 && <p>Nearest days with results: {near.map((x) => <button key={x.date} type="button" className="r7-lnk" onClick={() => c.apply({ ...c.f, sel: { date: x.date } })}>{dLong(x.date)} ({count(x.n)})</button>)}</p>}
    <button className="r7-lnk" type="button" onClick={() => c.apply(resetFilters(c.f))}>Clear the filters</button>
  </div>;
}
const anyFilterBut = (f: Filters, k: keyof Filters) => anyFilter({ ...f, [k]: k === "co" ? "" : f[k] });

function Pager({ c, total, phone }: { c: Ctx; total: number; phone?: boolean }) {
  const page = Math.floor(c.offset / c.per), pages = Math.max(1, Math.ceil(total / c.per));
  const go = (n: number) => { c.setOffset(n * c.per); c.setOpenRow(null); requestAnimationFrame(() => document.querySelector(".r7-co")?.scrollIntoView({ block: "start" })); };
  return <nav className={"r7-pager" + (phone ? " ph" : "")} aria-label="Pages">
    <button className="r7-pg" type="button" aria-label="Previous page" disabled={page <= 0} onClick={() => go(page - 1)}>‹ Previous</button>
    {pageList(page, pages).map((n, i) => n == null ? <span key={"g" + i} className="r7-pg gap" aria-hidden="true">…</span>
      : <button key={n} type="button" className={"r7-pg" + (n === page ? " on" : "")} aria-current={n === page ? "page" : undefined} aria-label={`Page ${n + 1}`} onClick={() => go(n)}>{n + 1}</button>)}
    <button className="r7-pg" type="button" aria-label="Next page" disabled={page >= pages - 1} onClick={() => go(page + 1)}>Next ›</button>
  </nav>;
}

function Notes({ c }: { c: Ctx }) {
  return <>
    {c.dateErr && <div className="r7-err" role="alert">{c.dateErr} <button type="button" className="r7-lnk" onClick={() => c.apply({ ...c.f, sel: {} })}>Show the whole quarter</button></div>}
    {c.lockedErr && <div className="r7-err" role="alert">{c.lockedErr} <button type="button" className="r7-lnk" onClick={() => c.need("Filtering and sorting by results figures is part of every paid plan.")}>See paid plans</button>
      <button type="button" className="r7-lnk" onClick={() => c.apply({ ...c.f, growth: DEFAULT_GROWTH, price: { ...DEFAULT_PRICE, w52: NO_SIDE, ath: NO_SIDE }, flagged: false, verdict: "", sort: "date", dir: "desc" })}>Remove those filters</button></div>}
    {c.res.isError && !c.dateErr && !c.lockedErr && <div className="r7-err" role="alert">The results could not be loaded. <RetryButton retry={() => c.res.refetch()} /></div>}
    {c.d?.locked && <div className="r7-cap"><span><b>The Free plan shows who declared, when, and the revenue.</b> Every paid plan shows every figure, growth against last year and last quarter, margins, the result against its industry, the sales-and-profit flag, all the sorting and filters, and a CSV download.</span>
      <button type="button" className="btn primary" onClick={() => c.need("Quarter results figures are part of every paid plan.")}>See paid plans</button></div>}
  </>;
}

function DesktopCompanies({ c }: { c: Ctx }) {
  const [more, setMore] = useState(false);
  const [glance, setGlance] = useState(false);
  const [set, setSetState] = useState<ColSet>(() => { const v = read("finlit-results-cols"); return (COL_SETS.some(([k]) => k === v) ? v : "key") as ColSet; });
  const setSet = (v: ColSet) => { setSetState(v); write("finlit-results-cols", v); };
  const d = c.d, total = d?.total ?? 0, q = d?.quarter;
  return <>
    <FilterBar c={c} more={more} setMore={setMore} />
    <Notes c={c} />
    <section className="r7-tc" aria-label="Companies">
      <div className="r7-tc-h">
        <div className="r7-tc-t"><b>{q?.label ?? "Results"}</b><span className="mut">{d ? showingText(c.offset, c.per, total) : c.res.isError ? "–" : "Loading…"}<span className="r7-tc-u"> · figures in ₹ crore</span></span></div>
        <div className="r7-tc-r">
          <Segs label="Columns" value={set} opts={COL_SETS} onPick={(v) => setSet(v as ColSet)} />
          <label className="r7-tsel"><span>Sort</span><select value={c.f.sort} aria-label="Sort" onChange={(e) => c.setSort(e.target.value as SortKey)}>
            {SORTS.map(([k, l]) => <option key={k} value={k}>{l}{!c.silver && !FREE_SORTS.includes(k) ? " (paid plans)" : ""}</option>)}
            {c.athOn ? <option value="ath">Below all-time high</option> : <option value="ath" disabled>Below all-time high (no data yet)</option>}</select></label>
          <button className="r7-tbtn" type="button" onClick={() => c.setSort(c.f.sort, c.f.dir === "asc" ? "desc" : "asc")}>{dirLabel(c.f.sort, c.f.dir)} ↕</button>
          <button className="r7-tbtn" type="button" aria-expanded={glance} onClick={() => setGlance(!glance)}>{glance ? "At a glance ▴" : "At a glance ▾"}</button>
          <button className="r7-tbtn ico" type="button" aria-label="Download these rows as a CSV file" title={c.silver ? "Download CSV" : "Download CSV (paid plans)"} onClick={c.exportCsv}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14" /></svg></button>
        </div>
      </div>
      {glance && <Glance c={c} onHide={() => setGlance(false)} onMore={() => { setMore(true); setGlance(false); }} />}
      {c.res.isLoading && !d ? <Waiting as="div" retry={() => c.res.refetch()}><div className="r7-skel" role="status" aria-label="Loading the companies" /></Waiting>
        : !d?.rows.length ? (c.dateErr ? null : <Empty c={c} />) : <Table c={c} set={set} />}
      {!!d?.rows.length && <div className="r7-tbar bot">
        <div className="r7-tbl"><span className="r7-cnt">{showingText(c.offset, c.per, total)}</span><span className="r7-sgn"><I id="signs" text="What the signs mean" label="What the signs mean" tip={TIPS.signs} up sm /></span></div>
        <Pager c={c} total={total} />
        <label className="r7-tsel"><span>Rows</span><select value={c.per} aria-label="Rows per page" onChange={(e) => c.setPer(Number(e.target.value))}>{PAGES.map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
      </div>}
    </section>
  </>;
}

// ------------------------------------------------------------------ phone (pack 01 §13, p02-p05)
function Card({ r, open, onToggle, c }: { r: Row; open: boolean; onToggle: () => void; c: Ctx }) {
  const l = coLines(r), k = resultOf(r), locked = !!c.d?.locked && r.hasNumbers;
  const D = ({ a, b }: { a: string; b: ReactNode }) => <><span>{a}</span><b>{b}</b></>;
  return <article className={"r7-card" + (open ? " on" : "")}>
    <button type="button" className="r7-pc-top" aria-expanded={open} onClick={onToggle}>
      <span className="r7-lg" style={{ background: TINTS[(r.symbol.charCodeAt(0) + r.symbol.length) % TINTS.length] }} aria-hidden="true">{initials(r)}</span>
      <span className="r7-pc-n"><span className="r7-l1"><span className="r7-nm" title={l.full}>{l.title}</span>{r.cap && <span className="r7-sz">{r.cap}</span>}</span><span className="r7-l2">{l.sub}</span></span>
      <span className={"r7-cv" + (open ? " on" : "")}><Chevron size={16} /></span>
    </button>
    {k.kind === "none" ? <p className="r7-nofig">{noneLine(r)}</p> : locked ? <><div className="r7-pc-kv"><div className="r7-k-rev"><span>Revenue, ₹ Cr</span><p><b>{money(r.revenue)}</b></p></div></div>
      <p className="r7-nofig">The other figures are part of every paid plan. <LockBtn c={c} /></p></> : <>
      <div className="r7-pc-kv">
        <div className="r7-k-rev"><span>Revenue, ₹ Cr</span><p><b>{money(r.revenue)}</b><i className={tone(r.revenueYoY)}>{pct(r.revenueYoY)}</i></p></div>
        <div className="r7-k-np"><span>Net profit, ₹ Cr</span><p><b>{money(r.netProfit)}</b><i className={profitTone(r)}>{profitGrowth(r)}</i></p></div>
        <div className="r7-k-nm"><span>Net margin</span><p><b>{plain(r.npm)}</b>{Math.abs(r.npm ?? 0) <= 100 && pts(r.npmChange) && <i className={tone(r.npmChange)}>{pts(r.npmChange)}</i>}</p></div>
      </div>
      <div className="r7-pc-v">{k.kind === "judged" ? <><span className={"r7-pill " + VCLS[k.label]}>{k.label}</span><span className="r7-mks">{marks(r.checks).map((m) => <span key={m.t} className={"r7-mk " + m.c}>{m.t} <b>{m.m}</b></span>)}</span>{k.flag && <span className="r7-flg">⚑</span>}</>
        : k.kind === "nj" ? <><span className="r7-pill v-none">Not judged</span><span className="r7-why">{k.why}</span></> : null}</div>
    </>}
    {open && <div className="r7-pc-d">
      {k.kind !== "none" && !locked && <div className="r7-pdl">
        <D a="Revenue, QoQ" b={<span className={tone(r.revenueQoQ)}>{pct(r.revenueQoQ)}</span>} /><D a="Operating profit, ₹ Cr" b={money(r.operatingProfit)} /><D a="Operating margin" b={plain(r.opm)} />
        <D a="Profit, QoQ" b={<span className={tone(r.profitQoQ)}>{pct(r.profitQoQ)}</span>} /><D a="EPS, ₹" b={epsText(r.eps)} /></div>}
      <div className="r7-pdl"><D a="Price, ₹" b={rupee(r.price)} /><D a="Below 52-week high" b={r.below52 == null ? "–" : r.below52 === 0 ? "At its high" : `${r.below52.toFixed(1)}%`} /><D a="Market value, ₹ Cr" b={money(r.marketCap)} /></div>
      {r.flagged && r.hasNumbers && !locked && <p className="r7-flgt">⚑ {whyFlag(r)}</p>}
      <Link className="r7-go" to={`/stocks/${encodeURIComponent(r.symbol)}#quarter`}>{k.kind === "none" ? "Open the company →" : "Open the report →"}</Link>
    </div>}
  </article>;
}

function FilterSheet({ c, onClose }: { c: Ctx; onClose: () => void }) {
  const [draft, setDraft] = useState<Filters>(c.f);
  const cnt = useQuarterResults(toQuery(draft, c.quarter, 0, 1));
  const n = cnt.data?.total;
  const decl = useDeclared(c, draft, setDraft);
  const d = c.d;
  const F = ({ label, children }: { label: string; children: ReactNode }) => <label className="r7-ps-f"><span>{label}</span>{children}</label>;
  const sel = (value: string, opts: [string, string][], on: (v: string) => void, label: string) => <select value={value} aria-label={label} onChange={(e) => on(e.target.value)}>{opts.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>;
  return <Sheet label="Filters" title="Filters" onClose={onClose} cls="r7-fsheet" foot={<>
    <button type="button" className="r7-fb" onClick={() => setDraft(resetFilters(draft))}>Reset</button>
    <button type="button" className="r7-show" onClick={() => { c.apply(draft); onClose(); }}>{n == null ? "Show companies" : `Show ${count(n)} ${n === 1 ? "company" : "companies"}`}</button></>}>
    <F label="Declared">{sel(decl.value, DECL_OPTS, (v) => decl.pick(v as DeclChoice), "Declared")}</F>
    {decl.boxes && <div className="r7-ps-dates">{decl.boxes}</div>}{decl.msg && <p className="r7-err" role="alert">{decl.msg}</p>}
    <F label="Companies">{sel(draft.co, CO_OPTS, (v) => setDraft({ ...draft, co: v as Filters["co"] }), "Companies")}</F>
    <F label="Sector">{sel(draft.sector, [["", "All sectors"], ...sectorOpts(d)], (v) => setDraft({ ...draft, sector: v }), "Sector")}</F>
    <F label="Size">{sel(draft.cap, sizeOpts(d), (v) => setDraft({ ...draft, cap: v }), "Size")}</F>
    <F label="Result">{sel(draft.verdict, resultOpts(d), (v) => setDraft({ ...draft, verdict: v }), "Result")}</F>
    <F label="Status"><StatusSel f={draft} onChange={setDraft} /></F>
    {draft.industry && <button className="r7-tagx" type="button" onClick={() => setDraft({ ...draft, industry: "" })}>Industry: {short(draft.industry)} ×</button>}
    <div className="r7-ps-h">Quick fills</div><div className="r7-qf"><QuickFills c={c} f={draft} onChange={setDraft} /></div>
    <div className="r7-ps-h">Growth, in %<I id="growth-p" label="About growth filters" tip={TIPS.growth} sm /></div>
    <GrowthGrid g={draft.growth} onChange={(g) => setDraft({ ...draft, growth: g })} phone />
    <Segs label="Growth logic" value={draft.growth.join} opts={[["and", "Match all"], ["or", "Match any"]]} onPick={(v) => setDraft({ ...draft, growth: { ...draft.growth, join: v as "and" | "or" } })} />
    <div className="r7-ps-price"><PriceFields c={c} f={draft} onChange={setDraft} /></div>
    <div className="r7-ps-flag"><Switch on={draft.flagged} onClick={() => setDraft({ ...draft, flagged: !draft.flagged })}>Only flagged</Switch><I id="flag-p" label="About Only flagged" tip={TIPS.flag} /></div>
    <NearLine d={d} />
  </Sheet>;
}

function PhoneCompanies({ c }: { c: Ctx }) {
  const [sheet, setSheet] = useState(false);
  const [q, setQ] = useState(c.f.q);
  useEffect(() => { setQ(c.f.q); }, [c.f.q]);
  useEffect(() => { if (q.trim() === c.f.q.trim()) return; const t = setTimeout(() => c.apply({ ...c.f, q }), 400); return () => clearTimeout(t); }, [q]); // eslint-disable-line react-hooks/exhaustive-deps
  const { setOpen } = useTips();
  const d = c.d, total = d?.total ?? 0, rows = (d?.rows ?? []) as Row[];
  const nf = nFilters(c.f);
  const byDay = useMemo(() => new Map((d?.days ?? []).map((x) => [x.date, x.n])), [d?.days]);
  const grouped = c.f.sort === "date";
  const groups: { date: string | null; wait?: boolean; rows: Row[] }[] = [];
  for (const r of rows) { const k = grouped ? r.date : null; const last = groups[groups.length - 1]; const wait = !!d?.locked && grouped && !r.hasNumbers;   // task #660 (B8): without a paid plan the companies with figures come first, so a day can have two groups
    if (last && last.date === k && !!last.wait === wait) last.rows.push(r); else groups.push({ date: k, wait, rows: [r] }); }
  return <>
    <div className="r7-prow">
      <label className="r7-psrch"><SearchIcon /><input type="search" placeholder="Find a company" value={q} maxLength={60} aria-label="Find a company or symbol" onChange={(e) => setQ(e.target.value)} /></label>
      <button type="button" className={"r7-fb" + (nf ? " on" : "")} onClick={() => { setOpen(null); setSheet(true); }}>{nf ? `Filters · ${nf}` : "Filters"}</button>
      <label className="r7-psort" title="Sort"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M7 4v16M3 16l4 4 4-4M17 20V4M13 8l4-4 4 4" /></svg>
        <select aria-label="Sort" value={`${c.f.sort}:${c.f.dir}`} onChange={(e) => { const [k, dir] = e.target.value.split(":"); c.setSort(k as SortKey, dir as Dir); }}>
          {SORTS.flatMap(([k, l]) => (["desc", "asc"] as Dir[]).map((dir) => <option key={k + dir} value={`${k}:${dir}`}>{l} · {dirLabel(k, dir)}</option>))}</select></label>
    </div>
    {c.f.industry && <div className="r7-act"><button className="r7-tagx" type="button" onClick={() => c.apply({ ...c.f, industry: "" })}>Industry: {short(c.f.industry)} ×</button></div>}
    <div className="r7-pcount"><span>{d ? showingText(c.offset, c.per, total) : c.res.isError ? "–" : "Loading…"}</span><I id="how-p" text="How we judge" label="How we judge a result" tip={TIPS.how} /></div>
    <Notes c={c} />
    {c.res.isLoading && !d ? <Waiting as="div" retry={() => c.res.refetch()}><div className="r7-skel" role="status" aria-label="Loading the companies" /></Waiting> : !rows.length ? (c.dateErr ? null : <Empty c={c} />) : groups.map((g, i) => <Fragment key={(g.date ?? "all") + i}>
      {g.date && (d?.locked ? <h3 className="r7-pday">{dLong(g.date)}{g.wait ? " · figures not out yet" : ""}</h3> : <h3 className="r7-pday">{dLong(g.date)} · {count(byDay.get(g.date) ?? g.rows.length)} {(byDay.get(g.date) ?? g.rows.length) === 1 ? "company" : "companies"}</h3>)}
      {g.rows.map((r) => <Fragment key={r.symbol}>{!grouped && <p className="r7-pdate">Declared {dShort(r.date)}</p>}
        <Card r={r} c={c} open={c.openRow === r.symbol} onToggle={() => c.setOpenRow(c.openRow === r.symbol ? null : r.symbol)} /></Fragment>)}
    </Fragment>)}
    {total > c.per && <Pager c={c} total={total} phone />}
    {sheet && <FilterSheet c={c} onClose={() => setSheet(false)} />}
  </>;
}

export type { Row };
