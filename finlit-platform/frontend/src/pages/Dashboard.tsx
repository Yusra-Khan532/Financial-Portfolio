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
import { FD_SLOTS, FD_OWN, COMPACT_DROP, fdPreOpen, fdPreset, fdRows, type FdId, type FdLayout } from "../lib/fdLayout";
import { FdHead, FiveFigures, PreOpen, SectionBar, Tour, fdJump, useFdSize, type TileMoney } from "../components/dashboard/fd/Frame";
import { FdCustomise, FdSection, HiddenRestore } from "../components/dashboard/fd/Sections";
import { MoneyBody, MoneyExpanded, MoneyTools, missingShort, moneyNote, useMoney } from "../components/dashboard/fd/Money";   // task #616 (pack 01): Your money
import { useWeek, WeekBody, weekLine, WeekTools } from "../components/dashboard/fd/Week";   // task #616 (pack 02): Your week ahead
import { AlertsBody, AlertsFolded, AlertsTools, useAlertsSection } from "../components/dashboard/fd/Alerts";   // task #616 (pack 03): Alerts
import { NewsBody, NewsTools } from "../components/dashboard/fd/News";   // task #616 (pack 04): News, results and IPOs
import { newsNote } from "../lib/fdNews";
import { IncomeBody, IncomeTools, useIncome } from "../components/dashboard/fd/Income";   // task #616 (pack 05): Dividends
import { FundsBody, FundsTools, useFunds } from "../components/dashboard/fd/Funds";   // task #616 (pack 06): Your funds this week
import { MarketBody, MarketTools, marketNote } from "../components/dashboard/fd/Market";   // task #616 (pack 07): The market
import { SECTORS_NOTE, SectorsBody, SectorsTools } from "../components/dashboard/fd/Sectors";   // task #616 (pack 08): Sectors and industries
import { FLOWS_NOTE, FlowsBody, FlowsTools } from "../components/dashboard/fd/Flows";   // task #616 (pack 09): FII / DII flows
import { GlobalBody, GlobalTools, useGlobalNote } from "../components/dashboard/fd/Global";   // task #616 (pack 10): Global markets
import { HeatBody, HeatTools, heatNote, useHeat } from "../components/dashboard/fd/Heat";   // task #616 (pack 11): Index heatmap
import { SCREENS_NOTE, ScreensBody, ScreensTools } from "../components/dashboard/fd/Screens";   // task #616 (pack 12): Your screens and baskets
import { useScreens } from "../lib/fdScreens";
import { LearnBody, MenuTools, ShortcutsBody, learnNote, useGlossary } from "../components/dashboard/fd/Learn";   // task #616 (pack 13): Learn and Shortcuts
import type { MoneyTab } from "../lib/fdMoney";
import "../components/dashboard/fd/fd.css";
import { useUniverse, type Row } from "../lib/screener";
import { useWatchlist, watch } from "../lib/watchlist";
import { useMyCompanies } from "../lib/mycompanies";
import { usePortfolio } from "../lib/portfolio";
import { aggOf } from "../lib/ledger";
import { useIndices } from "../lib/indices";
import { DEMO } from "../lib/demo";
import { useDocTitle } from "../lib/title";
import { firstName, greetingWord, istHour, longDay } from "../lib/dashboard";
import { dayWord } from "../lib/dashPack";
import { Card } from "../components/dashboard/parts";
import { MyStocks, Signals, type Followed } from "../components/dashboard/MyStocks";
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
import { AlertsScreens, Filings, Ipos, Learn, ResultsToday } from "../components/dashboard/NewsBlocks";
import { Buckets, CommoditiesW, DcfW, Locked, Movers, Results, SecondLook } from "../components/dashboard/Legacy";
import { WatchToday } from "../components/dashboard/Watch";
import { DxProvider, PaneCtx, SegDd, XSlot, useDashUi } from "../components/dashboard/dx";
import { useMfPortfolio } from "../lib/mfPortfolio";
import { useEtfPortfolio } from "../lib/etfPortfolio";
import { PLAN_FOR_PORTFOLIO, PLAN_FOR_PRISM } from "../lib/planGates";
import { SetupChip, useSetup } from "../components/dashboard/Setup";
import { DashCardsProvider } from "../components/dashboard/DashCards";
import { ShowingBar } from "../components/dashboard/ShowingBar";
import { useDashPick, type PickKind } from "../lib/dashPick";
import { PageFaqs } from "../components/PageFaqs";
import { PageDisclaimer } from "../components/PageDisclaimer";
import { SwotTile } from "../swot/SwotBits";   // task #551: the AI portfolio summary's tile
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
  const [edit, setEdit] = useState(params.get("edit") === "1");
  const rows: Row[] = uni.data?.rows ?? [];
  const bySym = useMemo(() => new Map(rows.map((r) => [r.symbol, r])), [rows]);
  const followed = useMemo<Followed[]>(() => {
    const out: Followed[] = [], seen = new Set<string>();
    for (const c of mine.companies.filter((c) => c.followed)) if (!seen.has(c.symbol)) { seen.add(c.symbol); out.push({ symbol: c.symbol, name: c.name ?? bySym.get(c.symbol)?.name ?? null }); }
    for (const s of [...wl.lists.flatMap((l) => l.symbols), ...pf.holdings.map((h) => h.symbol)]) if (!seen.has(s)) { seen.add(s); out.push({ symbol: s, name: bySym.get(s)?.name ?? null }); }
    return out;
  }, [mine.companies, wl, pf.holdings, bySym]);
  // task #248: Step 1 reads only the portfolios picked in its Showing bar; Steps 2 to 5 keep reading everything followed and held
  const pick = useDashPick(has(PLAN_FOR_PORTFOLIO));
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
  const setup = useSetup(followed.length, p.palette, plan);
  const [ui, setUi] = useDashUi();
  // task #616 (pack 00): the member's layout (saved with the account), one section shown alone, and the first-visit tour
  const L = p.dashLayout;
  const setL = (l: FdLayout) => prefs.set({ dashLayout: l });
  const [only, setOnly] = useState<FdId | null>(null);
  const [fdRef, fdSize] = useFdSize();
  const [tour, setTour] = useState(false);
  const [forced, setForced] = useState<FdId | null>(null);   // a link to a hidden section (#dsh-learn) shows it for this visit
  // task #616 (pack 01): Your money's figures (asked once for its five tabs), its tab (the persona's default), the expanded view and the account chooser
  const money = useMoney({ pick, held: heldPick, followed: followedPick, watch: watchSet, rows, funds: has(PLAN_FOR_PORTFOLIO) });
  const [mTab, setMTab] = useState<MoneyTab>(L.tab);
  useEffect(() => setMTab(L.tab), [L.person, L.tab]);
  const [mx, setMx] = useState(false), [accts, setAccts] = useState(false);
  // task #616 (pack 02): Your week ahead reads the exchange filings of every company held and followed (all accounts, like Steps 2 to 5)
  const week = useWeek(symbols);
  // task #616 (pack 05): Dividends this financial year, from the chosen portfolios' own dated buys and sales; "of your N companies" counts the shares held now
  const heldNow = useMemo(() => new Set(qtyPick.keys()), [qtyPick]);
  const income = useIncome(pick.holdings, heldNow, week.d?.records);
  const funds = useFunds(has(PLAN_FOR_PORTFOLIO), pick.param.mf);   // task #616 (pack 06): the same cached fund list Your money reads
  // task #616 (pack 03): Alerts opens by itself on an alert since the last look; otherwise as the member left it (Hide / Show, kept with the layout)
  const al = useAlertsSection();
  // task #616 rework (11 Dec 2026): the money tile shows section 01's own total for today and its shares' moves, never a second count
  const tileMoney: TileMoney = { today: money.classes.total.today, todayPct: money.classes.total.todayPct, rose: money.eq.filter((r) => (r.today ?? 0) > 0).length,
    shares: money.eq.length, known: money.eq.filter((r) => r.today != null).length, loading: money.loading, missing: missingShort(money.failed) };
  const [alSet, setAlSet] = useState<boolean | null>(null);
  const alOpen = alSet ?? (al.nNew > 0 || L.alertsOpen);
  const alToggle = () => { const next = !alOpen; setAlSet(next); setL({ ...L, alertsOpen: next }); };
  const watchOnly = useMemo(() => new Set([...watchSet].filter((s) => !pf.holdings.some((h) => h.symbol === s))), [watchSet, pf.holdings]);
  const endTour = useCallback(() => { setTour(false); if (!prefs.get().dashLayout.tour) prefs.set({ dashLayout: { ...prefs.get().dashLayout, tour: true } }); }, []);
  useEffect(() => { if (ready && user && !L.tour && !DEMO) { const t = window.setTimeout(() => { if (!prefs.get().dashLayout.tour) setTour(true); }, 1500); return () => clearTimeout(t); } }, [ready, user]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #315: Learn → Your bookmark (lib/nav.ts) and the Word of the Day panel open /dashboard#dsh-learn: bring the Learn card into view once it is drawn,
  // and again after the blocks above it have loaded and pushed it down
  const { hash } = useLocation();
  useEffect(() => {
    if ((hash !== "#dsh-learn" && hash !== "#fd-learn") || !ready || !user) return;
    // task #616: the Learn section may be off in the member's layout (it is for most personas) or another section shown alone: show it for this visit, unsaved,
    // and the Learn card inside it, so the link always lands on it
    setOnly(null);
    if (prefs.get().dashLayout.hidden.includes("learn")) setForced("learn");
    if (ui.hidden.includes("learn")) setUi({ hidden: ui.hidden.filter((x) => x !== "learn") });
    const go = () => (document.getElementById("dsh-b-learn") ?? document.getElementById("fd-learn"))?.scrollIntoView({ block: "start" });   // task #616 (pack 13): Learn is its own card now
    const t = [50, 700, 1800].map((ms) => window.setTimeout(go, ms));
    return () => t.forEach(clearTimeout);
  }, [hash, ready, user]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #316: the counts on the portfolio switch (the same cached answers the panes read)
  const mfN = useMfPortfolio(has(PLAN_FOR_PORTFOLIO), pick.param.mf).data?.count ?? null;
  const etfN = useEtfPortfolio(has(PLAN_FOR_PORTFOLIO), pick.param.etf).data?.items.filter((e) => !e.gone).length ?? null;
  // In the demo there is no server: the first nine largest companies stand in for a watchlist.
  useEffect(() => { if (DEMO && !wl.seeded && rows.length) watch.seed([...rows].sort((a, b) => (b.market_cap || 0) - (a.market_cap || 0)).slice(0, 9).map((r) => r.symbol)); }, [rows, wl.seeded]);
  const globalNote = useGlobalNote();   // pack 10: "3 of 7 open · 9 overseas indices: 7 down, 2 up"
  const heat = useHeat(rows);   // pack 11: the index, sort and view, shared by its tools, the line under its title and its tiles
  const screens = useScreens(!!user && (!L.hidden.includes("screens") || forced === "screens"));   // pack 12: asked only while the section is on
  const gloss = useGlossary(!!user && (!L.hidden.includes("learn") || forced === "learn" || !L.hidden.includes("tools")));   // pack 13: the glossary, while Learn or Shortcuts is on
  if (!ready) return <div className="wrap state" role="status"><div className="skeleton" style={{ height: 14, width: 200, margin: "40px auto" }} /></div>;
  if (!user) return <Navigate to="/login?next=%2Fdashboard" replace />;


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
      case "learn": return <Learn />;
      case "results": return legacy(<Results symbols={symbols.length ? symbols : ["RELIANCE"]} names={names} />);
      case "movers": return legacy(<Movers items={items} />);
      case "second": return legacy(<SecondLook items={items} meta={wl.meta} />);
      case "buckets": return legacy(<Buckets items={items} />);
      case "dcf": return <DcfW />;
      case "commodities": return legacy(<CommoditiesW />);
      default: return null;
    }
  };
  const kinds: PickKind[] = has(PLAN_FOR_PORTFOLIO) ? ["equity", "mf", "etf"] : ["equity"];   // the MF and ETF portfolios are Silver and up
  const name = firstName(user.name, user.email);
  // task #616 (pack 00): "Monday, 7 December · prices at the close · you hold 114 shares and follow 4 more"
  const asOf = idx.data?.asOf ?? null, closeDay = dayWord(new Date(), asOf);
  // task #616 (rework 2): the prices' trading day comes from the index feed; the screener list's as_of is the day its scores were worked out (a Saturday said "12 Dec close" for the 11 Dec prices)
  const priceOn = asOf ? asOf.slice(0, 10) : null;
  const prices = !idx.data ? null : idx.data.marketOpen ? "live prices" : closeDay === "Today" ? "prices at the close" : `prices at ${closeDay}'s close`;
  const nHeld = heldPick.size, nMore = Math.max(0, followed.length - nHeld);
  const holdLine = loadingFollowed ? null : nHeld ? `you hold ${nHeld} ${nHeld === 1 ? "share" : "shares"}${nMore ? ` and follow ${nMore} more` : ""}` : nMore ? `you follow ${nMore} ${nMore === 1 ? "stock" : "stocks"}` : "you hold and follow no stocks yet";
  const sub = [longDay(), prices, holdLine].filter(Boolean).join(" · ");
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
  const rowsFd = fdRows(forced ? { ...L, hidden: L.hidden.filter((x) => x !== forced) } : L, hasFd);
  const shownFd = (id: FdId) => rowsFd.some((r) => r.id === id);
  const drawn = only ? rowsFd.filter((r) => r.id === only) : rowsFd;
  // task #616 (pack 04): Your stocks · Whole market (kept with the dashboard settings, as the old "From" choice was); without stocks it is the whole market
  const newsScope: "mine" | "market" = symbols.length > 0 ? ui.who : "market";
  return (
    <DashCardsProvider userId={user.id}>
    <DxProvider>
    <div className="wrap dsh fd" data-density={L.density} data-fd-size={fdSize} ref={fdRef}>
      <HiddenAmountsBar />
      {fdPreOpen() && <PreOpen />}
      <FdHead greeting={`${greetingWord(istHour())}${name ? `, ${name}` : ""}`} line={sub} open={idx.data ? idx.data.marketOpen : null} layout={L}
        onPerson={(k) => setL({ ...fdPreset(k, L.tour), alertsOpen: L.alertsOpen })} onDensity={(d) => setL({ ...L, density: d, person: "own" })} onCustomise={() => setEdit(true)} onTour={() => setTour(true)}
        setup={<SetupChip steps={setup.steps} n={setup.n} />} />
      {edit && <FdCustomise layout={L} has={hasFd} onChange={setL} onDone={() => { setEdit(false); if (params.has("edit")) setParams({}, { replace: true }); }} />}
      <FiveFigures money={tileMoney} alerts={{ nNew: al.nNew, own: al.own, ready: al.ready, failed: al.failed }} follow={symbols} shown={shownFd} onGo={(id) => { setOnly(null); requestAnimationFrame(() => fdJump(id)); }} />
      {/* task #551: the headline of the member's AI portfolio summary and its top "Worth reviewing first" item, linking to the card */}
      <div className="p1-root p1-inline" data-p1="hide" data-p1-hide=""><SwotTile /></div>
      {rowsFd.length > 0 && <SectionBar list={rowsFd} only={only} onOnly={(id) => { setOnly(id); if (id) requestAnimationFrame(() => window.scrollTo({ top: Math.max(0, (document.getElementById("fd-sbar")?.offsetTop ?? 0) - 70), behavior: "smooth" })); }} />}
      <HiddenRestore />
      <div className="fd-grid" id="dsh-grid">
        {drawn.map((r) => {
          const blocks = inSlot(r.id);
          return (
            <FdSection key={r.id} id={r.id} n={r.n} w={r.w} explain={L.explain} note={r.id === "money" ? moneyNote(mTab, money) : r.id === "week" ? weekLine(week) : r.id === "alerts" ? (alOpen ? "Since you last looked · plus your industries that changed state this week" : "") : r.id === "news" ? newsNote(newsScope) : r.id === "income" ? "What your shares paid this financial year, and what is coming up" : r.id === "funds" ? "SIP debits, fund manager changes and funds that slipped in their category" : r.id === "market" ? marketNote(rows, priceOn, !!idx.data?.marketOpen) : r.id === "sectors" ? SECTORS_NOTE : r.id === "flows" ? FLOWS_NOTE : r.id === "global" ? globalNote : r.id === "heat" ? heatNote(heat.label, heat.cells.length || null) : r.id === "screens" ? SCREENS_NOTE : r.id === "learn" ? learnNote(gloss.term) : undefined}
              right={r.id === "news" ? <NewsTools scope={newsScope} onScope={(v) => setUi({ who: v })} hasStocks={symbols.length > 0} menu={<>
                <a role="menuitem" href="/results">Open Results</a>
                <a role="menuitem" href="/ipo">Open the IPO calendar</a>
                <a role="menuitem" href="/news">Open News &amp; filings</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "news"], person: "own" })}>Hide this section</button></>} />
              : r.id === "market" ? <MarketTools menu={<>
                <a role="menuitem" href="/markets">Open Markets today</a>
                <a role="menuitem" href="/macro">Open Rates and inflation</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "market"], person: "own" })}>Hide this section</button></>} />
              : r.id === "learn" ? <MenuTools label="Learn" menu={<>
                <a role="menuitem" href="/glossary">Open the glossary</a>
                <a role="menuitem" href="/learn">Open FinLit Learn</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "learn"], person: "own" })}>Hide this section</button></>} />
              : r.id === "tools" ? <MenuTools label="Shortcuts" menu={<>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "tools"], person: "own" })}>Hide this section</button></>} />
              : r.id === "screens" ? <ScreensTools d={screens} menu={<>
                <a role="menuitem" href="/advanced-score-screener">Open Ready-made screens</a>
                <a role="menuitem" href="/query-builder?view=baskets">Open Your baskets</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "screens"], person: "own" })}>Hide this section</button></>} />
              : r.id === "heat" ? <HeatTools s={heat} menu={<>
                <a role="menuitem" href="/markets">Open Markets today</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "heat"], person: "own" })}>Hide this section</button></>} />
              : r.id === "global" ? <GlobalTools menu={<>
                <a role="menuitem" href="/world/markets">Open World markets</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "global"], person: "own" })}>Hide this section</button></>} />
              : r.id === "flows" ? <FlowsTools menu={<>
                <a role="menuitem" href="/fii-dii">Open FII / DII flows</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "flows"], person: "own" })}>Hide this section</button></>} />
              : r.id === "sectors" ? <SectorsTools menu={<>
                <a role="menuitem" href="/sectors">Open Sector Pulse</a>
                <a role="menuitem" href="/sectors/rotation">Open Sector Rotation</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "sectors"], person: "own" })}>Hide this section</button></>} />
              : r.id === "funds" ? <FundsTools d={funds} menu={<>
                <a role="menuitem" href="/mf-portfolio">Open MF portfolio</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "funds"], person: "own" })}>Hide this section</button></>} />
              : r.id === "income" ? <IncomeTools d={income} menu={<>
                <a role="menuitem" href="/holdings#dividends">Open Dividends on Equity portfolio</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "income"], person: "own" })}>Hide this section</button></>} />
              : r.id === "money" ? <MoneyTools tab={mTab} onTab={setMTab} counts={money.counts} onExpand={() => setMx(true)} menu={<>
                <button type="button" role="menuitem" onClick={() => setAccts(!accts)}>{accts ? "Close the account chooser" : "Choose which accounts count"}</button>
                <a role="menuitem" href="/my-investments">Open All my investments</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "money"], person: "own" })}>Hide this section</button></>} />
              : r.id === "week" ? <WeekTools d={week} menu={<>
                <a role="menuitem" href="/results">Open the Results calendar</a>
                <a role="menuitem" href="/news">Open News &amp; filings</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "week"], person: "own" })}>Hide this section</button></>} />
              : r.id === "alerts" ? <AlertsTools d={al} open={alOpen} onToggle={alToggle} menu={<>
                <a role="menuitem" href="/alerts">Open alerts</a>
                <a role="menuitem" href="/sectors">Open Sector Pulse</a>
                <button type="button" role="menuitem" onClick={() => setL({ ...L, hidden: [...L.hidden, "alerts"], person: "own" })}>Hide this section</button></>} /> : undefined}>
              {r.id === "money" && <>
                {accts && <div className="dsh-grid fd-in"><div className="dsh-cell full" data-block="show"><ShowingBar pick={pick} kinds={kinds} /></div></div>}
                <MoneyBody d={money} tab={mTab} compact={L.density === "compact"} /></>}
              {r.id === "week" && <WeekBody w={week} watch={watchOnly} />}
              {r.id === "alerts" && (alOpen ? <AlertsBody d={al} /> : <AlertsFolded d={al} onOpen={alToggle} />)}
              {r.id === "news" && <NewsBody scope={newsScope} symbols={symbols} week={week} />}
              {r.id === "income" && <IncomeBody d={income} />}
              {r.id === "funds" && <FundsBody d={funds} />}
              {r.id === "flows" && <FlowsBody />}
              {r.id === "global" && <GlobalBody compact={L.density === "compact"} />}
              {r.id === "learn" && <LearnBody g={gloss} person={L.person} explain={L.explain} onExplain={(v) => setL({ ...L, explain: v, person: "own" })} />}
              {r.id === "tools" && <ShortcutsBody alerts={al.ownReady ? al.own : null} companies={rows.length || null} terms={gloss.terms.length || null} />}
              {r.id === "screens" && <ScreensBody d={screens} gold={has(PLAN_FOR_PRISM)} />}
              {r.id === "heat" && <HeatBody s={heat} loading={loadingRows} failed={uni.isError && !rows.length} asOf={priceOn} compact={L.density === "compact"} />}
              {r.id === "sectors" && <SectorsBody rows={rows} asOf={priceOn} compact={L.density === "compact"} />}
              {r.id === "market" && <MarketBody rows={rows} compact={L.density === "compact"} readings={blocks.some((b) => b.id === "marketread")} />}
              {blocks.length > 0 && <div className={"dsh-grid fd-in" + (r.id === "money" ? " fd-in-after" : "")}>
                {cellsOf(blocks).map((c) => <div key={c.key} id={c.key === "stack" ? "dsh-b-stack" : `dsh-b-${c.key}`} className={"dsh-cell " + (r.w === "half" ? "full" : c.size) + (c.key === "stack" ? " dx-stack" : "")} data-block={c.key} data-p1-hide={OWN.has(c.key) ? "" : undefined}>{c.key === "stack" ? cell(c) : <XSlot>{cell(c)}</XSlot>}</div>)}
              </div>}
            </FdSection>);
        })}
        {!rowsFd.length && <section className="fd-card full" id="fd-empty"><h2 className="fd-serif">Nothing to show here</h2><p className="fd-note">Every section is switched off. <button type="button" className="fd-lk" onClick={() => setEdit(true)}>Open Customise</button> to turn some on.</p></section>}
      </div>
      {tour && <Tour onEnd={endTour} />}
      {mx && <MoneyExpanded d={money} tab={mTab} onClose={() => setMx(false)} />}
      <PageFaqs inline />
      <PageDisclaimer inline />{/* task #607: the Disclaimer box straight under the questions, then the sources line, as on the Mutual fund pages */}
      <p className="dsh-fine">Describes prices, flows and company health from filings and prices; not a recommendation. Information only, not investment advice.</p>
    </div>
    </DxProvider>
    </DashCardsProvider>
  );
}
