// The dashboard: a greeting row (date, market state, followed stocks, Setup chip, Customise), then the blocks in five sections (task #195, dashboard pack of 15 Nov 2026):
// Your money, Your watchlist, The market, Results and news, Tools, on every screen size. Every block can be moved inside its section, switched off or resized in Customise;
// a switched-off block leaves its section, and a section with no blocks is not shown. Descriptive only, information only.
// Task #316 (dashboard file 22, 22 Nov 2026): the page is shorter and nothing is removed. A four-figure strip under the heading; the section bar is a filter (one section
// or all; a dropdown on a phone); the three "at a glance" cards are one card with Equity / Mutual funds / ETFs; the three watchlist cards are one card; Results today and
// IPOs are stacked beside Filings and news, with one From dropdown for the section; FII / DII flows and Global markets share a row; every card has an expand button
// (its full version) and a ⋯ menu (open the full page, hide this card). The choices are kept on the account (prefs.dashUi).
const GlobalMarkets = lazy(() => import("../components/dashboard/GlobalMarkets").then((m) => ({ default: m.GlobalMarkets })));   // task #294: the map's data loads with this card only
import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { PhoneFold } from "../components/PhoneFold";
import { Navigate, useLocation, useSearchParams } from "react-router";
import { useAuth } from "../lib/auth";
import { RANK, useUI } from "../lib/ui";
import { WIDGETS, prefs, stepGroups, usePrefs, type WidgetPref } from "../lib/prefs";
import { useUniverse, type Row } from "../lib/screener";
import { useWatchlist, watch } from "../lib/watchlist";
import { useMyCompanies } from "../lib/mycompanies";
import { usePortfolio } from "../lib/portfolio";
import { aggOf } from "../lib/ledger";
import { useIndices } from "../lib/indices";
import { DEMO } from "../lib/demo";
import { useDocTitle } from "../lib/title";
import { firstName, greetingWord, istHour, longDay } from "../lib/dashboard";
import { marketWhen } from "../lib/dashPack";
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
import { SectionFilter, SectionHead, TodayStrip, type Sec } from "../components/dashboard/Today";
import { Dd, DxProvider, PaneCtx, SegDd, XSlot, useDashUi } from "../components/dashboard/dx";
import { useMfPortfolio } from "../lib/mfPortfolio";
import { useEtfPortfolio } from "../lib/etfPortfolio";
import { PLAN_FOR_PORTFOLIO, PLAN_FOR_PRISM } from "../lib/planGates";
import { SetupChip, useSetup } from "../components/dashboard/Setup";
import { Customise } from "../components/dashboard/Customise";
import { DashCardsProvider } from "../components/dashboard/DashCards";
import { ShowingBar } from "../components/dashboard/ShowingBar";
import { useDashPick, type PickKind } from "../lib/dashPick";
import { PageFaqs } from "../components/PageFaqs";
import { PageDisclaimer } from "../components/PageDisclaimer";
import { SwotTile } from "../swot/SwotBits";   // task #551: the AI portfolio summary's tile
import "../styles/sectors-pack.css";
import "../styles/dashboard.css";
import "../styles/dash316.css";
import { afterDot } from "../lib/dots";
import { HiddenAmountsBar, HideAmountsButton } from "../p1/hide/HideAmounts";   // task #621 (pack 04): the eye switch and its bar
/** Task #621 (pack 04): the blocks that hold the member's own money, where "Hide amounts" masks rupee amounts; market blocks keep theirs. */
const OWN = new Set(["glance", "portfolio", "mfglance", "etfglance", "mystocks"]);

/** Task #248: the Step 1 blocks that read the member's portfolios; the Showing bar sits above them when any is on. */
const PICKED = new Set(["mystocks", "say", "portfolio", "mfglance", "etfglance"]);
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
  const { user, ready, seesAll } = useAuth();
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
  // task #315: Learn → Your bookmark (lib/nav.ts) and the Word of the Day panel open /dashboard#dsh-learn: bring the Learn card into view once it is drawn,
  // and again after the blocks above it have loaded and pushed it down
  const { hash } = useLocation();
  useEffect(() => {
    if (hash !== "#dsh-learn" || !ready || !user) return;
    // task #316 filters the sections and lets a card be hidden: show the Tools section and the Learn card so the link always lands on it
    if (ui.sec !== "all" && ui.sec !== "tools") setUi({ sec: "tools" });
    if (ui.hidden.includes("learn")) setUi({ hidden: ui.hidden.filter((x) => x !== "learn") });
    const go = () => document.getElementById("dsh-b-learn")?.scrollIntoView({ block: "start" });
    const t = [50, 700, 1800].map((ms) => window.setTimeout(go, ms));
    return () => t.forEach(clearTimeout);
  }, [hash, ready, user]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #316: the counts on the portfolio switch (the same cached answers the panes read)
  const mfN = useMfPortfolio(has(PLAN_FOR_PORTFOLIO), pick.param.mf).data?.count ?? null;
  const etfN = useEtfPortfolio(has(PLAN_FOR_PORTFOLIO), pick.param.etf).data?.items.filter((e) => !e.gone).length ?? null;
  // In the demo there is no server: the first nine largest companies stand in for a watchlist.
  useEffect(() => { if (DEMO && !wl.seeded && rows.length) watch.seed([...rows].sort((a, b) => (b.market_cap || 0) - (a.market_cap || 0)).slice(0, 9).map((r) => r.symbol)); }, [rows, wl.seeded]);
  if (!ready) return <div className="wrap state" role="status"><div className="skeleton" style={{ height: 14, width: 200, margin: "40px auto" }} /></div>;
  if (!user) return <Navigate to="/login?next=%2Fdashboard" replace />;

  const all = seesAll;

  const meta = Object.fromEntries(WIDGETS.map((w) => [w.id, w]));
  const loadingFollowed = !followed.length && mine.isLoading;
  const loadingRows = uni.isLoading;
  // An administrator seeing every plan's features gets every block (founder, 14 Nov 2026), except "Gold & silver today": its prices come through Dhan,
  // whose terms do not allow showing them on the site, so it stays off until a licensed source is connected.
  // Task #641: the India pre-open brief is a Global Desk card: left out while the desk is closed to this reader (members until the owner opens it)
  const shown = p.dashboard.filter((w) => (w.on || (all && w.id !== "commodities")) && (w.id !== "worldbrief" || deskOpen));
  const groups = stepGroups(shown);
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
  const state = idx.data ? marketWhen(new Date(), idx.data.marketOpen, idx.data.asOf ?? null) : [];   // pack 04: "Market opens at 9:15 · Figures from Friday's close"
  const sub = [longDay(), ...state, followed.length ? `You follow ${followed.length} stock${followed.length === 1 ? "" : "s"}` : loadingFollowed ? null : "You follow no stocks yet"].filter(Boolean).map(afterDot).join(" · ");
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
  const visible = groups.filter((g) => ui.sec === "all" || g.step.id === ui.sec || !groups.some((x) => x.step.id === ui.sec));
  const fromNews = (g: (typeof groups)[number]) => g.step.id === "news" && symbols.length > 0 && g.blocks.some((b) => b.id === "resultstoday" || b.id === "filings")
    ? <Dd k="From" value={ui.who} onChange={(v) => setUi({ who: v })} options={[{ v: "market", label: "Market" }, { v: "mine", label: "My stocks" }]} label={`From: ${ui.who === "mine" ? "My stocks" : "Market"} (results and filings)`} /> : null;
  return (
    <DashCardsProvider userId={user.id}>
    <DxProvider>
    <div className="wrap dsh">
      <HiddenAmountsBar />
      <header className="dsh-head card">
        <div><div className="dsh-kicker">Dashboard</div><h1 className="ui-title">{greetingWord(istHour())}{name ? `, ${name}` : ""}</h1><p className="dsh-meta">{sub}</p></div>
        <div className="dsh-actions"><HideAmountsButton /><SetupChip steps={setup.steps} n={setup.n} />
          <button type="button" className="dsh-btn" aria-pressed={edit} onClick={() => { setEdit(!edit); if (params.has("edit")) setParams({}, { replace: true }); }}>{edit ? "Done" : "Customise"}</button></div>
      </header>
      {edit && <Customise layout={p.dashboard} plan={plan} onChange={(dashboard) => prefs.set({ dashboard })} onReset={() => prefs.set({ dashboard: [] })} onDone={() => setEdit(false)} />}
      <TodayStrip symbols={symbols} held={[...heldPick]} rows={rows} prism={has(PLAN_FOR_PRISM)} loading={loadingRows} />
      {/* task #551: the headline of the member's AI portfolio summary and its top "Worth reviewing first" item, linking to the card */}
      <div className="p1-root p1-inline" data-p1="hide" data-p1-hide=""><SwotTile /></div>
      <SectionFilter sections={groups.map((g) => ({ id: g.step.id as Exclude<Sec, "all">, title: g.step.title }))} />
      <div className="dsh-grid" id="dsh-grid" data-sec={ui.sec}>
        {visible.map((g, gi) => {
          const cells = [
            <SectionHead key={"step-" + g.step.id} id={`dsh-s-${g.step.id}`} title={g.step.title} line={g.step.line}>{fromNews(g)}</SectionHead>,
            ...(g.blocks.some((b) => PICKED.has(b.id)) ? [<div key="dsh-show" className="dsh-cell full" data-block="show"><ShowingBar pick={pick} kinds={kinds} /></div>] : []),
            ...cellsOf(g.blocks).map((c) => <div key={c.key} id={c.key === "stack" ? "dsh-b-stack" : `dsh-b-${c.key}`} className={"dsh-cell " + c.size + (c.key === "stack" ? " dx-stack" : "")} data-block={c.key} data-p1-hide={OWN.has(c.key) ? "" : undefined}>{c.key === "stack" ? cell(c) : <XSlot>{cell(c)}</XSlot>}</div>),
          ];
          // task #310 part E (05-phone.md, fix 6): with "All sections" chosen, a phone shows the sections after the second as closed rows (name and line).
          // One section picked in the section filter is already short, so it is drawn open. Desktop unchanged (PhoneFold draws nothing of its own there).
          return ui.sec !== "all" || gi < 2 ? cells : <PhoneFold key={"fold-" + g.step.id} page="dashboard" id={g.step.id} title={g.step.title} line={g.step.line ?? ""}>{cells}</PhoneFold>;
        })}
        {!shown.length && <Card id="empty" title="Nothing to show here"><p className="dsh-note">Every block is switched off. <button type="button" className="dsh-link" onClick={() => setEdit(true)}>Open Customise</button> to turn some on.</p></Card>}
      </div>
      <PageFaqs inline />
      <PageDisclaimer inline />{/* task #607: the Disclaimer box straight under the questions, then the sources line, as on the Mutual fund pages */}
      <p className="dsh-fine">Describes prices, flows and company health from filings and prices; not a recommendation. Information only, not investment advice.</p>
    </div>
    </DxProvider>
    </DashCardsProvider>
  );
}
