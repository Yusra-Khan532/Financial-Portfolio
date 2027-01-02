// Task #716 (Chinmay Jain, 13 Dec 2026: "make these ui changes in IPO and no other section shall be changes except this no where exisitng UI shall
// be isturbed apart from the IPO section", with the team's "IPO dashboard" design pack): /ipo rebuilt to the pack: the page head (breadcrumb, title,
// search with Type / Exchange / Sort, the meta line), the status tabs Open · Upcoming · Closed · Listed, the quick filters, the card grid, the
// Listed tab's listing-day chart and performance table, compare (tray and window), the details panel with the lot calculator, the FAQ and source.
// The page sits in the site's layout, whose header already has the site search, the theme switch and Sign in, so the pack's top bar and side menu
// are not drawn again; its colours follow the site's theme. Task #733 (14 Dec 2026): the look is the Mutual funds page's (its cards, boxes, borders,
// corners, padding, type, chips, drop-downs, switch and hover colours, read through the site's tokens in ipo-dashboard.css); every element, its place
// and its behaviour are unchanged.
// Data: the site's own API only (GET /api/ipos through lib/ipo useIpos; every IPO since 2020 through lib/ipoHistory), mapped to the pack's data
// contract in model.ts. No sample data; a field the API does not send shows the pack's blank with its reason.
// Kept from the page before (tasks #297, #307, #329, #631): ?view=now (the dashboard, the default), ?view=all (every IPO since 2020, now the Listed
// tab's second scope, the old view unchanged), ?view=deals (bulk & block deals and the anchor lock-ins: since task #727 on News & filings,
// /markets/block-bulk-deals since task #751, where this address now leads, its filters kept), ?open=<id> (opens that IPO's details), /ipo/all and /deals (redirects), the GMP record
// ("What GMP said vs what actually listed", under Listed), the seven-week timeline (under Upcoming), Add to Google Calendar, the IPO report links.
// The address also keeps the tab and the filters (tab, q, type, ex, sort, dir), so a view can be shared.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from "react-router";
import { useDocTitle } from "../lib/title";
import { useIpos, type Ipo } from "../lib/ipo";
import { gRange, listedRecently, type GRangeKey } from "../lib/ipoCalendar";
import { rowFromCalendar, useIpoHistory } from "../lib/ipoHistory";
import { asOf } from "../pages/IpoDrawer";
import { IpoAllView } from "../pages/IpoHistory";
import { GmpRecord, GSTATE0, type GState } from "../components/ipo/GmpRecord";
import { dealsRedirectTo } from "../lib/deals";
import { GMP_NOTE, EMPTY, TABS } from "./content";
import {
  matchesIssue, matchesListed, QUICK, QUICK_KEYS, sortIssues, sortListed, sortOk, SORTS, todayIST, toDetail, toIssue, toListed,
  type Detail, type Filters, type Issue, type Listed, type QuickKey, type TabKey,
} from "./model";
import { CalendarLink, PageHead, QuickFilters, StatusTabs } from "./Toolbar";
import { IpoRows, ListedRows } from "./PhoneIpos";
import { FbSeg, FilterBar, type FbPill } from "../components/filterbar/FilterBar";
import { LIST_PHONE, ListHead, SortList } from "../components/listpage/ListPage";
import { useMedia } from "../components/header/shared";
import { IpoCard } from "./IpoCard";
import { ListedTable, ListingChart } from "./Listed";
import { CompareModal, CompareTray, Layer } from "./Compare";
import { IpoDetails } from "./IpoDetails";
import { HelpSection } from "./HelpSection";
import { IpoYears } from "./IpoYears";
import { Timeline } from "./Timeline";
import { useToast } from "./parts";
// the views kept from the page before draw with their own sheets, as they did (Discover's dropdowns, the all-IPOs table, the GMP record, the deals)
import "../discovery/discover.css";
import "../styles/ipo-all.css";
import "../styles/ipo-all-compact.css";
import "../styles/ipo-calendar.css";
import "../styles/ipo-views.css";
import "./ipo-dashboard.css";
import "./ipo660ab.css";
import { useBackState } from "../lib/backState";   // task #927: Back from an offer document brings these choices back

export type View = "now" | "all" | "deals";
/** The view the address asks for; otherwise the dashboard. */
export const viewOf = (p: URLSearchParams): View => (p.get("view") === "all" ? "all" : p.get("view") === "deals" ? "deals" : "now");
const TAB_KEYS: TabKey[] = ["open", "upcoming", "closed", "listed"];
const WATCH_KEY = "finlit-ipo-watchlist";
const nf = (n: number) => n.toLocaleString("en-IN");

function readWatch(): string[] {
  try { const v = JSON.parse(localStorage.getItem(WATCH_KEY) || "[]"); return Array.isArray(v) ? v.filter((x) => typeof x === "string") : []; } catch { return []; }
}

export function IpoDashboardPage() {
  const [sp, setSp] = useSearchParams();
  const view = viewOf(sp);
  useDocTitle(view === "deals" ? "Bulk & block deals" : "IPO", view === "deals" ? "NSE's bulk, block and short-selling deals, each trade counted once, and the anchor lock-ins of recent IPO."
    : "Every open, upcoming and recently listed IPO in India, and every mainboard and SME IPO since 2020: dates, price band, lot size, subscription, GMP, listing price against issue price and return since IPO.");
  const { data, isLoading, isError, refetch } = useIpos();
  const hist = useIpoHistory();
  const loc = useLocation();
  const nav = useNavigate();
  const from = useMemo(() => ({ from: loc.pathname + loc.search }), [loc.pathname, loc.search]);
  const today = useMemo(() => todayIST(), []);
  const [toast, say] = useToast();
  const phone = useMedia(LIST_PHONE) && view === "now";

  // ------------------------------------------------------------------ data, mapped to the pack's contract
  const rows = useMemo(() => data ?? [], [data]);
  const issues = useMemo(() => rows.map(toIssue).filter((i): i is Issue => !!i), [rows]);
  const listed = useMemo(() => rows.filter((r) => listedRecently(r)).map(toListed), [rows]);
  const extra = useMemo(() => rows.filter((r) => r.status === "not_listed" && !r.recordId).map(rowFromCalendar), [rows]);
  const totalAll = hist.data ? hist.data.items.length + extra.length : undefined;
  const updatedLabel = asOf(rows.map((r) => r.updatedAt).filter((v): v is string => !!v).sort().pop());
  const fromProvider = rows.some((r) => r.source === "FinEdge");
  const avg = useMemo(() => { const g = listed.map((l) => l.listingGainPct).filter((v): v is number => v != null); return g.length ? g.reduce((a, b) => a + b, 0) / g.length : null; }, [listed]);

  // ------------------------------------------------------------------ the address: tab and filters
  const tabParam = sp.get("tab") as TabKey | null;
  const plainOpen = issues.filter((i) => i.status === "open").length;
  const tab: TabKey = view === "all" ? "listed" : tabParam && TAB_KEYS.includes(tabParam) ? tabParam
    : !isLoading && data && plainOpen === 0 ? (TAB_KEYS.find((k) => (k === "listed" ? listed.length : issues.some((i) => i.status === k))) ?? "open") : "open";
  const f: Filters = {
    q: sp.get("q") ?? "", board: sp.get("type") === "sme" || sp.get("type") === "mainboard" ? (sp.get("type") as Filters["board"]) : "all",
    exchange: sp.get("ex") === "NSE" || sp.get("ex") === "BSE" ? (sp.get("ex") as Filters["exchange"]) : "all",
    sort: sortOk(tab, sp.get("sort")) ? sp.get("sort")! : SORTS[tab][0][0], dir: sp.get("dir") === "asc" ? -1 : 1,
  };
  const patch = useCallback((p: Record<string, string | null>) => setSp((prev) => {
    const n = new URLSearchParams(prev);
    for (const [k, v] of Object.entries(p)) { if (v) n.set(k, v); else n.delete(k); }
    return n;
  }, { replace: true }), [setSp]);
  const [gm, setGm] = useBackState<GState>("ipo-gmp", { ...GSTATE0, board: f.board });
  const setGmP = useCallback((p: Partial<GState>) => setGm((s) => ({ ...s, ...p })), []);
  const set = (p: Partial<Filters>) => {
    const out: Record<string, string | null> = {};
    if ("q" in p) out.q = p.q || null;
    if ("board" in p) { out.type = p.board && p.board !== "all" ? p.board : null; setGmP({ board: p.board ?? "all" }); }   // Type also sets the GMP record's Board, as before
    if ("exchange" in p) out.ex = p.exchange && p.exchange !== "all" ? p.exchange : null;
    if ("sort" in p) out.sort = p.sort && p.sort !== SORTS[tab][0][0] ? p.sort : null;
    if ("dir" in p) out.dir = p.dir === -1 ? "asc" : null;
    patch(out);
  };

  // ------------------------------------------------------------------ quick filters, watchlist, compare, selection
  const [quick, setQuick] = useBackState<QuickKey[]>("ipo-quick", []);
  const [watch, setWatchRaw] = useState<string[]>(readWatch);
  const setWatch = (w: string[]) => { setWatchRaw(w); try { localStorage.setItem(WATCH_KEY, JSON.stringify(w)); } catch { /* private window: kept for this visit only */ } };
  const [compare, setCompare] = useBackState<string[]>("ipo-compare", []);
  const [compareOpen, setCompareOpen] = useBackState("ipo-compare-open", false);
  const [selId, setSelId] = useBackState<string | null>("ipo-open", null);
  const [hover, setHover] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const ctx = { today, watch };

  const inTab = useMemo(() => issues.filter((i) => i.status === tab && matchesIssue(i, f)), [issues, tab, f.q, f.board, f.exchange]); // eslint-disable-line react-hooks/exhaustive-deps
  const cards = useMemo(() => sortIssues(inTab.filter((i) => quick.every((k) => QUICK[k].test(i, ctx))), f.sort), [inTab, quick, f.sort, watch, today]); // eslint-disable-line react-hooks/exhaustive-deps
  const listedRows = useMemo(() => sortListed(listed.filter((l) => matchesListed(l, f)), f.sort, f.dir), [listed, f.q, f.board, f.exchange, f.sort, f.dir]); // eslint-disable-line react-hooks/exhaustive-deps
  const counts: Record<TabKey, number> = {
    open: issues.filter((i) => i.status === "open" && matchesIssue(i, f)).length, upcoming: issues.filter((i) => i.status === "upcoming" && matchesIssue(i, f)).length,
    closed: issues.filter((i) => i.status === "closed" && matchesIssue(i, f)).length, listed: listed.filter((l) => matchesListed(l, f)).length,
  };
  // task #660 (G4): the title card's figures count every IPO, whatever the filters under it say
  const nOf = (s: TabKey) => (s === "listed" ? listed.length : issues.filter((i) => i.status === s).length);
  const headFigures = (["open", "upcoming", "closed", "listed"] as TabKey[]).map((s) => ({ label: TABS.find((t) => t.key === s)!.label, value: isLoading ? undefined : isError ? null : nf(nOf(s)) }));
  const quickCounts = Object.fromEntries(QUICK_KEYS.map((k) => [k, inTab.filter((i) => QUICK[k].test(i, ctx)).length])) as Record<QuickKey, number>;
  const both = [...issues, ...listed];
  const typeCounts = { all: both.length, mainboard: both.filter((x) => x.board === "mainboard").length, sme: both.filter((x) => x.board === "sme").length };
  const exchCounts = { NSE: both.filter((x) => x.exchanges.includes("NSE")).length, BSE: both.filter((x) => x.exchanges.includes("BSE")).length };
  const T = TABS.find((t) => t.key === tab)!;
  const filtered = !!(f.q.trim() || f.board !== "all" || f.exchange !== "all");

  const byId = useMemo(() => new Map(rows.map((r) => [String(r.id), r])), [rows]);
  const ids = tab === "listed" ? listedRows.map((l) => l.id) : cards.map((i) => i.id);
  const idx = selId ? ids.indexOf(selId) : -1;
  const selRow: Ipo | undefined = selId ? byId.get(selId) : undefined;
  const sel: Detail | null = selRow ? toDetail(selRow) : null;
  const compareItems = compare.map((id) => issues.find((i) => i.id === id)).filter((i): i is Issue => !!i);

  const phonePills: FbPill[] = [];
  if (f.q.trim()) phonePills.push({ key: "q", label: `Search: ${f.q.trim()}`, onRemove: () => set({ q: "" }) });
  if (f.board !== "all") phonePills.push({ key: "board", label: f.board === "sme" ? "SME" : "Mainboard", onRemove: () => set({ board: "all" }) });
  if (f.exchange !== "all") phonePills.push({ key: "ex", label: f.exchange, onRemove: () => set({ exchange: "all" }) });
  for (const k of quick) phonePills.push({ key: k, label: QUICK[k].label, onRemove: () => setQuick((q) => q.filter((x) => x !== k)) });

  const openSel = (id: string, el?: HTMLElement | null) => { opener.current = el ?? (document.activeElement as HTMLElement | null); setSelId(id); };
  const closeSel = useCallback(() => {
    const id = selId; setSelId(null);
    const el = opener.current;
    setTimeout(() => { (el && el.isConnected ? el : document.querySelector<HTMLElement>(`[data-ipo="${id}"] :is(.ipd-hit, .ipd-hit660)`))?.focus?.(); }, 0);
  }, [selId]);
  const toggleWatch = (i: { key: string; name: string }) => {
    const on = watch.includes(i.key);
    setWatch(on ? watch.filter((s) => s !== i.key) : [...watch, i.key]);
    say(on ? `Removed ${i.name} from your IPO watchlist` : `Watching ${i.name}. Your IPO watchlist is kept in this browser.`);
  };
  const toggleCompare = (id: string) => setCompare((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id].slice(0, 3)));
  const closeCompare = useCallback(() => setCompareOpen(false), []);
  const onTab = (k: TabKey) => {
    setQuick([]); setSelId(null); setHover(null);
    setSp((prev) => {
      const n = new URLSearchParams();
      if (viewOf(prev) === "now") for (const key of ["q", "type", "ex"]) { const v = prev.get(key); if (v) n.set(key, v); }
      if (k !== "open") n.set("tab", k);
      return n;
    });
  };
  const onSortCol = (k: string) => set(f.sort === k ? { dir: f.dir === 1 ? -1 : 1 } : { sort: k, dir: 1 });
  const reset = () => { patch({ q: null, type: null, ex: null }); setGmP({ board: "all" }); setQuick([]); };
  const openListed = (l: Listed, el?: HTMLElement | null) => { if (l.recordId) nav(`/ipo/${l.recordId}`, { state: from }); else openSel(l.id, el); };

  // ?open=<id> (Markets cards and the calendar feed link an IPO with no report yet here): its details open at once, and the parameter goes
  const openParam = sp.get("open");
  useEffect(() => {
    if (!openParam || !data) return;
    if (byId.has(openParam)) { opener.current = null; setSelId(openParam); }
    patch({ open: null });
  }, [openParam, data, byId, patch]);

  // ------------------------------------------------------------------ the GMP record (under Listed) and the links to and from every IPO since 2020
  const [gmOpen, setGmOpen] = useBackState("ipo-gmp-open", false);
  const gmpBox = useRef<HTMLDivElement>(null);
  const [goRow, setGoRow] = useState(0);
  useEffect(() => {
    if (!goRow) return;
    const t = window.setTimeout(() => (gmpBox.current?.querySelector(".p4-grr.hl") ?? gmpBox.current)?.scrollIntoView?.({ behavior: "smooth", block: "center" }), 80);
    return () => window.clearTimeout(t);
  }, [goRow]);
  const toListedTab = () => setSp(() => new URLSearchParams({ tab: "listed" }));
  /** "How close GMP came for past listings →" in the details: the GMP record opens on By GMP range, on the issue's board, its range lit. */
  const goGmp = (i: Detail) => {
    if (!i.gmp) return;
    setSelId(null);
    setGm((s) => ({ ...s, view: "range", board: i.board, hl: gRange(i.gmp!.pct), range: "", shown: 50 }));
    setGmOpen(true); toListedTab(); setGoRow((n) => n + 1);
  };
  /** "See the breakdown by GMP range →" in every IPO since 2020: back to the last 30 days with the record open. */
  const openGmpBlock = () => { setGmP({ view: "range", hl: "", range: "" }); setGmOpen(true); toListedTab(); setGoRow((n) => n + 1); };
  /** "See the N →" in the record: every IPO since 2020 with that GMP range selected. */
  const seeRange = (k: GRangeKey) => {
    const p: Record<string, string> = { view: "all", status: "listed", gmp: k };
    if (gm.board !== "all") p.board = gm.board;
    setSp(new URLSearchParams(p)); window.scrollTo?.({ top: 0 });
  };
  const allListed = () => setSp(new URLSearchParams({ view: "all", status: "listed" }));

  // ------------------------------------------------------------------ ?view=deals: the bulk & block deals moved to News & filings (task #727)
  if (view === "deals") return <Navigate to={dealsRedirectTo(loc.search)} replace />;

  // task #660 (F1): on a phone the title and the date, one bar that stays, the four tabs and the IPOs as rows; the chart, the calendar and the rest follow
  const quickBar = <QuickFilters active={quick} counts={quickCounts} onToggle={(k) => setQuick((q) => (q.includes(k) ? q.filter((x) => x !== k) : [...q, k]))} onClear={() => setQuick([])} />;
  const listedChart = listed.length > 0 && <ListingChart listed={listed} avgPct={avg} hover={hover} onHover={setHover} onOpen={(l) => openListed(l)} />;

  // ------------------------------------------------------------------ the tab's body
  let body;
  if (isLoading) body = <div className="ipd-card ipd-empty ipd-wait" role="status">Loading the IPO calendar…</div>;
  else if (isError && !data) body = <div className="ipd-card ipd-empty" role="alert">The IPO calendar could not be loaded just now. <button type="button" className="ipd-lnk ipd-lnk--body" onClick={() => refetch()}>Try again</button></div>;
  else if (view === "all") body = <div className="ipo p4 ipv ipd-legacy"><IpoAllView extra={extra} onGmp={openGmpBlock} /></div>;
  else if (tab !== "listed") {
    const none = inTab.length === 0;
    body = (
      <>
        {!phone && quickBar}
        {cards.length > 0 && phone && <IpoRows items={cards} today={today} compare={compare} onCompare={toggleCompare} onOpen={openSel} />}
        {cards.length > 0 && !phone && <div className="ipd-g3">
          {cards.map((i, n) => (
            <IpoCard key={i.id} ipo={i} today={today} index={n} watched={watch.includes(i.key)} inCompare={compare.includes(i.id)} compareFull={compare.length >= 3}
              onOpen={(el) => openSel(i.id, el)} onWatch={() => toggleWatch(i)} onCompare={() => toggleCompare(i.id)} />
          ))}
        </div>}
        {cards.length === 0 && (none && !filtered
          ? <div className="ipd-card ipd-empty">{EMPTY[tab]}{tab === "open" && counts.upcoming > 0 ? <> <button type="button" className="ipd-lnk ipd-lnk--body" onClick={() => onTab("upcoming")}>See the {counts.upcoming} upcoming</button></> : null}</div>
          : <div className="ipd-card ipd-empty">No IPO matches these filters{quick.length ? " and quick filters" : ""}. <button type="button" className="ipd-lnk ipd-lnk--body" onClick={reset}>Clear filters</button></div>)}
        {tab === "upcoming" && <Timeline issues={issues.filter((i) => i.status !== "closed" && (f.board === "all" || i.board === f.board))} today={today} onOpen={(i, el) => openSel(i.id, el)} />}
      </>
    );
  } else {
    body = (
      <>
        {!phone && listedChart}
        {listedRows.length > 0 && phone && <ListedRows rows={listedRows} onOpen={openListed} />}
        {phone && listedChart}
        {listedRows.length > 0 && !phone && <ListedTable rows={listedRows} sortKey={f.sort} dir={f.dir} onSort={onSortCol} hover={hover} onHover={setHover} onOpen={(l) => openListed(l)} />}
        {listedRows.length === 0 && (listed.length === 0 ? <div className="ipd-card ipd-empty">{EMPTY.listed} <button type="button" className="ipd-lnk ipd-lnk--body" onClick={allListed}>See every IPO since 2020</button></div>
          : <div className="ipd-card ipd-empty">No listing in the last 30 days matches these filters. <button type="button" className="ipd-lnk ipd-lnk--body" onClick={reset}>Clear filters</button></div>)}
        <div className="ipd-foot-note">Listings in the last 30 days. GMP said = the last unofficial grey-market premium before listing (InvestorGain). A company with a FinLit IPO report opens it; the others open their details.</div>
        {rows.length > 0 && <div ref={gmpBox} className="ipo p4 ipv ipd-legacy ipd-gmprec"><GmpRecord ipos={rows} s={gm} set={setGmP} open={gmOpen} setOpen={setGmOpen} onSee={seeRange} /></div>}
      </>
    );
  }

  const scopeSeg = tab === "listed" && (
    <div className="ipd-seg" role="group" aria-label="Which listings">
      <button type="button" className={view === "now" ? "is-on" : ""} aria-pressed={view === "now"} onClick={toListedTab}>Last 30 days<span className="ipd-seg__c ipd-num">{listed.length}</span></button>
      <button type="button" className={view === "all" ? "is-on" : ""} aria-pressed={view === "all"} onClick={allListed}>Every IPO since 2020<span className="ipd-seg__c ipd-num">{totalAll != null ? nf(totalAll) : "…"}</span></button>
    </div>
  );

  return (
    <div className="wrap ipd">
      <div className={"ipd-main" + (phone ? " ipd-main--rows" : "")}>
        {phone ? <>
          <ListHead title="IPO dashboard" about={`Open, upcoming, closed and recently listed IPO, and every IPO since 2020. ${GMP_NOTE}`} line={<span role="status">{isLoading ? "Loading the IPO list" : `${counts[tab]} ${T.label.toLowerCase()}`} · updated {updatedLabel ?? "at a time the source did not record"}</span>} />
          <FilterBar id="ipo" pills={phonePills} canReset={phonePills.length > 0} onReset={reset} noun="filters"
            search={<input type="search" className="lp660-find" aria-label="Search for any IPO" placeholder="Search an IPO" value={f.q} autoComplete="off" onChange={(e) => set({ q: e.target.value })} />}
            row={<><FbSeg label="Type" value={f.board} onChange={(b) => set({ board: b as Filters["board"] })} options={[["all", `All (${typeCounts.all})`], ["mainboard", `Mainboard (${typeCounts.mainboard})`], ["sme", `SME (${typeCounts.sme})`]]} />
              <FbSeg label="Exchange" value={f.exchange} onChange={(x) => set({ exchange: x as Filters["exchange"] })} options={[["all", "All"], ["NSE", `NSE (${exchCounts.NSE})`], ["BSE", `BSE (${exchCounts.BSE})`]]} />
              {tab !== "listed" && <div className="ipd lp660-in">{quickBar}</div>}</>}
            list={{ show: `Show ${ids.length} IPO`, sort: <SortList plain value={f.sort} dir="desc" onPick={(sort) => set({ sort, dir: 1 })} items={SORTS[tab].map(([v, label]) => ({ v, label }))} /> }} />
        </> : <PageHead filters={f} set={set} tab={tab} typeCounts={typeCounts} exchCounts={exchCounts} updatedLabel={updatedLabel} showFilters={view === "now"} figures={headFigures}
          crumb={view === "all" ? <><Link className="ipd-lnk" to="/ipo">IPO</Link><span aria-hidden="true">›</span><span>Every IPO since 2020</span></> : undefined} />}
        <StatusTabs tab={tab} counts={counts} onTab={onTab} loading={isLoading} />

        <section id="ipd-panel" role="tabpanel" aria-labelledby={`ipd-tab-${tab}`}>
          <div className={"ipd-sec-h" + (phone ? " lp660-sech" : "")}>
            <h2 className="ipd-h2">{view === "all" ? "Every IPO since 2020" : T.title}</h2>
            <span className="ipd-num ipd-cnt">({view === "all" ? (totalAll != null ? nf(totalAll) : "…") : isLoading ? "…" : counts[tab]})</span>
            {scopeSeg}
          </div>
          <p className="ipd-blurb">{view === "all" ? "Every mainboard and SME issue: listing, subscription, GMP and return since. Its own filters and sort are below." : T.blurb}</p>
          {body}
        </section>

        {phone && <div className="card lp660-which"><h2>IPO dates in your calendar</h2><CalendarLink /></div>}
        <HelpSection updatedLabel={updatedLabel} fromProvider={fromProvider} />
        <IpoYears rows={hist.data?.items} />
      </div>

      {!compareOpen && <CompareTray items={compareItems} onRemove={toggleCompare} onOpen={() => setCompareOpen(true)} onClear={() => { setCompare([]); setCompareOpen(false); }} />}
      {compareOpen && compareItems.length > 1 && <CompareModal items={compareItems} today={today} onClose={closeCompare} />}
      {sel && (
        <IpoDetails ipo={sel} today={today} position={idx >= 0 ? idx + 1 : 1} total={idx >= 0 ? ids.length : 1}
          onPrev={() => idx > 0 && setSelId(ids[idx - 1])} onNext={() => idx >= 0 && idx < ids.length - 1 && setSelId(ids[idx + 1])} onClose={closeSel}
          watched={watch.includes(sel.key)} onWatch={() => toggleWatch(sel)} onGmp={goGmp} from={from} />
      )}
      {toast && <Layer><div className="ipd-toast" role="status">{toast}</div></Layer>}
    </div>
  );
}
