// Task #715 part B (Discover pack of 13 Dec 2026, 01 §9 and §12, 04 §2–§6, 03 §2): All companies, desktop and phone.
//   Desktop: one filter bar (search, Theme, Stage, Macro sector, Industry grouped by sector with counts, Size with ₹ ranges and counts, More filters with
//   its badge) and Reset; the table's title bar (count, Ready-made views, Sort, Columns, the one Gold lock); the grouped table (group colours, sticky
//   heading 56 px from the top, widths from the weights, every heading sorts but Rotation · Pulse); row details; Rows 25 | 50 | 100 and pages.
//   Phone: search + Filters + Sort, company cards whose ▸ opens the same three parts, and a Filters bottom sheet.
// No required props: it reads the address (?q= ?open= ?theme= ?sector= …) and the member (plan, lists) itself. Describes; never a pick.
import { RetryButton } from "../../LoadState";   // task #660 (SW-2): a failed load offers Retry and the site status
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { watch } from "../../../lib/watchlist";
import { useUI } from "../../../lib/ui";
import { limitsFor } from "../../../lib/auth";
import {
  ALL_COLS, BANDS, COLS, CORNERS, EVENTS, GROUPS, SIZES, SIZE_WORD, STAGES, TRENDS, VIEWS, anySet, clearGold, colWidths, defaultCols, facet, filterRows,
  firstDir, fresh, groupSpans, moreCount, readAddress, reset, sortOptions, sortRows, viewCounts, visibleCols,
  type CRow, type ColKey, type Ctx, type FState, type SortKey, type ViewKey,
} from "./companies";
import { NOFIG, NOFIG_TITLE, belowHigh, count, crore, dLong, pct, pe, plural, roce, sign, slug, toneText } from "./format";
import { useCompanies715, useCompanyDetail, useMember, usePhone } from "./data";
import { Tip, closeTips } from "./Tip";
import { Sheet } from "./Sheet";
import "../../../styles/discover715b.css";

/** Where a theme link goes: the theme's own page (as live); the page shell may point it at its panel instead. */
export const themeHref = (thSlug: string) => `/discover/themes/${thSlug}`;
const STAGE_CLS: Record<string, string> = { Operating: "op", "Under execution": "ex", Planned: "pl", "MoU / pilot": "mou", "Not stated": "ns" };
const TREND_CLS: Record<string, string> = { "Strong uptrend": "su", Uptrend: "u", Sideways: "s", Downtrend: "d", "Strong downtrend": "sd" };
const BAND_CLS: Record<string, string> = { Strong: "su", Healthy: "u", Average: "s", Weak: "d", Poor: "sd" };
const PEER: Record<string, string> = { leader: "Leader", in_line: "In line", laggard: "Laggard" };
const colsKey = (uid: string | number | null) => `finlit-dsc-cols:${uid ?? "guest"}`;
const OLD_COL: Record<string, ColKey> = { cls: "cls", th: "th", ev: "ev", pr: "pr", st: "st", lt: "lt", r3m: "r3m", r1y: "r1y", hi: "hi", mc: "mc", cn: "cn" };

/** The Columns choice, kept per member in this browser for every Discover list (the key the other Discover tables read). */
function useCols(uid: string | number | null, reading: boolean): [Set<ColKey>, (k: ColKey, on: boolean) => void] {
  const read = useCallback((): Set<ColKey> => {
    try {
      const v = localStorage.getItem(colsKey(uid));
      if (v != null) return new Set(v.split(",").map((k) => OLD_COL[k]).filter(Boolean));
    } catch { /* storage blocked: the default */ }
    return defaultCols(reading);
  }, [uid, reading]);
  const [cols, setCols] = useState<Set<ColKey>>(read);
  useEffect(() => { setCols(read()); }, [read]);
  const set = useCallback((k: ColKey, on: boolean) => setCols((c) => {
    const n = new Set(c); if (on) n.add(k); else n.delete(k);
    try { localStorage.setItem(colsKey(uid), ALL_COLS.filter((x) => n.has(x)).join(",")); } catch { /* kept for this visit */ }
    return n;
  }), [uid]);
  return [cols, set];
}

const Miss = () => <span className="d7b-mut" title={NOFIG_TITLE}>{NOFIG}</span>;
const Val = ({ t, cls }: { t: string; cls?: string }) => (t === NOFIG ? <Miss /> : <span className={cls}>{t}</span>);
const Lock = () => <svg className="d7b-lk" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></svg>;
const Chev = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>;
const Search = () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>;

const evChips = (r: CRow) => EVENTS.filter((e) => r.ev[e.k]).map((e) => ({ k: e.k, t: `${r.ev[e.k]} ${r.ev[e.k] === 1 ? e.one : e.many}` }));
const cornerOf = (k: string | null) => CORNERS.find((c) => c.k === k) ?? null;

export function AllCompanies715() {
  const data = useCompanies715(), me = useMember(), phone = usePhone();
  const { toast, upgrade, has, plan } = useUI();
  const loc = useLocation(), nav = useNavigate();
  const rows = data.rows, reading = data.reading;
  const names = useMemo(() => ({
    themes: data.board?.themes ?? [],
    macros: [...new Set(rows.map((r) => r.mac).filter((x): x is string => !!x))].sort(),
    sectors: [...new Set(rows.map((r) => r.sc).filter((x): x is string => !!x))].sort(),
    industries: [...new Set(rows.map((r) => r.ind).filter((x): x is string => !!x))].sort(),
  }), [rows, data.board]);
  const [f, setF] = useState<FState>(fresh);
  const [open, setOpen] = useState("");
  const [pop, setPop] = useState<null | "views" | "cols" | "more">(null);
  const [sheet, setSheet] = useState(false);
  const [cols, setCol] = useCols(me.uid, !!reading);
  const ready = rows.length > 0;
  const jump = useRef<string>("");

  // the address: ?q= ?open= ?theme= ?sector= … (read again whenever it changes, once the data is in)
  useEffect(() => {
    if (!ready) return;
    const a = readAddress(loc.search, names);
    setF((p) => ({ ...a.f, sort: p.sort, dir: p.dir, per: p.per }));
    if (a.open) { setOpen(a.open); jump.current = a.open; }
  }, [loc.search, ready]); // eslint-disable-line react-hooks/exhaustive-deps
  // Gold → Free (a plan change or expiry): every Gold-only filter, view and sort comes off
  const wasGold = useRef(me.gold);
  useEffect(() => { if (wasGold.current && !me.gold) setF(clearGold); wasGold.current = me.gold; }, [me.gold]);

  const mineList = useMemo(() => {
    const w = new URLSearchParams(loc.search).get("list");
    return w === "portfolio" ? me.portfolio : w === "watchlist" ? me.watchlist : new Set([...me.portfolio, ...me.watchlist]);
  }, [me.portfolio, me.watchlist, loc.search]);
  const ctx: Ctx = useMemo(() => ({ gold: me.gold, mine: mineList }), [me.gold, mineList]);
  const list = useMemo(() => sortRows(filterRows(rows, f, ctx), f.sort, f.dir), [rows, f, ctx]);
  const pages = Math.max(1, Math.ceil(list.length / f.per)), page = Math.min(f.page, pages - 1);
  // ?open=: the page that holds that row, and the row in view
  useEffect(() => {
    const s = jump.current; if (!s || !list.length) return;
    const i = list.findIndex((r) => r.s === s);
    jump.current = "";
    if (i < 0) return;
    setF((p) => ({ ...p, page: Math.floor(i / p.per) }));
    const t = setTimeout(() => document.querySelector(`[data-d7b-row="${s.replace(/["\\]/g, "")}"]`)?.scrollIntoView?.({ block: "center" }), 120);
    return () => clearTimeout(t);
  }, [list]);
  const shown = list.slice(page * f.per, page * f.per + f.per);
  const upd = (p: Partial<FState>) => setF((x) => ({ ...x, ...p, page: 0 }));
  const vc = useMemo(() => viewCounts(rows, f, ctx), [rows, f, ctx]);
  const sizeN = useMemo(() => facet(rows, f, ctx, "size", (r) => r.sz), [rows, f, ctx]);
  const indN = useMemo(() => facet(rows, f, ctx, "ind", (r) => r.ind), [rows, f, ctx]);
  const ccN = useMemo(() => facet(rows, f, ctx, "cc", (r) => r.cc), [rows, f, ctx]);
  const vis = visibleCols(cols, me.gold);
  const filtered = anySet(f);
  const nMore = moreCount(f, me.gold), nViews = f.views.length;

  // one popover at a time; × or a click outside closes it
  const popBox = useRef<HTMLDivElement | null>(null);
  // the table's width, so a narrow screen keeps each figure's column wide enough (colWidths' MIN_PX)
  const [tw, setTw] = useState(0);
  const ro = useRef<ResizeObserver | null>(null);
  const tableRef = useCallback((el: HTMLTableElement | null) => {
    ro.current?.disconnect(); ro.current = null;
    if (!el || typeof ResizeObserver === "undefined") return;
    ro.current = new ResizeObserver(() => setTw(Math.round(el.clientWidth)));
    ro.current.observe(el);
  }, []);
  useEffect(() => {
    if (!pop) return;
    const down = (e: MouseEvent) => { if (popBox.current && !popBox.current.contains(e.target as Node)) setPop(null); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setPop(null); };
    document.addEventListener("mousedown", down); document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", down); document.removeEventListener("keydown", key); };
  }, [pop]);
  // a menu opens to the right of its button, or leftwards when there is not room for its 360 px before the screen's edge
  const [popR, setPopR] = useState(false);
  const togglePop = (k: "views" | "cols" | "more", btn?: HTMLElement) => {
    closeTips();
    if (btn) { const r = btn.getBoundingClientRect(); setPopR(r.left + 360 > window.innerWidth - 16 && r.right - 360 >= 16); }
    setPop((p) => (p === k ? null : k));
  };
  const boxRef = (k: string) => (el: HTMLDivElement | null) => { if (pop === k) popBox.current = el; };

  const clearSector = () => {
    upd({ sct: "" });
    const sp = new URLSearchParams(loc.search); sp.delete("sector");
    nav({ pathname: loc.pathname, search: sp.toString() ? "?" + sp : "" }, { replace: true });
  };
  const doReset = () => {
    setF(reset);
    if (/[?&](q|theme|sector|macro|industry|size|stage|event|mine|open)=/.test(loc.search)) nav({ pathname: loc.pathname, search: "" }, { replace: true });
  };
  const toggleWatch = (s: string, name: string) => {
    if (!me.signedIn) { toast("Sign in to keep a watchlist."); return; }
    if (watch.has(s)) { watch.remove(s); toast(`${name} removed from your watchlist.`); return; }
    const lim = limitsFor(plan);
    if (watch.total() >= lim.watchlist_symbols) {
      if (has("gold")) toast(`Your watchlist is full (${lim.watchlist_symbols} stocks).`); else upgrade("gold", `Your plan keeps up to ${lim.watchlist_symbols} stocks.`);
      return;
    }
    watch.add(s); toast(`${name} added to your watchlist.`);
  };
  const setSort = (k: SortKey, dir?: 1 | -1) => setF((x) => ({ ...x, sort: k, dir: dir ?? (x.sort === k ? (-x.dir as 1 | -1) : firstDir(k)), page: 0 }));
  const sortOpts = sortOptions(me.gold, f.sort, f.dir);
  const mine = (s: string) => me.portfolio.has(s) || me.watchlist.has(s);

  if (data.isError) return <div className="d7b d7b-co"><p className="d7b-empty" role="alert">All companies could not be loaded just now. <RetryButton /></p></div>;
  if (!ready) return <div className="d7b d7b-co"><p className="d7b-empty" aria-busy="true">Loading the companies…</p></div>;

  const themeOpts = names.themes.filter((t) => t.n > 0).slice().sort((a, b) => Number(a.broad) - Number(b.broad) || a.label.localeCompare(b.label));
  const indGroups = (() => {
    const by = new Map<string, Set<string>>();
    for (const r of rows) if (r.ind) { const sc = r.sc ?? "Other"; if (!by.has(sc)) by.set(sc, new Set()); by.get(sc)!.add(r.ind); }
    return [...by].sort((a, b) => a[0].localeCompare(b[0])).map(([sc, s]) => ({ sc, inds: [...s].sort() }));
  })();
  const showN = `Show ${count(list.length)}`;
  const cnt = `${count(list.length)} ${list.length === 1 ? "company" : "companies"}${filtered ? " match" : ""}`;
  const pageTxt = `Showing ${list.length ? count(page * f.per + 1) : 0}–${count(Math.min(list.length, page * f.per + f.per))} of ${count(list.length)}`;
  const viewsList = VIEWS.map((v) => {
    const lock = v.gold && !me.gold, on = f.views.includes(v.k), n = vc[v.k], dis = lock || (!on && (n ?? 0) === 0);
    return { ...v, lock, on, n, dis, go: () => { if (dis && !on) return; upd({ views: on ? f.views.filter((x) => x !== v.k) : [...f.views, v.k as ViewKey] }); } };
  });

  // ------------------------------------------------------------------ pieces shared by desktop and phone
  const sel = (label: string, value: string, onChange: (v: string) => void, opts: ReactNode, cls = "") =>
    <label className={"d7b-fsel " + cls}><span>{label}</span><select value={value} onChange={(e) => onChange(e.target.value)} aria-label={label}>{opts}</select></label>;
  const themeSel = (cls = "wide") => sel("Theme", f.th, (v) => upd({ th: v }), <><option value="">All themes</option>{themeOpts.map((t) => <option key={t.name} value={t.name}>{t.label}{t.broad ? " (broad)" : ""}</option>)}</>, cls);
  const stageSel = (cls = "") => sel("Stage", f.stage, (v) => upd({ stage: v }), <><option value="">Any stage</option>{STAGES.map((s) => <option key={s}>{s}</option>)}</>, cls);
  const macSel = (cls = "") => sel("Macro sector", f.mac, (v) => upd({ mac: v }), <><option value="">All</option>{names.macros.map((m) => <option key={m}>{m}</option>)}</>, cls);
  const indSel = (cls = "wide") => sel("Industry", f.ind, (v) => upd({ ind: v }), <><option value="">All industries</option>{indGroups.map((g) => <optgroup key={g.sc} label={g.sc}>{g.inds.map((i) => <option key={i} value={i}>{`${i} (${count(indN.get(i) ?? 0)})`}</option>)}</optgroup>)}</>, cls);
  const sizeSel = (cls = "") => sel("Size", f.size, (v) => upd({ size: v }), <><option value="">Any size</option>{SIZES.map((s) => <option key={s.k} value={s.k}>{`${s.l} · ${s.r} (${count(sizeN.get(s.k) ?? 0)})`}</option>)}</>, cls);
  const evSel = (cls = "d7b-pf") => sel("Filings, last 90 days", f.ev, (v) => upd({ ev: v }), <><option value="">Any filing</option>{EVENTS.map((e) => <option key={e.k} value={e.k}>{e.l}</option>)}</>, cls);
  const goldSels = me.gold
    ? <>{sel("Long-term trend", f.lt, (v) => upd({ lt: v }), <><option value="">Any</option>{TRENDS.map((t) => <option key={t}>{t}</option>)}</>, "d7b-pf")}
      {sel("Prism Fundamental", f.pr, (v) => upd({ pr: v }), <><option value="">Any</option>{BANDS.map((t) => <option key={t}>{t}</option>)}</>, "d7b-pf")}</>
    : <div className="d7b-pf d7b-lkline"><span className="d7b-lockb"><Lock />Gold</span><span>Long-term trend and Prism Fundamental filters</span></div>;
  const rotBox = <div className="d7b-pf">
    <span className="d7b-pfl">Sector Rotation box<Tip k="srot" /></span>
    <div className={"d7b-rbx" + (reading ? "" : " off")}>{CORNERS.map((c) => {
      const n = ccN.get(c.k) ?? 0, on = f.cc === c.k;
      return <button key={c.k} type="button" className={"d7b-rb0 c-" + c.k + (on ? " on" : "")} disabled={!reading || (!on && n === 0)} aria-pressed={on}
        onClick={() => upd({ cc: on ? "" : c.k })}><span>{c.a} {c.l}</span><b>{count(n)}</b></button>;
    })}</div>
    {!reading && <p className="d7b-note">No reading this week, so no company is in a box.</p>}
  </div>;
  const mineSw = <div className="d7b-pf d7b-pfrow"><span className="d7b-pfl">My names</span>
    <button type="button" role="switch" aria-checked={f.mine} className={"d7b-sw" + (f.mine ? " on" : "")} disabled={!me.signedIn}
      title={me.signedIn ? undefined : "Sign in to use your portfolio and watchlist"} onClick={() => upd({ mine: !f.mine })}><span className="d7b-knob" aria-hidden="true" />Only my names</button></div>;
  const viewRows = <div className="d7b-rvl">{viewsList.map((v) =>
    <button key={v.k} type="button" className={"d7b-rvw" + (v.on ? " on" : "") + (v.dis && !v.on ? " off" : "")} aria-pressed={v.on} aria-disabled={v.dis && !v.on} onClick={v.go}>
      <span className="d7b-ck" aria-hidden="true">{v.on ? "✓" : ""}</span><span className="d7b-rvt">{v.l}</span>
      {v.lock ? <span className="d7b-lockb d7b-sm"><Lock />Gold</span> : <b>{count(v.n ?? 0)}</b>}</button>)}</div>;
  const clearMore = () => upd({ ev: "", lt: "", pr: "", cc: "", mine: false });

  // ------------------------------------------------------------------ row details (01 §9.5)
  const details = (r: CRow) => <Details r={r} gold={me.gold} reading={reading} onInd={() => { upd({ ind: r.ind ?? "" }); }} watched={me.watchlist.has(r.s)} onWatch={() => toggleWatch(r.s, r.n)} />;

  // ------------------------------------------------------------------ phone (01 §12)
  if (phone) {
    const nF = [f.th, f.stage, f.mac, f.ind, f.size, f.sct].filter(Boolean).length + nMore + nViews;
    return <div className="d7b d7b-co d7b-ph">
      <div className="d7b-phbar">
        <label className="d7b-fsrch"><Search /><input type="search" placeholder="Company or symbol" aria-label="Find a company or symbol" value={f.q} onChange={(e) => upd({ q: e.target.value })} /></label>
        <button type="button" className={"d7b-tbtn" + (nF ? " on" : "")} onClick={() => setSheet(true)}>{nF ? `Filters · ${nF}` : "Filters"}</button>
      </div>
      <div className="d7b-phbar2"><span className="d7b-cnt">{pageTxt}</span>
        <label className="d7b-fsel bx"><span className="d7b-sr">Sort</span><select aria-label="Sort companies" value={`${f.sort}:${f.dir}`} onChange={(e) => { const [k, d] = e.target.value.split(":"); setSort(k as SortKey, Number(d) as 1 | -1); }}>
          {sortOpts.map((o) => <option key={o.v} value={o.v}>{o.l}</option>)}</select></label></div>
      {f.sct && <div className="d7b-fchip"><span>Sector: {f.sct}</span><button type="button" className="d7b-x" aria-label="Remove the sector filter" onClick={clearSector}>×</button></div>}
      {shown.length === 0 ? <p className="d7b-empty">No company matches these filters. <button type="button" className="d7b-lnk" onClick={doReset}>Reset them</button></p>
        : <div className="d7b-cards">{shown.map((r) => {
          const op = open === r.s, chips = evChips(r);
          return <article key={r.s} className={"d7b-pc" + (op ? " open" : "")} data-d7b-row={r.s}>
            <div className="d7b-pc-h"><div className="d7b-pc-t"><b>{r.n}</b>{mine(r.s) && <span className="d7b-yours">Yours</span>}</div>
              <button type="button" className={"d7b-rb" + (op ? " on" : "")} aria-expanded={op} aria-label={(op ? "Close" : "Open") + " the details of " + r.n} onClick={() => setOpen(op ? "" : r.s)}><Chev /></button></div>
            <p className="d7b-pc-s">{r.s} · <Link to={themeHref(r.thSlug)}>{r.thl}</Link> · <i className={"d7b-dot s-" + STAGE_CLS[r.st]} aria-hidden="true" />{r.st}</p>
            <p className="d7b-pc-n"><span>3M <Val t={pct(r.r3m)} cls={"d7b-n " + sign(r.r3m)} /></span><span>1Y <Val t={pct(r.r1y)} cls={"d7b-n " + sign(r.r1y)} /></span>
              <span><Val t={crore(r.mc)} /></span>{r.sz && <span className="d7b-mut">{SIZE_WORD[r.sz]}</span>}</p>
            {chips.length > 0 && <div className="d7b-evs l">{chips.slice(0, 2).map((e) => <span key={e.k} className="d7b-ev">{e.t}</span>)}{chips.length > 2 && <span className="d7b-evm">+{chips.length - 2} more</span>}</div>}
            {op && details(r)}
          </article>;
        })}</div>}
      <Pager page={page} pages={pages} go={(p) => setF((x) => ({ ...x, page: p }))} per={f.per} setPer={(n) => upd({ per: n })} txt={pageTxt} phone />
      {sheet && <Sheet title="Filters" onClose={() => setSheet(false)} foot={<><button type="button" className="d7b-pbtn" disabled={!filtered} onClick={doReset}>Reset</button>
        <button type="button" className="d7b-main" onClick={() => setSheet(false)}>{`Show ${plural(list.length, "company", "companies")}`}</button></>}>
        <div className="d7b-shf">
          {themeSel("d7b-st")}{stageSel("d7b-st")}{macSel("d7b-st")}{indSel("d7b-st")}{sizeSel("d7b-st")}{evSel("d7b-st")}
          {me.gold ? goldSels : <div className="d7b-pf d7b-lkline"><span className="d7b-lockb"><Lock />Gold</span><span>Long-term trend and Prism Fundamental filters</span></div>}
          {rotBox}
          <div className="d7b-pf"><span className="d7b-pfl">Ready-made views<Tip k="views" /></span>{viewRows}</div>
          {mineSw}
        </div>
      </Sheet>}
    </div>;
  }

  // ------------------------------------------------------------------ desktop
  const w = colWidths(vis, tw);
  const head = (k: SortKey, label: string) => {
    const on = f.sort === k;
    return <button type="button" className={"d7b-thb" + (on ? " on" : "")} onClick={() => setSort(k)} aria-label={`Sort by ${label}`}>
      {label} <span className="d7b-ar" aria-hidden="true">{on ? (f.dir < 0 ? "↓" : "↑") : "↕"}</span></button>;
  };
  const ariaSort = (k: SortKey | null) => (k && f.sort === k ? (f.dir < 0 ? "descending" : "ascending") : undefined);
  const firstOf = (i: number) => i === 0 || COLS.find((c) => c.k === vis[i - 1])!.g !== COLS.find((c) => c.k === vis[i])!.g;
  return <div className="d7b d7b-co">
    {pop && <div className="d7b-scrim0" aria-hidden="true" />}
    <section className="d7b-fw" aria-label="Filters">
      <div className="d7b-fbar">
        <label className="d7b-fsrch"><Search /><input type="search" placeholder="Company or symbol" aria-label="Find a company or symbol" value={f.q} onChange={(e) => upd({ q: e.target.value })} /></label>
        {themeSel()}{stageSel()}{macSel()}{indSel()}{sizeSel()}
        <div className="d7b-pw" ref={boxRef("more")}>
          <button type="button" className={"d7b-tbtn" + (pop === "more" ? " on" : "")} aria-expanded={pop === "more"} onClick={(e) => togglePop("more", e.currentTarget)}>More filters{nMore > 0 && <span className="d7b-bdg">{nMore}</span>} ▾</button>
          {pop === "more" && <div className={"d7b-pop" + (popR ? " r" : "")} role="dialog" aria-label="More filters">
            <div className="d7b-pop-h"><b>More filters</b><button type="button" className="d7b-x" aria-label="Close" onClick={() => setPop(null)}>×</button></div>
            {evSel()}{goldSels}{rotBox}{mineSw}
            <div className="d7b-pop-f"><button type="button" className="d7b-lnk" onClick={clearMore}>Clear these</button><button type="button" className="d7b-main d7b-sm" onClick={() => setPop(null)}>{showN}</button></div>
          </div>}
        </div>
      </div>
      <button type="button" className="d7b-reset" disabled={!filtered} onClick={doReset}>Reset</button>
    </section>
    {f.sct && <div className="d7b-fchip"><span>Sector: {f.sct}</span><button type="button" className="d7b-x" aria-label="Remove the sector filter" onClick={clearSector}>×</button></div>}
    <section className="d7b-tcard" aria-label="Companies">
      <div className="d7b-tcbar"><span className="d7b-cnt">{cnt}</span>
        <div className="d7b-pw" ref={boxRef("views")}>
          <button type="button" className={"d7b-tbtn" + (pop === "views" || nViews ? " on" : "")} aria-expanded={pop === "views"} onClick={(e) => togglePop("views", e.currentTarget)}>Ready-made views{nViews > 0 && <span className="d7b-bdg">{nViews}</span>} ▾</button>
          {pop === "views" && <div className={"d7b-pop" + (popR ? " r" : "")} role="dialog" aria-label="Ready-made views">
            <div className="d7b-pop-h"><b>Ready-made views</b><button type="button" className="d7b-x" aria-label="Close" onClick={() => setPop(null)}>×</button></div>
            <p className="d7b-mut d7b-sm">Filters you can switch on together. The number on each is how many companies it would leave, given the other filters.</p>
            {viewRows}
            <div className="d7b-pop-f"><button type="button" className="d7b-lnk" onClick={() => upd({ views: [] })}>Clear</button><button type="button" className="d7b-main d7b-sm" onClick={() => setPop(null)}>{showN}</button></div>
          </div>}
        </div>
        <label className="d7b-fsel bx"><span>Sort</span><select aria-label="Sort companies" value={`${f.sort}:${f.dir}`} onChange={(e) => { const [k, d] = e.target.value.split(":"); setSort(k as SortKey, Number(d) as 1 | -1); }}>
          {sortOpts.map((o) => <option key={o.v} value={o.v}>{o.l}</option>)}</select></label>
        <div className="d7b-pw" ref={boxRef("cols")}>
          <button type="button" className={"d7b-tbtn" + (pop === "cols" ? " on" : "")} aria-expanded={pop === "cols"} onClick={(e) => togglePop("cols", e.currentTarget)}>Columns <span className="d7b-bdg g">{vis.length}</span> ▾</button>
          {pop === "cols" && <div className={"d7b-pop" + (popR ? " r" : "")} role="dialog" aria-label="Columns">
            <div className="d7b-pop-h"><b>Columns</b><button type="button" className="d7b-x" aria-label="Close" onClick={() => setPop(null)}>×</button></div>
            <div className="d7b-ccl">{COLS.map((c, i) => {
              const lock = c.g === "rd" && !me.gold, on = cols.has(c.k) && !lock;
              return <div key={c.k} className="d7b-ccw">{(i === 0 || COLS[i - 1].g !== c.g) && <div className="d7b-ccg">{GROUPS[c.g]}</div>}
                <button type="button" className={"d7b-cck" + (on ? " on" : "") + (lock ? " off" : "")} aria-pressed={on} aria-disabled={lock} onClick={() => { if (!lock) setCol(c.k, !cols.has(c.k)); }}>
                  <span className="d7b-ck" aria-hidden="true">{on ? "✓" : ""}</span>{c.l}{lock && <span className="d7b-lockb d7b-sm">Gold</span>}</button></div>;
            })}</div>
            <p className="d7b-mut d7b-sm">Company is always shown. Your choice is kept for every Discover list.</p>
          </div>}
        </div>
        <span className="d7b-mut d7b-sm d7b-hint">Open a row (▸) for its details.</span>
        {!me.gold && <Link className="d7b-lockb end" to="/plans"><Lock />Prism and trend columns with Gold</Link>}
      </div>
      <table ref={tableRef} className="d7b-ct">
        <colgroup><col style={{ width: w.co + "%" }} />{vis.map((k) => <col key={k} style={{ width: w[k] + "%" }} />)}</colgroup>
        <thead>
          <tr className="d7b-grp"><th className="c-co" aria-hidden="true" />{groupSpans(vis).map((g, i) => <th key={g.g + i} colSpan={g.span} className={"c-" + g.g} scope="colgroup">{GROUPS[g.g]}</th>)}</tr>
          <tr className="d7b-hr">
            <th className="h-co" scope="col" aria-sort={ariaSort("co")}>{head("co", "Company")}</th>
            {vis.map((k, i) => { const c = COLS.find((x) => x.k === k)!;
              return <th key={k} scope="col" className={"h-" + c.g + (firstOf(i) ? " gf" : "")} aria-sort={ariaSort(c.sort)}>
                <span className="d7b-thw">{c.sort ? head(c.sort, c.l) : <span className="d7b-thn">{c.l}</span>}<Tip k={c.tip} o={{ reading }} /></span></th>; })}
          </tr>
        </thead>
        <tbody>
          {shown.map((r) => {
            const op = open === r.s;
            return [<tr key={r.s} className={"d7b-row" + (op ? " open" : "")} data-d7b-row={r.s}>
              <td className="d7b-tdco"><div className="d7b-cow">
                <button type="button" className={"d7b-rb" + (op ? " on" : "")} aria-expanded={op} aria-label={(op ? "Close" : "Open") + " the details of " + r.n} onClick={() => setOpen(op ? "" : r.s)}><Chev /></button>
                <div className="d7b-cot"><b className="d7b-nm" title={r.full}>{r.n}</b><span className="d7b-sym">{r.s}{mine(r.s) && <span className="d7b-yours">Yours</span>}</span></div></div></td>
              {vis.map((k, i) => <Cell key={k} k={k} r={r} first={firstOf(i)} />)}
            </tr>,
            op ? <tr key={r.s + ":d"} className="d7b-detr"><td colSpan={vis.length + 1}>{details(r)}</td></tr> : null];
          })}
        </tbody>
      </table>
      {shown.length === 0 && <p className="d7b-empty">No company matches these filters. <button type="button" className="d7b-lnk" onClick={doReset}>Reset them</button></p>}
      <Pager page={page} pages={pages} go={(p) => { setF((x) => ({ ...x, page: p })); setOpen(""); }} per={f.per} setPer={(n) => upd({ per: n })} txt={pageTxt} />
    </section>
  </div>;
}

function Cell({ k, r, first }: { k: ColKey; r: CRow; first: boolean }) {
  const g = COLS.find((c) => c.k === k)!.g, cls = "g-" + g + (first ? " gf" : "");
  switch (k) {
    case "cls": return <td className={cls + " d7b-tdl"} title={[r.mac, r.sc, r.ind].filter(Boolean).join(" › ")}>
      {r.sc || r.ind ? <><span className="d7b-v1">{r.sc ?? r.ind}</span>{r.ind && r.sc && r.ind !== r.sc && <span className="d7b-v2">{r.ind}</span>}</> : <Miss />}</td>;
    case "th": return <td className={cls + " d7b-tdl"}><Link className="d7b-thl" to={themeHref(r.thSlug)} title={r.thl}>{r.thl}</Link>
      <span className="d7b-stg"><i className={"d7b-dot s-" + STAGE_CLS[r.st]} aria-hidden="true" />{r.st}</span></td>;
    case "ev": { const e = evChips(r); return <td className={cls}>{e.length ? <div className="d7b-evs">{e.slice(0, 2).map((x) => <span key={x.k} className="d7b-ev">{x.t}</span>)}
      {e.length > 2 && <span className="d7b-evm">+{e.length - 2} more</span>}</div> : <span className="d7b-mut">None</span>}</td>; }
    case "pr": return <td className={cls}><span className="d7b-v1 b">{r.pr == null ? <Miss /> : r.pr}</span><span className={"d7b-v2 d7b-band b-" + (r.pl ? BAND_CLS[r.pl] : "nr")}>{r.pl ?? "Not rated"}</span></td>;
    case "st": case "lt": { const t = k === "st" ? r.strd : r.ltrd; return <td className={cls}><span className={"d7b-tr t-" + (t ? TREND_CLS[t] : "nr")}>{t ?? "Not rated"}</span></td>; }
    case "r3m": return <td className={cls}><Val t={pct(r.r3m)} cls={"d7b-n " + sign(r.r3m)} /></td>;
    case "r1y": return <td className={cls}><Val t={pct(r.r1y)} cls={"d7b-n " + sign(r.r1y)} /></td>;
    case "hi": return <td className={cls}>{r.hi == null ? <Miss /> : <><span className="d7b-v1">{belowHigh(r.hi)}</span>
      <span className="d7b-hb" aria-hidden="true"><i style={{ left: Math.max(0, Math.min(100, 100 - Math.abs(r.hi) * 2)) + "%" }} /></span></>}</td>;
    case "mc": return <td className={cls}><span className="d7b-v1 b"><Val t={crore(r.mc)} /></span>{r.sz && <span className="d7b-v2">{SIZE_WORD[r.sz]}</span>}</td>;
    case "cn": { const c = cornerOf(r.cc); return <td className={cls} title={c || r.pulse ? undefined : "No Sector Rotation or Pulse reading this week"}>
      {c || r.pulse ? <><span className={"d7b-v1 d7b-rot c-" + (c?.k ?? "none")}>{c ? `${c.a} ${c.l}` : "No reading"}</span><span className="d7b-v2">{r.pulse ?? "No reading"}</span></>
        : <><span className="d7b-v1 d7b-mut">No reading</span><span className="d7b-v2">latest week</span></>}</td>; }
  }
}

function Pager({ page, pages, go, per, setPer, txt, phone }: { page: number; pages: number; go: (p: number) => void; per: number; setPer: (n: 25 | 50 | 100) => void; txt: string; phone?: boolean }) {
  const nums: (number | "…")[] = [];
  for (let i = 0; i < pages; i++) {
    if (i === 0 || i === pages - 1 || Math.abs(i - page) <= (phone ? 0 : 1)) nums.push(i);
    else if (nums[nums.length - 1] !== "…") nums.push("…");
  }
  return <div className="d7b-tbar">
    {!phone && <span className="d7b-cnt">{txt}</span>}
    <label className="d7b-fsel bx d7b-sm"><span>Rows</span><select aria-label="Rows per page" value={per} onChange={(e) => setPer(Number(e.target.value) as 25 | 50 | 100)}>
      <option value={25}>25</option><option value={50}>50</option><option value={100}>100</option></select></label>
    {pages > 1 && <nav className="d7b-pager" aria-label="Pages">
      <button type="button" className="d7b-pg" disabled={page === 0} onClick={() => go(page - 1)}>{phone ? "←" : "← Previous"}</button>
      {nums.map((n, i) => (n === "…" ? <span key={"e" + i} className="d7b-mut" aria-hidden="true">…</span>
        : <button key={n} type="button" className={"d7b-pg" + (n === page ? " on" : "")} aria-current={n === page ? "page" : undefined} onClick={() => go(n)}>{n + 1}</button>))}
      <button type="button" className="d7b-pg" disabled={page >= pages - 1} onClick={() => go(page + 1)}>{phone ? "→" : "Next →"}</button>
    </nav>}
  </div>;
}

/** Row details (01 §9.5): Macro › Sector › Industry, Its industry today, and three boxes. */
function Details({ r, gold, reading, onInd, watched, onWatch }: { r: CRow; gold: boolean; reading: string | null; onInd: () => void; watched: boolean; onWatch: () => void }) {
  const q = useCompanyDetail(r.s, true), d = q.data;
  const ps = d?.passages ?? [], lead = ps.find((p) => p.names) ?? ps[0], rest = ps.filter((p) => p !== lead);
  const [more, setMore] = useState(false);
  const chips = evChips(r), c = cornerOf(r.cc);
  const also = r.also.filter((x) => x !== r.thl).slice(0, 2);
  const doc = d?.document ?? null;
  const pres = ["Investor presentation of " + (dLong(doc?.date ?? r.dd) || "—"), `${doc?.pages ?? r.pg ?? "—"} pages read`, also.length ? "Also mentions " + also.join(", ") : ""].filter(Boolean).join(" · ");
  const peer = r.lead ? `${PEER[r.lead]}${r.rank && r.ranked ? ` · ${r.rank} of ${r.ranked} in its peer group` : ""}` : "Not compared · not in the last weekly comparison";
  const filLink = r.lf?.l ?? d?.filings?.[0]?.l ?? null;
  return <div className="d7b-det">
    <div className="d7b-dtop">
      <nav className="d7b-crumb" aria-label="Where NSE places it">
        {r.mac ? <Link to={`/discover/sectors/${slug(r.mac)}`}>{r.mac}</Link> : <Miss />}<span aria-hidden="true">›</span>
        {r.mac && r.sc ? <Link to={`/discover/sectors/${slug(r.mac)}/${slug(r.sc)}`}>{r.sc}</Link> : <span>{r.sc ?? NOFIG}</span>}<span aria-hidden="true">›</span>
        {r.ind ? <button type="button" className="d7b-lnk" title={"Show only " + r.ind} onClick={onInd}>{r.ind}</button> : <Miss />}
      </nav>
      <span className="d7b-today"><b>Its industry today</b><span>Sector Rotation <b>{c ? `${c.a} ${c.l}` : "No reading"}</b></span><span>Sector Pulse <b>{r.pulse ?? "No reading"}</b></span>
        <span className="d7b-mut">· {reading ?? "latest week"}</span><Tip k="rotc" o={{ reading }} /></span>
    </div>
    <div className="d7b-dbx">
      <div className="d7b-dk">Why it is in {r.thl}</div>
      {lead ? <><p className="d7b-qt">“{lead.t.replace(/^["“]|["”]$/g, "")}”{lead.page ? <span className="d7b-mut"> · Page {lead.page}</span> : null}</p>
        {rest.length > 0 && <button type="button" className="d7b-lnk" aria-expanded={more} onClick={() => setMore(!more)}>{rest.length} more {rest.length === 1 ? "passage" : "passages"} from this presentation {more ? "▴" : "▾"}</button>}
        {more && rest.map((p, i) => <p key={i} className="d7b-qt s">“{p.t.replace(/^["“]|["”]$/g, "")}”{p.page ? <span className="d7b-mut"> · Page {p.page}</span> : null}</p>)}
        {d && d.words.length > 0 && <div className="d7b-wds"><span className="d7b-mut d7b-sm">Words that placed it</span>{d.words.slice(0, 6).map((x) => <span key={x} className="d7b-wd">{x}</span>)}</div>}</>
        : <p className="d7b-mut d7b-sm">The passage and the words that placed it load from the live presentation reading.</p>}
      <div className="d7b-kl"><span>Stage <b><i className={"d7b-dot s-" + STAGE_CLS[r.st]} aria-hidden="true" />{r.st}</b><Tip k="stage" up /></span>
        <span>Tone <b>{toneText(r.tone)}</b><Tip k="tone" up /></span></div>
      <p className="d7b-mut d7b-sm">{pres}{doc?.link && <> · <a className="d7b-lnk" href={doc.link} target="_blank" rel="noopener noreferrer">Read the presentation →</a></>}</p>
      <div className="d7b-peer"><span className="d7b-pk">Against peers<Tip k="peers" up /></span><span className={"d7b-pr pr-" + (r.lead ?? "n")}>{peer}</span></div>
    </div>
    <div className="d7b-dbx">
      <div className="d7b-dk">FinLit’s reading</div>
      {gold ? <div className="d7b-kv k3">
        <div><span>Prism</span><b>{r.pr ?? NOFIG} <span className={"d7b-band b-" + (r.pl ? BAND_CLS[r.pl] : "nr")}>{r.pl ?? "Not rated"}</span></b></div>
        <div><span>Short term</span><b><span className={"d7b-tr t-" + (r.strd ? TREND_CLS[r.strd] : "nr")}>{r.strd ?? "Not rated"}</span></b></div>
        <div><span>Long term</span><b><span className={"d7b-tr t-" + (r.ltrd ? TREND_CLS[r.ltrd] : "nr")}>{r.ltrd ?? "Not rated"}</span></b></div></div>
        : <div className="d7b-lockbox"><span className="d7b-lockb"><Lock />Gold</span><span>Prism and trends</span><Link className="d7b-go" to="/plans">See plans →</Link></div>}
      <div className="d7b-kv k4">
        <div><span>P/E</span><b><Val t={pe(r.pe)} /></b></div><div><span>ROCE</span><b><Val t={roce(r.roce)} /></b></div>
        <div><span>1 month</span><b><Val t={pct(r.r1m)} cls={"d7b-n " + sign(r.r1m)} /></b></div><div><span>1 year</span><b><Val t={pct(r.r1y)} cls={"d7b-n " + sign(r.r1y)} /></b></div></div>
      <div className="d7b-dk d7b-dk3">Filings, last 90 days</div>
      {chips.length > 0 && <div className="d7b-evs l">{chips.map((e) => <span key={e.k} className="d7b-ev">{e.t}</span>)}</div>}
      <p className="d7b-mut d7b-sm">{plural(r.fc, "filing", "filings")} in all · {r.lf ? `Latest: ${dLong(r.lf.d)} · ${r.lf.el}` : "No filing in 90 days"}
        {filLink && <> · <a className="d7b-lnk" href={filLink} target="_blank" rel="noopener noreferrer">Open the filing →</a></>}</p>
    </div>
    <div className="d7b-dbx">
      <div className="d7b-dk d7b-dk2">What to check</div>
      {r.verify.length ? <ul className="d7b-vl">{r.verify.slice(0, 3).map((v) => <li key={v}>{v}</li>)}</ul> : <p className="d7b-mut d7b-sm">Check the figures, orders, capacity and status in the presentation itself.</p>}
      <div className="d7b-dact"><Link className="d7b-main d7b-sm" to={`/stocks/${encodeURIComponent(r.s)}`}>Company report →</Link>
        <button type="button" className="d7b-pbtn" aria-pressed={watched} onClick={onWatch}>{watched ? "★ On your watchlist" : "☆ Add to watchlist"}</button></div>
    </div>
  </div>;
}
