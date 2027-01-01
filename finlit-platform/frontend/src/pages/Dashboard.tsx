// The dashboard: a greeting row (date, market state, followed stocks, Setup chip, Customise), then the blocks in five sections (task #195, dashboard pack of 15 Nov 2026):
// Your money, Your watchlist, The market, Results and news, Tools, on every screen size. Every block can be moved inside its section, switched off or resized in Customise;
// a switched-off block leaves its section, and a section with no blocks is not shown. Descriptive only, information only.
// Task #316 (dashboard file 22, 22 Nov 2026): the page is shorter and nothing is removed. A four-figure strip under the heading; the section bar is a filter (one section
// or all; a dropdown on a phone); the three "at a glance" cards are one card with Equity / Mutual funds / ETFs; the three watchlist cards are one card; Results today and
// IPOs are stacked beside Filings and news, with one From dropdown for the section; FII / DII flows and Global markets share a row; every card has an expand button
// (its full version) and a ⋯ menu (open the full page, hide this card). The choices are kept on the account (prefs.dashUi).
const GlobalMarkets = lazy(() => import("../components/dashboard/GlobalMarkets").then((m) => ({ default: m.GlobalMarkets })));   // task #294: the map's data loads with this card only
import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from "react";
import { Navigate, useLocation, useSearchParams } from "react-router";
import { useAuth } from "../lib/auth";
import { RANK, useUI } from "../lib/ui";
import { WIDGETS, prefs, usePrefs, type WidgetPref } from "../lib/prefs";
import { FD_SLOTS, FD_OWN, COMPACT_DROP, FD_IDS, fdPreOpen, fdPreset, fdRows, type FdId, type FdLayout } from "../lib/fdLayout";
import { AllSections, FdHead, FiveFigures, PreOpen, SectionBar, Tour, useFdSize, type TileMoney } from "../components/dashboard/fd/Frame";
import { FdDrawer, FdDrawerProvider } from "../components/dashboard/fd/Kit";   // task #748: the side panel
import { FdCustomise, FdSection, HiddenRestore } from "../components/dashboard/fd/Sections";
import { MoneyBody, MoneyExpanded, MoneyTools, missingShort, moneyNote, useMoney } from "../components/dashboard/fd/Money";   // task #616 (pack 01): Your money
import { useWeek, WeekBody, weekLine, WeekTools } from "../components/dashboard/fd/Week";   // task #616 (pack 02): Your week ahead
import { AlertsBody, AlertsTools, useAlertsSection, type Held } from "../components/dashboard/fd/Alerts";   // task #616 (pack 03): Alerts
import { NewsBody, NewsTools } from "../components/dashboard/fd/News";   // task #616 (pack 04): News, results and IPOs
import { newsNote } from "../lib/fdNews";
import { alertGroups, istMonth } from "../lib/fdAlerts";
import { IncomeBody, IncomeTools, useIncome } from "../components/dashboard/fd/Income";   // task #616 (pack 05): Dividends
import { FundsWeekStrip, useFunds } from "../components/dashboard/fd/Funds";   // task #616 (pack 06): the weekly fund checks; task #748: the top of the Mutual funds tab
import { MarketBody, MarketTools, marketNote } from "../components/dashboard/fd/Market";
import { BriefBody, BriefTools } from "../components/dashboard/fd/Brief";   // task #748 P4 (01 §05): the Market brief   // task #616 (pack 07): The market
import { SECTORS_NOTE, SectorsBody, SectorsTools } from "../components/dashboard/fd/Sectors";   // task #616 (pack 08): Sectors and industries
import { FLOWS_NOTE, FlowsBody, FlowsTools } from "../components/dashboard/fd/Flows";   // task #616 (pack 09): FII / DII flows
import { GlobalBody, GlobalTools, useGlobalNote } from "../components/dashboard/fd/Global";   // task #616 (pack 10): Global markets
import { HeatBody, HeatTools, heatNote, useHeat } from "../components/dashboard/fd/Heat";   // task #616 (pack 11): Index heatmap
import type { MoneyTab } from "../lib/fdMoney";
import "../components/dashboard/fd/fd.css";
import "../styles/dash660z.css";   // task #660 part Z: the Dashboard rows still open after task #748 (scoped to .fd and .fd-tok)
import { useUniverse, type Row } from "../lib/screener";
import { useWatchlist, watch } from "../lib/watchlist";
import { useMyCompanies } from "../lib/mycompanies";
import { usePortfolio } from "../lib/portfolio";
import { aggOf } from "../lib/ledger";
import { isLive, niftyOf, useIndices } from "../lib/indices";
import { DEMO } from "../lib/demo";
import { useDocTitle } from "../lib/title";
import { dayMonth, firstName, greetingWord, istHour, istToday } from "../lib/dashboard";
import { dayWord } from "../lib/dashPack";
import { Card } from "../components/dashboard/parts";
import { MyStocks, Signals, type Followed } from "../components/dashboard/MyStocks";
import { DashProviderMarks } from "../components/dashboard/DashProviderMarks";   // task #923
import { MarketToday } from "../components/dashboard/MarketToday";
import { Snapshot, Sectors } from "../components/dashboard/Snapshot";
import { MarketRead } from "../components/dashboard/MarketRead";
import { Flows } from "../components/dashboard/Flows";
import { WorldBriefCard } from "../components/dashboard/WorldBriefCard";   // task #641: Global Desk Part 11
import { useWorldStatus } from "../lib/world";
import { PortfolioGlance } from "../components/dashboard/Portfolio";
import { EtfsGlance, FundsGlance } from "../components/dashboard/FundsGlance";
import { Stress } from "../components/dashboard/Stress";
import { IndexHeatmap } from "../components/dashboard/Heatmap";
import { AlertsScreens, Filings, Ipos, ResultsToday } from "../components/dashboard/NewsBlocks";
import { Buckets, CommoditiesW, DcfW, Locked, Movers, Results, SecondLook } from "../components/dashboard/Legacy";
import { WatchToday } from "../components/dashboard/Watch";
import { DxProvider, PaneCtx, SegDd, XSlot, useDashUi } from "../components/dashboard/dx";
import { useMfPortfolio } from "../lib/mfPortfolio";
import { useEtfPortfolio } from "../lib/etfPortfolio";
import { useNotices } from "../lib/alerts";
import { PLAN_FOR_FUND_PORTFOLIO, PLAN_FOR_WATCHLIST } from "../lib/planGates";
import { SetupChip, useSetup } from "../components/dashboard/Setup";
import { DashCardsProvider } from "../components/dashboard/DashCards";
import { ShowingBar } from "../components/dashboard/ShowingBar";
import { useDashPick, type DashPick, type PickKind } from "../lib/dashPick";
import { FdFaq } from "../components/dashboard/fd/Faq";
import { PageDisclaimer } from "../components/PageDisclaimer";
import "../styles/sectors-pack.css";
import "../styles/dashboard.css";
import "../styles/dash316.css";
import { HiddenAmountsBar } from "../p1/hide/HideAmounts";   // task #621 (pack 04): the bar; task #616 (pack 01): the eye itself is in Your money
/** Task #621 (pack 04): the blocks that hold the member's own money, where "Hide amounts" masks rupee amounts; market blocks keep theirs. */
const OWN = new Set(["glance", "portfolio", "mfglance", "etfglance", "mystocks"]);

/** Task #248: the Step 1 blocks that read the member's portfolios; the Showing bar sits above them when any is on. */
/** Task #316: blocks shown together in one cell. The first of a set that is switched on takes the place of the set. */
const GLANCE = ["portfolio", "mfglance", "etfglance"] as const, WATCH = ["movers", "second", "buckets"] as const, STACK = ["resultstoday", "ipos"] as const, PAIR = ["flows", "globalmarkets"] as const;
const GLANCE_KEY = { portfolio: "eq", mfglance: "mf", etfglance: "etf" } as const;
type Cell = { key: string; ids: string[]; size: string };
/** One section's cells: the merged sets as above, the rest one block a cell, in the member's order. */
export function cellsOf(blocks: readonly WidgetPref[]): Cell[] {
  const on = new Set(blocks.map((b) => b.id)), out: Cell[] = [], done = new Set<string>();
  const has = (set: readonly string[]) => set.filter((id) => on.has(id));
  const filingsFull = blocks.some((b) => b.id === "filings" && b.size === "full");
  for (const b of blocks) {
    if (done.has(b.id)) continue;
    const set = ([GLANCE, WATCH, STACK, PAIR] as readonly (readonly string[])[]).find((x) => x.includes(b.id));
    if (!set) { out.push({ key: b.id, ids: [b.id], size: b.size }); continue; }
    const ids = has(set); ids.forEach((id) => done.add(id));
    if (set === GLANCE) out.push({ key: "glance", ids, size: "full" });
    else if (set === WATCH) out.push({ key: "watch", ids, size: "full" });
    // task #609: with "Filings and news" on the full row (its default since), Results today and IPO open now sit side by side, two halves of one row,
    // instead of one stack beside nothing; beside a half-width Filings (a member's own choice) they stay the stack, as before
    else if (set === STACK && ids.length > 1 && filingsFull) ids.forEach((id) => out.push({ key: id, ids: [id], size: "half" }));
    else if (set === STACK) out.push({ key: ids.length > 1 ? "stack" : ids[0], ids, size: on.has("filings") && !filingsFull ? "half" : "full" });
    else ids.forEach((id) => out.push({ key: id, ids: [id], size: ids.length > 1 ? "half" : "full" }));   // FII / DII flows beside Global markets
  }
  return out;
}

export function Dashboard() {
  useDocTitle("Dashboard", "Your FinLit dashboard: your stocks today, the market, results and filings, arranged your way.");
  const { user, ready } = useAuth();
  const { plan, has } = useUI();
  const p = usePrefs();
  const deskOpen = !!useWorldStatus().data?.desk;   // task #641: the Global Desk is open to this reader (members once the owner switches it on; administrators always)
  const wl = useWatchlist();
  const mine = useMyCompanies();
  const pf = usePortfolio();
  const uni = useUniverse();
  const idx = useIndices();
  const [params, setParams] = useSearchParams();
  const rows: Row[] = uni.data?.rows ?? [];
  const bySym = useMemo(() => new Map(rows.map((r) => [r.symbol, r])), [rows]);
  const followed = useMemo<Followed[]>(() => {
    const out: Followed[] = [], seen = new Set<string>();
    for (const c of mine.companies.filter((c) => c.followed)) if (!seen.has(c.symbol)) { seen.add(c.symbol); out.push({ symbol: c.symbol, name: c.name ?? bySym.get(c.symbol)?.name ?? null }); }
    for (const s of [...wl.lists.flatMap((l) => l.symbols), ...pf.holdings.map((h) => h.symbol)]) if (!seen.has(s)) { seen.add(s); out.push({ symbol: s, name: bySym.get(s)?.name ?? null }); }
    return out;
  }, [mine.companies, wl, pf.holdings, bySym]);
  // task #248: Step 1 reads only the portfolios picked in its Showing bar; Steps 2 to 5 keep reading everything followed and held
  const pick = useDashPick(has(PLAN_FOR_FUND_PORTFOLIO));
  const followedPick = useMemo<Followed[]>(() => {
    if (pick.choice.equity === "all") return followed;
    const keep = new Set([...mine.companies.filter((c) => c.followed).map((c) => c.symbol), ...wl.lists.flatMap((l) => l.symbols), ...pick.holdings.map((h) => h.symbol)]);
    return followed.filter((f) => keep.has(f.symbol));
  }, [followed, pick.choice.equity, pick.holdings, mine.companies, wl]);
  const heldPick = useMemo(() => new Set(pick.holdings.map((h) => h.symbol.toUpperCase())), [pick.holdings]);
  // task #235: what is left of each share, first in, first out within each portfolio, added across the picked ones (a name only, or a share sold in full, has none)
  const qtyPick = useMemo(() => { const m = new Map<string, number>(); for (const s of heldPick) { const q = aggOf(pick.holdings, s, "all")?.qty; if (q) m.set(s, q); } return m; }, [pick.holdings, heldPick]);
  const watchSet = useMemo(() => new Set(wl.lists.flatMap((l) => l.symbols)), [wl]);
  const items = followed.map((f) => bySym.get(f.symbol)).filter((r): r is Row => !!r);
  const caps = useMemo(() => new Map(rows.map((r) => [r.symbol, r.market_cap])), [rows]);
  const oneYear = useMemo(() => new Map(rows.map((r) => [r.symbol, r.return_1y ?? null])), [rows]);   // task #135: the 1 year column
  const names = useMemo(() => new Map(rows.map((r) => [r.symbol, r.name])), [rows]);
  const symbols = useMemo(() => followed.map((f) => f.symbol), [followed]);
  const setup = useSetup(followed.length, p.palette, has(PLAN_FOR_WATCHLIST));
  const [ui, setUi] = useDashUi();
  // task #616 (pack 00): the member's layout (saved with the account), one section shown alone, and the first-visit tour
  const L = p.dashLayout;
  const setL = (l: FdLayout) => prefs.set({ dashLayout: l });
  const [fdRef, fdSize] = useFdSize();
  const [tour, setTour] = useState(false);
  const [panel, setPanel] = useState<"all" | "cust" | null>(params.get("edit") === "1" ? "cust" : null);   // task #748: the side panel (All sections, Customise); ?edit=1 opens Customise
  // task #616 (pack 01): Your money's figures (asked once for its five tabs), its tab (the persona's default), the expanded view and the account chooser
  const money = useMoney({ pick, held: heldPick, followed: followedPick, watch: watchSet, rows, funds: has(PLAN_FOR_FUND_PORTFOLIO) });
  // Task #748 (team, 18 Dec 2026, point 1): the portfolio picker in Your money changes only Your money's summary, table and movers (the FAQ's words). With one
  // portfolio picked, the top line and the first figure counted only that one ("2 shares, 0 funds, 0 ETFs") while Sectors and the heatmap counted all 102.
  // Everything outside section 01 (top line, five figures, Market brief, Alerts' "What you hold", Week ahead's order, Dividends, the heatmap's names) now reads
  // all portfolios: the same figures, asked for every portfolio (with All portfolios picked both are the same cached answers, no extra request).
  const pickAll = useMemo<DashPick>(() => (pick.choice.equity === "all" && pick.choice.mf === "all" && pick.choice.etf === "all" ? pick
    : { ...pick, choice: { equity: "all", mf: "all", etf: "all" }, param: { equity: "all", mf: "all", etf: "all" }, holdings: pf.holdings, showing: null }), [pick, pf.holdings]);
  const heldAll = useMemo(() => new Set(pf.holdings.map((h) => h.symbol.toUpperCase())), [pf.holdings]);
  const moneyAll = useMoney({ pick: pickAll, held: heldAll, followed, watch: watchSet, rows, funds: has(PLAN_FOR_FUND_PORTFOLIO) });
  const [mTab, setMTab] = useState<MoneyTab>(L.tab);
  useEffect(() => setMTab(L.tab), [L.person, L.tab]);
  const [mx, setMx] = useState(false), [accts, setAccts] = useState(false);
  // task #616 (pack 02): Your week ahead reads the exchange filings of every company held and followed (all accounts, like Steps 2 to 5)
  const week = useWeek(symbols);
  // task #616 (pack 05): Dividends this financial year, from the chosen portfolios' own dated buys and sales; "of your N companies" counts the shares held now
  const heldNow = useMemo(() => { const m = new Set<string>(); for (const s of heldAll) if (aggOf(pf.holdings, s, "all")?.qty) m.add(s); return m; }, [pf.holdings, heldAll]);
  const income = useIncome(pf.holdings, heldNow, week.d?.records);   // task #748 (18 Dec, point 1): all portfolios, as Sectors and the heatmap
  const funds = useFunds(has(PLAN_FOR_FUND_PORTFOLIO), pick.param.mf);   // task #616 (pack 06): the same cached fund list Your money reads; task #748: its weekly checks head the Mutual funds tab
  // task #616 (pack 03): Alerts opens by itself on an alert since the last look; otherwise as the member left it (Hide / Show, kept with the layout)
  const al = useAlertsSection();
  const bell = useNotices();   // task #660 (W7): one unread count for the bell, the Alerts page and this page
  const alMonth = useMemo(() => alertGroups(al.list, istMonth(new Date())).length, [al.list]);   // task #748 (U-18): alert groups this month, as section 02 counts them
  // task #616 rework (11 Dec 2026): the money tile shows section 01's own total for today and its shares' moves, never a second count
  // task #748 (18 Dec, point 1): all portfolios, whatever Your money's picker shows
  const tileMoney: TileMoney = { today: moneyAll.classes.total.today, todayPct: moneyAll.classes.total.todayPct, rose: moneyAll.eq.filter((r) => (r.today ?? 0) > 0).length,
    shares: moneyAll.eq.length, known: moneyAll.eq.filter((r) => r.today != null).length, loading: moneyAll.loading, adding: moneyAll.adding, failed: moneyAll.pricesFailed, missing: missingShort(moneyAll.failed),
    total: moneyAll.classes.total.value, navOn: moneyAll.navOn ? dayMonth(moneyAll.navOn) : null };
  // task #748 P3: section 02's "What you hold" and its company names come from Your money's own rows (one source; a BSE code is never a name)
  const alHeld = useMemo<Held>(() => ({ value: new Map(moneyAll.eq.filter((r) => r.value != null).map((r) => [r.sym, r.value as number])),
    names: new Map([...moneyAll.wl, ...moneyAll.eq].map((r) => [r.sym, { name: r.name, ind: r.ind }])) }), [moneyAll.eq, moneyAll.wl]);   // all portfolios (18 Dec, point 1)
  const endTour = useCallback(() => { setTour(false); if (!prefs.get().dashLayout.tour) prefs.set({ dashLayout: { ...prefs.get().dashLayout, tour: true } }); }, []);
  useEffect(() => { if (ready && user && !L.tour && !DEMO) { const t = window.setTimeout(() => { if (!prefs.get().dashLayout.tour) setTour(true); }, 1500); return () => clearTimeout(t); } }, [ready, user]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #748: Learn is not one of the pack's 11 sections; "Your bookmark" (task #315) moved to the glossary, so an old /dashboard#dsh-learn link lands there
  const { hash } = useLocation();
  // task #316: the counts on the portfolio switch (the same cached answers the panes read)
  const mfN = useMfPortfolio(has(PLAN_FOR_FUND_PORTFOLIO), pick.param.mf).data?.count ?? null;
  const etfN = useEtfPortfolio(has(PLAN_FOR_FUND_PORTFOLIO), pick.param.etf).data?.items.filter((e) => !e.gone).length ?? null;
  // In the demo there is no server: the first nine largest companies stand in for a watchlist.
  useEffect(() => { if (DEMO && !wl.seeded && rows.length) watch.seed([...rows].sort((a, b) => (b.market_cap || 0) - (a.market_cap || 0)).slice(0, 9).map((r) => r.symbol)); }, [rows, wl.seeded]);
  const globalNote = useGlobalNote();   // pack 10: "3 of 7 open · 9 overseas indices: 7 down, 2 up"
  const heatNames = useMemo(() => new Map(moneyAll.eq.filter((r) => r.name).map((r) => [r.sym.toUpperCase(), r.name as string])), [moneyAll.eq]);
  const heat = useHeat(rows, false, heatNames);   // pack 11: the index, sort and view, shared by its tools, the line under its title and its tiles
  if (!ready) return <div className="wrap state" role="status"><div className="skeleton" style={{ height: 14, width: 200, margin: "40px auto" }} /></div>;
  if (!user) return <Navigate to="/login?next=%2Fdashboard" replace />;
  if (hash === "#dsh-learn" || hash === "#fd-learn") return <Navigate to="/glossary#your-bookmarks" replace />;


  const meta = Object.fromEntries(WIDGETS.map((w) => [w.id, w]));
  const loadingFollowed = !followed.length && mine.isLoading;
  const loadingRows = uni.isLoading;
  // An administrator seeing every plan's features gets every block (founder, 14 Nov 2026), except "Gold & silver today": its prices come through Dhan,
  // whose terms do not allow showing them on the site, so it stays off until a licensed source is connected.
  // Task #641: the India pre-open brief is a Global Desk card: left out while the desk is closed to this reader (members until the owner opens it)
  // task #616: every card is in its numbered section (the old per-card switches of Customise are replaced by the sections' own); a card hidden from its ⋯ menu stays hidden
  // ("N cards hidden · Show" brings it back). "Gold & silver today" stays off for everyone, as before. The India pre-open brief shows once the Global Desk is open to this reader.
  const shown = p.dashboard.filter((w) => !meta[w.id]?.off && (w.id !== "worldbrief" || deskOpen));
  const body = (id: string) => {
    const w = meta[id];
    if (RANK[plan] < RANK[w.min]) return <Card id={id} title={w.label}><Locked tier={w.min} label={w.label} /></Card>;
    const legacy = (el: React.ReactNode) => <Card id={id} title={w.label}>{el}</Card>;
    switch (id) {
      case "mystocks": return <MyStocks followed={followedPick} loading={loadingFollowed} watch={watchSet} held={heldPick} caps={caps} oneYear={oneYear} qty={qtyPick}
        mfPf={pick.param.mf} etfPf={pick.param.etf} heldIn={pick.heldIn} showing={pick.showing} eqPicked={pick.choice.equity === "all" ? null : pick.param.equity} />;
      case "say": return <Signals followed={followedPick} caps={caps} />;
      case "market": return <MarketToday />;
      case "globalmarkets": return <Suspense fallback={<Card id="globalmarkets" title="Global markets"><p className="dsh-note" role="status">Loading world markets…</p></Card>}><GlobalMarkets /></Suspense>;
      case "snapshot": return <Snapshot rows={rows} loading={loadingRows} />;
      case "sectors": return <Sectors rows={rows} loading={loadingRows} />;
      case "marketread": return <MarketRead rows={rows} loading={loadingRows} />;
      case "flows": return <Flows />;
      case "worldbrief": return <WorldBriefCard />;
      case "portfolio": return <PortfolioGlance held={[...heldPick]} rows={rows} loading={loadingRows} />;
      case "mfglance": return <FundsGlance pf={pick.param.mf} />;
      case "etfglance": return <EtfsGlance pf={pick.param.etf} />;
      case "stress": return <Stress followed={followed} loading={loadingFollowed} />;
      case "heatmap": return <IndexHeatmap rows={rows} loading={loadingRows} asOf={uni.data?.asOf} />;
      case "resultstoday": return <ResultsToday symbols={symbols} />;
      case "filings": return <Filings symbols={symbols} />;
      case "ipos": return <Ipos />;
      case "alerts": return <AlertsScreens />;
      case "results": return legacy(<Results symbols={symbols.length ? symbols : ["RELIANCE"]} names={names} />);
      case "movers": return legacy(<Movers items={items} />);
      case "second": return legacy(<SecondLook items={items} meta={wl.meta} />);
      case "buckets": return legacy(<Buckets items={items} />);
      case "dcf": return <DcfW />;
      case "commodities": return legacy(<CommoditiesW />);
      default: return null;
    }
  };
  const kinds: PickKind[] = has(PLAN_FOR_FUND_PORTFOLIO) ? ["equity", "mf", "etf"] : ["equity"];   // the MF and ETF portfolios are Silver and up
  const name = firstName(user.name, user.email);
  // task #748 (01 §1.3): row 2 of the top box, "Tue, 15 Dec · Live 10:25 IST · 114 shares · 7 funds · 4 ETFs · 2 followed"
  const asOf = idx.data?.asOf ?? null, closeDay = dayWord(new Date(), asOf);
  const priceOn = asOf ? asOf.slice(0, 10) : null;
  const istNow = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" });
  const today = istToday(), dayLine = new Date(today + "T00:00:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).replace(/^(\w+) /, "$1, ");
  const liveNow = isLive(idx.data, niftyOf(idx.data));   // task #748 rework: "Live" only once today's levels are in, never on yesterday's close
  const when = !idx.data ? null : liveNow ? `Live ${istNow} IST` : priceOn ? `Close of ${dayMonth(priceOn)}` : closeDay === "Today" ? "Prices at the close" : `Prices at ${closeDay}'s close`;
  const nHeld = moneyAll.eq.length, nFollowed = followed.filter((f) => !heldAll.has(f.symbol.toUpperCase())).length;   // all portfolios (18 Dec, point 1)
  // task #748 rework (17 Dec 2026): the counts are section 01's own (one source): held funds, not every fund row (the top line said "29 funds"
  // beside "7 funds" in the summary, tabs and table: the fund list's count includes followed funds with no units); held ETFs only (U-17)
  const mfHeld = moneyAll.counts.mf, etfHeld = moneyAll.counts.etfHeld;
  const heroLine: { b?: number; t: string }[] = [{ t: dayLine }, ...(when ? [{ t: when }] : []),
    { b: nHeld, t: nHeld === 1 ? "share" : "shares" }, ...(mfN != null ? [{ b: mfHeld, t: mfHeld === 1 ? "fund" : "funds" }] : []), ...(etfN != null ? [{ b: etfHeld, t: etfHeld === 1 ? "ETF" : "ETFs" }] : []),
    { b: nFollowed, t: "followed" }];
  const glanceIds = (shown.filter((w) => (GLANCE as readonly string[]).includes(w.id)).map((w) => w.id)) as (typeof GLANCE)[number][];
  const glanceLabel = (id: string) => id === "portfolio" ? `Equity (${heldPick.size} ${heldPick.size === 1 ? "share" : "shares"})` : id === "mfglance" ? `Mutual funds${mfN != null ? ` (${mfN} ${mfN === 1 ? "fund" : "funds"})` : ""}` : `ETFs${etfN != null ? ` (${etfN} ${etfN === 1 ? "ETF" : "ETFs"})` : ""}`;
  const glanceOn = glanceIds.find((id) => GLANCE_KEY[id] === ui.glance) ?? glanceIds[0];
  const cell = (c: Cell) => {
    if (c.key === "glance") return (
      <Card id="glance" title="Your portfolios at a glance" className="dsh-pg dx-glance"
        right={glanceIds.length > 1 ? <SegDd k="Portfolio" label="Portfolio" value={glanceOn} onChange={(id) => setUi({ glance: GLANCE_KEY[id] })} options={glanceIds.map((id) => ({ v: id, label: glanceLabel(id).replace(/ \(.*\)$/, ""), small: glanceLabel(id).match(/\((.*)\)$/)?.[1] }))} /> : undefined}>
        <PaneCtx.Provider value={{ active: glanceOn, label: glanceLabel }}>{glanceIds.map((id) => <div key={id} className="dx-pane-w">{body(id)}</div>)}</PaneCtx.Provider>
      </Card>);
    if (c.key === "watch") return <WatchToday items={items} loading={loadingFollowed || (followed.length > 0 && loadingRows)} plan={plan}
      parts={{ movers: c.ids.includes("movers") ? meta.movers.min : null, second: c.ids.includes("second") ? meta.second.min : null, buckets: c.ids.includes("buckets") ? meta.buckets.min : null }} />;
    if (c.key === "stack") return <>{c.ids.map((id) => <div key={id} className="dx-stack-i" id={`dsh-b-${id}`} data-block={id} data-p1-hide={OWN.has(id) ? "" : undefined}><XSlot>{body(id)}</XSlot></div>)}</>;
    return body(c.ids[0]);
  };
  // task #616 (pack 00): today's cards sit in the 14 numbered sections until each section's own part is built, so nothing disappears.
  // A section with nothing to show yet (Week ahead, Funds, Dividends, Screens) is left out of the page and the section bar, and Customise says it is being built.
  const inSlot = (id: FdId) => shown.filter((w) => (FD_SLOTS[id] as readonly string[]).includes(w.id) && !FD_OWN[id]?.has(w.id) && !(L.density === "compact" && COMPACT_DROP.has(w.id)));
  const hasFd = (id: FdId) => !!FD_OWN[id] || inSlot(id).length > 0;
  const rowsFd = fdRows(L, hasFd);
  const shownFd = (id: FdId) => rowsFd.some((r) => r.id === id);
  // task #616 (pack 04): Your stocks · Whole market (kept with the dashboard settings, as the old "From" choice was); without stocks it is the whole market
  const newsScope: "mine" | "market" = symbols.length > 0 ? ui.who : "market";
  // task #748: what each section says right now: its header line while folded, and its line in the All sections panel
  const sums: Partial<Record<FdId, string>> = { money: moneyNote(mTab, money), week: weekLine(week), news: newsNote(newsScope), market: marketNote(rows, priceOn, liveNow),
    sectors: SECTORS_NOTE, flows: FLOWS_NOTE, global: globalNote, heat: heatNote(heat.label, heat.total || null), alerts: al.ready ? `${bell.ready ? `${bell.unread} unread · ` : ""}${alMonth} this month` : undefined };
  const folded = (id: FdId) => L.collapsed.includes(id);
  const setFold = (id: FdId, v: boolean) => { const c = L.collapsed.filter((x) => x !== id); setL({ ...L, collapsed: v ? [...c, id] : c }); };
  // a pill, a figure or a line in All sections: open the section if folded, then bring its top under the sticky header and section bar
  const jump = (id: FdId) => {
    setPanel(null);
    if (folded(id)) setFold(id, false);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      const el = document.getElementById("fd-" + id), bar = document.getElementById("fd-sbar");
      if (!el) return;
      // task #660 (01-g1): on a phone held sideways the section bar does not stick (dash660z.css), so it takes no room under the header
      const off = (bar && getComputedStyle(bar).position === "sticky" ? bar.getBoundingClientRect().height : 0) + (parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--ui-header-h")) || 58) + 16;
      window.scrollTo({ top: Math.max(0, el.getBoundingClientRect().top + window.scrollY - off), behavior: "smooth" });
      el.classList.remove("fd-flash"); void el.offsetWidth; el.classList.add("fd-flash");
    }));
  };
  const hideMenu = (id: FdId) => <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, id], person: "own" })}>Hide this section</button>;
  return (
    <DashCardsProvider userId={user.id}>
    <DxProvider>
    <FdDrawerProvider>
    <div className="wrap dsh fd fd-tok" data-density={L.density} data-fd-size={fdSize} ref={fdRef}>
      <HiddenAmountsBar />
      {fdPreOpen() && <PreOpen />}
      <FdHead greeting={greetingWord(istHour())} name={name} line={heroLine} open={idx.data ? idx.data.marketOpen : null} layout={L}
        onPerson={(k) => setL(k === "own" ? { ...L, person: "own" } : fdPreset(k, L))} onDensity={(d) => setL({ ...L, density: d })} onCustomise={() => setPanel("cust")} onTour={() => setTour(true)}
        setup={<SetupChip steps={setup.steps} n={setup.n} />} />
      <FiveFigures money={tileMoney} alerts={{ unread: bell.unread, own: al.own, month: alMonth, ready: al.ready && (bell.ready || bell.failed), failed: al.failed || bell.failed }} follow={symbols} shown={shownFd} onGo={jump} />
      <DashProviderMarks followed={followed} />{/* task #923: results due and not in FinLit's data after the feed ended */}
      {rowsFd.length > 0 && <SectionBar list={rowsFd} onJump={jump} onAll={() => setPanel("all")} />}
      <HiddenRestore />
      <div className="fd-grid" id="dsh-grid">
        {rowsFd.map((r) => {
          const blocks = inSlot(r.id);
          return (
            <FdSection key={r.id} id={r.id} w={r.w} sum={sums[r.id]} folded={folded(r.id)} onFold={() => setFold(r.id, !folded(r.id))}
              right={r.id === "news" ? <NewsTools scope={newsScope} onScope={(v) => setUi({ who: v })} hasStocks={symbols.length > 0} menu={<>
                <a role="menuitem" href="/results">Open Results</a>
                <a role="menuitem" href="/ipo">Open the IPO calendar</a>
                <a role="menuitem" href="/news">Open News &amp; filings</a>{hideMenu("news")}</>} />
              : r.id === "brief" ? <BriefTools money={moneyAll} week={week} rows={rows} onMoney={() => jump("money")} menu={<>
                <a role="menuitem" href="/markets">Open Markets today</a>
                {deskOpen && <a role="menuitem" href="/world/brief">Open the India pre-open brief</a>}{hideMenu("brief")}</>} />
              : r.id === "market" ? <MarketTools rows={rows} menu={<>
                <a role="menuitem" href="/markets">Open Markets today</a>
                <a role="menuitem" href="/macro">Open Rates and inflation</a>{hideMenu("market")}</>} />
              : r.id === "heat" ? <HeatTools s={heat} menu={<>
                <a role="menuitem" href="/markets">Open Markets today</a>{hideMenu("heat")}</>} />
              : r.id === "global" ? <GlobalTools menu={<>
                <a role="menuitem" href="/world/markets">Open World markets</a>{hideMenu("global")}</>} />
              : r.id === "flows" ? <FlowsTools menu={<>
                <a role="menuitem" href="/fii-dii">Open FII / DII flows</a>{hideMenu("flows")}</>} />
              : r.id === "sectors" ? <SectorsTools menu={<>
                <a role="menuitem" href="/sectors">Open Sector Pulse</a>
                <a role="menuitem" href="/sectors/rotation">Open Sector Rotation</a>{hideMenu("sectors")}</>} />
              : r.id === "income" ? <IncomeTools d={income} menu={<>
                <a role="menuitem" href="/holdings#dividends">Open Dividends on Equity portfolio</a>{hideMenu("income")}</>} />
              : r.id === "money" ? <MoneyTools onExpand={() => setMx(true)} />
              : r.id === "week" ? <WeekTools d={week} menu={<>
                <a role="menuitem" href="/results">Open the Results calendar</a>
                <a role="menuitem" href="/news">Open News &amp; filings</a>{hideMenu("week")}</>} />
              : r.id === "alerts" ? <AlertsTools menu={<>
                <a role="menuitem" href="/alerts">Open alerts</a>
                <a role="menuitem" href="/sectors">Open Sector Pulse</a>{hideMenu("alerts")}</>} /> : undefined}>
              {r.id === "money" && <>
                {accts && <div className="dsh-grid fd-in"><div className="dsh-cell full" data-block="show"><ShowingBar pick={pick} kinds={kinds} /></div></div>}
                <MoneyBody d={money} tab={mTab} onTab={setMTab} compact={L.density === "compact"} pick={pick} onKinds={() => setAccts(!accts)} onAll={() => setMx(true)}
                  strip={has(PLAN_FOR_FUND_PORTFOLIO) ? <FundsWeekStrip d={funds} /> : undefined} /></>}
              {r.id === "week" && <WeekBody w={week} h={alHeld} />}
              {r.id === "brief" && <BriefBody money={moneyAll} week={week} rows={rows} onMoney={() => jump("money")} />}
              {r.id === "alerts" && <AlertsBody d={al} h={alHeld} />}
              {r.id === "news" && <NewsBody scope={newsScope} symbols={symbols} week={week} />}
              {r.id === "income" && <IncomeBody d={income} compact={L.density === "compact"} />}
              {r.id === "flows" && <FlowsBody compact={L.density === "compact"} />}
              {r.id === "global" && <GlobalBody compact={L.density === "compact"} />}
              {r.id === "heat" && <HeatBody s={heat} loading={loadingRows} failed={uni.isError && !rows.length} asOf={priceOn} compact={L.density === "compact"} />}
              {r.id === "sectors" && <SectorsBody rows={rows} asOf={priceOn} compact={L.density === "compact"} />}
              {r.id === "market" && <MarketBody rows={rows} compact={L.density === "compact"} />}
              {blocks.length > 0 && <div className={"dsh-grid fd-in" + (r.id === "money" ? " fd-in-after" : "")}>
                {cellsOf(blocks).map((c) => <div key={c.key} id={c.key === "stack" ? "dsh-b-stack" : `dsh-b-${c.key}`} className={"dsh-cell " + (r.w === "half" ? "full" : c.size) + (c.key === "stack" ? " dx-stack" : "")} data-block={c.key} data-p1-hide={OWN.has(c.key) ? "" : undefined}>{c.key === "stack" ? cell(c) : <XSlot>{cell(c)}</XSlot>}</div>)}
              </div>}
            </FdSection>);
        })}
        {!rowsFd.length && <section className="fd-card full" id="fd-empty"><h2 className="fd-serif">Nothing to show here</h2><p className="fd-note">Every section is switched off. <button type="button" className="fd-lk" onClick={() => setPanel("cust")}>Open Customise</button> to turn some on.</p></section>}
      </div>
      {tour && <Tour onEnd={endTour} />}
      {mx && <MoneyExpanded d={money} onClose={() => setMx(false)} />}
      {panel === "all" && <FdDrawer title="All sections" onClose={() => setPanel(null)}>
        <AllSections list={rowsFd} sums={sums} onJump={jump} onCustomise={() => setPanel("cust")}
          onFoldAll={(v) => { setL({ ...L, collapsed: v ? [...FD_IDS] : [] }); setPanel(null); }} /></FdDrawer>}
      {panel === "cust" && <FdDrawer title="Customise your dashboard" onClose={() => { setPanel(null); if (params.has("edit")) setParams({}, { replace: true }); }}>
        <FdCustomise layout={L} onChange={setL} onDone={() => { setPanel(null); if (params.has("edit")) setParams({}, { replace: true }); }} /></FdDrawer>}
      <FdFaq navOn={money.navOn} />{/* task #748 P7: the pack's nine questions, two columns (01 "FAQ and footer", 02 "FAQ (9)") */}
      <PageDisclaimer inline />{/* task #607: the Disclaimer box straight under the questions, then the sources line, as on the Mutual fund pages */}
      <p className="dsh-fine">Describes prices, flows and company health from filings and prices; not a recommendation. Information only, not investment advice.</p>
    </div>
    </FdDrawerProvider>
    </DxProvider>
    </DashCardsProvider>
  );
}
